"""Run pinned official OmniDocBench / MDPBench evaluators + Vietnamese diacritic & bootstrap CIs."""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import time

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from benchmark.scientific_evaluation.ocr_metric import (
    compute_cer,
    compute_dser_strict_detailed,
    compute_wer,
)

EVAL_PY = ROOT / ".venv-v8-extgt-eval" / "Scripts" / "python.exe"
OMNI_EVAL_DIR = ROOT / "scratch" / "external_gt_data" / "evaluators" / "OmniDocBench"
MDP_EVAL_DIR = ROOT / "scratch" / "external_gt_data" / "evaluators" / "MultimodalOCR" / "MDPBench"

SEED = 20261201


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_and_stage_predictions(run_dir: Path, run_tag: str) -> tuple[Path, dict]:
    manifest_path = run_dir / "predictions_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pred_dir = run_dir / "predictions"
    for row in manifest["files"]:
        p = pred_dir / row["pred_file"]
        if not p.is_file():
            raise FileNotFoundError(f"Missing prediction file {p}")
        if sha256_file(p) != row["pred_sha256"]:
            raise ValueError(f"Prediction hash mismatch before eval: {p}")

    stage_dir = run_dir / "eval_staging" / run_tag
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True, exist_ok=True)
    for row in manifest["files"]:
        shutil.copy2(pred_dir / row["pred_file"], stage_dir / row["pred_file"])
    return stage_dir, manifest


def strip_markdown_to_plain(md_text: str) -> str:
    # Strip images, HTML tags, markdown markers, math delimiters cleanly for plain CER/WER/DSER check
    txt = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", md_text)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"^\s*#{1,6}\s+", "", txt, flags=re.M)
    txt = re.sub(r"[*_`~|]", " ", txt)
    txt = txt.replace("$$", " ").replace("$", " ")
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def gt_plain_text(gt_row: dict) -> str:
    # Concatenate text blocks and titles in reading order (excluding header/footer/page_number/figure)
    keep = {"text_block", "title"}
    dets = [
        d for d in gt_row.get("layout_dets", [])
        if not d.get("ignore", False) and d.get("category_type") in keep and d.get("text")
    ]
    dets.sort(key=lambda d: (d.get("order") if d.get("order") is not None else 10**9))
    return re.sub(r"\s+", " ", " ".join(str(d["text"]).strip() for d in dets)).strip()


def bootstrap_ci(values: list[float], clusters: list[str] | None = None, *, B: int = 1000, seed: int = SEED) -> dict:
    arr = [(v, c) for v, c in zip(values, clusters or [str(i) for i in range(len(values))]) if v is not None and not np.isnan(v)]
    n = len(arr)
    if n == 0:
        return {"mean": None, "ci_low": None, "ci_high": None, "n": 0, "clusters": 0}
    mean_val = float(np.mean([v for v, _ in arr]))
    by_cl: dict[str, list[float]] = collections.defaultdict(list)
    for v, c in arr:
        by_cl[c].append(v)
    cl_keys = sorted(by_cl.keys())
    if len(cl_keys) == 1:
        return {"mean": mean_val, "ci_low": mean_val, "ci_high": mean_val, "n": n, "clusters": 1}
    rng = random.Random(seed)
    boots = []
    m = len(cl_keys)
    for _ in range(B):
        sampled = [cl_keys[rng.randrange(m)] for _ in range(m)]
        vals = [v for ck in sampled for v in by_cl[ck]]
        boots.append(float(np.mean(vals)))
    boots.sort()
    lo = float(np.percentile(boots, 2.5))
    hi = float(np.percentile(boots, 97.5))
    return {"mean": round(mean_val, 6), "ci_low": round(lo, 6), "ci_high": round(hi, 6), "n": n, "clusters": m}


