import re
from collections import Counter, defaultdict

from ..evidence import table_rows


def extract(doc, ex, validation, total):
    pages = ex["pages"]
    if not doc.get("chunks") or [p["page"] for p in pages] != list(range(1, total + 1)):
        raise ValueError("Nguồn rỗng hoặc thiếu trang")
    items = {(p["page"], i["id"]): i for p in pages for i in p["items"]}
    tables = {t["chunk_id"]: t for t in doc["tables"]}
    geometry = [
        {k: p[k] for k in ("page", "width", "height", "transforms", "coordinate_space")} for p in pages
    ]
    warnings = defaultdict(list)
    for w in validation.get("warnings", []):
        m = re.match(r"Page (\d+): (.+)", str(w))
        if m and ("without OCR text" in w or "kept out of the text" in w):
            warnings[int(m[1])].append(m[2])
    for p in pages:
        if p.get("rejected_ocr_lines"):
            warnings[p["page"]].append("Có dòng bị OCR loại")
    rows = []
    chunks = {ch["chunk_id"]: ch for ch in doc["chunks"]}
    for ch in doc["chunks"]:
        if ch["type"] not in ("paragraph", "list_item", "table"):
            continue
        for s in ch["spans"]:
            page = s["page"]
            refs = [items[(page, b)] for b in s["block_ids"]]
            src = refs[0]
            cols = set(i.get("column_id") for i in refs)
            base = dict(
                page=page,
                section=ch["section_id"],
                kind=ch["type"],
                blocks=s["block_ids"],
                sources=[i.get("source_id") for i in refs],
                order=src.get("reading_order_index"),
                column=src.get("column_id"),
                group=src.get("article_group_id"),
                multi=len(cols) > 1,
            )
            if ch["type"] == "table":
                tb = tables[ch["chunk_id"]]
                cap = tb.get("caption") or {}
                unit_id = cap.get("unit_chunk_id")
                unit = None
                if unit_id in chunks:
                    u = chunks[unit_id]
                    unit = dict(
                        text=u["text_raw"], id=unit_id, bbox=u["spans"][0]["bbox"], inferred=False
                    )
                elif s.get("bbox"):
                    for u in reversed(rows[-2:]):
                        if (
                            u["page"] != page
                            or u["kind"] == "table"
                            or u["column"] != base["column"]
                            or not u["bbox"]
                        ):
                            break
                        if (
                            0 <= s["bbox"][1] - u["bbox"][3] < 65
                            and len(u["raw"]) < 110
                            and re.search(
                                r"đơn vị tính|đvt|triệu đồng|tỷ đồng|năm 20\d\d", u["raw"], re.I
                            )
                        ):
                            unit = dict(text=u["raw"], id=u["id"], bbox=u["bbox"], inferred=True)
                            break
                rows.extend({**base, **row} for row in table_rows(tb, unit))
            else:
                split = len(ch["spans"]) > 1 or len(cols) > 1
                for group in [[i] for i in refs] if split else [refs]:
                    first = group[0]
                    if first.get("visibility") == "suppressed":
                        continue
                    raw = first["text_raw"] if split else ch["text_raw"]
                    if not raw.strip():
                        continue
                    rows.append(
                        dict(
                            base,
                            id=first["id"] if split else ch["chunk_id"],
                            raw=raw,
                            text=first["text_corrected"] if split else ch["text_corrected"],
                            bbox=first["bbox"] if split else s["bbox"],
                            blocks=[i["id"] for i in group],
                            sources=[i.get("source_id") for i in group],
                            review=bool(ch["needs_review"] or any(i.get("needs_review") for i in group)),
                        )
                    )
    if not rows:
        raise ValueError("Không còn chữ đọc được")
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Trùng mã đoạn dẫn chứng OCR")
    by_page = Counter(r["page"] for r in rows)
    for p in pages:
        if not by_page[p["page"]]:
            warnings[p["page"]].append("Trang không có đoạn chữ hoặc bảng đọc được")
    return rows, geometry, dict(sorted(warnings.items()))


def same_flow(a, b):
    if a["kind"] == "table" or b["kind"] == "table" or a["multi"] or b["multi"]:
        return False
    if any(a[k] != b[k] for k in ("page", "section", "group", "column")):
        return False
    if not a["group"] or not a["bbox"] or not b["bbox"] or a["order"] is None or b["order"] is None:
        return False
    if abs(b["order"] - a["order"]) > max(len(a["blocks"]), len(b["blocks"])):
        return False
    x, y = a["bbox"], b["bbox"]
    return min(x[2], y[2]) > max(x[0], y[0]) and max(x[1] - y[3], y[1] - x[3]) < 50


def context(rows, i):
    chosen = [i]
    count = len(rows[i]["raw"].split())
    for step in range(1, 10):
        for direction in (-1, 1):
            j = i + direction * step
            if count >= 150 or j < 0 or j >= len(rows) or j - direction not in chosen:
                continue
            if not same_flow(rows[j - direction], rows[j]):
                continue
            n = len(rows[j]["raw"].split())
            if count + n <= 300:
                chosen.append(j)
                count += n
    return [rows[j]["id"] for j in sorted(chosen)]
