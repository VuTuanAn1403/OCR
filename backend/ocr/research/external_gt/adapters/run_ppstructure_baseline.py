"""Baseline 2: PaddleOCR PP-StructureV3 (v3.7.0 CPU, resumable chunked execution in .venv-v8-ppstructure)."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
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


def extract_markdown_from_result(res_list) -> str:
    parts = []
    for res in res_list:
        md = getattr(res, "markdown", None)
        if isinstance(md, dict):
            txt = md.get("markdown_texts") or ""
            if txt:
                parts.append(txt)
        elif isinstance(md, str) and md:
            parts.append(md)
    return "\n\n".join(parts).strip()


def load_latest_telemetry(tel_path: Path) -> dict[str, dict]:
    by_id: dict[str, dict] = {}
    if not tel_path.is_file():
        return by_id
    for ln in tel_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
            sid = row.get("sample_id")
            if sid:
                by_id[sid] = row
        except json.JSONDecodeError:
            continue
    return by_id


def is_completed_ok(it: dict, tel_by_id: dict[str, dict], pred_dir: Path) -> bool:
    rec = tel_by_id.get(it["sample_id"])
    if not rec or rec.get("status") != "OK":
        return False
    out_path = pred_dir / pred_md_name(it["sample_id"], it["benchmark_id"])
    return out_path.is_file() and out_path.stat().st_size > 0


def run_worker_range(items: list[dict], args: argparse.Namespace, start: int, end: int) -> int:
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")

    from paddleocr import PPStructureV3
    import psutil

    pred_dir = args.export_dir / "predictions"
    raw_dir = args.export_dir / "raw_md"
    tel_path = args.export_dir / "telemetry.jsonl"
    pred_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    existing_ok = load_latest_telemetry(tel_path) if args.resume else {}

    pipelines: dict[str, PPStructureV3] = {}

    def get_pipeline(lang_key: str) -> PPStructureV3:
        if lang_key in pipelines:
            return pipelines[lang_key]
        kwargs = {
            "device": "cpu",
            "use_doc_unwarping": True,
        }
        if lang_key != "default":
            kwargs["lang"] = lang_key
        pipelines[lang_key] = PPStructureV3(**kwargs)
        return pipelines[lang_key]

    proc = psutil.Process()
    sub_items = items[start:end]
    for offset, it in enumerate(sub_items):
        global_idx = start + offset + 1
        if args.resume and is_completed_ok(it, existing_ok, pred_dir):
            continue

        b_id = it["benchmark_id"]
        if args.lang == "auto":
            lang_key = "vi" if b_id == "EXT-02" else "default"
        else:
            lang_key = args.lang

        pipe = get_pipeline(lang_key)
        img_path = ROOT / it["local_image_rel"]
        out_name = pred_md_name(it["sample_id"], b_id)
        out_path = pred_dir / out_name

        t0 = time.perf_counter()
        md_text = ""
        status = "OK"
        err_msg = None
        try:
            out_res = pipe.predict(str(img_path))
            sub_raw = raw_dir / it["doc_id"]
            if sub_raw.exists():
                shutil.rmtree(sub_raw, ignore_errors=True)
            sub_raw.mkdir(parents=True, exist_ok=True)
            for res in out_res:
                res.save_to_markdown(save_path=str(sub_raw))
            md_files = sorted(sub_raw.glob("*.md"))
            if md_files:
                md_text = "\n\n".join(p.read_text(encoding="utf-8", errors="replace") for p in md_files)
            else:
                md_text = extract_markdown_from_result(out_res)
        except Exception as exc:
            status = "FAILED"
            err_msg = f"{type(exc).__name__}: {exc}"

        dt = time.perf_counter() - t0
        rss_mib = round(proc.memory_info().rss / (1024 * 1024), 1)
        out_path.write_text(md_text, encoding="utf-8", newline="\n")

        rec = {
            "doc_id": it["doc_id"],
            "sample_id": it["sample_id"],
            "benchmark_id": b_id,
            "lang_key": lang_key,
            "status": status,
            "seconds": round(dt, 3),
            "rss_mib": rss_mib,
            "chars": len(md_text),
            "error": err_msg,
        }
        with tel_path.open("a", encoding="utf-8", newline="\n") as tf:
            tf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            tf.flush()

        print(f"[ppstructurev3] {global_idx}/{len(items)} {it['sample_id']} -> {status} ({dt:.2f}s, rss={rss_mib}MiB)", flush=True)
    return 0


def spawn_worker(args: argparse.Namespace, s: int, e: int, timeout_sec: float) -> tuple[int, str | None]:
    cmd = [
        sys.executable,
        str(Path(__file__).resolve()),
        "--pdf-map", str(args.pdf_map),
        "--export-dir", str(args.export_dir),
        "--lang", args.lang,
        "--per-page-timeout", str(args.per_page_timeout),
        "--worker-range", f"{s}:{e}",
        "--resume",
    ]
    if args.benchmark_filter is not None:
        cmd.extend(["--benchmark-filter", args.benchmark_filter])
    try:
        proc = subprocess.run(cmd, timeout=timeout_sec)
        return proc.returncode, None
    except subprocess.TimeoutExpired:
        return -9, f"TimeoutExpired after {timeout_sec:.0f}s"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-map", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--benchmark-filter", default=None)
    parser.add_argument("--lang", default="auto", help="auto selects 'vi' for EXT-02 and default None (ch/en) for EXT-01")
    parser.add_argument("--per-page-timeout", type=float, default=360.0)
    parser.add_argument("--chunk-size", type=int, default=10)
    parser.add_argument("--chunk-timeout", type=float, default=1800.0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--worker-range", default=None, help="Internal start:end slice for subprocess isolation")
    args = parser.parse_args()

    pdf_map = json.loads(args.pdf_map.read_text(encoding="utf-8"))
    items = [
        it for it in pdf_map["items"]
        if args.benchmark_filter is None or it["benchmark_id"] == args.benchmark_filter
    ]

    if args.worker_range is not None:
        s_str, e_str = args.worker_range.split(":", 1)
        return run_worker_range(items, args, int(s_str), int(e_str))

    pred_dir = args.export_dir / "predictions"
    raw_dir = args.export_dir / "raw_md"
    tel_path = args.export_dir / "telemetry.jsonl"
    pred_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    if not args.resume:
        for p in (tel_path, args.export_dir / "failures.jsonl", args.export_dir / "predictions_manifest.json"):
            if p.exists():
                p.unlink()

    chunk_size = max(1, int(args.chunk_size))
    n = len(items)
    for s in range(0, n, chunk_size):
        e = min(n, s + chunk_size)
        tel_by_id = load_latest_telemetry(tel_path)
        pending = [i for i in range(s, e) if not is_completed_ok(items[i], tel_by_id, pred_dir)]
        if not pending:
            print(f"[ppstructurev3] Chunk {s}:{e} already complete, skipping.", flush=True)
            continue

        print(f"[ppstructurev3] Running chunk {s}:{e} ({len(pending)} pending)...", flush=True)
        rc, timeout_err = spawn_worker(args, s, e, args.chunk_timeout)
        if rc != 0:
            print(f"[ppstructurev3] Chunk {s}:{e} abnormal exit (rc={rc}, err={timeout_err}); falling back to 1-by-1 isolation.", flush=True)
            tel_by_id = load_latest_telemetry(tel_path)
            for idx_i in range(s, e):
                it = items[idx_i]
                if is_completed_ok(it, tel_by_id, pred_dir):
                    continue
                rc1, to1 = spawn_worker(args, idx_i, idx_i + 1, args.per_page_timeout)
                tel_after = load_latest_telemetry(tel_path)
                if not is_completed_ok(it, tel_after, pred_dir) and (it["sample_id"] not in tel_after or tel_after[it["sample_id"]].get("status") != "OK"):
                    if rc1 != 0 and (it["sample_id"] not in tel_after or to1 is not None or tel_after[it["sample_id"]].get("status") == "OK"):
                        out_name = pred_md_name(it["sample_id"], it["benchmark_id"])
                        out_path = pred_dir / out_name
                        if not out_path.is_file():
                            out_path.write_text("", encoding="utf-8", newline="\n")
                        lang_key = ("vi" if it["benchmark_id"] == "EXT-02" else "default") if args.lang == "auto" else args.lang
                        fail_status = "TIMEOUT" if to1 else "NATIVE_CRASH"
                        err_msg = to1 or f"Subprocess exited rc={rc1}"
                        rec = {
                            "doc_id": it["doc_id"],
                            "sample_id": it["sample_id"],
                            "benchmark_id": it["benchmark_id"],
                            "lang_key": lang_key,
                            "status": fail_status,
                            "seconds": round(args.per_page_timeout, 3) if to1 else None,
                            "rss_mib": None,
                            "chars": 0,
                            "error": err_msg,
                        }
                        with tel_path.open("a", encoding="utf-8", newline="\n") as tf:
                            tf.write(json.dumps(rec, ensure_ascii=False) + "\n")
                            tf.flush()

    # Finalize ordered telemetry, failures, and predictions manifest
    final_tel_map = load_latest_telemetry(tel_path)
    ordered_tel = []
    manifest_rows = []
    failures = []
    for it in items:
        out_name = pred_md_name(it["sample_id"], it["benchmark_id"])
        out_path = pred_dir / out_name
        if not out_path.is_file():
            out_path.write_text("", encoding="utf-8", newline="\n")
        rec = final_tel_map.get(it["sample_id"])
        if rec is None:
            lang_key = ("vi" if it["benchmark_id"] == "EXT-02" else "default") if args.lang == "auto" else args.lang
            rec = {
                "doc_id": it["doc_id"],
                "sample_id": it["sample_id"],
                "benchmark_id": it["benchmark_id"],
                "lang_key": lang_key,
                "status": "FAILED",
                "seconds": None,
                "rss_mib": None,
                "chars": out_path.stat().st_size,
                "error": "Missing telemetry record",
            }
        ordered_tel.append(rec)
        st = rec.get("status", "FAILED")
        manifest_rows.append({
            "doc_id": it["doc_id"],
            "sample_id": it["sample_id"],
            "benchmark_id": it["benchmark_id"],
            "pred_file": out_name,
            "pred_sha256": sha256_file(out_path),
            "status": st,
        })
        if st != "OK":
            failures.append({
                "doc_id": it["doc_id"],
                "sample_id": it["sample_id"],
                "benchmark_id": it["benchmark_id"],
                "reason": rec.get("error") or st,
            })

    tel_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ordered_tel), encoding="utf-8"
    )
    (args.export_dir / "failures.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in failures), encoding="utf-8"
    )
    ok_cnt = sum(1 for r in manifest_rows if r["status"] == "OK")
    manifest = {
        "schema_version": "ocr-extgt-predictions-manifest-v1",
        "system": "PP-StructureV3_CPU",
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
    print(f"[ppstructurev3] Completed {ok_cnt}/{len(manifest_rows)} (coverage={manifest['coverage']:.2%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
