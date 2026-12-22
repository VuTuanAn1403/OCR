"""Package external benchmark images into verified 1-page image-only PDFs (no GT, no text layer)."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

from PIL import Image
import pymupdf

ROOT = Path(__file__).resolve().parents[3]
DPI = 180


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_stem(name: str, max_len: int = 40) -> str:
    s = Path(name).stem
    s = re.sub(r"[^A-Za-z0-9_-]+", "_", s).strip("_")
    return s[:max_len] or "page"


def make_opaque_png_bytes(image_path: Path) -> tuple[bytes, int, int, bool, str, str]:
    orig_sha = sha256_file(image_path)
    with Image.open(image_path) as im:
        has_alpha = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
        if has_alpha:
            rgba = im.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            rgb = bg
        else:
            rgb = im.convert("RGB")
        w, h = rgb.size
        # Check if we can embed original JPEG/PNG bytes directly when already opaque RGB
        if not has_alpha and image_path.suffix.lower() in (".jpg", ".jpeg", ".png") and im.mode in ("RGB", "L"):
            raw = image_path.read_bytes()
            embed_sha = orig_sha
            # Still verify PyMuPDF can open and decode without alpha
            pm = pymupdf.Pixmap(raw)
            if not pm.alpha and (pm.width, pm.height) == (w, h):
                return raw, w, h, False, orig_sha, embed_sha
        import io
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
        raw = buf.getvalue()
        return raw, w, h, has_alpha, orig_sha, sha256_bytes(raw)


def verify_pdf_one_page(pdf_path: Path, expected_w: int, expected_h: int) -> dict:
    with pymupdf.open(pdf_path) as pdf:
        if len(pdf) != 1:
            raise ValueError(f"Expected 1 page in {pdf_path}, got {len(pdf)}")
        page = pdf[0]
        imgs = page.get_images(full=True)
        if page.rotation != 0 or page.get_text() or page.get_drawings() or page.first_annot is not None or len(imgs) != 1:
            raise ValueError(f"PDF invariant violated in {pdf_path}")
        if imgs[0][1] != 0 or any(pdf.xref_get_key(imgs[0][0], k)[0] != "null" for k in ("Mask", "SMask")):
            raise ValueError(f"PDF mask invariant violated in {pdf_path}")
        pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(pdf, imgs[0][0]))
        if (pix.width, pix.height) != (expected_w, expected_h):
            raise ValueError(f"Embedded image size mismatch in {pdf_path}: {(pix.width, pix.height)} != {(expected_w, expected_h)}")
        return {
            "embedded_width": pix.width,
            "embedded_height": pix.height,
            "embedded_rgb_sha256": sha256_bytes(pix.samples),
        }


def build_pdf_set(samples: list[dict], prefix: str, out_dir: Path, map_path: Path, *, dpi: int = DPI) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    mappings = []
    for idx, s in enumerate(samples, start=1):
        img_path = ROOT / s["local_image_rel"]
        doc_id = f"{prefix}_{idx:04d}_{safe_stem(s['sample_id'])}"
        pdf_path = out_dir / f"{doc_id}.pdf"
        raw_img, w, h, alpha_flat, orig_sha, embed_sha = make_opaque_png_bytes(img_path)
        if not pdf_path.is_file():
            with pymupdf.open() as pdf:
                page = pdf.new_page(width=w * 72.0 / dpi, height=h * 72.0 / dpi)
                page.insert_image(page.rect, stream=raw_img)
                pdf_bytes = pdf.tobytes(garbage=4, deflate=True, no_new_id=True)
            pdf_path.write_bytes(pdf_bytes)
        proof = verify_pdf_one_page(pdf_path, w, h)
        mappings.append({
            "doc_id": doc_id,
            "pdf_name": pdf_path.name,
            "pdf_rel": pdf_path.relative_to(ROOT).as_posix(),
            "pdf_sha256": sha256_file(pdf_path),
            "sample_id": s["sample_id"],
            "local_image_rel": s["local_image_rel"],
            "orig_image_sha256": orig_sha,
            "embed_image_sha256": embed_sha,
            "alpha_flattened": alpha_flat,
            "width": w,
            "height": h,
            "dpi": dpi,
            "benchmark_id": s.get("benchmark_id") or ("EXT-02" if prefix.startswith("ext02") or s["sample_id"].startswith("vi_") else "EXT-01"),
            **proof,
        })
    payload = {
        "schema_version": "ocr-extgt-pdf-map-v1",
        "prefix": prefix,
        "dpi": dpi,
        "count": len(mappings),
        "alpha_flattened_count": sum(1 for m in mappings if m["alpha_flattened"]),
        "items": mappings,
    }
    map_path.parent.mkdir(parents=True, exist_ok=True)
    map_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[prepare_image_pdfs] {prefix}: packaged {len(mappings)} PDFs (alpha_flattened={payload['alpha_flattened_count']}) -> {out_dir}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", choices=("pilot", "ext02", "ext01", "ablation", "all"), default="all")
    args = parser.parse_args()

    mroot = ROOT / "research" / "external_gt" / "manifests"
    inroot = ROOT / "scratch" / "external_gt_data" / "inputs"

    if args.target in ("ext02", "all"):
        m = json.loads((mroot / "ext02_mdpbench_vi_full160.json").read_text(encoding="utf-8"))
        build_pdf_set(m["samples"], "ext02", inroot / "mdpbench_vi_pdfs", mroot / "ext02_pdf_map.json")

    if args.target in ("ext01", "all"):
        m = json.loads((mroot / "ext01_omnidocbench_v16_strat100.json").read_text(encoding="utf-8"))
        build_pdf_set(m["samples"], "ext01", inroot / "omnidocbench_v16_pdfs", mroot / "ext01_pdf_map.json")

    if args.target in ("pilot", "all"):
        pm = json.loads((mroot / "pilot_24p.json").read_text(encoding="utf-8"))
        mdp_s = [dict(s, benchmark_id="EXT-02") for s in pm["mdpbench_vi_samples"]]
        omni_s = [dict(s, benchmark_id="EXT-01") for s in pm["omnidocbench_v16_samples"]]
        build_pdf_set(mdp_s + omni_s, "pilot", inroot / "pilot_pdfs", mroot / "pilot_pdf_map.json")

    if args.target in ("ablation", "all"):
        am = json.loads((mroot / "ablation_paired_30p.json").read_text(encoding="utf-8"))
        mdp_s = [dict(s, benchmark_id="EXT-02") for s in am["mdpbench_vi_samples"]]
        omni_s = [dict(s, benchmark_id="EXT-01") for s in am["omnidocbench_en_samples"]]
        build_pdf_set(mdp_s + omni_s, "abl", inroot / "ablation_pdfs", mroot / "ablation_pdf_map.json")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
