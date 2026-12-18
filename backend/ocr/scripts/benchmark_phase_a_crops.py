"""Paired, fixed-pixel recognition microbenchmarks; no GT enters inference."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts"), str(ROOT)]
from profile_phase_a import Resources, emit, save, sha
from phase_a_perf_lab import Experiment, pixel_key

CASES = {
    "baseline": {},
    "E01_b8": {"batch_size": 8}, "E01_b16": {"batch_size": 16},
    "E01_b32": {"batch_size": 32}, "E01_b64": {"batch_size": 64},
    "E02_width": {"width_buckets": True},
    "E03_last_logits": {"last_logits": True},
    "E04_kv": {"kv_cache": True},
    "E05_dedup": {"deduplicate": True},
    "E06_fp16": {"precision": "fp16"}, "E06_bf16": {"precision": "bf16"},
    "E07_preprocess": {"preprocess_cache": True},
    "E01_virtual32": {"virtual_batches": True, "batch_size": 32},
    "E01_virtual64": {"virtual_batches": True, "batch_size": 64},
}


def compare(actual, expected):
    texts, probs = actual
    expected_texts, expected_probs = expected
    if len(texts) != len(expected_texts):
        raise ValueError("Crop count mismatch")
    deltas = [abs(float(a)-float(b)) for a,b in zip(probs, expected_probs)]
    crossings = {str(threshold): sum((float(a) >= threshold) != (float(b) >= threshold)
                                      for a,b in zip(probs,expected_probs)) for threshold in (.6,.8,.85,.9)}
    mismatches = [i for i,(a,b) in enumerate(zip(texts,expected_texts)) if a != b]
    return dict(text_mismatches=len(mismatches), mismatch_indices=mismatches,
                exact_probability_mismatches=sum(delta != 0 for delta in deltas),
                max_abs_probability_delta=max(deltas, default=0), threshold_crossings=crossings)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--crops", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scope", choices=("first", "all"), default="first")
    parser.add_argument("--cases", default=",".join(CASES))
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    request = json.loads(args.request.read_text(encoding="utf-8"))
    from ocr_runtime.fingerprint import extraction_fingerprint
    if extraction_fingerprint() != request["identity"]["source"]:
        raise ValueError("Product source drift")
    for path,digest in request["model_hashes"].items():
        if "vietocr" in path.lower() and sha(path) != digest:
            raise ValueError("Model drift: " + path)
    from PIL import Image
    import torch
    from ocr_recognition.vietnamese_seq2seq_engine import VietnameseSeq2SeqEngine
    from ocr_runtime.torch_placement import TorchPlacementAudit
    torch.set_num_threads(request["config"]["num_threads"])
    import cv2
    cv2.setNumThreads(request["config"]["num_threads"])
    data = json.loads(args.crops.read_text(encoding="utf-8"))
    items = {r["id"]:r for r in data["crops"]}
    selected_calls = data["calls"] if args.scope == "all" else [next(r for r in data["calls"] if r["category"] == "first_pass")]
    images = {}
    for crop_id in {i for r in selected_calls for i in r["ids"]}:
        item = items[crop_id]
        if sha(item["path"]) != item["png_sha256"]:
            raise ValueError("Fixed crop PNG changed")
        image = Image.open(item["path"]).convert(item["mode"])
        if pixel_key(image) != crop_id:
            raise ValueError("Fixed crop pixels changed")
        images[crop_id] = image
    groups = [[images[i] for i in r["ids"]] for r in selected_calls]
    expected = ([t for r in selected_calls for t in r["texts"]],
                [p for r in selected_calls for p in r["probabilities"]])
    engine = VietnameseSeq2SeqEngine(batch_size=4, device="cuda", num_threads=2,
                                    detector=object(), variant="vgg_transformer")
    placement = TorchPlacementAudit("cuda")
    placement.attach(engine._recognizer.model, "vietocr")
    manifest = dict(command=sys.argv, script_sha256=sha(__file__), lab_sha256=sha(ROOT/"scripts/phase_a_perf_lab.py"),
                    virtual_batches_sha256=sha(ROOT/"scripts/phase_a_virtual_batches.py"),
                    request_sha256=sha(args.request), fixed_crops_sha256=sha(args.crops), scope=args.scope,
                    crop_count=len(expected[0]), unique_crops=len(images),
                    torch=torch.__version__, gpu=torch.cuda.get_device_name(),
                    source_fingerprint=extraction_fingerprint(),
                    timing_policy="Unprofiled wall with original placement hooks; fixed crops held in RAM; preprocessing and inference included; model load, PNG I/O and output serialization excluded",
                    baseline_config=request["config"], bf16_supported=torch.cuda.is_bf16_supported())
    save(args.output / "manifest.json", manifest)
    rows = []
    def recognize():
        texts, probabilities = [], []
        for group in groups:
            t,p = engine._recognize_crops(group)
            texts.extend(t)
            probabilities.extend(float(value) for value in p)
        return texts, probabilities
    with Resources(args.output / "resources.jsonl"):
        # Exact same crop set once for warm-up, excluded from latency.
        warm = recognize()
        save(args.output / "warmup.json", dict(comparison=compare(warm,expected), texts=warm[0], probabilities=warm[1]))
        for case in args.cases.split(","):
            switches = CASES[case]
            if switches.get("precision") == "bf16" and not torch.cuda.is_bf16_supported():
                rows.append(dict(case=case,status="UNSUPPORTED"))
                continue
            experiment = Experiment(engine, project=ROOT, **switches)
            try:
                with experiment:
                    for repetition in range(args.repeat):
                        torch.cuda.synchronize()
                        torch.cuda.reset_peak_memory_stats()
                        started = time.perf_counter()
                        actual = recognize()
                        torch.cuda.synchronize()
                        row = dict(case=case, switches=switches, repetition=repetition, status="MEASURED",
                                   scope=args.scope, crop_count=len(actual[0]),
                                   wall_seconds=time.perf_counter()-started,
                                   effective_engine_batch_size=engine.batch_size,
                                   peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                                   peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                                   cache_state=("miss" if repetition == 0 else "hit") if case == "E07_preprocess" else "disabled",
                                   stats=dict(experiment.stats), comparison=compare(actual,expected),
                                   placement=placement.report(require_inference=True))
                        save(args.output / f"{case}-r{repetition}.json", dict(row=row,texts=actual[0],probabilities=actual[1]))
                        rows.append(row)
                        save(args.output / "results.json", rows)
                        emit(row)
            except Exception as exc:
                row = dict(case=case,status="FAILED",exception_type=type(exc).__name__,error=str(exc))
                rows.append(row)
                save(args.output / "results.json", rows)
                emit(row)
                if "out of memory" in str(exc).lower():
                    torch.cuda.empty_cache()
    for handle in placement.handles:
        handle.remove()
    manifest.update(status="COMPLETED", final_source_fingerprint=extraction_fingerprint())
    save(args.output / "manifest.json", manifest)


if __name__ == "__main__":
    main()
