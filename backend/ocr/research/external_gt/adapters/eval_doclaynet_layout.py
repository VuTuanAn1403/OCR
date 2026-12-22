"""P1 EXT-04: DocLayNet v1.2 Layout Detection benchmark (Phase A PP-DocLayout_plus-L vs Phase B Heron)."""
from __future__ import annotations

import argparse
import collections
import contextlib
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MANIFEST_PATH = ROOT / "research" / "external_gt" / "manifests" / "ext04_doclaynet_v12_test200.json"
GT_COCO_PATH = ROOT / "scratch" / "external_gt_data" / "datasets" / "doclaynet_v12" / "doclaynet_v12_test200_coco.json"

PP_MODEL_DIR = ROOT / "models" / "v8" / "pp-doclayout-plus-l"
HERON_DIR = ROOT / "models" / "docling" / "huggingface" / "hub" / "models--docling-project--docling-layout-heron" / "snapshots" / "8f39ad3c0b4c58e9c2d2c84a38465abf757272d8"
REGISTRY_PATH = ROOT / "models" / "v62" / "runtime-models.json"

DOCLAYNET_11_CLASSES = [
    "Caption", "Footnote", "Formula", "List-item", "Page-footer",
    "Page-header", "Picture", "Section-header", "Table", "Text", "Title",
]
DOCLAYNET_10_COMMON = [c for c in DOCLAYNET_11_CLASSES if c != "List-item"]

# Explicit label mappings to 11 DocLayNet COCO classes
PP_20_TO_DOCLAYNET_DIRECT = {
    "paragraph_title": "Section-header",
    "image": "Picture",
    "text": "Text",
    "number": "Page-footer",
    "abstract": "Text",
    "content": "Text",
    "figure_title": "Caption",
    "formula": "Formula",
    "table": "Table",
    "reference": "Text",
    "doc_title": "Title",
    "footnote": "Footnote",
    "header": "Page-header",
    "algorithm": "Text",
    "footer": "Page-footer",
    "seal": "Picture",
    "chart": "Picture",
    "formula_number": "Text",
    "aside_text": "Text",
    "reference_content": "Text",
}

# Production runtime-models.json label_map (note: maps footnote -> text and number -> page_number)
PROD_LABEL_TO_DOCLAYNET = {
    "section_header": "Section-header",
    "figure": "Picture",
    "text": "Text",
    "page_number": "Page-footer",
    "document_index": "Text",
    "caption": "Caption",
    "formula": "Formula",
    "table": "Table",
    "title": "Title",
    "header": "Page-header",
    "footer": "Page-footer",
}

HERON_TO_DOCLAYNET = {
    "caption": "Caption",
    "footnote": "Footnote",
    "formula": "Formula",
    "list_item": "List-item",
    "page_footer": "Page-footer",
    "page_header": "Page-header",
    "picture": "Picture",
    "section_header": "Section-header",
    "table": "Table",
    "text": "Text",
    "title": "Title",
    # Extra Heron classes not in DocLayNet 11 classes:
    "document_index": "Text",
    "code": "Text",
    "checkbox_selected": None,
    "checkbox_unselected": None,
    "form": "Text",
    "key_value_region": "Text",
}


