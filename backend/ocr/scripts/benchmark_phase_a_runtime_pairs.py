"""AB/BA fixed-crop execution checks against the sealed original placement hook."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from benchmark_phase_a_safe_runtime import read, sha, save


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--crops", type=Path, required=True)
    parser.add_argument("--scope", choices=("first", "all"), default="first")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--candidates", default="placement,gpu_tokens,combined")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    from PIL import Image
    import numpy as np
    import torch
    from ocr_recognition.vietnamese_seq2seq_engine import VietnameseSeq2SeqEngine
    from ocr_recognition.vietocr_runtime import configure_predictor, OptimizedVietOCRPredictor
    from ocr_runtime.fingerprint import extraction_fingerprint, source_files
    from ocr_runtime.torch_placement import TorchPlacementAudit
    from benchmark_phase_a_crosspdf import Resources
    torch.set_num_threads(2)
    sealed = ROOT / "scratch/phase_a_safe_runtime_20261211_001/baseline_source.zip"
    namespace = {"__name__": "sealed_original_placement"}
    with zipfile.ZipFile(sealed) as archive:
        exec(compile(archive.read("src/ocr_runtime/torch_placement.py"), str(sealed), "exec"), namespace)
    OriginalAudit = namespace["TorchPlacementAudit"]
    with zipfile.ZipFile(args.output / "source_snapshot.zip", "x", zipfile.ZIP_DEFLATED) as archive:
        for path in [*source_files(), ROOT / "config/profiles.yaml", Path(__file__), ROOT / "scripts/benchmark_phase_a_safe_runtime.py"]:
            archive.write(path, path.relative_to(ROOT).as_posix())
    data = read(args.crops)
    calls = data["calls"] if args.scope == "all" else [next(call for call in data["calls"] if call["category"] == "first_pass")]
    records = {crop["id"]: crop for crop in data["crops"]}
    images = {}
    for value in {value for call in calls for value in call["ids"]}:
        record = records[value]
        assert sha(record["path"]) == record["png_sha256"]
        images[value] = Image.open(record["path"]).convert(record["mode"])
    groups = [[images[value] for value in call["ids"]] for call in calls]
    engine = VietnameseSeq2SeqEngine(batch_size=4, device="cuda", num_threads=2, detector=object(), variant="vgg_transformer")
    cases = {"baseline": {}, "placement": {}, "mask": {"causal_mask_cache": True},
             "gpu_tokens": {"gpu_token_selection": True}, "combined": {"causal_mask_cache": True, "gpu_token_selection": True}}
    candidates = args.candidates.split(",")
    assert all(case in cases and case != "baseline" for case in candidates)
    manifest = dict(status="RUNNING", pid=os.getpid(), started_unix=time.time(), source_fingerprint=extraction_fingerprint(),
                    baseline_source_sha256=sha(sealed), source_snapshot_sha256=sha(args.output / "source_snapshot.zip"),
                    crops_sha256=sha(args.crops), command=sys.argv, batch_size=4, precision="fp32", profiler=False,
                    torch=torch.__version__, gpu=torch.cuda.get_device_name(), scope=args.scope,
                    caveat="Fixed crops only; warm model/shapes. A mask cache can miss after case switches. Candidate blocks ordered; each paired block balances AB/BA.")
    save(args.output / "manifest.json", manifest)
    rows = []; reference = None
    def execute(case, repetition, candidate, excluded=False):
        nonlocal reference
        engine._recognizer = configure_predictor(engine._recognizer, cases[case])
        audit = (OriginalAudit if case == "baseline" else TorchPlacementAudit)("cuda")
        audit.attach(engine._recognizer.model, "vietocr")
        try:
            torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
            started = time.perf_counter(); texts, probabilities = [], []
            for group in groups:
                t, p = engine._recognize_crops(group)
                texts.extend(t); probabilities.extend(float(value) for value in p)
            torch.cuda.synchronize(); elapsed = time.perf_counter()-started
            if reference is None: reference = texts, probabilities
            a, b = np.asarray(reference[1]), np.asarray(probabilities)
            row = dict(candidate=candidate, case=case, repetition=repetition, excluded=excluded, seconds=elapsed,
                       text_equal=reference[0]==texts, probabilities_equal=bool(np.array_equal(a,b,equal_nan=True)),
                       max_probability_delta=float(np.nanmax(np.abs(a-b))), placement=audit.report(require_inference=True),
                       runtime=engine._recognizer.report() if isinstance(engine._recognizer,OptimizedVietOCRPredictor) else {"active":"upstream"},
                       peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved())
            rows.append(row); save(args.output / "benchmarks.json", rows)
            save(args.output / f"{candidate}_{case}_r{repetition}.json", dict(texts=texts, probabilities=[v if np.isfinite(v) else str(v) for v in probabilities]))
            print(json.dumps(row), flush=True)
        finally:
            for handle in audit.handles: handle.remove()
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        with Resources(args.output / "resources.jsonl"):
            for candidate in candidates:
                execute("baseline", -1, candidate, True); execute(candidate, -1, candidate, True)
                for repetition in range(args.repeat):
                    for case in (["baseline",candidate] if repetition%2==0 else [candidate,"baseline"]):
                        execute(case,repetition,candidate)
    finally:
        engine._recognizer = configure_predictor(engine._recognizer)
        if os.name == "nt": ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    manifest.update(status="COMPLETED", finished_unix=time.time(), final_source_fingerprint=extraction_fingerprint(), temporary_awake_request="RELEASED")
    assert manifest["source_fingerprint"] == manifest["final_source_fingerprint"]
    save(args.output / "manifest.json",manifest)


if __name__ == "__main__": main()
