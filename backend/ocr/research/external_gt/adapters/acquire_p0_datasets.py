"""Acquire and lock P0 external GT datasets (EXT-02 MDPBench vi & EXT-01 OmniDocBench v1.6)."""
from __future__ import annotations

import collections
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import random
import urllib.parse
import urllib.request

from PIL import Image

SEED = 20261201
ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = ROOT / "scratch" / "external_gt_data" / "datasets"
MANIFEST_ROOT = ROOT / "research" / "external_gt" / "manifests"

MDPBENCH_REV = "252df132fe1b418dbd5830515ef4b5a06fa7164f"
OMNIDOC_REV = "aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec"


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
            with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as out:
                while True:
                    buf = resp.read(256 * 1024)
                    if not buf:
                        break
                    out.write(buf)
            tmp.replace(dest)
            return dest
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed to download {url} after {retries} retries: {last_err}")


def mdp_cluster_and_meta(image_path: str) -> dict:
    name = Path(image_path).name
    stem = Path(name).stem
    parts = stem.split("_")
    # Digital pages have exactly 3 tokens: vi_<type>_<num>
    # Photographed pages have degradation suffix tokens after <num>
    doc_type = parts[1] if len(parts) > 1 else "unknown"
    cluster_id = "_".join(parts[:3]) if len(parts) >= 3 else stem
    is_digital = len(parts) == 3
    degradations = parts[3:] if len(parts) > 3 else []
    return {
        "image_name": name,
        "doc_type": doc_type,
        "cluster_id": cluster_id,
        "modality": "digital" if is_digital else "photographed",
        "degradations": degradations,
    }


