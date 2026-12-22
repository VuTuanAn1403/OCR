"""Baseline 3: Vintern-1B-v3.5 (pinned MIT revision b98f263e, GPU via .venv-v8-vintern)."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import time

from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmark.challengers.vlm.backends import VinternBackend, open_backend

PROMPT_VI_MARKDOWN = (
    "Trích xuất toàn bộ nội dung tài liệu trong ảnh theo đúng thứ tự đọc sang Markdown tiếng Việt giữ nguyên dấu, "
    "chính tả và toàn bộ con số. Biểu diễn bảng bằng thẻ HTML <table>...</table> hoặc Markdown, "
    "công thức toán bằng LaTeX ($$...$$). Không giải thích thêm, chỉ xuất nội dung tài liệu."
)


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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-map", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--benchmark-filter", default="EXT-02")
    parser.add_argument("--max-tiles", type=int, default=6)
    parser.add_argument("--max-new-tokens", type=int, default=2048)
    args = parser.parse_args()

    import torch

    weights_dir = ROOT / "models" / "v8" / "vintern-1b-v3_5"
    backend = open_backend("vintern-1b-v3.5", weights_dir)
    assert isinstance(backend, VinternBackend)
    backend.max_tiles = args.max_tiles
    backend.generation["max_new_tokens"] = args.max_new_tokens

    pdf_map = json.loads(args.pdf_map.read_text(encoding="utf-8"))
    items = [
        it for it in pdf_map["items"]
        if args.benchmark_filter is None or it["benchmark_id"] == args.benchmark_filter
    ]

    pred_dir = args.export_dir / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    failures = []
    telemetry = []

    for idx, it in enumerate(items, start=1):
        img_path = ROOT / it["local_image_rel"]
        out_name = pred_md_name(it["sample_id"], it["benchmark_id"])
        out_path = pred_dir / out_name

        with Image.open(img_path) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="PNG")
            png_bytes = buf.getvalue()

        torch.cuda.reset_peak_memory_stats()
        t0 = time.perf_counter()
        md_text = ""
        status = "OK"
        err_msg = None
        try:
            md_text = backend.transcribe(png_bytes, PROMPT_VI_MARKDOWN) or ""
        except torch.cuda.OutOfMemoryError as exc:
            torch.cuda.empty_cache()
            status = "CUDA_OOM"
            err_msg = f"CUDA_OOM (max_tiles={args.max_tiles}): {exc}"
            failures.append({
                "doc_id": it["doc_id"],
                "sample_id": it["sample_id"],
                "benchmark_id": it["benchmark_id"],
                "reason": err_msg,
            })
        except Exception as exc:
            status = "FAILED"
            err_msg = f"{type(exc).__name__}: {exc}"
            failures.append({
                "doc_id": it["doc_id"],
                "sample_id": it["sample_id"],
                "benchmark_id": it["benchmark_id"],
                "reason": err_msg,
            })

        dt = time.perf_counter() - t0
        peak_alloc_mib = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
        sys_vram = query_nvidia_vram_mib()
        out_path.write_text(md_text, encoding="utf-8", newline="\n")

        manifest_rows.append({
            "doc_id": it["doc_id"],
            "sample_id": it["sample_id"],
            "benchmark_id": it["benchmark_id"],
            "pred_file": out_name,
            "pred_sha256": sha256_file(out_path),
            "status": status,
        })
        telemetry.append({
            "doc_id": it["doc_id"],
            "sample_id": it["sample_id"],
            "benchmark_id": it["benchmark_id"],
            "max_tiles": args.max_tiles,
            "status": status,
            "seconds": round(dt, 3),
            "peak_cuda_alloc_mib": peak_alloc_mib,
            "nvidia_smi_used_mib": sys_vram,
            "chars": len(md_text),
            "error": err_msg,
        })
        if idx % 10 == 0 or idx == len(items):
            print(f"[vintern-1b] {idx}/{len(items)} {it['sample_id']} -> {status} ({dt:.2f}s, alloc={peak_alloc_mib}MiB)", flush=True)

    (args.export_dir / "failures.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in failures), encoding="utf-8"
    )
    (args.export_dir / "telemetry.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in telemetry), encoding="utf-8"
    )
    ok_cnt = sum(1 for r in manifest_rows if r["status"] == "OK")
    manifest = {
        "schema_version": "ocr-extgt-predictions-manifest-v1",
        "system": f"Vintern-1B-v3.5_tiles{args.max_tiles}",
        "model_version": backend.model_version,
        "prompt_sha256": hashlib.sha256(PROMPT_VI_MARKDOWN.encode("utf-8")).hexdigest(),
        "pdf_map": str(args.pdf_map),
        "benchmark_filter": args.benchmark_filter,
        "total_samples": len(manifest_rows),
        "succeeded_samples": ok_cnt,
        "failed_samples": len(manifest_rows) - ok_cnt,
        "coverage": round(ok_cnt / len(manifest_rows), 6) if manifest_rows else 0.0,
        "files": manifest_rows,
    }
    (args.export_dir / "predictions_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[vintern-1b] Completed {ok_cnt}/{len(manifest_rows)} (coverage={manifest['coverage']:.2%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