def predict_pp_doclayout(out_json: Path, threshold: float = 0.05) -> None:
    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))
    import cv2
    import onnxruntime as ort
    from ocr_layout.model_adapters import PaddleDetrLayoutAdapter

    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))["layout_model"]
    class_names = reg["class_names"]
    adapter = PaddleDetrLayoutAdapter(len(class_names), input_size=reg["input_size"], threshold=threshold)

    so = ort.SessionOptions()
    providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    sess = ort.InferenceSession(str(PP_MODEL_DIR / "inference.onnx"), sess_options=so, providers=providers)
    active_providers = sess.get_providers()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    preds = []
    latencies = []
    for idx, s in enumerate(manifest["samples"], start=1):
        img = cv2.imread(str(ROOT / s["local_image_rel"]), cv2.IMREAD_COLOR)
        t0 = time.perf_counter()
        feed, geom = adapter.prepare(img)
        outs = sess.run(None, feed)
        out_map = {sess.get_outputs()[i].name: outs[i] for i in range(len(outs))}
        dets = adapter.decode(out_map, geom)
        latencies.append(time.perf_counter() - t0)
        for d in dets:
            x1, y1, x2, y2 = d.bbox
            preds.append({
                "image_id": s["image_id"],
                "raw_label": class_names[d.class_id],
                "score": round(float(d.score), 6),
                "bbox": [round(x1, 3), round(y1, 3), round(x2 - x1, 3), round(y2 - y1, 3)],
            })
        if idx % 50 == 0 or idx == len(manifest["samples"]):
            print(f"[PP-DocLayout_plus-L] {idx}/{len(manifest['samples'])} mean={np.mean(latencies)*1000:.1f}ms/img", flush=True)

    payload = {
        "model": "PP-DocLayout_plus-L_onnx",
        "providers": active_providers,
        "threshold": threshold,
        "images": len(manifest["samples"]),
        "total_predictions": len(preds),
        "mean_latency_ms": round(float(np.mean(latencies) * 1000), 2),
        "median_latency_ms": round(float(np.median(latencies) * 1000), 2),
        "predictions": preds,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload), encoding="utf-8")
    print(f"[PP-DocLayout_plus-L] Saved {len(preds)} detections -> {out_json}")


def predict_heron(out_json: Path, threshold: float = 0.05) -> None:
    import torch
    from PIL import Image
    from transformers import RTDetrImageProcessor, RTDetrV2ForObjectDetection

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA required for Docling Heron evaluation")

    cfg = json.loads((HERON_DIR / "config.json").read_text(encoding="utf-8"))
    id2label = {int(k): v for k, v in cfg["id2label"].items()}
    processor = RTDetrImageProcessor.from_pretrained(str(HERON_DIR), local_files_only=True)
    model = RTDetrV2ForObjectDetection.from_pretrained(str(HERON_DIR), local_files_only=True).eval().cuda()

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    preds = []
    latencies = []
    torch.cuda.reset_peak_memory_stats()

    for idx, s in enumerate(manifest["samples"], start=1):
        with Image.open(ROOT / s["local_image_rel"]) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
        t0 = time.perf_counter()
        inputs = processor(images=[rgb], return_tensors="pt")
        inputs = {k: v.cuda() if hasattr(v, "cuda") else v for k, v in inputs.items()}
        with torch.inference_mode():
            outputs = model(**inputs)
        results = processor.post_process_object_detection(
            outputs,
            target_sizes=torch.tensor([[h, w]], device="cuda"),
            threshold=threshold,
        )
        torch.cuda.synchronize()
        latencies.append(time.perf_counter() - t0)

        res0 = results[0]
        for score, lid, box in zip(res0["scores"].tolist(), res0["labels"].tolist(), res0["boxes"].tolist()):
            x1, y1, x2, y2 = box
            x1, y1 = max(0.0, x1), max(0.0, y1)
            x2, y2 = min(float(w), x2), min(float(h), y2)
            if x2 <= x1 or y2 <= y1:
                continue
            preds.append({
                "image_id": s["image_id"],
                "raw_label": id2label[int(lid)],
                "score": round(float(score), 6),
                "bbox": [round(x1, 3), round(y1, 3), round(x2 - x1, 3), round(y2 - y1, 3)],
            })
        if idx % 50 == 0 or idx == len(manifest["samples"]):
            print(f"[Heron] {idx}/{len(manifest['samples'])} mean={np.mean(latencies)*1000:.1f}ms/img", flush=True)

    peak_mib = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
    payload = {
        "model": "docling-layout-heron",
        "device": "cuda",
        "peak_cuda_alloc_mib": peak_mib,
        "threshold": threshold,
        "images": len(manifest["samples"]),
        "total_predictions": len(preds),
        "mean_latency_ms": round(float(np.mean(latencies) * 1000), 2),
        "median_latency_ms": round(float(np.median(latencies) * 1000), 2),
        "predictions": preds,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload), encoding="utf-8")
    print(f"[Heron] Saved {len(preds)} detections (peak={peak_mib}MiB) -> {out_json}")


