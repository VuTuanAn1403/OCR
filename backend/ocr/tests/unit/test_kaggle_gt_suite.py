"""Check task isolation, GT exclusion, portability and sealed result integrity."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import pytest

from scripts import build_kaggle_gt_suite as builder
from scripts import kaggle_gt_runner as runner
from scripts import import_kaggle_gt_results as receiver

ROOT = Path(__file__).resolve().parents[2]


def test_task_ownership_is_disjoint_and_local_keeps_active_mdpbench():
    tasks = [t["id"] for values in builder.JOB_TASKS.values() for t in values]
    assert len(tasks) == len(set(tasks))
    assert not set(tasks).intersection(builder.LOCAL_TASKS)
    assert "EXT02_VINTERN_160" in builder.LOCAL_TASKS
    assert "EXT02_PPSTRUCT_CPU_160" in builder.LOCAL_TASKS


def test_gt_annotations_and_gt_dimensions_do_not_reach_inference():
    full = {"benchmark_id": "EXT-03", "dataset_repo": "dataset", "dataset_revision": "revision", "samples": [{
        "sample_id": "table_1", "local_image_rel": "images/table_1.png", "image_sha256": "a" * 64,
        "width": 10, "height": 20, "text": "SECRET_GT", "num_rows": 9, "num_cols": 8,
        "complexity": "complex", "coco_width": 99, "gt_height": 100, "local_xml_rel": "labels/1.xml"}]}
    clean = builder.inference_manifest(full)
    assert "SECRET_GT" not in json.dumps(clean)
    assert clean["samples"][0]["complexity"] == "NOT_USED_IN_INFERENCE"
    assert set(clean["samples"][0]).isdisjoint({"num_rows", "num_cols", "coco_width", "gt_height", "local_xml_rel"})
    runner.verify_inference_manifest(clean)
    clean["samples"][0]["text"] = "forbidden"
    with pytest.raises(ValueError, match="GT-derived"):
        runner.verify_inference_manifest(clean)


def test_portable_adapter_only_changes_root_assignment():
    for name in builder.ADAPTER_NAMES:
        original = (ROOT / "research/external_gt/adapters" / name).read_text(encoding="utf-8")
        portable = builder.portable_adapter(name, original).decode("utf-8")
        def without_root(source):
            tree = ast.parse(source)
            tree.body = [n for n in tree.body if not (isinstance(n, ast.Assign) and
                any(isinstance(t, ast.Name) and t.id == "ROOT" for t in n.targets))]
            return ast.dump(tree, include_attributes=False)
        assert without_root(original) == without_root(portable)
        assert "ROOT = Path(__file__).resolve().parents[3]" in portable


def test_notebook_cells_and_embedded_python_compile_for_every_job():
    base = json.loads((ROOT / "kaggle/ocr_pdf_kaggle.ipynb").read_text(encoding="utf-8"))
    for job in builder.JOB_TASKS:
        book = builder.notebook(job, base, "a" * 64, "b" * 64)
        assert len({c["id"] for c in book["cells"]}) == len(book["cells"])
        for cell in book["cells"]:
            if cell["cell_type"] != "code":
                continue
            assert cell["outputs"] == [] and cell["execution_count"] is None
            source = "".join(cell["source"])
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                    if any(isinstance(n, ast.Name) and n.id in {"DETECTOR_DOWNLOAD_PROGRAM", "DOCLING_DOWNLOAD_PROGRAM", "probe", "font_probe"} for n in node.targets):
                        compile(node.value.value, "embedded", "exec")
        assert book["metadata"]["ocr_extgt"]["tasks"] == [t["id"] for t in builder.JOB_TASKS[job]]


@pytest.mark.parametrize("name", ["../escape", "/absolute", "C:/escape", "a/../../escape", "a\\escape"])
def test_relative_paths_cannot_escape(tmp_path, name):
    with pytest.raises(ValueError, match="Unsafe|escapes"):
        runner.safe_path(tmp_path, name)


def test_completed_task_with_modified_prediction_is_rejected(tmp_path):
    p = tmp_path / "predictions.json"
    p.write_text("{}", encoding="utf-8")
    runner.frozen_json(tmp_path / "completed.json", {"files": {p.name: runner.digest(p)}})
    assert runner.task_proof(tmp_path)
    p.write_text('{"changed":true}', encoding="utf-8")
    with pytest.raises(ValueError, match="Completed task changed"):
        runner.task_proof(tmp_path)


def test_seal_excludes_live_console_and_marks_missing_tasks_partial(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "ROOT", tmp_path / "runtime")
    out = tmp_path / "results"
    runner.frozen_json(out / "assignment.json", {"job": "k1", "plan_id": "test",
                       "assignment": {"tasks": [{"id": "pending"}]}})
    (out / "logs").mkdir()
    log = out / "logs/seal-console.log"
    log.write_text("still writing", encoding="utf-8")
    archive = tmp_path / "results.zip"
    runner.seal(out, archive)
    log.write_text("changed after sealing", encoding="utf-8")
    with zipfile.ZipFile(archive) as stream:
        manifest = json.loads(stream.read("results-manifest.json"))
        assert manifest["status"] == "PARTIAL"
        assert "logs/seal-console.log" not in manifest["files"]
        assert all(hashlib.sha256(stream.read(n)).hexdigest() == h for n, h in manifest["files"].items())


def test_result_import_rejects_wrong_package_before_creating_output(tmp_path):
    suite = tmp_path / "suite"
    suite.mkdir()
    (suite / "assignments.json").write_text(json.dumps({"plan_id": "plan", "jobs": {"k1": {"tasks": [{"id": "one"}]}}}), encoding="utf-8")
    (suite / "checksums.json").write_text(json.dumps({"source_manifest_sha256": "a" * 64}), encoding="utf-8")
    raw = json.dumps({"source_manifest_sha256": "b" * 64}).encode()
    manifest = {"schema_version": "ocr-extgt-kaggle-results-v1", "plan_id": "plan", "job": "k1",
                "task_completion": {"one": False}, "files": {"package_identity.json": hashlib.sha256(raw).hexdigest()}}
    archive = tmp_path / "result.zip"
    with zipfile.ZipFile(archive, "w") as stream:
        stream.writestr("package_identity.json", raw)
        stream.writestr("results-manifest.json", json.dumps(manifest))
    destination = tmp_path / "imported"
    with pytest.raises(ValueError, match="different source package"):
        receiver.import_archive(archive, suite, destination)
    assert not destination.exists()


def failed_pp_task(tmp_path):
    task = {"id": "EXT01_PPSTRUCT_CPU_100", "kind": "ppstructure", "benchmark": "EXT-01", "samples": 2}
    task_dir = tmp_path / "tasks" / task["id"]
    pred = task_dir / "run/predictions"
    pred.mkdir(parents=True)
    rows = []
    for sid in ("page_a.jpg", "page_b.jpg"):
        file = pred / (Path(sid).stem + ".md")
        file.write_text("", encoding="utf-8")
        rows.append({"sample_id": sid, "pred_file": file.name, "pred_sha256": runner.digest(file), "status": "FAILED"})
    runner.frozen_json(task_dir / "run/predictions_manifest.json", {
        "total_samples": 2, "succeeded_samples": 0, "failed_samples": 2, "coverage": 0, "files": rows})
    samples = [{"sample_id": r["sample_id"]} for r in rows]
    return task, task_dir, samples


def test_zero_exit_with_failure_placeholders_cannot_complete_task(tmp_path, monkeypatch):
    task, task_dir, samples = failed_pp_task(tmp_path)
    plan = tmp_path / "plan.json"
    plan.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(runner, "PLAN", plan)
    monkeypatch.setattr(runner, "cohort_for_task", lambda _: samples)
    with pytest.raises(ValueError, match="inference is incomplete"):
        runner.run_task(task["id"], [sys.executable, "-c", "pass"], tmp_path,
                        [task_dir / "run/predictions_manifest.json"], task=task, resume=True)
    assert not (task_dir / "completed.json").exists()


def test_legacy_completed_receipt_does_not_turn_failed_predictions_into_success(tmp_path, monkeypatch):
    task, task_dir, samples = failed_pp_task(tmp_path)
    runner.frozen_json(task_dir / "completed.json", {"files": {
        p.relative_to(task_dir).as_posix(): runner.digest(p) for p in task_dir.rglob("*") if p.is_file()}})
    monkeypatch.setattr(runner, "ROOT", tmp_path / "source")
    monkeypatch.setattr(runner, "cohort_for_task", lambda _: samples)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    assert not runner.task_proof(task_dir, task)
    runner.frozen_json(tmp_path / "assignment.json", {"job": "k2", "plan_id": "test", "assignment": {"tasks": [task]}})
    archive = tmp_path.parent / (tmp_path.name + "_failed.zip")
    runner.seal(tmp_path, archive)
    with zipfile.ZipFile(archive) as z:
        manifest = json.loads(z.read("results-manifest.json"))
    assert manifest["status"] == "PARTIAL"
    assert manifest["task_completion"][task["id"]] is False


def test_task_audit_accepts_success_and_rejects_changed_cohort(tmp_path):
    task, task_dir, samples = failed_pp_task(tmp_path)
    manifest = runner.read_json(task_dir / "run/predictions_manifest.json")
    manifest.update(succeeded_samples=2, failed_samples=0, coverage=1)
    for row in manifest["files"]:
        row["status"] = "OK"
    reader = lambda _: manifest
    hasher = lambda name: runner.digest(task_dir / name)
    assert runner.audit_task_artifacts(task, reader, hasher, samples)["complete"]
    samples[0]["sample_id"] = "wrong_page.jpg"
    with pytest.raises(ValueError, match="cohort mismatch"):
        runner.audit_task_artifacts(task, reader, hasher, samples)


def test_pp_notebook_installs_parser_extras_and_checks_them_before_inference():
    base = json.loads((ROOT / "kaggle/ocr_pdf_kaggle.ipynb").read_text(encoding="utf-8"))
    cells = {c["id"]: "".join(c["source"]) for c in builder.notebook("k2", base, "a" * 64, "b" * 64)["cells"]}
    assert "paddleocr[doc-parser]==3.7.0" in cells["setup"]
    assert "paddlex[ocr]==3.7.2" in cells["setup"]
    assert "require_extra('ocr'" in cells["runtime-check"]