def mdp_sample_meta(sample_id: str) -> dict:
    stem = Path(sample_id).stem
    parts = stem.split("_")
    doc_type = parts[1] if len(parts) > 1 else "unknown"
    cluster_id = "_".join(parts[:3]) if len(parts) >= 3 else stem
    modality = "digital" if len(parts) == 3 else "photographed"
    degradations = parts[3:] if len(parts) > 3 else []
    return {
        "sample_id": sample_id,
        "img_id": stem,
        "doc_type": doc_type,
        "cluster_id": cluster_id,
        "modality": modality,
        "degradations": degradations,
    }


def eval_mdpbench(gt_json: Path, run_dir: Path, run_tag: str) -> dict:
    stage_dir, pred_manifest = verify_and_stage_predictions(run_dir, run_tag)
    eval_out = run_dir / "eval_out"
    eval_out.mkdir(parents=True, exist_ok=True)

    cfg = {
        "end2end_eval": {
            "metrics": {
                "text_block": {"metric": ["Edit_dist"]},
                "display_formula": {"metric": ["Edit_dist"]},
                "table": {"metric": ["TEDS", "Edit_dist"]},
                "reading_order": {"metric": ["Edit_dist"]},
            },
            "dataset": {
                "dataset_name": "end2end_dataset",
                "ground_truth": {"data_path": str(gt_json.resolve())},
                "prediction": {"data_path": str(stage_dir.resolve())},
                "match_method": "quick_match",
            },
        }
    }
    cfg_path = eval_out / "mdpbench_eval_config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    res_subdir = MDP_EVAL_DIR / "result" / f"{run_tag}_result"
    if res_subdir.exists():
        shutil.rmtree(res_subdir)

    t0 = time.perf_counter()
    p1 = subprocess.run(
        [str(EVAL_PY), "pdf_validation.py", "--config", str(cfg_path.resolve())],
        cwd=str(MDP_EVAL_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    (eval_out / "mdpbench_pdf_validation.stdout.log").write_text(p1.stdout + "\n--- STDERR ---\n" + p1.stderr, encoding="utf-8")
    if p1.returncode != 0:
        raise RuntimeError(f"MDPBench pdf_validation.py failed (rc={p1.returncode}): {p1.stderr[-1500:]}")

    p2 = subprocess.run(
        [str(EVAL_PY), "tools/calculate_scores.py", "--result_folder", str(res_subdir)],
        cwd=str(MDP_EVAL_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    (eval_out / "mdpbench_calculate_scores.stdout.log").write_text(p2.stdout + "\n--- STDERR ---\n" + p2.stderr, encoding="utf-8")
    if p2.returncode != 0:
        raise RuntimeError(f"MDPBench calculate_scores.py failed (rc={p2.returncode}): {p2.stderr[-1500:]}")
    eval_sec = round(time.perf_counter() - t0, 2)

    dest_res = eval_out / f"{run_tag}_result"
    if dest_res.exists():
        shutil.rmtree(dest_res)
    shutil.move(str(res_subdir), str(dest_res))

    # Parse per-page results cleanly
    prefix = dest_res.name
    gt_rows = json.loads(gt_json.read_text(encoding="utf-8"))
    gt_by_id = {Path(r["page_info"]["image_path"]).stem: r for r in gt_rows}

    def _load_opt(name: str, default):
        fp = dest_res / name
        return json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else default

    per_page_text = _load_opt(f"{prefix}_text_block_All_per_page_edit.json", {})
    text_items = _load_opt(f"{prefix}_text_block_result.json", [])
    table_items = _load_opt(f"{prefix}_table_result.json", [])
    formula_items = _load_opt(f"{prefix}_display_formula_result.json", [])
    ro_items = _load_opt(f"{prefix}_reading_order_result.json", [])
    metric_summary = _load_opt(f"{prefix}_metric_result.json", {})

    text_cnt = collections.Counter(x.get("img_id") for x in text_items if x.get("img_id"))
    text_by_id = collections.defaultdict(list)
    for x in text_items:
        if x.get("img_id"):
            text_by_id[x["img_id"]].append(x)
    tables_by_id = collections.defaultdict(list)
    for x in table_items:
        if x.get("img_id"):
            tables_by_id[x["img_id"]].append(x)
    forms_by_id = collections.defaultdict(list)
    for x in formula_items:
        # In MDPBench display_formula_result.json, img_id may be `<id>_<idx>` or `<id>`; page_id holds `<id>`
        pid = x.get("page_id") or re.sub(r"_\d+$", "", str(x.get("img_id", "")))
        if pid:
            forms_by_id[pid].append(x)
    ro_by_id = {x.get("page_id") or x.get("img_id"): x for x in ro_items if x.get("page_id") or x.get("img_id")}

    # Telemetry and failure map
    tel_rows = {}
    tel_p = run_dir / "telemetry.jsonl"
    if tel_p.is_file():
        for ln in tel_p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                tel_rows[r["sample_id"]] = r

    pred_dir = run_dir / "predictions"
    per_sample = []
    for r in gt_rows:
        sid = Path(r["page_info"]["image_path"]).name
        img_id = Path(sid).stem
        meta = mdp_sample_meta(sid)
        n_text = int(text_cnt.get(img_id, 0))
        t_edit = per_page_text.get(img_id)
        s_text = max(0.0, min(1.0, 1.0 - float(t_edit))) if t_edit is not None else None

        tbls = tables_by_id.get(img_id, [])
        n_table = len(tbls)
        def _teds_val(x: dict) -> float:
            m = x.get("metric")
            if isinstance(m, dict) and m.get("TEDS") is not None:
                return float(m["TEDS"])
            return float(x.get("TEDS", 0.0))
        def _teds_s_val(x: dict) -> float | None:
            m = x.get("metric")
            if isinstance(m, dict) and m.get("TEDS_structure_only") is not None:
                return float(m["TEDS_structure_only"])
            return float(x["TEDS_structure_only"]) if "TEDS_structure_only" in x else None
        t_teds = float(np.mean([_teds_val(x) for x in tbls])) if tbls else None
        t_teds_s_vals = [v for v in (_teds_s_val(x) for x in tbls) if v is not None]
        t_teds_struct = float(np.mean(t_teds_s_vals)) if t_teds_s_vals else None
        t_tedit = float(np.mean([float(x.get("edit", 1.0)) for x in tbls])) if tbls else None

        frms = forms_by_id.get(img_id, [])
        n_formula = len(frms)
        n_gt_formula = sum(
            1
            for b in r.get("layout_dets", [])
            if b.get("category_type") in ("equation_isolated", "display_formula") and not b.get("ignore", False)
        )
        f_edit = float(np.mean([float(x.get("edit", 1.0)) for x in frms])) if frms else None
        s_formula_noncdm = max(0.0, min(1.0, 1.0 - f_edit)) if f_edit is not None else None

        ro_rec = ro_by_id.get(img_id)
        ro_edit = float(ro_rec["edit"]) if ro_rec and "edit" in ro_rec else None

        # Composite schemes:
        # 1) Official non-CDM text+table script (s_formula = NaN)
        comps_tt = [x for x in (s_text if n_text > 0 else None, t_teds if n_table > 0 else None) if x is not None]
        score_text_table = float(np.mean(comps_tt)) * 100.0 if comps_tt else None
        # 2) Exact_NoFormula (fixed GT no-formula cohort: 144 pages without non-ignored GT display formulas)
        score_exact_noformula = score_text_table if n_gt_formula == 0 else None
        # 3) NonCDM_Proxy (includes 1 - formula_edit when n_formula > 0)
        comps_proxy = [x for x in (s_text if n_text > 0 else None, t_teds if n_table > 0 else None, s_formula_noncdm if n_formula > 0 else None) if x is not None]
        score_noncdm_proxy = float(np.mean(comps_proxy)) * 100.0 if comps_proxy else None

        # Supplementary Vietnamese CER / WER / DSER_strict on matched GT text blocks
        matched_txt = sorted(
            [x for x in text_by_id.get(img_id, []) if str(x.get("gt", "")).strip()],
            key=lambda x: (min(x["gt_idx"]) if isinstance(x.get("gt_idx"), list) and x["gt_idx"] else 10**9),
        )
        if matched_txt:
            gt_txt = "\n".join(str(x.get("gt", "")).strip() for x in matched_txt)
            pred_txt = "\n".join(str(x.get("pred", "")).strip() for x in matched_txt)
        else:
            gt_txt = gt_plain_text(r)
            pred_md = (pred_dir / f"{img_id}.md").read_text(encoding="utf-8", errors="replace")
            pred_txt = strip_markdown_to_plain(pred_md)
        cer_val = compute_cer(gt_txt, pred_txt, policy="reading_normalized_v1") if gt_txt else None
        wer_val = compute_wer(gt_txt, pred_txt, policy="reading_normalized_v1") if gt_txt else None
        dser_res = compute_dser_strict_detailed(gt_txt, pred_txt, policy="reading_normalized_v1") if gt_txt else {}
        dser_strict = dser_res.get("dser")

        tel = tel_rows.get(sid, {})
        per_sample.append({
            **meta,
            "status": tel.get("status", "OK"),
            "latency_sec": tel.get("total_sec") if tel.get("total_sec") is not None else tel.get("seconds"),
            "n_text": n_text,
            "text_edit": round(float(t_edit), 6) if t_edit is not None else None,
            "s_text_pct": round(s_text * 100.0, 2) if s_text is not None else None,
            "n_table": n_table,
            "table_teds_pct": round(t_teds * 100.0, 2) if t_teds is not None else None,
            "table_teds_struct_pct": round(t_teds_struct * 100.0, 2) if t_teds_struct is not None else None,
            "table_edit": round(t_tedit, 6) if t_tedit is not None else None,
            "n_formula": n_formula,
            "n_gt_formula": n_gt_formula,
            "formula_edit": round(f_edit, 6) if f_edit is not None else None,
            "s_formula_noncdm_pct": round(s_formula_noncdm * 100.0, 2) if s_formula_noncdm is not None else None,
            "reading_order_edit": round(ro_edit, 6) if ro_edit is not None else None,
            "score_exact_noformula_pct": round(score_exact_noformula, 2) if score_exact_noformula is not None else None,
            "score_official_text_table_pct": round(score_text_table, 2) if score_text_table is not None else None,
            "score_noncdm_proxy_pct": round(score_noncdm_proxy, 2) if score_noncdm_proxy is not None else None,
            "cer": round(float(cer_val), 6) if cer_val is not None else None,
            "wer": round(float(wer_val), 6) if wer_val is not None else None,
            "dser_strict": round(float(dser_strict), 6) if dser_strict is not None else None,
            "dser_eligible_chars": dser_res.get("ref_slots"),
            "dser_mismatches": dser_res.get("dser_errors"),
            "fallback_region_count": tel.get("fallback_region_count"),
            "suppressed_block_count": tel.get("suppressed_block_count"),
            "table_engines": tel.get("table_engines"),
        })

    def _agg(sub: list[dict]) -> dict:
        cl = [x["cluster_id"] for x in sub]
        return {
            "pages": len(sub),
            "clusters": len({x["cluster_id"] for x in sub}),
            "succeeded": sum(1 for x in sub if x["status"] == "OK"),
            "coverage": round(sum(1 for x in sub if x["status"] == "OK") / len(sub), 6) if sub else 0.0,
            "exact_noformula_score": bootstrap_ci([x["score_exact_noformula_pct"] for x in sub if x["score_exact_noformula_pct"] is not None], [x["cluster_id"] for x in sub if x["score_exact_noformula_pct"] is not None]),
            "official_text_table_score": bootstrap_ci([x["score_official_text_table_pct"] for x in sub], cl),
            "noncdm_proxy_score": bootstrap_ci([x["score_noncdm_proxy_pct"] for x in sub], cl),
            "text_score_pct": bootstrap_ci([x["s_text_pct"] for x in sub], cl),
            "text_edit": bootstrap_ci([x["text_edit"] for x in sub], cl),
            "table_teds_pct": bootstrap_ci([x["table_teds_pct"] for x in sub if x["table_teds_pct"] is not None], [x["cluster_id"] for x in sub if x["table_teds_pct"] is not None]),
            "table_edit": bootstrap_ci([x["table_edit"] for x in sub if x["table_edit"] is not None], [x["cluster_id"] for x in sub if x["table_edit"] is not None]),
            "reading_order_edit": bootstrap_ci([x["reading_order_edit"] for x in sub if x["reading_order_edit"] is not None], [x["cluster_id"] for x in sub if x["reading_order_edit"] is not None]),
            "formula_edit": bootstrap_ci([x["formula_edit"] for x in sub if x["formula_edit"] is not None], [x["cluster_id"] for x in sub if x["formula_edit"] is not None]),
            "cer": bootstrap_ci([x["cer"] for x in sub if x["cer"] is not None], [x["cluster_id"] for x in sub if x["cer"] is not None]),
            "wer": bootstrap_ci([x["wer"] for x in sub if x["wer"] is not None], [x["cluster_id"] for x in sub if x["wer"] is not None]),
            "dser_strict": bootstrap_ci([x["dser_strict"] for x in sub if x["dser_strict"] is not None], [x["cluster_id"] for x in sub if x["dser_strict"] is not None]),
        }

    summary = {
        "schema_version": "ocr-extgt-mdpbench-eval-v1",
        "benchmark_id": "EXT-02",
        "run_tag": run_tag,
        "system": pred_manifest["system"],
        "evaluator_commit": "5770b5c93855027207b3d6511f11d108853a18c3",
        "cdm_status": "NOT_EVALUATED_WINDOWS_NO_TEXLIVE_IMAGEMAGICK_GS",
        "eval_seconds": eval_sec,
        "overall": _agg(per_sample),
        "by_modality": {
            m: _agg([x for x in per_sample if x["modality"] == m])
            for m in ("digital", "photographed")
            if any(x["modality"] == m for x in per_sample)
        },
        "by_doc_type": {
            dt: _agg([x for x in per_sample if x["doc_type"] == dt])
            for dt in sorted({x["doc_type"] for x in per_sample})
        },
        "official_calculate_scores_stdout": p2.stdout,
        "official_metric_result": metric_summary,
        "per_sample": per_sample,
    }
    (run_dir / "evaluation_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(run_dir / "eval_staging", ignore_errors=True)
    ov = summary["overall"]
    print(f"[eval_mdpbench:{run_tag}] All_TT={ov['official_text_table_score']['mean']:.2f} | ExactNoForm={ov['exact_noformula_score']['mean']} | Text={ov['text_score_pct']['mean']:.2f} | TEDS={ov['table_teds_pct']['mean']} | RO_Edit={ov['reading_order_edit']['mean']} | CER={ov['cer']['mean']}")
    return summary


def eval_omnidocbench(gt_json: Path, run_dir: Path, run_tag: str) -> dict:
    stage_dir, pred_manifest = verify_and_stage_predictions(run_dir, run_tag)
    eval_out = run_dir / "eval_out"
    eval_out.mkdir(parents=True, exist_ok=True)

    cfg = {
        "end2end_eval": {
            "metrics": {
                "text_block": {"metric": ["Edit_dist"]},
                "display_formula": {"metric": ["Edit_dist"]},
                "table": {"metric": ["TEDS", "Edit_dist"], "teds_workers": 1},
                "reading_order": {"metric": ["Edit_dist"]},
            },
            "dataset": {
                "dataset_name": "end2end_dataset",
                "ground_truth": {"data_path": str(gt_json.resolve())},
                "prediction": {"data_path": str(stage_dir.resolve())},
                "match_method": "quick_match",
                "match_workers": 1,
                "quick_match_truncated_timeout_sec": 300,
                "match_timeout_sec": 420,
                "timeout_fallback_max_chunk_span": 10,
                "timeout_fallback_order_penalty": 0.10,
            },
        }
    }
    cfg_path = eval_out / "omnidocbench_eval_config.yaml"
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"

    save_name = f"{run_tag}_quick_match"
    res_dir = OMNI_EVAL_DIR / "result"
    # Clear only files matching save_name
    if res_dir.is_dir():
        for p in res_dir.glob(f"{save_name}*"):
            if p.is_file():
                p.unlink()

    t0 = time.perf_counter()
    p1 = subprocess.run(
        [str(EVAL_PY), "pdf_validation.py", "--config", str(cfg_path.resolve())],
        cwd=str(OMNI_EVAL_DIR),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    (eval_out / "omnidocbench_pdf_validation.stdout.log").write_text(p1.stdout + "\n--- STDERR ---\n" + p1.stderr, encoding="utf-8")
    if p1.returncode != 0:
        raise RuntimeError(f"OmniDocBench pdf_validation.py failed (rc={p1.returncode}): {p1.stderr[-1500:]}")
    eval_sec = round(time.perf_counter() - t0, 2)

    dest_res = eval_out / "official_files"
    dest_res.mkdir(parents=True, exist_ok=True)
    for p in res_dir.glob(f"{save_name}*"):
        if p.is_file():
            shutil.move(str(p), str(dest_res / p.name))

    def _load_opt(suffix: str, default):
        fp = dest_res / f"{save_name}_{suffix}"
        return json.loads(fp.read_text(encoding="utf-8")) if fp.is_file() else default

    metric_result = _load_opt("metric_result.json", {})
    run_summary = _load_opt("run_summary.json", {})
    text_items = _load_opt("text_block_result.json", [])
    table_items = _load_opt("table_result.json", [])
    formula_items = _load_opt("display_formula_result.json", [])
    ro_items = _load_opt("reading_order_result.json", [])

    gt_rows = json.loads(gt_json.read_text(encoding="utf-8"))
    # Index telemetry
    tel_rows = {}
    tel_p = run_dir / "telemetry.jsonl"
    if tel_p.is_file():
        for ln in tel_p.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                tel_rows[r["sample_id"]] = r

    text_by_img = collections.defaultdict(list)
    for x in text_items:
        iname = Path(str(x.get("image_name") or x.get("img_id") or "")).name
        if iname:
            text_by_img[iname].append(x)

    tbl_matched = collections.defaultdict(list)
    for x in table_items:
        iname = Path(str(x.get("image_name") or x.get("img_id") or "")).name
        if iname:
            tbl_matched[iname].append(x)

    frm_matched = collections.defaultdict(list)
    for x in formula_items:
        iname = Path(str(x.get("image_name") or x.get("img_id") or "")).name
        if iname:
            frm_matched[iname].append(x)

    ro_by_img = {}
    for x in ro_items:
        iname = Path(str(x.get("image_name") or x.get("img_id") or "")).name
        if iname:
            ro_by_img[iname] = x

    # Also read official page split directly from metric_result if available
    page_text_official = metric_result.get("text_block", {}).get("page", {}).get("ALL", {})

    def _om_teds(x: dict) -> float:
        m = x.get("metric")
        if isinstance(m, dict) and m.get("TEDS") is not None:
            return float(m["TEDS"])
        return float(x.get("TEDS", 0.0))

    def _om_teds_s(x: dict) -> float | None:
        m = x.get("metric")
        if isinstance(m, dict) and m.get("TEDS_structure_only") is not None:
            return float(m["TEDS_structure_only"])
        return float(x["TEDS_structure_only"]) if "TEDS_structure_only" in x else None

    per_sample = []
    for r in gt_rows:
        img_name = Path(r["page_info"]["image_path"]).name
        stem = img_name[:-4]
        pa = r["page_info"].get("page_attribute", {})
        t_list = text_by_img.get(img_name, [])
        # Calculate weighted text edit distance for the page (same as OmniDocBench per-page Edit_dist)
        if img_name in page_text_official:
            text_edit = float(page_text_official[img_name])
        elif stem in page_text_official:
            text_edit = float(page_text_official[stem])
        elif t_list:
            tot_dist = sum(float(x.get("edit", 1.0)) * max(len(str(x.get("norm_gt", ""))), len(str(x.get("norm_pred", "")))) for x in t_list)
            tot_len = sum(max(len(str(x.get("norm_gt", ""))), len(str(x.get("norm_pred", "")))) for x in t_list)
            text_edit = (tot_dist / tot_len) if tot_len > 0 else float(np.mean([float(x.get("edit", 1.0)) for x in t_list]))
        else:
            text_edit = None

        tbls = tbl_matched.get(img_name, [])
        t_teds = float(np.mean([_om_teds(x) for x in tbls])) if tbls else None
        t_teds_s_vals = [v for v in (_om_teds_s(x) for x in tbls) if v is not None]
        t_teds_struct = float(np.mean(t_teds_s_vals)) if t_teds_s_vals else None
        t_edit = float(np.mean([float(x.get("edit", 1.0)) for x in tbls])) if tbls else None

        frms = frm_matched.get(img_name, [])
        f_edit = float(np.mean([float(x.get("edit", 1.0)) for x in frms])) if frms else None

        ro = ro_by_img.get(img_name)
        ro_edit = float(ro["edit"]) if ro and "edit" in ro else None

        tel = tel_rows.get(img_name, {})
        per_sample.append({
            "sample_id": img_name,
            "stem": stem,
            "language": pa.get("language"),
            "data_source": pa.get("data_source"),
            "layout": pa.get("layout"),
            "subset": pa.get("subset"),
            "status": tel.get("status", "OK"),
            "latency_sec": tel.get("total_sec") if tel.get("total_sec") is not None else tel.get("seconds"),
            "n_text": len(t_list),
            "text_edit": round(text_edit, 6) if text_edit is not None else None,
            "text_score_pct": round((1.0 - text_edit) * 100.0, 2) if text_edit is not None else None,
            "n_table": len(tbls),
            "table_teds_pct": round(t_teds * 100.0, 2) if t_teds is not None else None,
            "table_teds_struct_pct": round(t_teds_struct * 100.0, 2) if t_teds_struct is not None else None,
            "table_edit": round(t_edit, 6) if t_edit is not None else None,
            "n_formula": len(frms),
            "formula_edit": round(f_edit, 6) if f_edit is not None else None,
            "reading_order_edit": round(ro_edit, 6) if ro_edit is not None else None,
            "fallback_region_count": tel.get("fallback_region_count"),
            "suppressed_block_count": tel.get("suppressed_block_count"),
            "table_engines": tel.get("table_engines"),
        })

    def _agg(sub: list[dict]) -> dict:
        ids = [x["sample_id"] for x in sub]
        return {
            "pages": len(sub),
            "succeeded": sum(1 for x in sub if x["status"] == "OK"),
            "coverage": round(sum(1 for x in sub if x["status"] == "OK") / len(sub), 6) if sub else 0.0,
            "text_edit": bootstrap_ci([x["text_edit"] for x in sub if x["text_edit"] is not None], [x["sample_id"] for x in sub if x["text_edit"] is not None]),
            "text_score_pct": bootstrap_ci([x["text_score_pct"] for x in sub if x["text_score_pct"] is not None], [x["sample_id"] for x in sub if x["text_score_pct"] is not None]),
            "table_teds_pct": bootstrap_ci([x["table_teds_pct"] for x in sub if x["table_teds_pct"] is not None], [x["sample_id"] for x in sub if x["table_teds_pct"] is not None]),
            "table_edit": bootstrap_ci([x["table_edit"] for x in sub if x["table_edit"] is not None], [x["sample_id"] for x in sub if x["table_edit"] is not None]),
            "reading_order_edit": bootstrap_ci([x["reading_order_edit"] for x in sub if x["reading_order_edit"] is not None], [x["sample_id"] for x in sub if x["reading_order_edit"] is not None]),
            "formula_edit": bootstrap_ci([x["formula_edit"] for x in sub if x["formula_edit"] is not None], [x["sample_id"] for x in sub if x["formula_edit"] is not None]),
        }

    official_aggregates = {
        "text_block_all_page_avg_edit": metric_result.get("text_block", {}).get("all", {}).get("Edit_dist", {}).get("ALL_page_avg"),
        "table_teds_all": metric_result.get("table", {}).get("all", {}).get("TEDS", {}).get("all"),
        "table_teds_struct_all": metric_result.get("table", {}).get("all", {}).get("TEDS_structure_only", {}).get("all"),
        "table_all_page_avg_edit": metric_result.get("table", {}).get("all", {}).get("Edit_dist", {}).get("ALL_page_avg"),
        "display_formula_all_page_avg_edit": metric_result.get("display_formula", {}).get("all", {}).get("Edit_dist", {}).get("ALL_page_avg"),
        "reading_order_all_page_avg_edit": metric_result.get("reading_order", {}).get("all", {}).get("Edit_dist", {}).get("ALL_page_avg"),
    }

    summary = {
        "schema_version": "ocr-extgt-omnidocbench-eval-v1",
        "benchmark_id": "EXT-01",
        "run_tag": run_tag,
        "system": pred_manifest["system"],
        "evaluator_commit": "ea2d138c7d2e185feb71ef8014e97d7206820b34",
        "cdm_status": "NOT_EVALUATED_WINDOWS_NO_TEXLIVE_IMAGEMAGICK_GS",
        "eval_seconds": eval_sec,
        "official_aggregates": official_aggregates,
        "overall": _agg(per_sample),
        "by_language": {
            lang: _agg([x for x in per_sample if x["language"] == lang])
            for lang in sorted({x["language"] for x in per_sample if x["language"]})
        },
        "by_subset": {
            subn: _agg([x for x in per_sample if x["subset"] == subn])
            for subn in sorted({x["subset"] for x in per_sample if x["subset"]})
        },
        "by_layout": {
            lay: _agg([x for x in per_sample if x["layout"] == lay])
            for lay in sorted({x["layout"] for x in per_sample if x["layout"]})
        },
        "by_data_source": {
            src: _agg([x for x in per_sample if x["data_source"] == src])
            for src in sorted({x["data_source"] for x in per_sample if x["data_source"]})
        },
        "official_metric_result": metric_result,
        "official_run_summary": run_summary,
        "per_sample": per_sample,
    }
    (run_dir / "evaluation_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    shutil.rmtree(run_dir / "eval_staging", ignore_errors=True)
    ov = summary["overall"]
    en = summary["by_language"].get("english", {})
    print(f"[eval_omnidoc:{run_tag}] All_TextEdit={ov['text_edit']['mean']} | EN_TextEdit={en.get('text_edit',{}).get('mean')} | TEDS={ov['table_teds_pct']['mean']} | RO_Edit={ov['reading_order_edit']['mean']} | FormEdit={ov['formula_edit']['mean']}")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--benchmark", choices=("EXT-01", "EXT-02"), required=True)
    parser.add_argument("--gt-json", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--run-tag", required=True)
    args = parser.parse_args()

    if args.benchmark == "EXT-02":
        eval_mdpbench(args.gt_json, args.run_dir, args.run_tag)
    else:
        eval_omnidocbench(args.gt_json, args.run_dir, args.run_tag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