def run_coco_eval(coco_gt_obj, mapped_preds: list[dict], class_names: list[str], *, img_ids: list[int] | None = None, min_score: float = 0.0) -> dict:
    from pycocotools.coco import COCO
    from pycocotools.cocoeval import COCOeval

    cat_id_by_name = {c["name"]: c["id"] for c in coco_gt_obj.dataset["categories"]}
    cat_ids = [cat_id_by_name[n] for n in class_names]

    dt_list = []
    for p in mapped_preds:
        if p["score"] < min_score:
            continue
        cid = cat_id_by_name.get(p["mapped_label"])
        if cid is None or cid not in cat_ids:
            continue
        dt_list.append({
            "image_id": p["image_id"],
            "category_id": cid,
            "bbox": p["bbox"],
            "score": p["score"],
        })

    if not dt_list:
        return {"mAP_50_95": 0.0, "AP50": 0.0, "AP75": 0.0, "AR100": 0.0, "per_class_AP": {n: 0.0 for n in class_names}}

    with contextlib.redirect_stdout(io.StringIO()):
        coco_dt = coco_gt_obj.loadRes(dt_list)
        ev = COCOeval(coco_gt_obj, coco_dt, "bbox")
        ev.params.catIds = cat_ids
        if img_ids is not None:
            ev.params.imgIds = img_ids
        ev.evaluate()
        ev.accumulate()
        ev.summarize()

    stats = [float(x) for x in ev.stats]
    # Compute per-class AP@[.50:.95] from ev.eval["precision"] (shape: [T, R, K, A, M])
    prec = ev.eval["precision"]
    per_cls = {}
    per_cls_ap50 = {}
    for k_idx, cname in enumerate(class_names):
        p_all = prec[:, :, k_idx, 0, -1]
        p_all = p_all[p_all > -1]
        per_cls[cname] = round(float(np.mean(p_all)) * 100.0, 2) if p_all.size else None
        p_50 = prec[0, :, k_idx, 0, -1]
        p_50 = p_50[p_50 > -1]
        per_cls_ap50[cname] = round(float(np.mean(p_50)) * 100.0, 2) if p_50.size else None

    return {
        "mAP_50_95_pct": round(stats[0] * 100.0, 2),
        "AP50_pct": round(stats[1] * 100.0, 2),
        "AP75_pct": round(stats[2] * 100.0, 2),
        "AR100_pct": round(stats[8] * 100.0, 2),
        "predictions_used": len(dt_list),
        "per_class_mAP": per_cls,
        "per_class_AP50": per_cls_ap50,
    }


