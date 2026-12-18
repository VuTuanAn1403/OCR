"""Read-only OCR runtime. Request paths come from the trusted backend."""

import base64
import json
import math
import sys
from contextlib import ExitStack, redirect_stdout
from pathlib import Path

# Use the V8 source tree selected by the backend for this supervisor.
# ruff: noqa: E402
sys.path[:0] = [str(Path.cwd() / "src"), str(Path.cwd())]

import pymupdf
from ocr_document.source_identity import valid_bbox
from ocr_keywords.contract import dictionary_snapshot, validate_snapshot
from ocr_pdf_io.document_view import processing_pdf
from ocr_pipeline.analysis_run import discover_sources, verify_source
from ocr_runtime.paths import default_keywords_path


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def verify(req):
    folder = Path(req["path"])
    if (folder / "source.json").exists():
        claimed = Path(read(folder / "source.json")["extraction"]["source_dir"]).resolve()
        if not any(claimed.is_relative_to(Path(root)) for root in req["roots"]):
            raise ValueError("Extraction gốc chưa được đăng ký")
    verified = verify_source(folder)
    kw = read(folder / "keyword_counts.json")
    file = folder.parent / "keyword_dictionary.snapshot.json"
    snapshot = read(file) if file.is_file() else dictionary_snapshot(default_keywords_path())
    validate_snapshot(snapshot)
    if (
        kw["identity"]["dictionary_sha256"] != snapshot["snapshot_sha256"]
        or kw["identity"]["result_md_sha256"] != verified["result_md_sha256"]
    ):
        raise ValueError("Từ điển hoặc văn bản đếm không trùng khớp")
    verified["dictionary"] = {r["id"]: r["keyword"] for r in snapshot["canonical_keywords"]}
    verified["files"] = read(Path(verified["source_dir"]) / "ocr_receipt.json")["files"]
    verified["counted_files"] = read(folder / "COMPLETED.json")["files"]
    return verified


view_stack = ExitStack()
view_key = None


def render(req):
    global view_key, pdf, view
    path = Path(req["pdf"])
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns, req["sha"], req["policy"])
    if view_key != key:
        view_stack.close()
        view_key = None
        pdf, view = view_stack.enter_context(
            processing_pdf(path, req["policy"], expected_sha256=req["sha"])
        )
        view_key = key
    if req.get("view") and req["view"] != view["view_pdf_sha256"]:
        raise ValueError("Bản dựng PDF khác bản OCR")
    if req["op"] == "page_texts":
        # Read the verified PDF view directly, never synthesize a text layer from OCR.
        out = {}
        for key, geom, bbox in req["regions"]:
            page = pdf[geom["page"] - 1]
            # Only clip when the unrotated PDF coordinates are the OCR coordinates.
            box = None
            if (
                bbox
                and valid_bbox(bbox)
                and not geom.get("transforms")
                and not page.rotation
                and geom["coordinate_space"] == "pdf_points_top_left"
                and abs(page.rect.width - geom["width"]) < 0.2
                and abs(page.rect.height - geom["height"]) < 0.2
            ):
                box = pymupdf.Rect(bbox) & page.rect
            text = page.get_text("text", clip=box)
            out[key] = [text if len(text) <= 200_000 else None, bool(box)]
        return out
    info = req["geometry"]
    page = pdf[info["page"] - 1]
    initial = page.rotation
    try:
        ts = info["transforms"]
        if (
            info["coordinate_space"] == "pdf_points_top_left_rotated"
            and len(ts) == 1
            and ts[0].get("op") == "rotate"
            and ts[0].get("degrees") in (90, 180, 270)
        ):
            page.set_rotation((initial + ts[0]["degrees"]) % 360)
        elif info["coordinate_space"] != "pdf_points_top_left" or ts:
            raise ValueError("Phép biến đổi trang chưa được hỗ trợ")
        rect = page.rect
        aligned = abs(rect.width - info["width"]) <= 0.2 and abs(rect.height - info["height"]) <= 0.2
        if req.get("bbox") is not None:
            if not aligned or not valid_bbox(req["bbox"]):
                raise ValueError("Không khớp tọa độ, hãy xem trang đầy đủ")
            box = pymupdf.Rect(req["bbox"]) & rect
            if box.is_empty:
                raise ValueError("Vùng ngoài trang")
            pad = 2 if req["crop"] == "target" else 20
            rect = (box + (-pad, -pad, pad, pad)) & rect
        scale = min(req["dpi"] / 72, math.sqrt(6000000 / rect.get_area()))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=rect, alpha=False)
        return {"png": base64.b64encode(pix.tobytes("png")).decode(), "aligned": aligned}
    finally:
        page.set_rotation(initial)


def run(req):
    if req["op"] == "verify":
        return verify(req)
    if req["op"] == "discover":
        return discover_sources([Path(req["path"])])
    if req["op"] in ("render", "page_texts"):
        return render(req)
    raise ValueError("Unknown command")


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            with redirect_stdout(sys.stderr):
                result = run(json.loads(line))
            reply = {"data": result}
        except Exception as exc:
            reply = {"error": str(exc)}
        print(json.dumps(reply, ensure_ascii=False), flush=True)
    view_stack.close()
