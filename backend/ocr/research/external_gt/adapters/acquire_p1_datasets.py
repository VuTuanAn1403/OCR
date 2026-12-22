"""Acquire and lock P1 stratified test subsets (EXT-04 DocLayNet v1.2 & EXT-03 PubTables-1M) with minimal disk footprint."""
from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
from pathlib import Path
import random
import tarfile
import urllib.request
import xml.etree.ElementTree as ET

import pyarrow.parquet as pq
from PIL import Image

SEED = 20261201
ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = ROOT / "scratch" / "external_gt_data" / "datasets"
MANIFEST_ROOT = ROOT / "research" / "external_gt" / "manifests"

DOCLAYNET_REV = "0daf93102e2efce76c3e11a274a5e0d0969391d3"
PUBTABLES_REV = "35b1c097807e0b07ec5313879b85956b7b3890db"

DOCLAYNET_CATEGORIES = [
    {"id": 1, "name": "Caption"},
    {"id": 2, "name": "Footnote"},
    {"id": 3, "name": "Formula"},
    {"id": 4, "name": "List-item"},
    {"id": 5, "name": "Page-footer"},
    {"id": 6, "name": "Page-header"},
    {"id": 7, "name": "Picture"},
    {"id": 8, "name": "Section-header"},
    {"id": 9, "name": "Table"},
    {"id": 10, "name": "Text"},
    {"id": 11, "name": "Title"},
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path, retries: int = 4) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0:
        return dest
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ocr-pdf-extgt-bench/1.0"})
            tmp = dest.with_suffix(dest.suffix + ".part")
            with urllib.request.urlopen(req, timeout=180) as resp, tmp.open("wb") as out:
                while True:
                    buf = resp.read(1024 * 1024)
                    if not buf:
                        break
                    out.write(buf)
            tmp.replace(dest)
            return dest
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed to download {url}: {last_err}")


