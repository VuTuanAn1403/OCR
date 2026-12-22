"""Baseline 1: Docling 2.137.0 Default (NO Phase A VietOCR bridge; GPU + Tesseract 5.5.3 CLI OCR)."""
from __future__ import annotations

import argparse
import atexit
import datetime as dt
import gc
import hashlib
import importlib.metadata as importlib_metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pred_md_name(sample_id: str, benchmark_id: str) -> str:
    if benchmark_id == "EXT-01":
        return sample_id[:-4] + ".md"
    return Path(sample_id).stem + ".md"


def query_nvidia_vram_mib() -> int | None:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        ).strip()
        return int(out.splitlines()[0].strip())
    except Exception:
        return None


def query_nvidia_vram_info() -> dict[str, int | str | None]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader,nounits"],
            text=True,
            timeout=5,
        ).strip()
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        return {
            "gpu_name": parts[0] if len(parts) > 0 else None,
            "gpu_total_vram_mib": int(parts[1]) if len(parts) > 1 else None,
            "gpu_used_vram_mib": int(parts[2]) if len(parts) > 2 else None,
        }
    except Exception:
        return {"gpu_name": None, "gpu_total_vram_mib": None, "gpu_used_vram_mib": None}


def _atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    tmp.replace(path)


def _git_head() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
    except Exception:
        return None


