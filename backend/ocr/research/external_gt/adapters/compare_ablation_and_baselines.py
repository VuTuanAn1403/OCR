"""Aggregate evaluated runs into paired comparisons, clustered bootstrap CIs, and ablation deltas."""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.external_gt.adapters.weakness_and_stats import paired_comparison


def load_eval(run_dir: Path) -> dict:
    return json.loads((run_dir / "evaluation_summary.json").read_text(encoding="utf-8"))


def compare_mdpbench_systems(run_dirs: dict[str, Path], out_json: Path) -> dict:
    evals = {name: load_eval(p) for name, p in run_dirs.items()}
    base_name = "OCR_PDF_v8.0"
    base_samples = evals[base_name]["per_sample"]

    paired = {}
    for name, ev in evals.items():
        if name == base_name:
            continue
        other_samples = ev["per_sample"]
        paired[f"{base_name}_vs_{name}"] = {
            "official_text_table_score_pct": paired_comparison(base_samples, other_samples, "score_official_text_table_pct", higher_is_better=True),
            "exact_noformula_score_pct": paired_comparison(base_samples, other_samples, "score_exact_noformula_pct", higher_is_better=True),
            "text_score_pct": paired_comparison(base_samples, other_samples, "s_text_pct", higher_is_better=True),
            "table_teds_pct": paired_comparison(base_samples, other_samples, "table_teds_pct", higher_is_better=True),
            "reading_order_edit": paired_comparison(base_samples, other_samples, "reading_order_edit", higher_is_better=False),
            "cer": paired_comparison(base_samples, other_samples, "cer", higher_is_better=False),
            "wer": paired_comparison(base_samples, other_samples, "wer", higher_is_better=False),
            "dser_strict": paired_comparison(base_samples, other_samples, "dser_strict", higher_is_better=False),
        }

    # Degradation factor breakdown for OCR PDF v8.0
    deg_groups = collections.defaultdict(list)
    for s in base_samples:
        if s["modality"] == "digital":
            deg_groups["digital_clean"].append(s)
        else:
            for d in s.get("degradations") or ["other_photo"]:
                deg_groups[d].append(s)

    deg_summary = {}
    for deg, rows in sorted(deg_groups.items()):
        vals_tt = [r["score_official_text_table_pct"] for r in rows if r["score_official_text_table_pct"] is not None]
        vals_tx = [r["s_text_pct"] for r in rows if r["s_text_pct"] is not None]
        vals_cer = [r["cer"] for r in rows if r["cer"] is not None]
        deg_summary[deg] = {
            "pages": len(rows),
            "mean_official_tt_pct": round(sum(vals_tt) / len(vals_tt), 2) if vals_tt else None,
            "mean_text_pct": round(sum(vals_tx) / len(vals_tx), 2) if vals_tx else None,
            "mean_cer": round(sum(vals_cer) / len(vals_cer), 4) if vals_cer else None,
        }

    payload = {
        "schema_version": "ocr-extgt-mdpbench-comparison-v1",
        "benchmark_id": "EXT-02",
        "systems": {
            name: {
                "overall": ev["overall"],
                "by_modality": ev["by_modality"],
                "by_doc_type": ev["by_doc_type"],
            }
            for name, ev in evals.items()
        },
        "paired_vs_v8": paired,
        "v8_by_degradation_tag": deg_summary,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def compare_omnidocbench_systems(run_dirs: dict[str, Path], out_json: Path) -> dict:
    evals = {name: load_eval(p) for name, p in run_dirs.items()}
    base_name = "OCR_PDF_v8.0"
    base_samples = evals[base_name]["per_sample"]
    base_en = [s for s in base_samples if s.get("language") == "english"]

    paired = {}
    paired_en = {}
    for name, ev in evals.items():
        if name == base_name:
            continue
        other = ev["per_sample"]
        other_en = [s for s in other if s.get("language") == "english"]
        paired[f"{base_name}_vs_{name}"] = {
            "text_edit": paired_comparison(base_samples, other, "text_edit", higher_is_better=False, cluster_key="sample_id"),
            "table_teds_pct": paired_comparison(base_samples, other, "table_teds_pct", higher_is_better=True, cluster_key="sample_id"),
            "reading_order_edit": paired_comparison(base_samples, other, "reading_order_edit", higher_is_better=False, cluster_key="sample_id"),
            "formula_edit": paired_comparison(base_samples, other, "formula_edit", higher_is_better=False, cluster_key="sample_id"),
        }
        paired_en[f"{base_name}_vs_{name}_EN"] = {
            "text_edit": paired_comparison(base_en, other_en, "text_edit", higher_is_better=False, cluster_key="sample_id"),
            "table_teds_pct": paired_comparison(base_en, other_en, "table_teds_pct", higher_is_better=True, cluster_key="sample_id"),
            "reading_order_edit": paired_comparison(base_en, other_en, "reading_order_edit", higher_is_better=False, cluster_key="sample_id"),
            "formula_edit": paired_comparison(base_en, other_en, "formula_edit", higher_is_better=False, cluster_key="sample_id"),
        }

    payload = {
        "schema_version": "ocr-extgt-omnidocbench-comparison-v1",
        "benchmark_id": "EXT-01",
        "systems": {
            name: {
                "overall": ev["overall"],
                "by_language": ev["by_language"],
                "by_subset": ev["by_subset"],
                "by_layout": ev["by_layout"],
                "by_data_source": ev["by_data_source"],
            }
            for name, ev in evals.items()
        },
        "paired_vs_v8_all": paired,
        "paired_vs_v8_en": paired_en,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload
