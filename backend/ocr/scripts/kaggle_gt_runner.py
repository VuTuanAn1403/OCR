"""Run a reserved inference-only external benchmark job on Kaggle."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import platform
import subprocess
import sys
import time
from urllib.parse import quote
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "kaggle_gt/assignments.json"
ADAPTERS = ROOT / "research/external_gt/adapters_kaggle"
MANIFESTS = ROOT / "research/external_gt/manifests"


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def frozen_json(path, value):
    path = Path(path)
    if path.exists():
        if read_json(path) != value:
            raise ValueError(f"Identity changed; use a new output directory: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def safe_path(root, name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or "\\" in name or ":" in name or any(p in ("", ".", "..") for p in name.split("/")):
        raise ValueError(f"Unsafe relative path: {name}")
    target = (Path(root) / name).resolve()
    if not target.is_relative_to(Path(root).resolve()):
        raise ValueError(f"Path escapes root: {name}")
    return target


def load_adapter(name):
    path = ADAPTERS / name
    spec = importlib.util.spec_from_file_location("extgt_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_inference_manifest(manifest):
    allowed = {"sample_id", "image_id", "image_path", "local_image_rel", "image_sha256", "bytes", "width", "height", "complexity"}
    rows = manifest["samples"]
    if manifest["sample_count"] != len(rows) or len({s["sample_id"] for s in rows}) != len(rows):
        raise ValueError("Inference cohort count or unique IDs mismatch")
    for row in rows:
        if set(row) - allowed or row.get("complexity", "NOT_USED_IN_INFERENCE") != "NOT_USED_IN_INFERENCE":
            raise ValueError("GT-derived fields are forbidden in inference manifests")
        safe_path(ROOT, row["local_image_rel"])
    return rows


def acquire_images(manifest):
    rows = verify_inference_manifest(manifest)
    for index, row in enumerate(rows, 1):
        target = safe_path(ROOT, row["local_image_rel"])
        expected = row["image_sha256"]
        if not target.is_file() or digest(target) != expected:
            if manifest["benchmark_id"] != "EXT-01":
                raise ValueError(f"Bundled P1 image missing or changed: {target}")
            url = (manifest["dataset_repo"] + "/resolve/" + manifest["dataset_revision"]
                   + "/images/" + quote(row["image_path"], safe=""))
            temporary = target.with_suffix(target.suffix + ".download")
            target.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(3):
                try:
                    with urlopen(url, timeout=180) as response, temporary.open("wb") as stream:
                        for chunk in iter(lambda: response.read(1 << 20), b""):
                            stream.write(chunk)
                    if digest(temporary) != expected:
                        raise ValueError(f"Input checksum mismatch: {row['sample_id']}")
                    temporary.replace(target)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(2)
        if index % 10 == 0 or index == len(rows):
            print(f"[input] {manifest['benchmark_id']} {index}/{len(rows)} verified", flush=True)
    return rows


def prepare(job, output):
    plan = read_json(PLAN)
    assignment = plan["jobs"][job]
    rows_by_benchmark = {}
    for name in assignment["manifests"]:
        manifest = read_json(MANIFESTS / name)
        rows_by_benchmark[manifest["benchmark_id"]] = acquire_images(manifest)
    frozen_json(output / "assignment.json", {"plan_id": plan["plan_id"], "job": job, "assignment": assignment,
                                             "assignments_sha256": digest(PLAN)})
    adapter = load_adapter("prepare_image_pdfs.py")
    for bid, rows in rows_by_benchmark.items():
        if bid == "EXT-01":
            items = [{"doc_id": f"ext01_{i:04d}_" + adapter.safe_stem(s["sample_id"]),
                      "sample_id": s["sample_id"], "benchmark_id": bid, "local_image_rel": s["local_image_rel"]}
                     for i, s in enumerate(rows, 1)]
            frozen_json(output / "ext01_image_map.json", {"items": items, "count": len(items)})
    if job == "k1":
        mapping = adapter.build_pdf_set(rows_by_benchmark["EXT-01"], "ext01",
                    ROOT / "scratch/external_gt_data/inputs/k1_ext01_pdfs", output / "ext01_pdf_map.json")
        if mapping["count"] != 100:
            raise ValueError("Expected the entire locked 100-page cohort")


def cohort_for_task(task):
    names = {"EXT-01": "ext01_omnidocbench_v16_strat100.json",
             "EXT-03": "ext03_pubtables1m_tsr_test200.json",
             "EXT-04": "ext04_doclaynet_v12_test200.json"}
    return read_json(MANIFESTS / names[task["benchmark"]])["samples"]


def audit_task_artifacts(task, json_reader, hash_reader, samples):
    """Check inference coverage against the locked cohort, independently of receipts."""
    expected = task["samples"]
    ids = {s["sample_id"] for s in samples}
    if len(ids) != expected:
        raise ValueError("Locked task cohort count differs")
    try:
        data = json_reader("run/predictions_manifest.json" if task["kind"] in {"v8", "ppstructure"} else "predictions.json")
    except (FileNotFoundError, KeyError):
        return {"complete": False, "expected": expected, "succeeded": None, "reason": "Missing predictions"}
    if task["kind"] in {"v8", "ppstructure"}:
        rows = data["files"]
        if len(rows) != expected or {r["sample_id"] for r in rows} != ids:
            raise ValueError("Prediction sample cohort mismatch")
        for row in rows:
            if hash_reader("run/predictions/" + row["pred_file"]) != row["pred_sha256"]:
                raise ValueError("Prediction manifest hash mismatch")
        succeeded = sum(r.get("status") == "OK" for r in rows)
        if (data["total_samples"] != expected or data["succeeded_samples"] != succeeded
                or data["failed_samples"] != expected - succeeded):
            raise ValueError("Prediction manifest counters disagree with rows")
    elif task["kind"] == "table":
        rows = data["predictions"]
        if data["sample_count"] != expected or len(rows) != expected or {r["sample_id"] for r in rows} != ids:
            raise ValueError("Table sample cohort mismatch")
        succeeded = sum(r.get("status") == "OK" for r in rows)
        if data.get("failures") and succeeded == expected:
            raise ValueError("Table failures disagree with row status")
    else:
        image_ids = {s["image_id"] for s in samples}
        if data["images"] != expected or not {r["image_id"] for r in data["predictions"]}.issubset(image_ids):
            raise ValueError("Layout image cohort mismatch")
        if data["total_predictions"] != len(data["predictions"]):
            raise ValueError("Layout detection count mismatch")
        succeeded = expected
    return {"complete": succeeded == expected, "expected": expected, "succeeded": succeeded,
            "failed": expected - succeeded, "reason": None if succeeded == expected else "Inference failures"}


def audit_task_directory(task_dir, task):
    return audit_task_artifacts(task, lambda n: read_json(safe_path(task_dir, n)),
                               lambda n: digest(safe_path(task_dir, n)), cohort_for_task(task))


def task_proof(task_dir, task=None):
    path = task_dir / "completed.json"
    if not path.exists():
        return False
    proof = read_json(path)
    for name, expected in proof["files"].items():
        target = safe_path(task_dir, name)
        if not target.is_file() or digest(target) != expected:
            raise ValueError(f"Completed task changed: {target}")
    return audit_task_directory(task_dir, task)["complete"] if task is not None else True


def run_task(task_id, command, output, expected, *, task, resume=False):
    task_dir = output / "tasks" / task_id
    identity = {"task_id": task_id, "command": [str(x) for x in command], "assignments_sha256": digest(PLAN)}
    frozen_json(task_dir / "request.json", identity)
    if task_proof(task_dir, task):
        print(f"[task] {task_id}: verified completed output; skipping", flush=True)
        return
    if not resume and any(p.exists() for p in expected):
        raise ValueError(f"Incomplete non-resumable task {task_id}; use a new RESULTS_DIR")
    log = task_dir / f"attempt-{time.time_ns()}.log"
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join((str(ROOT), str(ROOT / "src")))
    with log.open("w", encoding="utf-8") as stream:
        process = subprocess.Popen([str(x) for x in command], cwd=ROOT, env=env,
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            stream.write(line)
            stream.flush()
            print(line, end="", flush=True)
        code = process.wait()
    if code:
        raise subprocess.CalledProcessError(code, command)
    if not all(path.is_file() for path in expected):
        raise ValueError(f"Task did not publish required files: {task_id}")
    audit = audit_task_directory(task_dir, task)
    if not audit["complete"]:
        raise ValueError(f"Task inference is incomplete: {task_id}: {audit}")
    # Keep both prediction artifacts and their manifests immutable for later import.
    artifacts = [path for path in task_dir.rglob("*") if path.is_file() and path.name != "completed.json"]
    frozen_json(task_dir / "completed.json", {"task_id": task_id,
        "files": {p.relative_to(task_dir).as_posix(): digest(p) for p in artifacts}})


def run_job(job, output, gpu_env, pp_python):
    assignment = read_json(PLAN)["jobs"][job]
    if job == "k2":
        task_id = assignment["tasks"][0]["id"]
        target = output / "tasks" / task_id / "run"
        command = [pp_python, ADAPTERS / "run_ppstructure_baseline.py", "--pdf-map", output / "ext01_image_map.json",
                   "--export-dir", target, "--benchmark-filter", "EXT-01", "--lang", "default", "--chunk-size", "4", "--resume"]
        run_task(task_id, command, output, [target / "predictions_manifest.json"], task=assignment["tasks"][0], resume=True)
        return
    if job == "k3":
        for task in assignment["tasks"]:
            task_id = task["id"]
            target = output / "tasks" / task_id / "predictions.json"
            if task["kind"] == "layout_pp":
                python = gpu_env / "text/bin/python"
                command = [python, Path(__file__), "_predict-pp", "--out", target]
            elif task["kind"] == "layout_heron":
                command = [gpu_env / "docling/bin/python", ADAPTERS / "eval_doclaynet_layout.py",
                           "--mode", "predict_heron", "--heron-json", target]
            else:
                command = [gpu_env / "docling/bin/python", ADAPTERS / "eval_pubtables_tsr.py",
                           "--mode", "predict", "--table-mode", task["table_mode"], "--pred-json", target]
            run_task(task_id, command, output, [target], task=task)


def export_v8(output):
    task_id = read_json(PLAN)["jobs"]["k1"]["tasks"][0]["id"]
    target = output / "tasks" / task_id / "run"
    command = [sys.executable, ADAPTERS / "export_v8_to_markdown.py", "--pdf-map", output / "ext01_pdf_map.json",
               "--batch-output", output / "documents", "--export-dir", target, "--benchmark-filter", "EXT-01"]
    run_task(task_id, command, output, [target / "predictions_manifest.json"], task=read_json(PLAN)["jobs"]["k1"]["tasks"][0])


def seal(output, archive):
    assignment = read_json(output / "assignment.json")
    tasks = assignment["assignment"]["tasks"]
    states = {task["id"]: task_proof(output / "tasks" / task["id"], task) for task in tasks}
    metadata = {"job": assignment["job"], "plan_id": assignment["plan_id"], "task_completion": states,
                "status": "PREDICTIONS_COMPLETE" if all(states.values()) else "PARTIAL",
                "quality_acceptance": "NOT_EVALUATED", "platform": platform.platform(),
                "sealing_python": sys.version, "evaluator_run": False}
    registry = ROOT / "models/v62/runtime-models.json"
    model_hashes = {}
    if registry.exists():
        reg = read_json(registry)
        for role in ("text_detector", "layout_model"):
            entry = reg.get(role, {})
            p = ROOT / entry.get("model_path", "_missing")
            if p.is_file():
                model_hashes[p.relative_to(ROOT).as_posix()] = digest(p)
        for name in reg.get("files", {}):
            p = ROOT / name
            if p.is_file() and p.suffix in {".safetensors", ".pth"}:
                model_hashes[name] = digest(p)
    paddle_roots = [Path.home() / ".paddlex/official_models"]
    if os.environ.get("PADDLE_PDX_CACHE_HOME"):
        paddle_roots.append(Path(os.environ["PADDLE_PDX_CACHE_HOME"]))
    if assignment["job"] == "k2":
        for cache in paddle_roots:
            if cache.is_dir():
                for p in sorted(cache.rglob("*")):
                    if p.is_file() and p.suffix in {".pdparams", ".pdiparams", ".json", ".yml", ".yaml"}:
                        model_hashes["paddle/" + p.relative_to(cache).as_posix()] = digest(p)
    (output / "model_hashes.json").write_text(json.dumps(model_hashes, indent=2) + "\n", encoding="utf-8")
    (output / "delivery.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    files = {p.relative_to(output).as_posix(): digest(p) for p in sorted(output.rglob("*"))
             if p.is_file() and p.name not in {"results-manifest.json", "seal-console.log"} and not p.name.endswith(".tmp")}
    (output / "results-manifest.json").write_text(json.dumps({"schema_version": "ocr-extgt-kaggle-results-v1",
        **metadata, "files": files}, indent=2) + "\n", encoding="utf-8")
    if archive.resolve().is_relative_to(output.resolve()):
        raise ValueError("The ZIP must be outside the results directory")
    temp = archive.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as stream:
        for name in [*files, "results-manifest.json"]:
            stream.write(output / name, name)
    temp.replace(archive)
    print(json.dumps({"archive": str(archive), "sha256": digest(archive), **metadata}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "run", "export-v8", "seal", "_predict-pp"))
    parser.add_argument("--job", choices=("k1", "k2", "k3"))
    parser.add_argument("--output", type=Path)
    parser.add_argument("--gpu-env", type=Path)
    parser.add_argument("--pp-python", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.job, args.output)
    elif args.action == "run":
        run_job(args.job, args.output, args.gpu_env, args.pp_python)
    elif args.action == "export-v8":
        export_v8(args.output)
    elif args.action == "seal":
        seal(args.output, args.archive)
    else:
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA is required")
        load_adapter("eval_doclaynet_layout.py").predict_pp_doclayout(args.out)
        if "CUDAExecutionProvider" not in read_json(args.out)["providers"]:
            raise RuntimeError("ONNX silently fell back to CPU; result is not accepted")


if __name__ == "__main__":
    main()
