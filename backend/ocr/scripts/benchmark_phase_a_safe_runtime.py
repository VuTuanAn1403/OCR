"""Paired fixed-crop benchmark for semantics-preserving VietOCR execution."""
import argparse
from contextlib import nullcontext
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]


def read(path): return json.loads(Path(path).read_text(encoding="utf-8"))
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--crops", type=Path, required=True)
    parser.add_argument("--scope", choices=("first", "all"), default="first")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    from PIL import Image
    import numpy as np
    import torch
    from ocr_recognition.vietnamese_seq2seq_engine import VietnameseSeq2SeqEngine
    from ocr_recognition.vietocr_runtime import configure_predictor, OptimizedVietOCRPredictor
    from ocr_runtime.fingerprint import extraction_fingerprint
    from ocr_runtime.torch_placement import TorchPlacementAudit
    torch.set_num_threads(2)
    data = read(args.crops)
    calls = data["calls"] if args.scope == "all" else [next(call for call in data["calls"] if call["category"] == "first_pass")]
    records = {crop["id"]: crop for crop in data["crops"]}
    images = {}
    for crop_id in {value for call in calls for value in call["ids"]}:
        record = records[crop_id]
        assert sha(record["path"]) == record["png_sha256"]
        images[crop_id] = Image.open(record["path"]).convert(record["mode"])
    groups = [[images[value] for value in call["ids"]] for call in calls]
    engine = VietnameseSeq2SeqEngine(batch_size=4, device="cuda", num_threads=2, detector=object(), variant="vgg_transformer")
    placement = TorchPlacementAudit("cuda")
    placement.attach(engine._recognizer.model, "vietocr")
    cases = {"baseline": {}, "mask": {"causal_mask_cache": True}, "gpu_tokens": {"gpu_token_selection": True},
             "combined": {"causal_mask_cache": True, "gpu_token_selection": True}}
    manifest = dict(pid=os.getpid(), started_unix=time.time(), command=sys.argv, script_sha256=sha(__file__),
        source_fingerprint=extraction_fingerprint(), crops_sha256=sha(args.crops), scope=args.scope,
        crop_observations=sum(len(group) for group in groups), torch=torch.__version__, gpu=torch.cuda.get_device_name(),
        packages={name:importlib.metadata.version(name) for name in ("vietocr", "numpy", "Pillow")},
        batch_size=4, precision="fp32", profiler=False, results_scope="fixed crops only; no page performance claim")
    save(args.output / "manifest.json", manifest)
    def recognize():
        texts, probabilities = [], []
        for group in groups:
            t, p = engine._recognize_crops(group)
            texts.extend(t)
            probabilities.extend(float(value) for value in p)
        return texts, probabilities
    rows = []; reference = None
    old_awake = None
    if os.name == "nt":
        import ctypes
        old_awake = ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        # Every case receives a full excluded warmup of the exact workload.
        for name, options in cases.items():
            engine._recognizer = configure_predictor(engine._recognizer, options)
            started = time.perf_counter(); observed = recognize(); torch.cuda.synchronize()
            save(args.output / (name + "_warmup.json"), dict(excluded=True, seconds=time.perf_counter()-started))
            if reference is None: reference = observed
            for repetition in range(args.repeat):
                torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
                started = time.perf_counter(); actual = recognize(); torch.cuda.synchronize()
                elapsed = time.perf_counter()-started
                a, b = np.asarray(reference[1]), np.asarray(actual[1])
                row = dict(case=name, repetition=repetition, seconds=elapsed, text_equal=reference[0]==actual[0],
                    probabilities_equal=bool(np.array_equal(a,b, equal_nan=True)),
                    max_probability_delta=float(np.nanmax(np.abs(a-b))),
                    peak_allocated_bytes=torch.cuda.max_memory_allocated(), peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                    runtime=engine._recognizer.report() if isinstance(engine._recognizer,OptimizedVietOCRPredictor) else {"active":"upstream"})
                rows.append(row)
                save(args.output / "benchmarks.json", rows)
                # Tag nonfinite observations only for serialization, never inference.
                output = dict(texts=actual[0], probabilities=[value if np.isfinite(value) else str(value) for value in actual[1]])
                save(args.output / f"{name}_r{repetition}.json", output)
                print(json.dumps(row), flush=True)
    finally:
        engine._recognizer = configure_predictor(engine._recognizer)
        for handle in placement.handles: handle.remove()
        if os.name == "nt": ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    manifest.update(status="COMPLETED", finished_unix=time.time(), placement=placement.report(require_inference=True),
                    final_source_fingerprint=extraction_fingerprint(), temporary_awake_request="RELEASED")
    assert manifest["source_fingerprint"] == manifest["final_source_fingerprint"]
    save(args.output / "manifest.json",manifest)


if __name__ == "__main__": main()