def acquire_mdpbench_vi() -> tuple[dict, list[dict]]:
    mdp_dir = DATA_ROOT / "mdpbench_vi"
    img_dir = mdp_dir / "images"
    mdp_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    full_json = mdp_dir / "MDPBench_public.json"
    vi_json = mdp_dir / "MDPBench_vi_public.json"

    if not vi_json.is_file():
        url = f"https://huggingface.co/datasets/Delores-Lin/MDPBench/resolve/{MDPBENCH_REV}/MDPBench_public.json"
        print(f"[EXT-02] Downloading {url}...")
        download_file(url, full_json)
        full_sha = sha256_file(full_json)
        full_size = full_json.stat().st_size
        all_rows = json.loads(full_json.read_text(encoding="utf-8"))
        vi_rows = [
            r for r in all_rows
            if r.get("page_info", {}).get("page_attribute", {}).get("language") == "Vietnamese"
        ]
        vi_json.write_text(json.dumps(vi_rows, ensure_ascii=False, indent=2), encoding="utf-8")
        # Remove full 69.6MB file to save disk; metadata recorded in manifest
        full_json.unlink()
    else:
        vi_rows = json.loads(vi_json.read_text(encoding="utf-8"))
        prev_mpath = MANIFEST_ROOT / "ext02_mdpbench_vi_full160.json"
        if prev_mpath.is_file():
            prev_m = json.loads(prev_mpath.read_text(encoding="utf-8"))
            full_sha = prev_m.get("full_public_gt_sha256", "unknown")
            full_size = prev_m.get("full_public_gt_bytes", 0)
        else:
            full_sha = "already_pruned_see_manifest"
            full_size = 0

    vi_sha = sha256_file(vi_json)

    def _dl(row: dict) -> dict:
        ip = row["page_info"]["image_path"]
        fname = Path(ip).name
        dest = img_dir / fname
        quoted = urllib.parse.quote(ip)
        url = f"https://huggingface.co/datasets/Delores-Lin/MDPBench/resolve/{MDPBENCH_REV}/MDPBench_img_public/{quoted}"
        download_file(url, dest)
        with Image.open(dest) as im:
            w, h = im.size
            mode = im.mode
        meta = mdp_cluster_and_meta(ip)
        dets = row.get("layout_dets", [])
        cats = collections.Counter(d.get("category_type") for d in dets if not d.get("ignore", False))
        return {
            "sample_id": fname,
            "image_path": ip,
            "local_image_rel": f"scratch/external_gt_data/datasets/mdpbench_vi/images/{fname}",
            "image_sha256": sha256_file(dest),
            "bytes": dest.stat().st_size,
            "width": w,
            "height": h,
            "mode": mode,
            "gt_width": row["page_info"].get("width"),
            "gt_height": row["page_info"].get("height"),
            "has_table": cats.get("table", 0) > 0,
            "table_count": cats.get("table", 0),
            "has_display_formula": cats.get("equation_isolated", 0) > 0,
            "formula_count": cats.get("equation_isolated", 0),
            "text_block_count": cats.get("text_block", 0),
            **meta,
        }

    records = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_dl, r) for r in vi_rows]
        for f in as_completed(futs):
            records.append(f.result())

    records.sort(key=lambda x: x["sample_id"])
    assert len(records) == 160, f"Expected 160 VI pages, got {len(records)}"

    manifest = {
        "schema_version": "ocr-extgt-manifest-v1",
        "benchmark_id": "EXT-02",
        "name": "MDPBench-Public-VI",
        "split": "public_vi_full",
        "dataset_repo": "https://huggingface.co/datasets/Delores-Lin/MDPBench",
        "dataset_revision": MDPBENCH_REV,
        "license": "Apache-2.0",
        "full_public_gt_file": "MDPBench_public.json",
        "full_public_gt_sha256": full_sha,
        "full_public_gt_bytes": full_size,
        "filtered_gt_rel": "scratch/external_gt_data/datasets/mdpbench_vi/MDPBench_vi_public.json",
        "filtered_gt_sha256": vi_sha,
        "sample_count": len(records),
        "digital_count": sum(1 for r in records if r["modality"] == "digital"),
        "photographed_count": sum(1 for r in records if r["modality"] == "photographed"),
        "clusters_count": len({r["cluster_id"] for r in records}),
        "doc_type_counts": dict(collections.Counter(r["doc_type"] for r in records)),
        "samples": records,
    }
    mpath = MANIFEST_ROOT / "ext02_mdpbench_vi_full160.json"
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[EXT-02] Locked {len(records)} Vietnamese pages -> {mpath}")
    return manifest, vi_rows


