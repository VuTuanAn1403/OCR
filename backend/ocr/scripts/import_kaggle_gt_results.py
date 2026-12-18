"""Verify a Kaggle GT result ZIP and import it into a new local directory."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts.kaggle_gt_runner import safe_path, digest, audit_task_artifacts


def verify_archive(archive_path, suite):
    suite = Path(suite)
    plan = json.loads((suite / "assignments.json").read_text(encoding="utf-8"))
    checksums = json.loads((suite / "checksums.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate result ZIP entry")
        manifest = json.loads(archive.read("results-manifest.json"))
        if manifest.get("schema_version") != "ocr-extgt-kaggle-results-v1":
            raise ValueError("Unsupported results manifest")
        if manifest["plan_id"] != plan["plan_id"] or manifest["job"] not in plan["jobs"]:
            raise ValueError("Wrong job or assignment plan")
        expected_tasks = {t["id"] for t in plan["jobs"][manifest["job"]]["tasks"]}
        if set(manifest["task_completion"]) != expected_tasks:
            raise ValueError("Result task ownership differs from the plan")
        files = manifest["files"]
        if set(names) != set(files) | {"results-manifest.json"}:
            raise ValueError("ZIP contents differ from the sealed manifest")
        for name, expected in files.items():
            safe_path(Path.cwd(), name)
            info = archive.getinfo(name)
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Result ZIP symlinks are forbidden")
            with archive.open(name) as stream:
                h = hashlib.sha256()
                for chunk in iter(lambda: stream.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() != expected:
                raise ValueError(f"Result checksum mismatch: {name}")
        identity = json.loads(archive.read("package_identity.json"))
        if identity.get("source_manifest_sha256") != checksums["source_manifest_sha256"]:
            raise ValueError("Results came from a different source package")
        actual_assignment = json.loads(archive.read("assignment.json"))
        if actual_assignment["assignment"] != plan["jobs"][manifest["job"]]:
            raise ValueError("Per-job assignment differs")
        # Confirm the local official cohort has not changed since packaging.
        with zipfile.ZipFile(suite / "ocr_extgt_source.zip") as source:
            if digest(suite / "ocr_extgt_source.zip") != checksums["source_zip_sha256"]:
                raise ValueError("Local source package changed")
            for filename in plan["jobs"][manifest["job"]]["manifests"]:
                clean = json.loads(source.read("research/external_gt/manifests/" + filename))
                full_path = ROOT / "research/external_gt/manifests" / filename
                if digest(full_path) != clean["source_manifest_sha256"]:
                    raise ValueError(f"The local cohort changed: {filename}")
        cohorts = {}
        for filename in plan["jobs"][manifest["job"]]["manifests"]:
            full = json.loads((ROOT / "research/external_gt/manifests" / filename).read_text(encoding="utf-8"))
            cohorts[full["benchmark_id"]] = full["samples"]
        audits = {}
        for task in plan["jobs"][manifest["job"]]["tasks"]:
            prefix = "tasks/" + task["id"] + "/"
            audits[task["id"]] = audit_task_artifacts(task,
                lambda n: json.loads(archive.read(prefix + n)),
                lambda n: files[prefix + n], cohorts[task["benchmark"]])
        manifest["verified_task_results"] = audits
        manifest["verified_prediction_status"] = "PREDICTIONS_COMPLETE" if all(a["complete"] for a in audits.values()) else "PARTIAL"
    return manifest


def import_archive(archive_path, suite, destination):
    archive_path, suite, destination = Path(archive_path), Path(suite), Path(destination).resolve()
    if destination.exists():
        raise FileExistsError("Use a new import directory; running Anti outputs must stay untouched")
    manifest = verify_archive(archive_path, suite)
    destination.mkdir(parents=True)
    with zipfile.ZipFile(archive_path) as archive:
        for name in archive.namelist():
            target = safe_path(destination, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as source, target.open("xb") as output:
                for chunk in iter(lambda: source.read(1 << 20), b""):
                    output.write(chunk)
    # Join reporting-only strata AFTER inference, retaining the original prediction file.
    evaluation_inputs = []
    if manifest["job"] == "k3":
        full = json.loads((ROOT / "research/external_gt/manifests/ext03_pubtables1m_tsr_test200.json").read_text(encoding="utf-8"))
        strata = {s["sample_id"]: s["complexity"] for s in full["samples"]}
        for task_id in ("EXT03_TF_FAST_200", "EXT03_TF_ACCURATE_200"):
            if not manifest["verified_task_results"][task_id]["complete"]:
                continue
            raw_path = destination / "tasks" / task_id / "predictions.json"
            data = json.loads(raw_path.read_text(encoding="utf-8"))
            rows = data["predictions"]
            if len(rows) != len(strata) or {r["sample_id"] for r in rows} != set(strata):
                raise ValueError(f"Table sample cohort mismatch: {task_id}")
            for row in rows:
                row["complexity"] = strata[row["sample_id"]]
            target = destination / "evaluation_inputs" / task_id / "predictions.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
            evaluation_inputs.append({"task": task_id, "raw_sha256": digest(raw_path),
                "evaluation_input_sha256": digest(target), "gt_manifest_sha256": digest(ROOT / "research/external_gt/manifests/ext03_pubtables1m_tsr_test200.json"),
                "only_change": "GT complexity stratum joined for reporting after inference"})
    receipt = {"archive_sha256": digest(archive_path), "job": manifest["job"], "plan_id": manifest["plan_id"],
               "prediction_status": manifest["verified_prediction_status"],
               "reported_prediction_status": manifest["status"],
               "task_audit": manifest["verified_task_results"], "quality_acceptance": "NOT_EVALUATED",
               "evaluation_inputs": evaluation_inputs}
    (destination / "import_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return {"destination": str(destination), **receipt}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(import_archive(args.archive, args.suite, args.destination)))
