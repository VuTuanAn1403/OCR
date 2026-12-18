"""Inspect worst-performing pages, module telemetry, and weakness patterns from an evaluated run."""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path


def inspect_run(run_dir: Path, top_k: int = 15) -> dict:
    summary = json.loads((run_dir / "evaluation_summary.json").read_text(encoding="utf-8"))
    samples = summary.get("per_sample", [])
    telemetry = {}
    tp = run_dir / "telemetry.jsonl"
    if tp.is_file():
        for ln in tp.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                telemetry[r["sample_id"]] = r

    # Aggregate telemetry diagnostics
    table_engines = collections.Counter()
    suppressed_reasons = collections.Counter()
    total_suppressed_pages = 0
    total_fallback_pages = 0
    total_rotated_pages = 0
    latencies = []
    vram_text = []
    vram_struct = []

    for r in telemetry.values():
        if r.get("latency_sec") or r.get("total_sec") or r.get("seconds"):
            latencies.append(r.get("total_sec") or r.get("seconds"))
        if r.get("peak_vram_text_mib") is not None:
            vram_text.append(r["peak_vram_text_mib"])
        if r.get("peak_vram_struct_mib") is not None:
            vram_struct.append(r["peak_vram_struct_mib"])
        if (r.get("suppressed_block_count") or 0) > 0:
            total_suppressed_pages += 1
        for sr in r.get("suppressed_reasons") or []:
            suppressed_reasons[sr] += 1
        if (r.get("fallback_region_count") or 0) > 0:
            total_fallback_pages += 1
        if (r.get("rotated_region_count") or 0) > 0:
            total_rotated_pages += 1
        for eng, cnt in (r.get("table_engines") or {}).items():
            table_engines[eng] += cnt

    # Sort worst by text_edit descending (or composite ascending)
    by_text_err = sorted(
        [s for s in samples if s.get("text_edit") is not None],
        key=lambda s: float(s["text_edit"]),
        reverse=True,
    )
    by_table_err = sorted(
        [s for s in samples if s.get("table_teds_pct") is not None],
        key=lambda s: float(s["table_teds_pct"]),
    )
    by_ro_err = sorted(
        [s for s in samples if s.get("reading_order_edit") is not None],
        key=lambda s: float(s["reading_order_edit"]),
        reverse=True,
    )
    by_form_err = sorted(
        [s for s in samples if s.get("formula_edit") is not None],
        key=lambda s: float(s["formula_edit"]),
        reverse=True,
    )

    diag = {
        "run_dir": str(run_dir),
        "system": summary.get("system"),
        "benchmark_id": summary.get("benchmark_id"),
        "sample_count": len(samples),
        "table_engines": dict(table_engines),
        "pages_with_suppressed_blocks": total_suppressed_pages,
        "suppression_reasons": dict(suppressed_reasons),
        "pages_with_fallback_regions": total_fallback_pages,
        "pages_with_rotated_regions": total_rotated_pages,
        "mean_latency_sec": round(sum(latencies) / len(latencies), 2) if latencies else None,
        "max_vram_text_mib": max(vram_text) if vram_text else None,
        "max_vram_struct_mib": max(vram_struct) if vram_struct else None,
        "worst_text": by_text_err[:top_k],
        "worst_table": by_table_err[:top_k],
        "worst_reading_order": by_ro_err[:top_k],
        "worst_formula": by_form_err[:top_k],
    }
    out_p = run_dir / "diagnostics_summary.json"
    out_p.write_text(json.dumps(diag, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[inspect_errors] {run_dir.name}: engines={dict(table_engines)} suppressed_pages={total_suppressed_pages} fallback_pages={total_fallback_pages} rotated_pages={total_rotated_pages}")
    print("  Top 5 worst text_edit:", [(x["sample_id"], x["text_edit"], x.get("cer")) for x in by_text_err[:5]])
    print("  Top 5 worst table_teds:", [(x["sample_id"], x["table_teds_pct"], x.get("table_engines")) for x in by_table_err[:5]])
    return diag


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--top-k", type=int, default=15)
    args = parser.parse_args()
    inspect_run(args.run_dir, args.top_k)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