def sample_omnidocbench_strat100(all_rows: list[dict]) -> tuple[list[dict], dict]:
    rng = random.Random(SEED)

    def has_table(row: dict) -> bool:
        return any(d.get("category_type") == "table" and not d.get("ignore", False) for d in row.get("layout_dets", []))

    def has_formula(row: dict) -> bool:
        return any(d.get("category_type") == "equation_isolated" and not d.get("ignore", False) for d in row.get("layout_dets", []))

    def row_id(row: dict) -> str:
        return Path(row["page_info"]["image_path"]).name

    selected_ids: set[str] = set()
    selected_rows: list[dict] = []
    stratum_map: dict[str, str] = {}

    def pick(pool: list[dict], k: int, stratum_label: str) -> None:
        avail = [r for r in pool if row_id(r) not in selected_ids]
        avail.sort(key=row_id)
        if len(avail) <= k:
            chosen = avail
        else:
            chosen = rng.sample(avail, k)
        for r in chosen:
            rid = row_id(r)
            selected_ids.add(rid)
            selected_rows.append(r)
            stratum_map[rid] = stratum_label

    # Stratum B: English Hard Subset (n=15): 5 equation_hard, 6 table_hard, 4 layout_hard
    en_hard_eq = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "english" and r["page_info"]["page_attribute"].get("subset") == "equation_hard"]
    en_hard_tab = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "english" and r["page_info"]["page_attribute"].get("subset") == "table_hard"]
    en_hard_lay = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "english" and r["page_info"]["page_attribute"].get("subset") == "layout_hard"]
    pick(en_hard_eq, 5, "B_en_equation_hard")
    pick(en_hard_tab, 6, "B_en_table_hard")
    pick(en_hard_lay, 4, "B_en_layout_hard")

    # Stratum A: English General v1.5 (n=55)
    # Include EN research_report / note if present in v1.5 (or any EN), then stratify across the 7 remaining EN sources
    en_all = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "english"]
    en_v15 = [r for r in en_all if r["page_info"]["page_attribute"].get("subset") == "v1.5"]
    pick([r for r in en_all if r["page_info"]["page_attribute"].get("data_source") == "research_report"], 1, "A_en_research_report")
    pick([r for r in en_all if r["page_info"]["page_attribute"].get("data_source") == "note"], 1, "A_en_note")

    # Target per remaining EN sources (total 55 across Stratum A, ensuring table & formula & multi-column coverage):
    en_quotas = {
        "academic_literature": 10,
        "book": 8,
        "PPT2PDF": 8,
        "magazine": 7,
        "exam_paper": 7,
        "newspaper": 7,
        "colorful_textbook": 6,
    }
    for src, q in en_quotas.items():
        pool = [r for r in en_v15 if r["page_info"]["page_attribute"].get("data_source") == src]
        # Prefer up to 3 table pages and 2 formula pages in each source when available so module coverage is rich
        tab_pool = [r for r in pool if has_table(r)]
        form_pool = [r for r in pool if has_formula(r) and not has_table(r)]
        pick(tab_pool, min(3, q // 2, len(tab_pool)), f"A_en_{src}")
        rem = q - sum(1 for r in selected_rows if stratum_map[row_id(r)] == f"A_en_{src}")
        if rem > 0 and form_pool:
            pick(form_pool, min(2, rem, len(form_pool)), f"A_en_{src}")
        rem = q - sum(1 for r in selected_rows if stratum_map[row_id(r)] == f"A_en_{src}")
        if rem > 0:
            pick(pool, rem, f"A_en_{src}")

    # Top up Stratum A to 55 (total A+B = 70) if research_report/note was already picked in Stratum B
    stratum_a_cnt = sum(1 for v in stratum_map.values() if v.startswith("A_"))
    if stratum_a_cnt < 55:
        pick(en_v15, 55 - stratum_a_cnt, "A_en_topup")

    # Stratum C: Chinese & En-Ch Mixed (n=30):
    # 15 ZH research_report (financial/industry reports), 10 en_ch_mixed, 5 ZH general with tables
    zh_rr = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "simplified_chinese" and r["page_info"]["page_attribute"].get("data_source") == "research_report"]
    zh_rr_tab = [r for r in zh_rr if has_table(r)]
    pick(zh_rr_tab, 8, "C_zh_research_report")
    pick(zh_rr, 7, "C_zh_research_report")

    mix_all = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "en_ch_mixed"]
    pick([r for r in mix_all if has_table(r) or has_formula(r)], 5, "C_en_ch_mixed")
    pick(mix_all, 5, "C_en_ch_mixed")

    zh_other_tab = [r for r in all_rows if r["page_info"]["page_attribute"].get("language") == "simplified_chinese" and r["page_info"]["page_attribute"].get("data_source") != "research_report" and has_table(r)]
    pick(zh_other_tab, 5, "C_zh_general_table")

    assert len(selected_rows) == 100, f"Expected 100 sampled rows, got {len(selected_rows)}"
    return selected_rows, stratum_map


