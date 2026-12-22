"""P1 EXT-03: PubTables-1M Table Structure Recognition (Oracle Table Crop track: TableFormer fast vs accurate)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = ROOT / "research" / "external_gt" / "manifests" / "ext03_pubtables1m_tsr_test200.json"
GT_PATH = ROOT / "scratch" / "external_gt_data" / "datasets" / "pubtables_1m" / "pubtables1m_tsr_test200_gt.json"
DOCLING_MODELS_SNAPSHOT = ROOT / "models" / "docling" / "huggingface" / "hub" / "models--docling-project--docling-models" / "snapshots" / "fc0f2d45e2218ea24bce5045f58a389aed16dc23"


def predict_tableformer(table_mode: str, out_json: Path) -> None:
    import cv2
    import torch
    from docling_ibm_models.tableformer.data_management.tf_predictor import TFPredictor

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for TableFormer evaluation")

    tf_dir = DOCLING_MODELS_SNAPSHOT / "model_artifacts" / "tableformer" / table_mode
    cfg = json.loads((tf_dir / "tm_config.json").read_text(encoding="utf-8"))
    cfg["model"]["save_dir"] = str(tf_dir)
    # Use cuda:0 explicitly
    predictor = TFPredictor(cfg, device="cuda:0", num_threads=2)

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    preds = []
    latencies = []
    failures = []
    torch.cuda.reset_peak_memory_stats()

    for idx, s in enumerate(manifest["samples"], start=1):
        img = cv2.imread(str(ROOT / s["local_image_rel"]), cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        iocr_page = {"width": float(w), "height": float(h), "image": img, "tokens": []}
        t0 = time.perf_counter()
        status = "OK"
        err = None
        cells_out = []
        num_rows = 0
        num_cols = 0
        html_seq = []
        try:
            res = predictor.multi_table_predict(
                iocr_page,
                [[0.0, 0.0, float(w), float(h)]],
                do_matching=False,
                sort_row_col_indexes=True,
            )[0]
            torch.cuda.synchronize()
            det = res["predict_details"]
            num_rows = int(det.get("num_rows", 0))
            num_cols = int(det.get("num_cols", 0))
            html_seq = det.get("prediction", {}).get("html_seq", [])
            for c in res["tf_responses"]:
                bb = c["bbox"]
                cells_out.append({
                    "start_row": int(c["start_row_offset_idx"]),
                    "end_row": int(c["end_row_offset_idx"]),
                    "start_col": int(c["start_col_offset_idx"]),
                    "end_col": int(c["end_col_offset_idx"]),
                    "row_span": int(c["row_span"]),
                    "col_span": int(c["col_span"]),
                    "bbox": [float(bb["l"]), float(bb["t"]), float(bb["r"]), float(bb["b"])],
                    "column_header": bool(c.get("column_header", False)),
                    "row_header": bool(c.get("row_header", False)),
                })
        except Exception as exc:
            status = "FAILED"
            err = f"{type(exc).__name__}: {exc}"
            failures.append({"sample_id": s["sample_id"], "reason": err})
        dt = time.perf_counter() - t0
        latencies.append(dt)
        preds.append({
            "sample_id": s["sample_id"],
            "complexity": s["complexity"],
            "status": status,
            "error": err,
            "latency_sec": round(dt, 4),
            "num_rows": num_rows,
            "num_cols": num_cols,
            "cells": cells_out,
            "html_seq": html_seq,
        })
        if idx % 50 == 0 or idx == len(manifest["samples"]):
            print(f"[TableFormer:{table_mode}] {idx}/{len(manifest['samples'])} mean={np.mean(latencies)*1000:.1f}ms/tbl", flush=True)

    peak_mib = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
    payload = {
        "model": f"TableFormer_{table_mode}",
        "track": "oracle_table_crop_not_end2end",
        "device": "cuda:0",
        "peak_cuda_alloc_mib": peak_mib,
        "sample_count": len(preds),
        "failures": failures,
        "mean_latency_ms": round(float(np.mean(latencies) * 1000), 2),
        "median_latency_ms": round(float(np.median(latencies) * 1000), 2),
        "predictions": preds,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload), encoding="utf-8")
    print(f"[TableFormer:{table_mode}] Saved {len(preds)} predictions (peak={peak_mib}MiB, fails={len(failures)}) -> {out_json}")


# --- PubTables-1M GT grid construction & GriTS + TEDS-Struct evaluation ---

def _iou(b1: list[float], b2: list[float]) -> float:
    x1 = max(b1[0], b2[0])
    y1 = max(b1[1], b2[1])
    x2 = min(b1[2], b2[2])
    y2 = min(b1[3], b2[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    a1 = max(0.0, b1[2] - b1[0]) * max(0.0, b1[3] - b1[1])
    a2 = max(0.0, b2[2] - b2[0]) * max(0.0, b2[3] - b2[1])
    den = a1 + a2 - inter
    return inter / den if den > 0 else 0.0


def gt_xml_to_cells(gt_rec: dict) -> tuple[int, int, list[dict]]:
    objs = gt_rec["objects"]
    rows = sorted([o["bbox"] for o in objs if o["name"] == "table row"], key=lambda b: (b[1] + b[3]) / 2)
    cols = sorted([o["bbox"] for o in objs if o["name"] == "table column"], key=lambda b: (b[0] + b[2]) / 2)
    spans = [o["bbox"] for o in objs if o["name"] == "table spanning cell"]
    col_headers = [o["bbox"] for o in objs if o["name"] == "table column header"]
    R, C = len(rows), len(cols)
    if R == 0 or C == 0:
        return 0, 0, []

    # Map spanning cells to grid rectangles
    occupied = [[False] * C for _ in range(R)]
    cells = []
    for sb in spans:
        r_idx = []
        c_idx = []
        for ri, rb in enumerate(rows):
            ov_y = max(0.0, min(sb[3], rb[3]) - max(sb[1], rb[1]))
            if (rb[3] - rb[1]) > 0 and ov_y / (rb[3] - rb[1]) >= 0.5:
                r_idx.append(ri)
        for ci, cb in enumerate(cols):
            ov_x = max(0.0, min(sb[2], cb[2]) - max(sb[0], cb[0]))
            if (cb[2] - cb[0]) > 0 and ov_x / (cb[2] - cb[0]) >= 0.5:
                c_idx.append(ci)
        if r_idx and c_idx:
            r0, r1 = min(r_idx), max(r_idx) + 1
            c0, c1 = min(c_idx), max(c_idx) + 1
            for ri in range(r0, r1):
                for ci in range(c0, c1):
                    occupied[ri][ci] = True
            is_ch = any(
                (max(0.0, min(sb[3], hb[3]) - max(sb[1], hb[1])) / max(1e-6, sb[3] - sb[1])) >= 0.5
                for hb in col_headers
            )
            cells.append({
                "start_row": r0, "end_row": r1,
                "start_col": c0, "end_col": c1,
                "row_span": r1 - r0, "col_span": c1 - c0,
                "bbox": sb,
                "column_header": is_ch,
            })

    for ri, rb in enumerate(rows):
        is_ch = any(
            (max(0.0, min(rb[3], hb[3]) - max(rb[1], hb[1])) / max(1e-6, rb[3] - rb[1])) >= 0.5
            for hb in col_headers
        )
        for ci, cb in enumerate(cols):
            if occupied[ri][ci]:
                continue
            bbox = [cb[0], rb[1], cb[2], rb[3]]
            cells.append({
                "start_row": ri, "end_row": ri + 1,
                "start_col": ci, "end_col": ci + 1,
                "row_span": 1, "col_span": 1,
                "bbox": bbox,
                "column_header": is_ch,
            })
    return R, C, cells


def cells_to_html(R: int, C: int, cells: list[dict]) -> str:
    if R <= 0 or C <= 0 or not cells:
        return "<table></table>"
    grid_start: dict[tuple[int, int], dict] = {(c["start_row"], c["start_col"]): c for c in cells}
    parts = ["<table><tbody>"]
    for r in range(R):
        parts.append("<tr>")
        for c in range(C):
            cell = grid_start.get((r, c))
            if cell is None:
                continue
            attrs = ""
            if cell["row_span"] > 1:
                attrs += f' rowspan="{cell["row_span"]}"'
            if cell["col_span"] > 1:
                attrs += f' colspan="{cell["col_span"]}"'
            parts.append(f"<td{attrs}></td>")
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def compute_grits_metrics(gt_R: int, gt_C: int, gt_cells: list[dict], pr_R: int, pr_C: int, pr_cells: list[dict]) -> tuple[float, float]:
    """Compute GriTS_Top (exact 2D factored topology F1) and GriTS_Loc (2D factored IoU F1) using 2D DP alignment."""
    if gt_R == 0 or gt_C == 0 or pr_R == 0 or pr_C == 0:
        return 0.0, 0.0

    # Build per-cell [r0, c0, r1, c1] topology arrays & bbox arrays on R x C grids
    def build_grids(R: int, C: int, cells: list[dict]):
        topo = np.zeros((R, C, 4), dtype=np.float32)
        bbox = np.zeros((R, C, 4), dtype=np.float32)
        for cell in cells:
            r0, r1 = max(0, cell["start_row"]), min(R, cell["end_row"])
            c0, c1 = max(0, cell["start_col"]), min(C, cell["end_col"])
            for r in range(r0, r1):
                for c in range(c0, c1):
                    # Relative span box matching GriTS definition: [c0-c, r0-r, c1-c, r1-r]
                    topo[r, c] = [c0 - c, r0 - r, c1 - c, r1 - r]
                    bbox[r, c] = cell["bbox"]
        return topo, bbox

    gt_topo, gt_box = build_grids(gt_R, gt_C, gt_cells)
    pr_topo, pr_box = build_grids(pr_R, pr_C, pr_cells)

    def iou_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
        # A: (R1, C1, 4), B: (R2, C2, 4) -> returns pairwise row-col similarity via factored 2D-MSS heuristic:
        # First compute all-pairs 4-D IoU matrix (R1, C1, R2, C2)
        x1 = np.maximum(A[:, :, None, None, 0], B[None, None, :, :, 0])
        y1 = np.maximum(A[:, :, None, None, 1], B[None, None, :, :, 1])
        x2 = np.minimum(A[:, :, None, None, 2], B[None, None, :, :, 2])
        y2 = np.minimum(A[:, :, None, None, 3], B[None, None, :, :, 3])
        inter = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
        areaA = np.maximum(0.0, A[:, :, None, None, 2] - A[:, :, None, None, 0]) * np.maximum(0.0, A[:, :, None, None, 3] - A[:, :, None, None, 1])
        areaB = np.maximum(0.0, B[None, None, :, :, 2] - B[None, None, :, :, 0]) * np.maximum(0.0, B[None, None, :, :, 3] - B[None, None, :, :, 1])
        union = areaA + areaB - inter
        return np.where(union > 0, inter / union, 0.0)

    def factored_2d_f1(sim_4d: np.ndarray) -> float:
        # Alternating exact 1D sequence DP (row alignment -> col alignment -> row alignment) matching GriTS factored_2dmss
        R1, C1, R2, C2 = sim_4d.shape

        def best_1d_subseq(M: np.ndarray) -> tuple[list[int], list[int], float]:
            n, m = M.shape
            dp = np.zeros((n + 1, m + 1), dtype=np.float64)
            for i in range(n):
                for j in range(m):
                    v = dp[i, j] + M[i, j]
                    dp[i + 1, j + 1] = max(v, dp[i, j + 1], dp[i + 1, j])
            # Backtrack
            idx1, idx2 = [], []
            i, j = n, m
            while i > 0 and j > 0:
                if abs(dp[i, j] - (dp[i - 1, j - 1] + M[i - 1, j - 1])) < 1e-9 and M[i - 1, j - 1] > 0:
                    idx1.append(i - 1)
                    idx2.append(j - 1)
                    i -= 1
                    j -= 1
                elif dp[i - 1, j] >= dp[i, j - 1]:
                    i -= 1
                else:
                    j -= 1
            idx1.reverse()
            idx2.reverse()
            return idx1, idx2, float(dp[n, m])

        # Initialize col alignment by summing over all rows, then iterate 3 passes
        col_sim = sim_4d.sum(axis=(0, 2))  # (C1, C2)
        c1_idx, c2_idx, _ = best_1d_subseq(col_sim)
        best_score = 0.0
        for _ in range(4):
            if not c1_idx:
                break
            row_sim = sim_4d[:, c1_idx, :, c2_idx].sum(axis=0)
            r1_idx, r2_idx, sc = best_1d_subseq(row_sim)
            best_score = max(best_score, sc)
            if not r1_idx:
                break
            col_sim = sim_4d[r1_idx, :, r2_idx, :].sum(axis=0)
            c1_idx, c2_idx, sc = best_1d_subseq(col_sim)
            best_score = max(best_score, sc)

        total_gt = R1 * C1
        total_pr = R2 * C2
        return (2.0 * best_score / (total_gt + total_pr)) if (total_gt + total_pr) > 0 else 0.0

    grits_top = factored_2d_f1(iou_matrix(gt_topo, pr_topo))
    grits_loc = factored_2d_f1(iou_matrix(gt_box, pr_box))
    return grits_top, grits_loc


def compute_teds_struct(pred_html: str, gt_html: str) -> float:
    from apted import APTED, Config
    from apted.helpers import Tree
    from lxml import html as lxml_html

    class TNode(Tree):
        def __init__(self, tag, colspan=None, rowspan=None, *children):
            self.tag = tag
            self.colspan = colspan
            self.rowspan = rowspan
            self.children = list(children)

    class TConfig(Config):
        def rename(self, n1, n2):
            if n1.tag != n2.tag or n1.colspan != n2.colspan or n1.rowspan != n2.rowspan:
                return 1.0
            return 0.0

    def to_tree(el):
        if el.tag == "td":
            return TNode("td", int(el.attrib.get("colspan", "1")), int(el.attrib.get("rowspan", "1")))
        return TNode(el.tag, None, None, *(to_tree(ch) for ch in el))

    def count_nodes(el):
        return 1 + sum(count_nodes(ch) for ch in el)

    p_doc = lxml_html.fromstring(f"<html><body>{pred_html}</body></html>")
    g_doc = lxml_html.fromstring(f"<html><body>{gt_html}</body></html>")
    p_tbls = p_doc.xpath("//table")
    g_tbls = g_doc.xpath("//table")
    if not p_tbls or not g_tbls:
        return 0.0
    n_max = max(count_nodes(p_tbls[0]), count_nodes(g_tbls[0]))
    if n_max == 0:
        return 0.0
    dist = APTED(to_tree(p_tbls[0]), to_tree(g_tbls[0]), TConfig()).compute_edit_distance()
    return max(0.0, 1.0 - dist / n_max)


def evaluate_predictions(pred_json: Path, out_json: Path) -> dict:
    gt_records = json.loads(GT_PATH.read_text(encoding="utf-8"))
    gt_map = {r["sample_id"]: r for r in gt_records}
    pred_data = json.loads(pred_json.read_text(encoding="utf-8"))

    per_sample = []
    for pr in pred_data["predictions"]:
        sid = pr["sample_id"]
        gt = gt_map[sid]
        gt_R, gt_C, gt_cells = gt_xml_to_cells(gt)
        pr_R, pr_C, pr_cells = pr["num_rows"], pr["num_cols"], pr["cells"]

        if pr["status"] != "OK" or pr_R == 0 or pr_C == 0:
            grits_top, grits_loc, teds_struct = 0.0, 0.0, 0.0
        else:
            grits_top, grits_loc = compute_grits_metrics(gt_R, gt_C, gt_cells, pr_R, pr_C, pr_cells)
            gt_html = cells_to_html(gt_R, gt_C, gt_cells)
            pr_html = cells_to_html(pr_R, pr_C, pr_cells)
            teds_struct = compute_teds_struct(pr_html, gt_html)

        per_sample.append({
            "sample_id": sid,
            "complexity": pr["complexity"],
            "status": pr["status"],
            "latency_sec": pr["latency_sec"],
            "gt_rows": gt_R,
            "gt_cols": gt_C,
            "pred_rows": pr_R,
            "pred_cols": pr_C,
            "row_exact": gt_R == pr_R,
            "col_exact": gt_C == pr_C,
            "grid_exact": (gt_R == pr_R and gt_C == pr_C),
            "grits_top_pct": round(grits_top * 100.0, 2),
            "grits_loc_pct": round(grits_loc * 100.0, 2),
            "teds_struct_pct": round(teds_struct * 100.0, 2),
        })

    def _agg(sub: list[dict]) -> dict:
        if not sub:
            return {}
        rng = random.Random(20261201)
        def bci(vals):
            arr = np.array(vals, dtype=float)
            boots = sorted(float(np.mean([arr[rng.randrange(len(arr))] for _ in range(len(arr))])) for _ in range(1000))
            return {"mean": round(float(np.mean(arr)), 2), "ci_low": round(float(np.percentile(boots, 2.5)), 2), "ci_high": round(float(np.percentile(boots, 97.5)), 2)}
        return {
            "count": len(sub),
            "grits_top_pct": bci([x["grits_top_pct"] for x in sub]),
            "grits_loc_pct": bci([x["grits_loc_pct"] for x in sub]),
            "teds_struct_pct": bci([x["teds_struct_pct"] for x in sub]),
            "row_exact_pct": round(sum(x["row_exact"] for x in sub) / len(sub) * 100.0, 2),
            "col_exact_pct": round(sum(x["col_exact"] for x in sub) / len(sub) * 100.0, 2),
            "grid_exact_pct": round(sum(x["grid_exact"] for x in sub) / len(sub) * 100.0, 2),
            "mean_latency_ms": round(float(np.mean([x["latency_sec"] * 1000 for x in sub])), 2),
        }

    summary = {
        "schema_version": "ocr-extgt-pubtables-eval-v1",
        "benchmark_id": "EXT-03",
        "track": "oracle_table_crop_not_end2end",
        "grits_con_status": "NOT_EVALUATED_ORACLE_NO_GT_WORDS",
        "model": pred_data["model"],
        "peak_cuda_alloc_mib": pred_data["peak_cuda_alloc_mib"],
        "overall": _agg(per_sample),
        "simple": _agg([x for x in per_sample if x["complexity"] == "simple"]),
        "complex": _agg([x for x in per_sample if x["complexity"] == "complex"]),
        "per_sample": per_sample,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ov = summary["overall"]
    sm = summary["simple"]
    cx = summary["complex"]
    print(f"[PubTables-1M:{pred_data['model']}] All GriTS_Top={ov['grits_top_pct']['mean']} TEDS-S={ov['teds_struct_pct']['mean']} GridExact={ov['grid_exact_pct']}% | Simple={sm['grits_top_pct']['mean']} | Complex={cx['grits_top_pct']['mean']}")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("predict", "eval"), required=True)
    parser.add_argument("--table-mode", choices=("fast", "accurate"), default="fast")
    parser.add_argument("--pred-json", type=Path, required=True)
    parser.add_argument("--out-summary", type=Path, default=None)
    args = parser.parse_args()

    if args.mode == "predict":
        predict_tableformer(args.table_mode, args.pred_json)
    else:
        assert args.out_summary is not None
        evaluate_predictions(args.pred_json, args.out_summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
