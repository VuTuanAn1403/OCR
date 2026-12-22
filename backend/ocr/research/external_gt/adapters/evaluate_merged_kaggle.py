"""Post-merge CPU evaluator and comparison builder for incoming Kaggle K2 and EXTGT-SHARDS-20261202-001 outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
EXT_ROOT = ROOT / "research" / "external_gt"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.external_gt.adapters.build_excel_report import build_excel
from research.external_gt.adapters.build_markdown_report import build_report
from research.external_gt.adapters.build_weakness_and_audit import build_reproducibility_audit, build_weakness_register
from research.external_gt.adapters.run_official_eval import eval_mdpbench, eval_omnidocbench
from research.external_gt.adapters.weakness_and_stats import paired_comparison

GT_OMNI_100 = ROOT / "scratch" / "external_gt_data" / "datasets" / "omnidocbench_v16" / "OmniDocBench_strat100.json"
GT_OMNI_10 = ROOT / "scratch" / "external_gt_data" / "datasets" / "omnidocbench_v16" / "OmniDocBench_ablation10.json"
GT_MDP_20 = ROOT / "scratch" / "external_gt_data" / "datasets" / "mdpbench_vi" / "MDPBench_vi_ablation20.json"

ABL_GROUPS = {
    "ABL00_FULL": ("ABL00_FULL_T4", "abl00_full_t4"),
    "ABL03_NO_RETRY": ("ABL03_NO_RETRY_T4", "abl03_no_retry_t4"),
    "ABL04_TABLE_ACCURATE": ("ABL04_TABLE_ACCURATE_T4", "abl04_table_accurate_t4"),
    "ABL05_VGG_SEQ2SEQ": ("ABL05_VGG_SEQ2SEQ_T4", "abl05_vgg_seq2seq_t4"),
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def stage_full_run(src_run_dir: Path, dst_run_dir: Path) -> None:
    if dst_run_dir.exists():
        shutil.rmtree(dst_run_dir)
    dst_run_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src_run_dir / "predictions", dst_run_dir / "predictions")
    for fname in ("predictions_manifest.json", "telemetry.jsonl", "failures.jsonl"):
        p = src_run_dir / fname
        if p.is_file():
            shutil.copy2(p, dst_run_dir / fname)


def stage_sliced_run(src_run_dir: Path, dst_run_dir: Path, sample_ids: set[str], expected_n: int, benchmark_id: str) -> None:
    if dst_run_dir.exists():
        shutil.rmtree(dst_run_dir)
    (dst_run_dir / "predictions").mkdir(parents=True, exist_ok=True)
    pm_src = load_json(src_run_dir / "predictions_manifest.json")
    files = [f for f in pm_src["files"] if f["sample_id"] in sample_ids]
    if len(files) != expected_n:
        raise ValueError(f"{dst_run_dir.name}: expected {expected_n} samples, got {len(files)}")
    for f in files:
        shutil.copy2(src_run_dir / "predictions" / f["pred_file"], dst_run_dir / "predictions" / f["pred_file"])
    ok_cnt = sum(1 for f in files if f.get("status") == "OK")
    pm_dst = dict(pm_src)
    pm_dst.update({
        "sliced_from": str(src_run_dir),
        "benchmark_filter": benchmark_id,
        "total_samples": len(files),
        "succeeded_samples": ok_cnt,
        "failed_samples": len(files) - ok_cnt,
        "coverage": round(ok_cnt / len(files), 6),
        "files": files,
    })
    (dst_run_dir / "predictions_manifest.json").write_text(json.dumps(pm_dst, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _omni_paired(base_samples: list[dict], other_samples: list[dict]) -> dict[str, Any]:
    metrics = [("text_edit", False), ("table_teds_pct", True), ("reading_order_edit", False), ("formula_edit", False)]
    base_en = [s for s in base_samples if s.get("language") == "english"]
    other_en = [s for s in other_samples if s.get("language") == "english"]
    return {
        "all_100": {m: paired_comparison(base_samples, other_samples, m, higher_is_better=hib, cluster_key="sample_id") for m, hib in metrics},
        "english_70": {m: paired_comparison(base_en, other_en, m, higher_is_better=hib, cluster_key="sample_id") for m, hib in metrics},
    }


def _mdp_paired(base_samples: list[dict], other_samples: list[dict]) -> dict[str, Any]:
    metrics = [
        ("score_official_text_table_pct", True),
        ("score_exact_noformula_pct", True),
        ("s_text_pct", True),
        ("table_teds_pct", True),
        ("reading_order_edit", False),
        ("cer", False),
        ("wer", False),
        ("dser_strict", False),
    ]
    return {m: paired_comparison(base_samples, other_samples, m, higher_is_better=hib) for m, hib in metrics}


def build_ext01_comparison() -> dict[str, Any] | None:
    b98_p = EXT_ROOT / "runs" / "ext01_v8_k1_baseline98" / "evaluation_summary.json"
    r100_p = EXT_ROOT / "runs" / "ext01_v8_k1_recovery100" / "evaluation_summary.json"
    k2_p = EXT_ROOT / "runs" / "ext01_ppstructurev3" / "evaluation_summary.json"
    doc_p = EXT_ROOT / "runs" / "ext01_docling_default" / "evaluation_summary.json"
    if not (b98_p.is_file() and r100_p.is_file()):
        return None
    challengers = {}
    if k2_p.is_file():
        challengers["PP_StructureV3_K2"] = load_json(k2_p)
    if doc_p.is_file():
        doc_dir = EXT_ROOT / "runs" / "ext01_docling_default"
        ri_p = doc_dir / "run_identity.json"
        is_local_rtx = ri_p.is_file() and (load_json(ri_p) or {}).get("hardware", {}).get("execution_host") == "local_windows_rtx2050"
        doc_key = "Docling_Default_Local_RTX2050" if is_local_rtx else "Docling_Default_K4Shards"
        challengers[doc_key] = load_json(doc_p)
    if not challengers:
        return None

    b98 = load_json(b98_p)
    r100 = load_json(r100_p)
    systems = {"K1_Baseline98": b98, "K1_Recovery100": r100, **challengers}
    payload = {
        "schema_version": "ocr-extgt-ext01-comparison-v1",
        "benchmark_id": "EXT-01",
        "systems": {k: {sk: sv for sk, sv in v.items() if sk != "per_sample"} for k, v in systems.items()},
        "paired_vs_k1_baseline98": {
            f"K1_Baseline98_vs_{cname}": _omni_paired(b98["per_sample"], ceval["per_sample"])
            for cname, ceval in challengers.items()
        },
        "paired_vs_k1_recovery100": {
            f"K1_Recovery100_vs_{cname}": _omni_paired(r100["per_sample"], ceval["per_sample"])
            for cname, ceval in challengers.items()
        },
    }
    out_p = EXT_ROOT / "results" / "ext01_comparison.json"
    out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[evaluate_merged_kaggle] Wrote {out_p}")
    return payload


def build_rq3_summary() -> dict[str, Any] | None:
    part = load_json(EXT_ROOT / "results" / "abl_local_partial_summary.json")
    t4_mdp: dict[str, dict] = {}
    t4_omni: dict[str, dict] = {}
    for _, (sys_key, dir_prefix) in ABL_GROUPS.items():
        mp = EXT_ROOT / "runs" / f"{dir_prefix}_mdp20" / "evaluation_summary.json"
        op = EXT_ROOT / "runs" / f"{dir_prefix}_omni10" / "evaluation_summary.json"
        if mp.is_file():
            t4_mdp[sys_key] = load_json(mp)
        if op.is_file():
            t4_omni[sys_key] = load_json(op)

    doc_omni10_p = EXT_ROOT / "runs" / "abl01_docling_default_omni10" / "evaluation_summary.json"
    if "ABL00_FULL_T4" not in t4_mdp or "ABL00_FULL_T4" not in t4_omni or len(t4_mdp) < 2 or len(t4_omni) < 2:
        return None

    mdp_all = {k: {sk: sv for sk, sv in v.items() if sk != "per_sample"} for k, v in t4_mdp.items()}
    mdp_all.update(part["mdpbench_vi_20p"]["systems"])
    omni_all = {k: {sk: sv for sk, sv in v.items() if sk != "per_sample"} for k, v in t4_omni.items()}
    if doc_omni10_p.is_file():
        d_o = load_json(doc_omni10_p)
        pm10_p = EXT_ROOT / "runs" / "abl01_docling_default_omni10" / "predictions_manifest.json"
        is_local10 = pm10_p.is_file() and (load_json(pm10_p) or {}).get("execution_host") == "local_windows_rtx2050"
        d10_key = "ABL01_docling_default_rtx2050" if is_local10 else "ABL01_docling_default_t4"
        omni_all[d10_key] = {sk: sv for sk, sv in d_o.items() if sk != "per_sample"}
        if not is_local10:
            t4_omni[d10_key] = d_o
    omni_all.update(part["omnidocbench_en_10p"]["systems"])

    expected_t4 = ("ABL00_FULL_T4", "ABL03_NO_RETRY_T4", "ABL04_TABLE_ACCURATE_T4", "ABL05_VGG_SEQ2SEQ_T4")
    missing_t4 = [k for k in expected_t4 if k not in t4_mdp or k not in t4_omni]
    base_m = t4_mdp["ABL00_FULL_T4"]["per_sample"]
    base_o = t4_omni["ABL00_FULL_T4"]["per_sample"]
    payload = {
        "schema_version": "ocr-extgt-ablation-rq3-v1",
        "complete": len(missing_t4) == 0,
        "missing_t4_variants": missing_t4,
        "manifest": "research/external_gt/manifests/ablation_paired_30p.json",
        "mdpbench_vi_20p": {
            "systems": mdp_all,
            "paired_same_hw_t4": {
                f"ABL00_vs_{k}": _mdp_paired(base_m, t4_mdp[k]["per_sample"])
                for k in ("ABL03_NO_RETRY_T4", "ABL04_TABLE_ACCURATE_T4", "ABL05_VGG_SEQ2SEQ_T4")
                if k in t4_mdp
            },
            "paired_local_deltas": part["mdpbench_vi_20p"]["paired_deltas"],
        },
        "omnidocbench_en_10p": {
            "systems": omni_all,
            "paired_same_hw_t4": {
                f"ABL00_vs_{k}": {m: paired_comparison(base_o, v["per_sample"], m, higher_is_better=hib, cluster_key="sample_id") for m, hib in [("text_edit", False), ("table_teds_pct", True), ("reading_order_edit", False), ("formula_edit", False)]}
                for k, v in t4_omni.items()
                if k != "ABL00_FULL_T4"
            },
            "paired_k1_deltas": part["omnidocbench_en_10p"]["paired_deltas"],
        },
    }
    out_p = EXT_ROOT / "results" / "ablation_rq3_summary.json"
    out_p.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[evaluate_merged_kaggle] Wrote {out_p}")
    return payload


def run_pipeline(k2_import_dir: Path | None, shards_merged_dir: Path | None, copy_to_baibao: bool) -> int:
    m30 = load_json(EXT_ROOT / "manifests" / "ablation_paired_30p.json")
    s02 = {x["sample_id"] for x in m30["mdpbench_vi_samples"]}
    s01 = {x["sample_id"] for x in m30["omnidocbench_en_samples"]}

    if k2_import_dir:
        k2_run = k2_import_dir / "tasks" / "EXT01_PPSTRUCT_CPU_100" / "run"
        if not (k2_run / "predictions_manifest.json").is_file():
            raise FileNotFoundError(f"Missing K2 run manifest at {k2_run}")
        dst_k2 = EXT_ROOT / "runs" / "ext01_ppstructurev3"
        stage_full_run(k2_run, dst_k2)
        eval_omnidocbench(GT_OMNI_100, dst_k2, "ext01_ppstructurev3")

    if shards_merged_dir:
        doc_src = shards_merged_dir / "EXT01_DOCLING_DEFAULT_100"
        if doc_src.is_dir():
            dst_doc = EXT_ROOT / "runs" / "ext01_docling_default"
            stage_full_run(doc_src, dst_doc)
            eval_omnidocbench(GT_OMNI_100, dst_doc, "ext01_docling_default")
            dst_doc10 = EXT_ROOT / "runs" / "abl01_docling_default_omni10"
            stage_sliced_run(doc_src, dst_doc10, s01, 10, "EXT-01")
            eval_omnidocbench(GT_OMNI_10, dst_doc10, "abl01_docling_default_omni10")

        for grp_name, (_, dir_prefix) in ABL_GROUPS.items():
            gdir = shards_merged_dir / grp_name
            if not gdir.is_dir():
                continue
            dst_m20 = EXT_ROOT / "runs" / f"{dir_prefix}_mdp20"
            stage_sliced_run(gdir, dst_m20, s02, 20, "EXT-02")
            eval_mdpbench(GT_MDP_20, dst_m20, dst_m20.name)

            dst_o10 = EXT_ROOT / "runs" / f"{dir_prefix}_omni10"
            stage_sliced_run(gdir, dst_o10, s01, 10, "EXT-01")
            eval_omnidocbench(GT_OMNI_10, dst_o10, dst_o10.name)

    build_ext01_comparison()
    build_rq3_summary()
    build_weakness_register()
    build_reproducibility_audit()
    build_excel()
    build_report(copy_to_baibao=copy_to_baibao)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--k2-import-dir", type=Path, default=None)
    parser.add_argument("--shards-merged-dir", type=Path, default=None)
    parser.add_argument("--copy-to-baibao", action="store_true")
    args = parser.parse_args()
    return run_pipeline(args.k2_import_dir, args.shards_merged_dir, args.copy_to_baibao)


if __name__ == "__main__":
    raise SystemExit(main())