def acquire_omnidocbench() -> tuple[dict, list[dict]]:
    omni_dir = DATA_ROOT / "omnidocbench_v16"
    img_dir = omni_dir / "images"
    omni_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    full_json = omni_dir / "OmniDocBench.json"
    full_sha = sha256_file(full_json)
    all_rows = json.loads(full_json.read_text(encoding="utf-8"))

    sampled_rows, stratum_map = sample_omnidocbench_strat100(all_rows)
    sampled_rows.sort(key=lambda r: Path(r["page_info"]["image_path"]).name)

    sub_json = omni_dir / "OmniDocBench_strat100.json"
    sub_json.write_text(json.dumps(sampled_rows, ensure_ascii=False, indent=2), encoding="utf-8")
    sub_sha = sha256_file(sub_json)

    def _dl(row: dict) -> dict:
        ip = row["page_info"]["image_path"]
        fname = Path(ip).name
        dest = img_dir / fname
        quoted = urllib.parse.quote(ip)
        url = f"https://huggingface.co/datasets/opendatalab/OmniDocBench/resolve/{OMNIDOC_REV}/images/{quoted}"
        download_file(url, dest)
        with Image.open(dest) as im:
            w, h = im.size
            mode = im.mode
        pa = row["page_info"].get("page_attribute", {})
        dets = [d for d in row.get("layout_dets", []) if not d.get("ignore", False)]
        cats = collections.Counter(d.get("category_type") for d in dets)
        return {
            "sample_id": fname,
            "image_path": ip,
            "local_image_rel": f"scratch/external_gt_data/datasets/omnidocbench_v16/images/{fname}",
            "image_sha256": sha256_file(dest),
            "bytes": dest.stat().st_size,
            "width": w,
            "height": h,
            "mode": mode,
            "gt_width": row["page_info"].get("width"),
            "gt_height": row["page_info"].get("height"),
            "stratum": stratum_map[fname],
            "language": pa.get("language"),
            "data_source": pa.get("data_source"),
            "layout": pa.get("layout"),
            "subset": pa.get("subset"),
            "has_table": cats.get("table", 0) > 0,
            "table_count": cats.get("table", 0),
            "has_display_formula": cats.get("equation_isolated", 0) > 0,
            "formula_count": cats.get("equation_isolated", 0),
            "text_block_count": cats.get("text_block", 0),
        }

    records = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(_dl, r) for r in sampled_rows]
        for f in as_completed(futs):
            records.append(f.result())

    records.sort(key=lambda x: x["sample_id"])
    assert len(records) == 100

    manifest = {
        "schema_version": "ocr-extgt-manifest-v1",
        "benchmark_id": "EXT-01",
        "name": "OmniDocBench-v1.6-Strat100",
        "split": "stratified_100_seed_20261201",
        "sampling_seed": SEED,
        "dataset_repo": "https://huggingface.co/datasets/opendatalab/OmniDocBench",
        "dataset_revision": OMNIDOC_REV,
        "evaluator_repo": "https://github.com/opendatalab/OmniDocBench",
        "evaluator_commit": "ea2d138c7d2e185feb71ef8014e97d7206820b34",
        "full_gt_file": "OmniDocBench.json",
        "full_gt_sha256": full_sha,
        "subset_gt_rel": "scratch/external_gt_data/datasets/omnidocbench_v16/OmniDocBench_strat100.json",
        "subset_gt_sha256": sub_sha,
        "sample_count": len(records),
        "language_counts": dict(collections.Counter(r["language"] for r in records)),
        "stratum_counts": dict(collections.Counter(r["stratum"] for r in records)),
        "layout_counts": dict(collections.Counter(r["layout"] for r in records)),
        "source_counts": dict(collections.Counter(r["data_source"] for r in records)),
        "pages_with_table": sum(1 for r in records if r["has_table"]),
        "pages_with_formula": sum(1 for r in records if r["has_display_formula"]),
        "samples": records,
    }
    mpath = MANIFEST_ROOT / "ext01_omnidocbench_v16_strat100.json"
    mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[EXT-01] Locked {len(records)} OmniDocBench v1.6 pages -> {mpath}")
    return manifest, sampled_rows