def build_local_identity(
    *,
    pdf_map_path: Path,
    benchmark_filter: str | None,
    total_items: int,
    ocr_lang: str,
    table_mode: str,
    tess_exe: Path,
    torch_module,
) -> tuple[dict, str]:
    required_pkgs = ["docling-slim", "pydantic"]
    optional_pkgs = ["docling-core", "docling-ibm-models", "transformers"]
    packages = {name: importlib_metadata.version(name) for name in required_pkgs}
    for name in optional_pkgs:
        try:
            packages[name] = importlib_metadata.version(name)
        except importlib_metadata.PackageNotFoundError:
            packages[name] = None

    tess_ver = subprocess.check_output(
        [str(tess_exe), "--version"], text=True, stderr=subprocess.STDOUT, timeout=5
    ).splitlines()[0].strip()

    tess_dirs = []
    if ocr_lang in ("eng+chi_sim", "auto"):
        tess_dirs.append(ROOT / "scratch" / "external_gt_data" / "tessdata_eng_chi")
    if ocr_lang in ("vie", "auto") and benchmark_filter != "EXT-01":
        tess_dirs.append(ROOT / "scratch" / "external_gt_data" / "tessdata_vie_best")
    tessdata_hashes = {}
    for tdir in tess_dirs:
        if tdir.is_dir():
            for fp in sorted(tdir.glob("*.traineddata")):
                tessdata_hashes[fp.relative_to(ROOT).as_posix()] = sha256_file(fp)

    docling_models_dir = ROOT / "models" / "docling"
    model_hashes = {
        fp.relative_to(ROOT).as_posix(): sha256_file(fp)
        for fp in sorted(docling_models_dir.rglob("*"))
        if fp.is_file() and fp.suffix.lower() in {".onnx", ".pth", ".safetensors", ".bin"}
    }

    gpu_info = query_nvidia_vram_info()
    adapter_path = Path(__file__).resolve()
    try:
        adapter_rel = adapter_path.relative_to(ROOT).as_posix()
    except ValueError:
        adapter_rel = str(adapter_path)

    canonical_core = {
        "schema_version": "ocr-extgt-docling-local-identity-v1",
        "code": {
            "git_head": _git_head(),
            "adapter_rel": adapter_rel,
            "adapter_sha256": sha256_file(adapter_path),
        },
        "input": {
            "pdf_map": str(pdf_map_path),
            "pdf_map_sha256": sha256_file(pdf_map_path),
            "benchmark_filter": benchmark_filter,
            "total_items": total_items,
            "gt_loaded_during_inference": False,
        },
        "config": {
            "ocr_lang": ocr_lang,
            "table_mode": table_mode,
            "do_cell_matching": True,
            "force_full_page_ocr": True,
            "do_formula_enrichment": True,
            "formula_max_new_tokens": 256,
            "formula_expansion_factor": 0.05,
            "batch_sizes": {"layout": 1, "table": 1, "ocr": 1, "formula": 1},
            "workers": 1,
        },
        "runtime": {
            "python_exe": sys.executable,
            "python_version": sys.version.split()[0],
            "platform": platform.platform(),
            "torch_version": torch_module.__version__,
            "cuda_available": bool(torch_module.cuda.is_available()),
            "packages": packages,
            "tesseract_exe": tess_exe.relative_to(ROOT).as_posix() if tess_exe.is_relative_to(ROOT) else str(tess_exe),
            "tesseract_version": tess_ver,
            "tessdata_dirs": [d.relative_to(ROOT).as_posix() for d in tess_dirs],
            "tessdata_hashes": tessdata_hashes,
        },
        "hardware": {
            "execution_host": "local_windows_rtx2050",
            "gpu_name": torch_module.cuda.get_device_name(0) if torch_module.cuda.is_available() else gpu_info["gpu_name"],
            "gpu_total_vram_mib": gpu_info["gpu_total_vram_mib"],
            "single_configuration_baseline": True,
            "hardware_class": "Local RTX 2050 4GB (distinct from Kaggle Tesla T4 16GB)",
        },
        "model_hashes": model_hashes,
    }
    identity_sha = hashlib.sha256(
        json.dumps(canonical_core, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    payload = {
        **canonical_core,
        "identity_sha256": identity_sha,
        "created_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return payload, identity_sha


def freeze_identity(identity_path: Path, payload: dict) -> str:
    if identity_path.is_file():
        existing = json.loads(identity_path.read_text(encoding="utf-8"))
        existing_cmp = {k: v for k, v in existing.items() if k != "created_utc"}
        new_cmp = {k: v for k, v in payload.items() if k != "created_utc"}
        if existing_cmp != new_cmp:
            raise ValueError(f"Frozen run_identity.json differs from current run at {identity_path}; use a new export_dir")
        return str(existing["identity_sha256"])
    _atomic_write_text(identity_path, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return str(payload["identity_sha256"])


def load_verified_checkpoint(checkpoint_path: Path, sample: dict, out_dir: Path, expected_identity: str | None) -> dict | None:
    if not checkpoint_path.is_file():
        return None
    data = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    if expected_identity is not None and data.get("identity") != expected_identity:
        raise ValueError(f"Checkpoint identity mismatch for {sample['sample_id']}: {data.get('identity')} != {expected_identity}")
    row = data.get("prediction", {})
    expected_name = pred_md_name(sample["sample_id"], sample["benchmark_id"])
    if row.get("sample_id") != sample["sample_id"] or row.get("pred_file") != expected_name:
        raise ValueError(f"Checkpoint metadata mismatch for {sample['sample_id']}")
    pred_path = out_dir / "predictions" / expected_name
    if not pred_path.is_file() or sha256_file(pred_path) != row.get("pred_sha256"):
        raise ValueError(f"Checkpoint prediction file missing or tampered for {sample['sample_id']}")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-map", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--benchmark-filter", default=None)
    parser.add_argument("--ocr-lang", choices=("vie", "eng+chi_sim", "auto"), default="auto")
    parser.add_argument("--table-mode", choices=("fast", "accurate"), default="fast")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--write-identity", action="store_true")
    parser.add_argument("--max-pages", type=int, default=None)
    parser.add_argument("--log-every-page", action="store_true")
    args = parser.parse_args()

    # Pin offline HF cache to local models/docling/huggingface BEFORE importing docling/transformers
    docling_models = (ROOT / "models" / "docling").resolve()
    hf_home = docling_models / "huggingface"
    hub = hf_home / "hub"
    os.environ.pop("DOCLING_ARTIFACTS_PATH", None)
    os.environ["HF_HOME"] = str(hf_home)
    os.environ["HF_HUB_CACHE"] = str(hub)
    os.environ["HUGGINGFACE_HUB_CACHE"] = str(hub)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["OMP_NUM_THREADS"] = "2"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"

    tess_bin = ROOT / "models" / "v8" / "tesseract-5.5.3" / "Library" / "bin"
    tess_exe = tess_bin / "tesseract.exe"
    if not tess_exe.is_file():
        raise FileNotFoundError(f"Missing tesseract.exe at {tess_exe}")
    os.environ["PATH"] = str(tess_bin) + os.pathsep + os.environ.get("PATH", "")

    import torch
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        TableFormerMode,
        TableStructureOptions,
        TesseractCliOcrOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.models.stages.code_formula.code_formula_vlm_model import CodeFormulaVlmModel

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for Docling GPU baseline")

    pdf_map = json.loads(args.pdf_map.read_text(encoding="utf-8"))
    items = [
        it for it in pdf_map["items"]
        if args.benchmark_filter is None or it["benchmark_id"] == args.benchmark_filter
    ]

    pred_dir = args.export_dir / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)
    checkpoint_dir = args.export_dir / "page-checkpoints"

    identity_sha = None
    if args.write_identity or args.resume:
        id_payload, identity_sha = build_local_identity(
            pdf_map_path=args.pdf_map,
            benchmark_filter=args.benchmark_filter,
            total_items=len(items),
            ocr_lang=args.ocr_lang,
            table_mode=args.table_mode,
            tess_exe=tess_exe,
            torch_module=torch,
        )
        id_path = args.export_dir / "run_identity.json"
        if args.write_identity or id_path.is_file():
            identity_sha = freeze_identity(id_path, id_payload)

    print(
        f"[docling-default] pid={os.getpid()} export_dir={args.export_dir} total={len(items)} resume={args.resume} max_pages={args.max_pages} identity={identity_sha[:12] if identity_sha else 'none'}",
        flush=True,
    )

    converters: dict[str, DocumentConverter] = {}

    def get_converter(lang_mode: str) -> DocumentConverter:
        if lang_mode in converters:
            return converters[lang_mode]
        if lang_mode == "vie":
            tessdata = ROOT / "scratch" / "external_gt_data" / "tessdata_vie_best"
            langs = ["vie"]
        else:
            tessdata = ROOT / "scratch" / "external_gt_data" / "tessdata_eng_chi"
            langs = ["eng", "chi_sim"]
        os.environ["TESSDATA_PREFIX"] = str(tessdata)

        opts = PdfPipelineOptions()
        opts.accelerator_options = AcceleratorOptions(device=AcceleratorDevice.CUDA, num_threads=2)
        opts.layout_batch_size = 1
        opts.table_batch_size = 1
        opts.ocr_batch_size = 1
        opts.do_table_structure = True
        opts.table_structure_options = TableStructureOptions(
            mode=TableFormerMode(args.table_mode),
            do_cell_matching=True,
        )
        opts.do_formula_enrichment = True
        opts.generate_parsed_pages = True
        opts.do_code_enrichment = False
        opts.enable_remote_services = False
        opts.do_ocr = True
        opts.ocr_options = TesseractCliOcrOptions(
            tesseract_cmd=str(tess_exe),
            lang=langs,
            force_full_page_ocr=True,
            path=str(tessdata),
        )
        opts.code_formula_options.model_spec = opts.code_formula_options.model_spec.model_copy(
            update={"max_new_tokens": 256}
        )
        opts.code_formula_options.expansion_factor = 0.05

        conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
        conv.initialize_pipeline(InputFormat.PDF)
        for rt in conv.initialized_pipelines.values():
            for mdl in rt.enrichment_pipe:
                if isinstance(mdl, CodeFormulaVlmModel) and mdl.engine is not None:
                    mdl.elements_batch_size = 1
                    orig_pred = mdl.engine.predict_batch
                    def bounded_predict(inputs, _p=orig_pred):
                        for v in inputs:
                            v.max_new_tokens = min(v.max_new_tokens, 256)
                        return _p(inputs)
                    mdl.engine.predict_batch = bounded_predict
        converters[lang_mode] = conv
        return conv

    manifest_rows = []
    telemetry = []
    processed_new = 0

    def finalize_outputs() -> dict:
        processed_ids = {r["sample_id"] for r in manifest_rows}
        if args.max_pages is None and len(processed_ids) < len(items):
            for it in items:
                if it["sample_id"] in processed_ids:
                    continue
                b_id = it["benchmark_id"]
                lang_mode = ("vie" if b_id == "EXT-02" else "eng+chi_sim") if args.ocr_lang == "auto" else args.ocr_lang
                out_name = pred_md_name(it["sample_id"], b_id)
                out_path = pred_dir / out_name
                out_path.write_text("", encoding="utf-8", newline="\n")
                manifest_rows.append({
                    "doc_id": it["doc_id"],
                    "sample_id": it["sample_id"],
                    "benchmark_id": b_id,
                    "pred_file": out_name,
                    "pred_sha256": sha256_file(out_path),
                    "status": "FAILED",
                })
                telemetry.append({
                    "doc_id": it["doc_id"],
                    "sample_id": it["sample_id"],
                    "benchmark_id": b_id,
                    "lang_mode": lang_mode,
                    "status": "FAILED",
                    "seconds": None,
                    "peak_cuda_alloc_mib": None,
                    "nvidia_smi_used_mib": None,
                    "chars": 0,
                    "error": "Not processed before exit (materialized empty prediction in denominator)",
                })

        failures = [
            {
                "doc_id": r["doc_id"],
                "sample_id": r["sample_id"],
                "benchmark_id": r["benchmark_id"],
                "reason": t.get("error"),
            }
            for r, t in zip(manifest_rows, telemetry)
            if r["status"] != "OK"
        ]
        _atomic_write_text(
            args.export_dir / "failures.jsonl",
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in failures),
        )
        _atomic_write_text(
            args.export_dir / "telemetry.jsonl",
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in telemetry),
        )
        ok_cnt = sum(1 for r in manifest_rows if r["status"] == "OK")
        manifest = {
            "schema_version": "ocr-extgt-predictions-manifest-v1",
            "system": f"Docling_Default_Tesseract_{args.table_mode}",
            "pdf_map": str(args.pdf_map),
            "benchmark_filter": args.benchmark_filter,
            "total_samples": len(manifest_rows),
            "succeeded_samples": ok_cnt,
            "failed_samples": len(manifest_rows) - ok_cnt,
            "coverage": round(ok_cnt / len(manifest_rows), 6) if manifest_rows else 0.0,
            "files": manifest_rows,
        }
        if identity_sha is not None:
            manifest["identity_sha256"] = identity_sha
            manifest["execution_host"] = "local_windows_rtx2050"
            manifest["hardware_class"] = "Local RTX 2050 4GB (distinct from Kaggle Tesla T4 16GB)"
            manifest["single_configuration_baseline"] = True
        if args.max_pages is not None:
            manifest["smoke_partial"] = True
        _atomic_write_text(
            args.export_dir / "predictions_manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        )
        return manifest

    atexit.register(finalize_outputs)

    for idx, it in enumerate(items, start=1):
        b_id = it["benchmark_id"]
        lang_mode = ("vie" if b_id == "EXT-02" else "eng+chi_sim") if args.ocr_lang == "auto" else args.ocr_lang
        pdf_path = ROOT / it["pdf_rel"]
        out_name = pred_md_name(it["sample_id"], b_id)
        out_path = pred_dir / out_name
        ckpt_key = hashlib.sha256(it["sample_id"].encode("utf-8")).hexdigest()
        ckpt_path = checkpoint_dir / f"{ckpt_key}.json"

        if args.resume:
            saved = load_verified_checkpoint(ckpt_path, it, args.export_dir, identity_sha)
            if saved and saved["prediction"].get("status") == "OK":
                manifest_rows.append(saved["prediction"])
                telemetry.append(saved["telemetry"])
                if args.log_every_page:
                    print(f"[docling-default] {idx}/{len(items)} {it['sample_id']} -> SKIPPED_CHECKPOINT (OK)", flush=True)
                continue

        if args.max_pages is not None and processed_new >= args.max_pages:
            break

        conv = get_converter(lang_mode)

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()

        t0 = time.perf_counter()
        md_text = ""
        status = "OK"
        err_msg = None
        res = None
        try:
            res = conv.convert(pdf_path, raises_on_error=True)
            md_text = res.document.export_to_markdown() or ""
        except Exception as exc:
            status = "FAILED"
            err_msg = f"{type(exc).__name__}: {exc}"
        finally:
            res = None
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        dt = time.perf_counter() - t0
        peak_alloc_mib = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
        sys_vram = query_nvidia_vram_mib()
        processed_new += 1

        out_path.write_text(md_text, encoding="utf-8", newline="\n")
        manifest_rows.append({
            "doc_id": it["doc_id"],
            "sample_id": it["sample_id"],
            "benchmark_id": b_id,
            "pred_file": out_name,
            "pred_sha256": sha256_file(out_path),
            "status": status,
        })
        telemetry.append({
            "doc_id": it["doc_id"],
            "sample_id": it["sample_id"],
            "benchmark_id": b_id,
            "lang_mode": lang_mode,
            "status": status,
            "seconds": round(dt, 3),
            "peak_cuda_alloc_mib": peak_alloc_mib,
            "nvidia_smi_used_mib": sys_vram,
            "chars": len(md_text),
            "error": err_msg,
        })
        if args.resume:
            _atomic_write_text(
                ckpt_path,
                json.dumps(
                    {
                        "identity": identity_sha,
                        "prediction": manifest_rows[-1],
                        "telemetry": telemetry[-1],
                    },
                    ensure_ascii=False,
                ),
            )
        if idx % 10 == 0 or idx == len(items):
            print(f"[docling-default] {idx}/{len(items)} {it['sample_id']} -> {status} ({dt:.2f}s, alloc={peak_alloc_mib}MiB)", flush=True)
        if args.log_every_page and (idx % 10 != 0 and idx != len(items)):
            print(f"[docling-default] {idx}/{len(items)} {it['sample_id']} -> {status} ({dt:.2f}s, alloc={peak_alloc_mib}MiB, smi={sys_vram}MiB, chars={len(md_text)})", flush=True)

    atexit.unregister(finalize_outputs)
    manifest = finalize_outputs()
    ok_cnt = manifest["succeeded_samples"]
    print(f"[docling-default] Completed {ok_cnt}/{len(manifest['files'])} (coverage={manifest['coverage']:.2%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
