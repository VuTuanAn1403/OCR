"""Verify frozen experiment inputs, snapshots and exported measurement logs.

This proves artifact consistency, never independent OCR accuracy.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"src"), str(ROOT/"scripts")]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            value.update(block)
    return value.hexdigest()


def main():
    from PIL import Image
    from phase_a_perf_lab import pixel_key
    from ocr_runtime.fingerprint import extraction_fingerprint
    evidence = ROOT/"scratch/phase_a_perf_20261211"
    out = ROOT/"docs/performance/phase_a_20261211"
    protocol = read(evidence/"protocol.json")
    fingerprint = extraction_fingerprint()
    assert fingerprint == protocol["source_fingerprint"] == "d585dc6a7ac523f8"
    fixed = read(evidence/"baseline123_001/diagnostic/fixed_crops.json")
    for crop in fixed["crops"]:
        assert sha(crop["path"]) == crop["png_sha256"]
        with Image.open(crop["path"]) as image:
            assert pixel_key(image.convert(crop["mode"])) == crop["id"]

    runs, snapshot_count, verified_inputs, page_count, crop_result_count = [], 0, {}, 0, 0
    for directory in sorted(evidence.iterdir()):
        path = directory/"manifest.json"
        if not directory.is_dir() or not path.exists():
            continue
        manifest = read(path)
        if "source_fingerprint" not in manifest:
            continue
        assert manifest["source_fingerprint"] == manifest["final_source_fingerprint"] == fingerprint
        assert manifest["status"] == "COMPLETED"
        runs.append(directory.name)
        for key,names in [("script_sha256",["runner_snapshot.py"]),("lab_sha256",["lab_snapshot.py"]),
                          ("virtual_batches_sha256",["virtual_snapshot.py","virtual_batches_snapshot.py"])]:
            if key in manifest:
                assert any((directory/n).exists() and sha(directory/n) == manifest[key] for n in names), (directory,key)
                snapshot_count += 1
        mappings = [manifest.get("files",{}),manifest.get("installed_vietocr_sources",{})]
        for mapping in mappings:
            for file,expected in mapping.items():
                if file in verified_inputs:
                    assert verified_inputs[file] == expected
                else:
                    assert sha(file) == expected, file
                    verified_inputs[file] = expected
        if "request_sha256" in manifest:
            request = Path(manifest.get("request",ROOT/protocol["baseline_request"]))
            assert sha(request) == manifest["request_sha256"]
        if "fixed_crops_sha256" in manifest:
            assert sha(evidence/"baseline123_001/diagnostic/fixed_crops.json") == manifest["fixed_crops_sha256"]
        if (directory/"benchmarks.json").exists():
            for row in read(directory/"benchmarks.json"):
                page = directory/"pages"/f"r{row['repetition']}-p{row['page']:04}.json"
                assert sha(page) == row["output_sha256"]
                assert row["mode"] == "benchmark_uninstrumented"
                page_count += 1
        if (directory/"results.json").exists():
            for row in read(directory/"results.json"):
                if row["status"] != "MEASURED":
                    continue
                result = read(directory/f"{row['case']}-r{row['repetition']}.json")
                assert len(result["texts"]) == len(result["probabilities"]) == row["crop_count"] == 53
                crop_result_count += 1

    for filename in ["baseline_repeat_parity.json","e03_page123_parity.json","virtual32_page123_parity.json"]:
        for comparison in read(evidence/filename)["comparisons"]:
            assert sha(ROOT/comparison["baseline"]) == comparison["baseline_sha256"]
            assert sha(ROOT/comparison["candidate"]) == comparison["candidate_sha256"]
            if filename == "virtual32_page123_parity.json":
                assert comparison["status"] == "DIFFERENT" and comparison["difference_count"] == 437
            else:
                assert comparison["status"] == "EXACT_SEMANTIC_PARITY"
    lab = read(evidence/"lab_regression.json")
    assert lab["status"] == "PASSED" and len(lab["checks"]) == 10
    for name,expected in lab["script_sha256"].items():
        assert sha(ROOT/"scripts"/name) == expected

    csv_counts = {}
    for filename in ["PROFILING_RESULTS.csv","BENCHMARK_RESULTS.csv"]:
        with (out/filename).open(encoding="utf-8-sig",newline="") as stream:
            rows = list(csv.DictReader(stream))
        assert rows and all(None not in r for r in rows)
        csv_counts[filename] = len(rows)
        for row in rows:
            assert Path(row["source"]).exists(), row["source"]
            for field in ["wall_seconds","cuda_stream_seconds","value","peak_allocated_bytes","peak_reserved_bytes"]:
                if row.get(field):
                    assert math.isfinite(float(row[field])) and float(row[field]) >= 0
            if row.get("kind") == "gate":
                assert row["status"] == "NOT_RUN_QUALITY_GATE_HELD" and not row["wall_seconds"]
    gates = read(evidence/"gates.json")
    assert len(gates["expansion_gates"]) == 4 and gates["promoted_candidate"] is None
    documents = ["PERFORMANCE_AUDIT.md","PROFILING_RESULTS.csv","OPTIMIZATION_PLAN.md",
                 "BENCHMARK_RESULTS.csv","ACCURACY_REGRESSION_REPORT.md"]
    report = dict(status="PASSED",scope="Artifact integrity only, not OCR accuracy acceptance",
        source_fingerprint=fingerprint,run_count=len(runs),runs=runs,
        verified_frozen_input_files=len(verified_inputs),verified_harness_snapshots=snapshot_count,
        verified_crop_images=len(fixed["crops"]),verified_page_outputs=page_count,
        verified_crop_results=crop_result_count,csv_rows=csv_counts,
        deliverable_sha256={name:sha(out/name) for name in documents})
    (evidence/"evidence_validation.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