def build_pilot_and_ablation_manifests(
    mdp_manifest: dict, mdp_rows: list[dict], omni_manifest: dict, omni_rows: list[dict]
) -> None:
    rng = random.Random(SEED + 1)

    # Pilot 24p: 12 MDPBench vi (6 digital + 6 photo) + 12 OmniDocBench (8 EN general + 2 EN hard + 2 ZH/mixed)
    mdp_dig = [s for s in mdp_manifest["samples"] if s["modality"] == "digital"]
    mdp_pho = [s for s in mdp_manifest["samples"] if s["modality"] == "photographed"]
    # Ensure at least one financialreport, one table, one formula in pilot
    p_dig = []
    for want in [
        lambda s: s["doc_type"] == "financialreport",
        lambda s: s["has_table"],
        lambda s: s["has_display_formula"],
    ]:
        cand = next((s for s in mdp_dig if want(s) and s["sample_id"] not in {x["sample_id"] for x in p_dig}), None)
        if cand:
            p_dig.append(cand)
    rem_dig = [s for s in mdp_dig if s["sample_id"] not in {x["sample_id"] for x in p_dig}]
    p_dig.extend(rng.sample(rem_dig, 6 - len(p_dig)))

    p_pho = []
    for want in [
        lambda s: s["doc_type"] == "financialreport",
        lambda s: s["has_table"],
        lambda s: s["has_display_formula"],
    ]:
        cand = next((s for s in mdp_pho if want(s) and s["sample_id"] not in {x["sample_id"] for x in p_pho}), None)
        if cand:
            p_pho.append(cand)
    rem_pho = [s for s in mdp_pho if s["sample_id"] not in {x["sample_id"] for x in p_pho}]
    p_pho.extend(rng.sample(rem_pho, 6 - len(p_pho)))

    omni_en_gen = [s for s in omni_manifest["samples"] if s["stratum"].startswith("A_en")]
    omni_en_hard = [s for s in omni_manifest["samples"] if s["stratum"].startswith("B_en")]
    omni_c = [s for s in omni_manifest["samples"] if s["stratum"].startswith("C_")]

    p_omni = []
    for pool, k in [(omni_en_gen, 8), (omni_en_hard, 2), (omni_c, 2)]:
        # Include table & formula pages
        chosen = []
        t = next((s for s in pool if s["has_table"]), None)
        if t:
            chosen.append(t)
        f = next((s for s in pool if s["has_display_formula"] and s["sample_id"] not in {x["sample_id"] for x in chosen}), None)
        if f and len(chosen) < k:
            chosen.append(f)
        rem = [s for s in pool if s["sample_id"] not in {x["sample_id"] for x in chosen}]
        chosen.extend(rng.sample(rem, k - len(chosen)))
        p_omni.extend(chosen)

    pilot_manifest = {
        "schema_version": "ocr-extgt-pilot-manifest-v1",
        "purpose": "24-page technical smoke test (EGT-03); NOT reported as full benchmark score",
        "seed": SEED + 1,
        "mdpbench_vi_samples": sorted(p_dig + p_pho, key=lambda x: x["sample_id"]),
        "omnidocbench_v16_samples": sorted(p_omni, key=lambda x: x["sample_id"]),
    }
    (MANIFEST_ROOT / "pilot_24p.json").write_text(json.dumps(pilot_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Filtered pilot GT JSONs
    p_mdp_ids = {s["sample_id"] for s in pilot_manifest["mdpbench_vi_samples"]}
    p_omni_ids = {s["sample_id"] for s in pilot_manifest["omnidocbench_v16_samples"]}
    (DATA_ROOT / "mdpbench_vi" / "MDPBench_vi_pilot12.json").write_text(
        json.dumps([r for r in mdp_rows if Path(r["page_info"]["image_path"]).name in p_mdp_ids], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (DATA_ROOT / "omnidocbench_v16" / "OmniDocBench_pilot12.json").write_text(
        json.dumps([r for r in omni_rows if Path(r["page_info"]["image_path"]).name in p_omni_ids], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Ablation 30p (RQ3): 20 MDPBench vi (10 digital + 10 photo) + 10 OmniDocBench EN (with tables/formulas/multi-col)
    rng_abl = random.Random(SEED + 2)
    a_dig = []
    for want in [
        lambda s: s["doc_type"] == "financialreport",
        lambda s: s["has_table"],
        lambda s: s["has_display_formula"],
    ]:
        for s in mdp_dig:
            if want(s) and s["sample_id"] not in {x["sample_id"] for x in a_dig} and len(a_dig) < 6:
                a_dig.append(s)
    rem_dig = [s for s in mdp_dig if s["sample_id"] not in {x["sample_id"] for x in a_dig}]
    a_dig.extend(rng_abl.sample(rem_dig, 10 - len(a_dig)))

    a_pho = []
    for want in [
        lambda s: s["doc_type"] == "financialreport",
        lambda s: s["has_table"],
        lambda s: s["has_display_formula"],
    ]:
        for s in mdp_pho:
            if want(s) and s["sample_id"] not in {x["sample_id"] for x in a_pho} and len(a_pho) < 5:
                a_pho.append(s)
    rem_pho = [s for s in mdp_pho if s["sample_id"] not in {x["sample_id"] for x in a_pho}]
    a_pho.extend(rng_abl.sample(rem_pho, 10 - len(a_pho)))

    omni_en_all = [s for s in omni_manifest["samples"] if s["language"] == "english"]
    a_omni = []
    for want in [
        lambda s: s["has_table"] and s["stratum"].startswith("B_"),
        lambda s: s["has_table"],
        lambda s: s["has_display_formula"],
        lambda s: s["layout"] in ("double_column", "three_column"),
    ]:
        for s in omni_en_all:
            if want(s) and s["sample_id"] not in {x["sample_id"] for x in a_omni} and len(a_omni) < 7:
                a_omni.append(s)
    rem_omni = [s for s in omni_en_all if s["sample_id"] not in {x["sample_id"] for x in a_omni}]
    a_omni.extend(rng_abl.sample(rem_omni, 10 - len(a_omni)))

    abl_manifest = {
        "schema_version": "ocr-extgt-ablation-manifest-v1",
        "purpose": "Locked 30-page paired subset for RQ3 single-variable ablations",
        "seed": SEED + 2,
        "mdpbench_vi_samples": sorted(a_dig + a_pho, key=lambda x: x["sample_id"]),
        "omnidocbench_en_samples": sorted(a_omni, key=lambda x: x["sample_id"]),
    }
    (MANIFEST_ROOT / "ablation_paired_30p.json").write_text(json.dumps(abl_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    a_mdp_ids = {s["sample_id"] for s in abl_manifest["mdpbench_vi_samples"]}
    a_omni_ids = {s["sample_id"] for s in abl_manifest["omnidocbench_en_samples"]}
    (DATA_ROOT / "mdpbench_vi" / "MDPBench_vi_ablation20.json").write_text(
        json.dumps([r for r in mdp_rows if Path(r["page_info"]["image_path"]).name in a_mdp_ids], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (DATA_ROOT / "omnidocbench_v16" / "OmniDocBench_ablation10.json").write_text(
        json.dumps([r for r in omni_rows if Path(r["page_info"]["image_path"]).name in a_omni_ids], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("[EGT-01] Locked pilot_24p.json and ablation_paired_30p.json")


def main() -> int:
    MANIFEST_ROOT.mkdir(parents=True, exist_ok=True)
    mdp_manifest, mdp_rows = acquire_mdpbench_vi()
    omni_manifest, omni_rows = acquire_omnidocbench()
    build_pilot_and_ablation_manifests(mdp_manifest, mdp_rows, omni_manifest, omni_rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