def evaluate_all(pp_json: Path, heron_json: Path, out_summary: Path) -> dict:
    from pycocotools.coco import COCO

    with contextlib.redirect_stdout(io.StringIO()):
        coco_gt = COCO(str(GT_COCO_PATH))

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    reg = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))["layout_model"]
    prod_map = reg["label_map"]

    pp_raw = json.loads(pp_json.read_text(encoding="utf-8"))
    heron_raw = json.loads(heron_json.read_text(encoding="utf-8"))

    # 1. PP-DocLayout_plus-L raw 20-class direct mapping
    pp_direct_preds = []
    for p in pp_raw["predictions"]:
        mapped = PP_20_TO_DOCLAYNET_DIRECT.get(p["raw_label"])
        if mapped:
            pp_direct_preds.append({**p, "mapped_label": mapped})

    # 2. PP-DocLayout_plus-L with production runtime-models.json lossy label_map + threshold 0.5
    pp_prod_preds = []
    for p in pp_raw["predictions"]:
        if p["score"] < reg["threshold"]:
            continue
        inter = prod_map.get(p["raw_label"])
        mapped = PROD_LABEL_TO_DOCLAYNET.get(inter)
        if mapped:
            pp_prod_preds.append({**p, "mapped_label": mapped})

    # 3. Heron mapped to 11 DocLayNet classes (full score curve threshold>=0.05 and default 0.5)
    heron_preds = []
    for p in heron_raw["predictions"]:
        mapped = HERON_TO_DOCLAYNET.get(p["raw_label"])
        if mapped:
            heron_preds.append({**p, "mapped_label": mapped})

    by_cat_imgs: dict[str, list[int]] = collections.defaultdict(list)
    for s in manifest["samples"]:
        by_cat_imgs[s["doc_category"]].append(s["image_id"])

    variants = {
        "PP-DocLayout_plus-L_direct_20to11": (pp_direct_preds, 0.05, pp_raw),
        "PP-DocLayout_plus-L_prod_map_thr0.5": (pp_prod_preds, 0.5, pp_raw),
        "Docling_Heron_all_thr0.05": (heron_preds, 0.05, heron_raw),
        "Docling_Heron_thr0.5": (heron_preds, 0.5, heron_raw),
    }

    results = {}
    for vname, (vpreds, min_sc, raw_meta) in variants.items():
        res_11 = run_coco_eval(coco_gt, vpreds, DOCLAYNET_11_CLASSES, min_score=min_sc)
        res_10 = run_coco_eval(coco_gt, vpreds, DOCLAYNET_10_COMMON, min_score=min_sc)
        per_cat = {
            cat: run_coco_eval(coco_gt, vpreds, DOCLAYNET_11_CLASSES, img_ids=ids, min_score=min_sc)["mAP_50_95_pct"]
            for cat, ids in sorted(by_cat_imgs.items())
        }
        results[vname] = {
            "mean_latency_ms": raw_meta["mean_latency_ms"],
            "median_latency_ms": raw_meta["median_latency_ms"],
            "peak_cuda_alloc_mib": raw_meta.get("peak_cuda_alloc_mib"),
            "eval_11_classes": res_11,
            "eval_10_common_no_listitem": res_10,
            "per_doc_category_mAP_11cls": per_cat,
        }
        print(f"[DocLayNet eval] {vname}: 11cls mAP={res_11['mAP_50_95_pct']} AP50={res_11['AP50_pct']} | 10cls mAP={res_10['mAP_50_95_pct']} | fin={per_cat.get('financial_reports')}")

    summary = {
        "schema_version": "ocr-extgt-doclaynet-eval-v1",
        "benchmark_id": "EXT-04",
        "dataset_revision": manifest["dataset_revision"],
        "sample_count": manifest["sample_count"],
        "total_gt_annotations": manifest["total_annotations"],
        "overlap_warning": "Docling_Heron has KNOWN_OVERLAP with DocLayNet (arXiv:2509.11720); published benchmark evaluation only, NOT unseen generalization",
        "label_mappings": {
            "PP_20_TO_DOCLAYNET_DIRECT": PP_20_TO_DOCLAYNET_DIRECT,
            "PROD_LABEL_TO_DOCLAYNET": PROD_LABEL_TO_DOCLAYNET,
            "HERON_TO_DOCLAYNET": HERON_TO_DOCLAYNET,
        },
        "variants": results,
    }
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("predict_pp", "predict_heron", "eval"), required=True)
    parser.add_argument("--pp-json", type=Path, default=ROOT / "research" / "external_gt" / "runs" / "ext04_doclaynet_200p" / "pp_preds.json")
    parser.add_argument("--heron-json", type=Path, default=ROOT / "research" / "external_gt" / "runs" / "ext04_doclaynet_200p" / "heron_preds.json")
    parser.add_argument("--out-summary", type=Path, default=ROOT / "research" / "external_gt" / "runs" / "ext04_doclaynet_200p" / "evaluation_summary.json")
    args = parser.parse_args()

    if args.mode == "predict_pp":
        predict_pp_doclayout(args.pp_json)
    elif args.mode == "predict_heron":
        predict_heron(args.heron_json)
    else:
        evaluate_all(args.pp_json, args.heron_json, args.out_summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
