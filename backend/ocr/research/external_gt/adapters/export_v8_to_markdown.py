"""Prediction-only adapter: export OCR PDF v8.0 canonical outputs to evaluator Markdown and collect module telemetry."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from benchmark.scientific_evaluation.omnidocbench_adapter import _page_markdown

PIPE_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json_safe(path: Path) -> dict | list | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def pred_md_name(sample_id: str, benchmark_id: str) -> str:
    if benchmark_id == "EXT-01":
        # OmniDocBench pinned resolver uses img_name[:-4] + '.md'
        return sample_id[:-4] + ".md"
    # MDPBench uses os.path.splitext(img_name)[0] + '.md'
    return Path(sample_id).stem + ".md"


def inspect_markdown_features(md_text: str) -> dict:
    lines = md_text.splitlines()
    pipe_rows = sum(1 for ln in lines if PIPE_TABLE_SEP_RE.match(ln))
    html_tables = len(re.findall(r"<table\b", md_text, flags=re.I))
    display_eq = len(re.findall(r"\$\$.+?\$\$", md_text, flags=re.S))
    inline_eq = len(re.findall(r"(?<!\$)\$[^$\n]+\$(?!\$)", md_text))
    return {
        "chars": len(md_text),
        "lines": len(lines),
        "pipe_table_count": pipe_rows,
        "html_table_count": html_tables,
        "display_formula_count": display_eq,
        "inline_formula_count": inline_eq,
    }


def export_run(
    pdf_map_path: Path,
    batch_output_dir: Path,
    export_dir: Path,
    *,
    benchmark_filter: str | None = None,
    phase_a_only: bool = False,
) -> dict:
    pdf_map = json.loads(pdf_map_path.read_text(encoding="utf-8"))
    items = [
        it for it in pdf_map["items"]
        if benchmark_filter is None or it["benchmark_id"] == benchmark_filter
    ]

    pred_dir = export_dir / "predictions"
    pred_dir.mkdir(parents=True, exist_ok=True)
    failures_path = export_dir / "failures.jsonl"
    telemetry_path = export_dir / "telemetry.jsonl"

    batch_report = load_json_safe(batch_output_dir / "batch_report.json") or {}
    docs_by_id = {d.get("id"): d for d in batch_report.get("documents", []) if isinstance(d, dict)}

    manifest_rows = []
    failure_rows = []
    telemetry_rows = []

    for it in items:
        doc_id = it["doc_id"]
        sample_id = it["sample_id"]
        b_id = it["benchmark_id"]
        out_name = pred_md_name(sample_id, b_id)
        out_path = pred_dir / out_name

        doc_dir = batch_output_dir / doc_id
        completed = load_json_safe(doc_dir / "COMPLETED.json")
        doc_report = docs_by_id.get(doc_id, {})
        outcome = doc_report.get("outcome") or ("SUCCEEDED" if completed else "MISSING_OUTPUT")
        rmd_path = doc_dir / "result.md"

        md_body = ""
        status = "OK"
        fail_reason = None

        if outcome != "SUCCEEDED" or not rmd_path.is_file() or not completed:
            status = "FAILED"
            fail_reason = doc_report.get("error") or f"outcome={outcome}, completed={bool(completed)}, result_md={rmd_path.is_file()}"
            failure_rows.append({
                "doc_id": doc_id,
                "sample_id": sample_id,
                "benchmark_id": b_id,
                "outcome": outcome,
                "reason": fail_reason,
                "attempts": doc_report.get("attempts"),
            })
        else:
            try:
                if phase_a_only:
                    page1 = load_json_safe(doc_dir / "pages" / "page-0001.json") or {}
                    blocks = page1.get("blocks", [])
                    ordered = sorted(
                        [b for b in blocks if b.get("visibility", "visible") != "suppressed"],
                        key=lambda b: (b.get("reading_order_index") if b.get("reading_order_index") is not None else 10**9),
                    )
                    md_body = "\n\n".join((b.get("text_corrected") or b.get("text") or "").strip() for b in ordered if (b.get("text_corrected") or b.get("text") or "").strip())
                else:
                    md_body = _page_markdown(rmd_path.read_bytes())
            except Exception as exc:
                status = "EXPORT_ERROR"
                fail_reason = f"{type(exc).__name__}: {exc}"
                failure_rows.append({
                    "doc_id": doc_id,
                    "sample_id": sample_id,
                    "benchmark_id": b_id,
                    "outcome": outcome,
                    "reason": fail_reason,
                })

        out_path.write_text(md_body, encoding="utf-8", newline="\n")
        md_sha = sha256_file(out_path)

        # Collect rich per-module telemetry (never touches GT!)
        sched = load_json_safe(doc_dir / "gpu_scheduler.json") or {}
        qual = load_json_safe(doc_dir / "quality.json") or {}
        doc_json = load_json_safe(doc_dir / "document.json") or {}
        page1 = load_json_safe(doc_dir / "pages" / "page-0001.json") or {}

        phases = sched.get("phases", {})
        t_sec = phases.get("text", {}).get("seconds")
        s_sec = phases.get("structure", {}).get("seconds")
        e_sec = phases.get("export", {}).get("seconds")
        total_sec = sum(x for x in (t_sec, s_sec, e_sec) if isinstance(x, (int, float))) if any(
            isinstance(x, (int, float)) for x in (t_sec, s_sec, e_sec)
        ) else None

        def _peak_vram(phase_name: str) -> int | None:
            samples = phases.get(phase_name, {}).get("samples", [])
            if not samples:
                return None
            return max(s.get("used_mib", 0) for s in samples)

        blocks = page1.get("blocks", [])
        suppressed_blocks = [b for b in blocks if b.get("visibility") == "suppressed"]
        tables = page1.get("tables", [])
        table_engines = {}
        for t in tables:
            eng = str(t.get("engine") or "unknown")
            table_engines[eng] = table_engines.get(eng, 0) + 1
        regions = page1.get("regions", [])
        fallback_regions = sum(1 for r in regions if r.get("needs_fallback"))
        rotated_regions = sum(1 for r in regions if (r.get("rotation") or 0) != 0)
        formulas = page1.get("formulas", [])
        md_feats = inspect_markdown_features(md_body)

        trow = {
            "doc_id": doc_id,
            "sample_id": sample_id,
            "benchmark_id": b_id,
            "status": status,
            "validation": doc_report.get("validation"),
            "text_sec": t_sec,
            "structure_sec": s_sec,
            "export_sec": e_sec,
            "total_sec": round(total_sec, 3) if total_sec is not None else None,
            "text_resumed": phases.get("text", {}).get("resumed"),
            "structure_resumed": phases.get("structure", {}).get("resumed"),
            "peak_vram_text_mib": _peak_vram("text"),
            "peak_vram_struct_mib": _peak_vram("structure"),
            "mean_ocr_confidence": qual.get("mean_ocr_confidence"),
            "mean_quality_score": qual.get("mean_quality_score"),
            "block_count": len(blocks),
            "suppressed_block_count": len(suppressed_blocks),
            "suppressed_reasons": sorted({b.get("suppression_reason") for b in suppressed_blocks if b.get("suppression_reason")}),
            "region_count": len(regions),
            "fallback_region_count": fallback_regions,
            "rotated_region_count": rotated_regions,
            "table_count": len(tables),
            "table_engines": table_engines,
            "formula_count_json": len(formulas),
            "doc_chunks_count": len(doc_json.get("chunks", [])),
            **md_feats,
        }
        telemetry_rows.append(trow)

        manifest_rows.append({
            "doc_id": doc_id,
            "sample_id": sample_id,
            "benchmark_id": b_id,
            "pred_file": out_name,
            "pred_sha256": md_sha,
            "status": status,
            "result_md_sha256": sha256_file(rmd_path) if rmd_path.is_file() else None,
            "completed_sha256": sha256_file(doc_dir / "COMPLETED.json") if completed else None,
        })

    failures_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in failure_rows), encoding="utf-8")
    telemetry_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in telemetry_rows), encoding="utf-8")

    ok_cnt = sum(1 for r in manifest_rows if r["status"] == "OK")
    manifest = {
        "schema_version": "ocr-extgt-predictions-manifest-v1",
        "system": "OCR_PDF_v8.0_phase_a_only" if phase_a_only else "OCR_PDF_v8.0",
        "pdf_map": str(pdf_map_path),
        "batch_output_dir": str(batch_output_dir),
        "benchmark_filter": benchmark_filter,
        "total_samples": len(manifest_rows),
        "succeeded_samples": ok_cnt,
        "failed_samples": len(manifest_rows) - ok_cnt,
        "coverage": round(ok_cnt / len(manifest_rows), 6) if manifest_rows else 0.0,
        "files": manifest_rows,
    }
    mpath = export_dir / "predictions_manifest.json"
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[export_v8] Exported {ok_cnt}/{len(manifest_rows)} succeeded (coverage={manifest['coverage']:.2%}) -> {export_dir}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-map", type=Path, required=True)
    parser.add_argument("--batch-output", type=Path, required=True)
    parser.add_argument("--export-dir", type=Path, required=True)
    parser.add_argument("--benchmark-filter", default=None)
    parser.add_argument("--phase-a-only", action="store_true")
    args = parser.parse_args()
    export_run(args.pdf_map, args.batch_output, args.export_dir, benchmark_filter=args.benchmark_filter, phase_a_only=args.phase_a_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
