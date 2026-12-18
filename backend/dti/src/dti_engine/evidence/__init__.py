"""Conservative row reconstruction. Never rewrite OCR or invent coordinates."""

import re
from collections import defaultdict


def coords(cell):
    return cell.get("bbox") if cell.get("bbox_source") == "cell" else None


def union(boxes):
    a = [b for b in boxes if b and len(b) == 4]
    if not a:
        return None
    return [min(b[0] for b in a), min(b[1] for b in a), max(b[2] for b in a), max(b[3] for b in a)]


def table_rows(table, preceding):
    lines = defaultdict(list)
    for c in table["cells"]:
        if c["text_raw"].strip():
            lines[c["row"]].append(c)
    heads = {}
    for r, cells in sorted(lines.items()):
        for c in cells:
            is_header = c.get("column_header")
            if is_header is True or (
                is_header is None
                and r == 0
                and len(lines) > 1
                and re.search(
                    r"^(?:năm )?20\d\d$|chỉ tiêu|hạng mục|nội dung|đơn vị tính|số tiền",
                    c["text_raw"].strip(),
                    re.I,
                )
            ):
                for col in range(c["col"], c["col"] + c["col_span"]):
                    heads.setdefault(col, []).append(c)
    for r, cells in sorted(lines.items()):
        parts = []
        refs = []
        for c in sorted(cells, key=lambda x: x["col"]):
            h = [a for a in heads.get(c["col"], []) if a["row"] < r]
            label = " / ".join(x["text_raw"] for x in h)
            parts.append((label + " = " if label else "") + c["text_corrected"])
            refs.append(
                dict(
                    id=f"{table['table_id']}:r{r}:c{c['col']}",
                    row=r,
                    col=c["col"],
                    raw=c["text_raw"],
                    bbox=coords(c),
                    header=label,
                    header_boxes=[coords(x) for x in h],
                    inferred=any(x.get("column_header") is None for x in h),
                    row_header=c.get("row_header"),
                    review=c.get("needs_review", False),
                )
            )
        yield dict(
            id=f"{table['table_id']}:r{r}",
            text=" | ".join(parts),
            raw=" | ".join(c["raw"] for c in refs),
            cells=refs,
            bbox=union(c["bbox"] for c in refs),
            unit=preceding,
            engine=table["engine"],
            review=bool(
                table.get("needs_review")
                or any(c["review"] or not c["bbox"] or c["inferred"] for c in refs)
            ),
        )
