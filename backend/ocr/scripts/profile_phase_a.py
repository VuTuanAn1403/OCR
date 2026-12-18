"""Isolated Phase A audit. Never writes product receipts, source, GT or weights.

Run with the pinned text-worker Python from the repository root. Measurements
with instrumentation are diagnostic and explicitly excluded from benchmarks.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
import copy
import functools
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024**2), b""):
            h.update(block)
    return h.hexdigest()


def save(path, value):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def emit(value):
    print(json.dumps(value, ensure_ascii=False), flush=True)


class Resources:
    """One-second psutil sampling and five-second nvidia-smi sampling."""
    def __init__(self, path):
        self.path, self.stop = path, threading.Event()
        self.thread = threading.Thread(target=self.sample, daemon=True)

    def sample(self):
        import psutil
        process = psutil.Process()
        process.cpu_percent(None)
        tick = 0
        with self.path.open("w", encoding="utf-8") as stream:
            while not self.stop.is_set():
                row = dict(time_unix=time.time(), cpu_percent_one_core_scale=process.cpu_percent(None),
                           process_rss_bytes=process.memory_info().rss,
                           system_ram_used_bytes=psutil.virtual_memory().used,
                           system_cpu_percent=psutil.cpu_percent(None))
                if tick % 5 == 0:
                    try:
                        row["gpu"] = subprocess.check_output([
                            "nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,clocks.sm",
                            "--format=csv,noheader,nounits"], text=True, timeout=4).strip()
                    except Exception as exc:
                        row["gpu_error"] = str(exc)
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                tick += 1
                self.stop.wait(1)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join(timeout=5)


class Instrumentation:
    def __init__(self, processor, output, torch):
        self.processor, self.output, self.torch = processor, output, torch
        self.spans, self.stack, self.patches = [], [], []
        self.crop_calls, self.crops, self.retry_audits, self.decodes = [], {}, [], []
        self.bucket_calls, self.active_bucket = [], None
        self.page, self.mode, self.capture = None, "diagnostic", True

    @contextmanager
    def span(self, name, *, cuda=False, details=None):
        started = time.perf_counter()
        events = None
        if cuda:
            events = (self.torch.cuda.Event(enable_timing=True), self.torch.cuda.Event(enable_timing=True))
            events[0].record()
        entry = dict(name=name, page=self.page, mode=self.mode, depth=len(self.stack),
                     parent=self.stack[-1] if self.stack else None, details=details or {})
        self.stack.append(name)
        with self.torch.profiler.record_function("phase_a/" + name):
            try:
                yield entry
            finally:
                self.stack.pop()
                if events:
                    events[1].record()
                entry["wall_seconds"] = time.perf_counter() - started
                entry["events"] = events
                self.spans.append(entry)

    def patch(self, target, name, replacement):
        self.patches.append((target, name, getattr(target, name)))
        setattr(target, name, replacement)

    def wrap(self, target, name, label, cuda=False):
        original = getattr(target, name)
        @functools.wraps(original)
        def measured(*args, **kwargs):
            with self.span(label, cuda=cuda):
                return original(*args, **kwargs)
        self.patch(target, name, measured)

    def install(self):
        import ocr_recognition.vietnamese_seq2seq_engine as engine_module
        import ocr_workers.text_page as page_module
        import vietocr.tool.predictor as predictor_module
        engine = self.processor.ocr_engine
        predictor = engine._recognizer
        model = predictor.model
        for target, name, label in [
            (engine_module, "retry_line_context", "retry.line_context"),
            (engine_module, "retry_numeric_context", "retry.numeric_context"),
            (engine_module, "retry_long_lines", "retry.long_line"),
            (page_module, "retry_reading_regions", "retry.regional"),
            (page_module, "retry_diacritic_blocks", "retry.diacritic"),
            (page_module, "retry_short_token_blocks", "retry.short_token")]:
            original = getattr(target, name)
            def factory(fn, category):
                @functools.wraps(fn)
                def measured(*args, **kwargs):
                    with self.span(category):
                        value = fn(*args, **kwargs)
                    audit = value[-1] if isinstance(value, tuple) else value
                    self.retry_audits.append(dict(page=self.page, category=category, audit=audit))
                    return value
                return measured
            self.patch(target, name, factory(original, label))

        original = engine._recognize_crops
        def crops(images):
            caller = inspect.currentframe().f_back
            first = caller.f_code.co_name == "predict_image" and not caller.f_locals.get("upside_down")
            category = next((s for s in reversed(self.stack) if s.startswith("retry.")),
                            "first_pass" if first else "retry.rotation180")
            ids = []
            # Persist pixels only in the diagnostic run, outside the recognition span.
            for image in images:
                key = hashlib.sha256(str((image.mode, image.size)).encode() + image.tobytes()).hexdigest()
                ids.append(key)
                if key not in self.crops:
                    path = self.output / "crops" / (key + ".png")
                    path.parent.mkdir(parents=True, exist_ok=True)
                    image.save(path)
                    self.crops[key] = dict(id=key, size=list(image.size), mode=image.mode,
                                           path=str(path.resolve()), png_sha256=sha(path))
            with self.span("recognize_crops", details=dict(category=category, count=len(images))) as entry:
                texts, probs = original(images)
            self.crop_calls.append(dict(page=self.page, category=category, ids=ids,
                                        texts=texts, probabilities=[float(p) for p in probs],
                                        wall_seconds=entry["wall_seconds"]))
            return texts, probs
        self.patch(engine, "_recognize_crops", crops)
        self.wrap(type(engine._detector), "__call__", "detector")
        self.wrap(self.processor.renderer, "render_page", "render")
        self.wrap(predictor_module, "process_input", "preprocess")
        self.wrap(predictor, "predict_batch", "predict_batch")
        self.wrap(predictor, "predict", "predict_single_fallback")
        self.wrap(model.cnn, "forward", "cnn", cuda=True)
        self.wrap(model.transformer, "forward_encoder", "transformer_encoder", cuda=True)
        decoder = model.transformer.forward_decoder
        def decode(tgt, memory, *args, **kwargs):
            with self.span("decoder", cuda=True) as entry:
                result = decoder(tgt, memory, *args, **kwargs)
            self.decodes.append(dict(page=self.page, bucket=self.active_bucket, prefix=int(tgt.shape[0]),
                                     batch=int(tgt.shape[1]), logits_shape=list(result[0].shape)))
            return result
        self.patch(model.transformer, "forward_decoder", decode)
        translate = predictor_module.translate
        def translation(img, model, *args, **kwargs):
            old_bucket = self.active_bucket
            self.active_bucket = len(self.bucket_calls)
            record = dict(page=self.page, bucket=self.active_bucket, shape=list(img.shape),
                          category=next((s for s in reversed(self.stack) if s.startswith("retry.")), "first_pass"))
            self.bucket_calls.append(record)
            with self.span("translate", cuda=True) as entry:
                value = translate(img, model, *args, **kwargs)
            record.update(wall_seconds=entry["wall_seconds"],
                          output_tokens_shape=list(value[0].shape),
                          first_eos_positions=[next((i for i,v in enumerate(seq) if v == 2), None)
                                               for seq in value[0].tolist()])
            self.active_bucket = old_bucket
            return value
        self.patch(predictor_module, "translate", translation)

    def finish(self):
        self.torch.cuda.synchronize()
        for record in self.spans:
            events = record.pop("events")
            record["cuda_stream_elapsed_ms"] = events[0].elapsed_time(events[1]) if events else None
        save(self.output / "timings.json", self.spans)
        save(self.output / "fixed_crops.json", dict(crops=list(self.crops.values()), calls=self.crop_calls))
        save(self.output / "retry_audits.json", self.retry_audits)
        save(self.output / "decode_calls.json", dict(buckets=self.bucket_calls, decoder_calls=self.decodes))
        for target, name, original in reversed(self.patches):
            setattr(target, name, original)


def main():
    boot = time.perf_counter()
    parser = argparse.ArgumentParser()
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pages", default="123")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--diagnostic", action="store_true")
    parser.add_argument("--profiler", action="store_true")
    parser.add_argument("--experiment", default="baseline")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Output must be a new directory")
    args.output.mkdir(parents=True)
    request = json.loads(args.request.read_text(encoding="utf-8"))
    from ocr_runtime.fingerprint import extraction_fingerprint
    fingerprint = extraction_fingerprint()
    if fingerprint != request["identity"]["source"]:
        raise ValueError("Product source no longer matches frozen baseline")
    relevant = {p:d for p,d in request["model_hashes"].items()
                if "vietocr" in p.lower() or "inference.onnx" in p or p.endswith("runtime-models.json")}
    relevant.update(request["lock_hashes"])
    relevant[request["pdf"]] = request["identity"]["pdf"]
    for path, digest in relevant.items():
        if sha(path) != digest:
            raise ValueError("Frozen input mismatch: " + path)
    manifest = dict(request=str(args.request.resolve()), request_sha256=sha(args.request),
                    script_sha256=sha(__file__), command=sys.argv, pid=os.getpid(),
                    started_unix=time.time(), source_fingerprint=fingerprint, files=relevant,
                    python=sys.executable, python_version=sys.version, platform=platform.platform(),
                    timing_policy="Uninstrumented only for benchmark. CUDA events are stream elapsed, not kernel-active time.")
    save(args.output / "manifest.json", manifest)
    started = time.perf_counter()
    import torch
    import vietocr.tool.predictor as predictor_module
    from ocr_pdf_io.document_view import processing_pdf
    from ocr_workers.text_page import TextPageExtractor
    from ocr_recognition.route_page import RoutePageUseCase
    from ocr_recognition.routing_policy import RoutingPolicy
    from ocr_runtime.torch_placement import TorchPlacementAudit
    from ocr_recognition.text_detector import ONNXTextDetector
    from ocr_layout.dla_engine import DLAEngine
    imports = time.perf_counter() - started
    manifest.update(torch=torch.__version__, cuda=torch.version.cuda,
                    cudnn=torch.backends.cudnn.version(), gpu=torch.cuda.get_device_name(),
                    compute_capability=torch.cuda.get_device_capability(),
                    bf16_supported=torch.cuda.is_bf16_supported(),
                    packages={k:importlib.metadata.version(k) for k in
                              ("vietocr","torchvision","onnxruntime-gpu","numpy","Pillow","PyMuPDF")},
                    cudnn_benchmark=torch.backends.cudnn.benchmark,
                    matmul_allow_tf32=torch.backends.cuda.matmul.allow_tf32,
                    installed_vietocr_sources={str(p):sha(p) for p in
                        (Path(predictor_module.__file__), Path(predictor_module.__file__).with_name("translate.py"))},
                    imports_seconds=imports)
    config = copy.deepcopy(request["config"])
    config["docling"]["enabled"] = False
    save(args.output / "config.json", config)
    init_timings = []
    init_patches = []
    for cls, label in ((ONNXTextDetector,"detector_init"), (predictor_module.Predictor,"vietocr_init"), (DLAEngine,"layout_init")):
        original = cls.__init__
        def factory(fn, name):
            def measured(self, *a, **kw):
                t = time.perf_counter()
                result = fn(self, *a, **kw)
                init_timings.append(dict(name=name, wall_seconds=time.perf_counter()-t))
                return result
            return measured
        init_patches.append((cls, original))
        cls.__init__ = factory(original, label)
    with Resources(args.output / "resources.jsonl"):
        t = time.perf_counter()
        with processing_pdf(request["pdf"], config["pdf_render_policy"], expected_sha256=request["identity"]["pdf"]) as (doc, view):
            init_timings.append(dict(name="pdf_open_normalization", wall_seconds=time.perf_counter()-t))
            t = time.perf_counter()
            processor = TextPageExtractor(doc, config, request["identity"]["pdf"][:16])
            placement = TorchPlacementAudit("cuda")
            placement.attach(processor.ocr_engine._recognizer.model, "vietocr")
            torch.cuda.synchronize()
            init_timings.append(dict(name="processor_init_inclusive", wall_seconds=time.perf_counter()-t))
            for cls, original in init_patches:
                cls.__init__ = original
            save(args.output / "initialization.json", init_timings)
            manifest["predictor_config"] = processor.ocr_engine._recognizer.config
            manifest["cold_boot_to_ready_seconds_including_validation"] = time.perf_counter()-boot
            save(args.output / "manifest.json", manifest)
            router = RoutePageUseCase(RoutingPolicy(**config["native_quality"]))
            rows = []
            pages = [int(p) for p in args.pages.split(",")]
            experiment = None
            try:
                if args.experiment != "baseline":
                    from benchmark_phase_a_crops import CASES
                    from phase_a_perf_lab import Experiment
                    switches = CASES[args.experiment]
                    experiment = Experiment(processor.ocr_engine, project=ROOT, **switches)
                    experiment.__enter__()
                    manifest.update(experiment=args.experiment, switches=switches,
                                    lab_sha256=sha(ROOT / "scripts/phase_a_perf_lab.py"),
                                    virtual_batches_sha256=sha(ROOT / "scripts/phase_a_virtual_batches.py"))
                    save(args.output / "manifest.json", manifest)
                for repetition in range(args.repeat):
                    for page_num in pages:
                        torch.cuda.reset_peak_memory_stats()
                        torch.cuda.synchronize()
                        started_unix = time.time()
                        started = time.perf_counter()
                        page = processor.execute(page_num, len(doc), router)
                        torch.cuda.synchronize()
                        elapsed = time.perf_counter() - started
                        row = dict(mode="benchmark_uninstrumented", repetition=repetition, page=page_num,
                                   experiment=args.experiment, started_unix=started_unix, finished_unix=time.time(),
                                   warm_state="first_page_after_load" if not rows else "warm",
                                   stage_cache="miss", wall_seconds=elapsed,
                                   peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                                   peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                                   placement=placement.report(require_inference=True),
                                   errors=page.quality.errors)
                        path = args.output / "pages" / f"r{repetition}-p{page_num:04d}.json"
                        save(path, page.model_dump(mode="json"))
                        row["output_sha256"] = sha(path)
                        rows.append(row)
                        save(args.output / "benchmarks.json", rows)
                        emit(row)
                if args.diagnostic:
                    diagnostic = Instrumentation(processor, args.output / "diagnostic", torch)
                    diagnostic.install()
                    try:
                        for page_num in pages:
                            diagnostic.page = page_num
                            started = time.perf_counter()
                            page = processor.execute(page_num, len(doc), router)
                            torch.cuda.synchronize()
                            save(args.output / "diagnostic" / f"page-{page_num:04d}.json", page.model_dump(mode="json"))
                            emit(dict(mode="diagnostic_excluded", page=page_num, wall_seconds=time.perf_counter()-started))
                    finally:
                        diagnostic.finish()
                if args.profiler:
                    profiler_crops(processor, args.output, torch)
            finally:
                if experiment is not None:
                    experiment.__exit__()
                processor.close()
                for handle in placement.handles:
                    handle.remove()
    manifest.update(finished_unix=time.time(), status="COMPLETED", final_source_fingerprint=extraction_fingerprint())
    save(args.output / "manifest.json", manifest)


def profiler_crops(processor, output, torch):
    """Bounded fixed-width bucket; profiler overhead never enters benchmarks."""
    from PIL import Image
    import vietocr.tool.predictor as predictor_module
    data = json.loads((output / "diagnostic/fixed_crops.json").read_text(encoding="utf-8"))
    first = next(c for c in data["calls"] if c["category"] == "first_pass")
    items = {c["id"]:c for c in data["crops"]}
    crops = [Image.open(items[c]["path"]).convert("RGB") for c in first["ids"]]
    predictor = processor.ocr_engine._recognizer
    sizes = defaultdict(list)
    from vietocr.tool.translate import resize
    ds = predictor.config["dataset"]
    for crop in crops:
        width, _ = resize(*crop.size, ds["image_height"], ds["image_min_width"], ds["image_max_width"])
        sizes[width].append(crop)
    width, selected = max(sizes.items(), key=lambda item: (min(4,len(item[1])),item[0]))
    selected = selected[:4]
    predictor.predict_batch(selected, return_prob=True)
    torch.cuda.synchronize()
    activities = [torch.profiler.ProfilerActivity.CPU, torch.profiler.ProfilerActivity.CUDA]
    started = time.perf_counter()
    with torch.profiler.profile(activities=activities, record_shapes=True, profile_memory=False, with_stack=False) as prof:
        result = predictor.predict_batch(selected, return_prob=True)
        torch.cuda.synchronize()
    prof.export_chrome_trace(str(output / "torch_trace.json"))
    events = []
    for e in prof.key_averages():
        events.append(dict(name=e.key, count=e.count, self_cpu_us=e.self_cpu_time_total,
                           cpu_total_us=e.cpu_time_total, self_device_us=getattr(e,"self_device_time_total",None),
                           device_total_us=getattr(e,"device_time_total",None)))
    save(output / "torch_profiler.json", dict(mode="profiler_excluded", batch=len(selected), width=width,
                                              result=result, wall_seconds=time.perf_counter()-started, events=events))
    emit(dict(mode="torch_profiler_finished", batch=len(selected), width=width))


if __name__ == "__main__":
    main()