def acquire_doclaynet_test200() -> dict:
    dl_dir = DATA_ROOT / "doclaynet_v12"
    img_dir = dl_dir / "images"
    dl_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    gt_json_path = dl_dir / "doclaynet_v12_test200_coco.json"
    manifest_path = MANIFEST_ROOT / "ext04_doclaynet_v12_test200.json"

    # Clear old images before rebuilding full 6-category stratified set
    for old_img in img_dir.glob("*.png"):
        old_img.unlink()

    # Scan all 6 DocLayNet test shards (each shard is grouped by doc_category; delete each parquet right after parsing)
    shard_names = [f"data/test-{i:05d}-of-00006.parquet" for i in range(6)]
    shard_info = []
    rows_by_cat: dict[str, list[dict]] = collections.defaultdict(list)
    rng = random.Random(SEED)

    for shard_rel in shard_names:
        local_pq = dl_dir / Path(shard_rel).name
        url = f"https://huggingface.co/datasets/docling-project/DocLayNet-v1.2/resolve/{DOCLAYNET_REV}/{shard_rel}"
        print(f"[EXT-04] Downloading {shard_rel}...")
        download_file(url, local_pq)
        pq_sha = sha256_file(local_pq)
        pq_bytes = local_pq.stat().st_size
        shard_info.append({"file": shard_rel, "sha256": pq_sha, "bytes": pq_bytes})

        # Read everything except the heavy binary 'pdf' column!
        table = pq.read_table(
            local_pq,
            columns=["image", "bboxes", "category_id", "area", "metadata"],
        )
        for i in range(table.num_rows):
            meta = table["metadata"][i].as_py()
            cat = meta["doc_category"]
            rows_by_cat[cat].append({
                "shard": shard_rel,
                "row_idx": i,
                "image_bytes": table["image"][i].as_py()["bytes"],
                "bboxes": table["bboxes"][i].as_py(),
                "category_id": table["category_id"][i].as_py(),
                "area": table["area"][i].as_py(),
                "metadata": meta,
            })
        del table
        # Immediately remove parquet to preserve disk space
        local_pq.unlink()
        print("  counts:", {k: len(v) for k, v in rows_by_cat.items()})

    # Deterministic stratified selection of 200 pages across all 6 doc_categories:
    # 40 financial_reports + 32 each for the other 5 categories = 200 pages (or proportional fallback)
    target_quotas = {
        "financial_reports": 40,
        "scientific_articles": 32,
        "laws_and_regulations": 32,
        "manuals": 32,
        "patents": 32,
        "government_tenders": 32,
    }
    selected = []
    for cat, q in target_quotas.items():
        pool = sorted(rows_by_cat.get(cat, []), key=lambda r: (r["metadata"]["page_hash"], r["metadata"]["image_id"]))
        chosen = pool if len(pool) <= q else rng.sample(pool, q)
        selected.extend(chosen)

    # Top up to 200 deterministically if any category had fewer than quota
    if len(selected) < 200:
        used_hashes = {r["metadata"]["page_hash"] for r in selected}
        rem_pool = [
            r for cat_rows in rows_by_cat.values() for r in cat_rows
            if r["metadata"]["page_hash"] not in used_hashes
        ]
        rem_pool.sort(key=lambda r: (r["metadata"]["page_hash"], r["metadata"]["image_id"]))
        selected.extend(rng.sample(rem_pool, 200 - len(selected)))

    selected.sort(key=lambda r: (r["metadata"]["doc_category"], r["metadata"]["page_hash"]))

    coco_images = []
    coco_annotations = []
    manifest_samples = []
    ann_id = 1

    for idx, row in enumerate(selected, start=1):
        meta = row["metadata"]
        fname = f"dlv12_{meta['doc_category']}_{meta['page_hash'][:16]}.png"
        img_path = img_dir / fname
        with Image.open(io.BytesIO(row["image_bytes"])) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            rgb.save(img_path, format="PNG")
        img_sha = sha256_file(img_path)

        # Verify bbox coordinate space in DocLayNet-v1.2:
        # DocLayNet COCO bboxes are [x, y, w, h] at coco_width x coco_height (1025x1025).
        coco_w = int(meta["coco_width"])
        coco_h = int(meta["coco_height"])
        sx = w / coco_w
        sy = h / coco_h

        coco_images.append({
            "id": idx,
            "file_name": fname,
            "width": w,
            "height": h,
            "doc_category": meta["doc_category"],
            "page_hash": meta["page_hash"],
            "original_filename": meta["original_filename"],
            "page_no": meta["page_no"],
        })
        for bbox, cid in zip(row["bboxes"], row["category_id"]):
            # DocLayNet parquet bboxes are [x, y, bw, bh] in coco_width x coco_height coordinates
            bx, by, bw, bh = map(float, bbox)
            # Scale to saved image pixels if needed (usually coco_width == w == 1025)
            bx_s, by_s, bw_s, bh_s = bx * sx, by * sy, bw * sx, bh * sy
            if bw_s <= 0 or bh_s <= 0:
                continue
            coco_annotations.append({
                "id": ann_id,
                "image_id": idx,
                "category_id": int(cid),
                "bbox": [round(bx_s, 3), round(by_s, 3), round(bw_s, 3), round(bh_s, 3)],
                "area": round(bw_s * bh_s, 3),
                "iscrowd": 0,
            })
            ann_id += 1

        manifest_samples.append({
            "image_id": idx,
            "sample_id": fname,
            "local_image_rel": f"scratch/external_gt_data/datasets/doclaynet_v12/images/{fname}",
            "image_sha256": img_sha,
            "width": w,
            "height": h,
            "coco_width": coco_w,
            "coco_height": coco_h,
            "doc_category": meta["doc_category"],
            "page_hash": meta["page_hash"],
            "source_shard": row["shard"],
            "annotation_count": len(row["bboxes"]),
        })

    coco_gt = {
        "info": {
            "description": "DocLayNet v1.2 stratified 200-page test subset",
            "dataset_revision": DOCLAYNET_REV,
            "seed": SEED,
        },
        "categories": DOCLAYNET_CATEGORIES,
        "images": coco_images,
        "annotations": coco_annotations,
    }
    gt_json_path.write_text(json.dumps(coco_gt, ensure_ascii=False), encoding="utf-8")

    manifest = {
        "schema_version": "ocr-extgt-manifest-v1",
        "benchmark_id": "EXT-04",
        "name": "DocLayNet-v1.2-Test200",
        "split": "test_stratified_200_seed_20261201",
        "sampling_seed": SEED,
        "dataset_repo": "https://huggingface.co/datasets/docling-project/DocLayNet-v1.2",
        "dataset_revision": DOCLAYNET_REV,
        "license": "CDLA-Permissive-1.0",
        "source_shards": shard_info,
        "coco_gt_rel": "scratch/external_gt_data/datasets/doclaynet_v12/doclaynet_v12_test200_coco.json",
        "coco_gt_sha256": sha256_file(gt_json_path),
        "sample_count": len(manifest_samples),
        "total_annotations": len(coco_annotations),
        "doc_category_counts": dict(collections.Counter(s["doc_category"] for s in manifest_samples)),
        "samples": manifest_samples,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[EXT-04] Locked {len(manifest_samples)} DocLayNet v1.2 test pages ({len(coco_annotations)} boxes) -> {manifest_path}")
    return manifest


def _parse_pubtables_xml(xml_bytes: bytes) -> dict:
    root = ET.fromstring(xml_bytes)
    size = root.find("size")
    w = int(float(size.findtext("width", "0")))
    h = int(float(size.findtext("height", "0")))
    objs = []
    for obj in root.findall("object"):
        name = obj.findtext("name", "")
        bb = obj.find("bndbox")
        box = [
            float(bb.findtext("xmin")),
            float(bb.findtext("ymin")),
            float(bb.findtext("xmax")),
            float(bb.findtext("ymax")),
        ]
        objs.append({"name": name, "bbox": box})
    rows = sum(1 for o in objs if o["name"] == "table row")
    cols = sum(1 for o in objs if o["name"] == "table column")
    spans = sum(1 for o in objs if o["name"] == "table spanning cell")
    headers = sum(1 for o in objs if o["name"] == "table column header")
    proj = sum(1 for o in objs if o["name"] == "table projected row header")
    return {
        "width": w,
        "height": h,
        "num_rows": rows,
        "num_cols": cols,
        "num_spanning": spans,
        "num_col_headers": headers,
        "num_projected_headers": proj,
        "is_complex": spans > 0 or proj > 0,
        "objects": objs,
    }


def acquire_pubtables_tsr200() -> dict:
    pt_dir = DATA_ROOT / "pubtables_1m"
    img_dir = pt_dir / "images"
    xml_dir = pt_dir / "annotations"
    pt_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)
    xml_dir.mkdir(parents=True, exist_ok=True)

    ann_tgz = pt_dir / "PubTables-1M-Structure_Annotations_Test.tar.gz"
    ann_url = f"https://huggingface.co/datasets/bsmock/pubtables-1m/resolve/{PUBTABLES_REV}/PubTables-1M-Structure_Annotations_Test.tar.gz"
    print(f"[EXT-03] Downloading {ann_url}...")
    download_file(ann_url, ann_tgz)
    ann_tgz_sha = sha256_file(ann_tgz)

    rng = random.Random(SEED)
    simple_pool = []
    complex_pool = []

    print("[EXT-03] Scanning test XML annotations...")
    with tarfile.open(ann_tgz, "r:gz") as tf:
        for member in tf:
            if not member.isfile() or not member.name.endswith(".xml"):
                continue
            f = tf.extractfile(member)
            if f is None:
                continue
            raw_xml = f.read()
            parsed = _parse_pubtables_xml(raw_xml)
            if parsed["num_rows"] < 2 or parsed["num_cols"] < 2 or parsed["width"] < 64 or parsed["height"] < 64:
                continue
            stem = Path(member.name).stem
            rec = {"stem": stem, "member_name": member.name, "raw_xml": raw_xml, "parsed": parsed}
            if parsed["is_complex"]:
                complex_pool.append(rec)
            else:
                simple_pool.append(rec)

    simple_pool.sort(key=lambda r: r["stem"])
    complex_pool.sort(key=lambda r: r["stem"])
    chosen_simple = rng.sample(simple_pool, 100)
    chosen_complex = rng.sample(complex_pool, 100)
    chosen = chosen_simple + chosen_complex
    chosen.sort(key=lambda r: r["stem"])

    wanted_stems = {r["stem"]: r for r in chosen}
    for r in chosen:
        (xml_dir / f"{r['stem']}.xml").write_bytes(r["raw_xml"])
    ann_tgz.unlink()

    img_tgz = pt_dir / "PubTables-1M-Structure_Images_Test.tar.gz"
    img_url = f"https://huggingface.co/datasets/bsmock/pubtables-1m/resolve/{PUBTABLES_REV}/PubTables-1M-Structure_Images_Test.tar.gz"
    print(f"[EXT-03] Downloading {img_url} (2.57 GB, will extract 200 images and delete archive)...")
    download_file(img_url, img_tgz)
    img_tgz_sha = sha256_file(img_tgz)

    extracted = 0
    with tarfile.open(img_tgz, "r:gz") as tf:
        for member in tf:
            if not member.isfile():
                continue
            stem = Path(member.name).stem
            if stem in wanted_stems:
                f = tf.extractfile(member)
                if f is not None:
                    ext = Path(member.name).suffix.lower() or ".jpg"
                    out_img = img_dir / f"{stem}{ext}"
                    out_img.write_bytes(f.read())
                    wanted_stems[stem]["image_file"] = out_img.name
                    extracted += 1
                    if extracted == len(wanted_stems):
                        break

    img_tgz.unlink()
    assert extracted == 200, f"Expected 200 PubTables images extracted, got {extracted}"

    manifest_samples = []
    gt_records = []
    for r in chosen:
        stem = r["stem"]
        img_name = r["image_file"]
        img_path = img_dir / img_name
        xml_path = xml_dir / f"{stem}.xml"
        with Image.open(img_path) as im:
            w, h = im.size
        p = r["parsed"]
        manifest_samples.append({
            "sample_id": stem,
            "image_file": img_name,
            "local_image_rel": f"scratch/external_gt_data/datasets/pubtables_1m/images/{img_name}",
            "local_xml_rel": f"scratch/external_gt_data/datasets/pubtables_1m/annotations/{stem}.xml",
            "image_sha256": sha256_file(img_path),
            "xml_sha256": sha256_file(xml_path),
            "width": w,
            "height": h,
            "complexity": "complex" if p["is_complex"] else "simple",
            "num_rows": p["num_rows"],
            "num_cols": p["num_cols"],
            "num_spanning": p["num_spanning"],
            "num_col_headers": p["num_col_headers"],
            "num_projected_headers": p["num_projected_headers"],
        })
        gt_records.append({
            "sample_id": stem,
            "image_file": img_name,
            "complexity": "complex" if p["is_complex"] else "simple",
            **p,
        })

    gt_json_path = pt_dir / "pubtables1m_tsr_test200_gt.json"
    gt_json_path.write_text(json.dumps(gt_records, ensure_ascii=False), encoding="utf-8")

    manifest = {
        "schema_version": "ocr-extgt-manifest-v1",
        "benchmark_id": "EXT-03",
        "name": "PubTables-1M-Structure-Test200",
        "track": "oracle_table_crop_not_end2end",
        "split": "test_stratified_200_seed_20261201",
        "sampling_seed": SEED,
        "dataset_repo": "https://huggingface.co/datasets/bsmock/pubtables-1m",
        "dataset_revision": PUBTABLES_REV,
        "license": "CDLA-Permissive-2.0",
        "source_archives": {
            "annotations_test_tgz_sha256": ann_tgz_sha,
            "images_test_tgz_sha256": img_tgz_sha,
        },
        "gt_json_rel": "scratch/external_gt_data/datasets/pubtables_1m/pubtables1m_tsr_test200_gt.json",
        "gt_json_sha256": sha256_file(gt_json_path),
        "sample_count": len(manifest_samples),
        "simple_count": sum(1 for s in manifest_samples if s["complexity"] == "simple"),
        "complex_count": sum(1 for s in manifest_samples if s["complexity"] == "complex"),
        "samples": manifest_samples,
    }
    manifest_path = MANIFEST_ROOT / "ext03_pubtables1m_tsr_test200.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[EXT-03] Locked {len(manifest_samples)} PubTables-1M oracle table crops -> {manifest_path}")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=("all", "doclaynet", "pubtables"), default="all")
    args = parser.parse_args()
    if args.only in ("all", "doclaynet"):
        acquire_doclaynet_test200()
    if args.only in ("all", "pubtables"):
        acquire_pubtables_tsr200()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
