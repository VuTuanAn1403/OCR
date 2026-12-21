"""Read-only diagnostics for MP. These checks never replace the saved DTI scores."""

import json
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from dti_engine.contracts import CODE_HASH, CONFIG_HASH, IND, fold, norm
from dti_engine.retrieval import assess
from dti_engine.scoring import EXCLUDE, OTHER, score
from dti_engine.weighting import make, totals

from ..core import dump, read

LEXICON = read(Path(__file__).with_name("mp_terms.json"))
TYPES = ("TECH_SYS", "ORG_ROLE", "PLAN_KW", "METRIC_NUM")
TERM = re.compile(
    "|".join(
        rf"(?P<{name}>(?<!\w)(?:"
        + "|".join(re.escape(t).replace(r"\ ", r"\s+") for t in sorted(terms, key=len, reverse=True))
        + r")(?!\w))"
        for name, terms in LEXICON.items()
    )
    + r"|(?P<METRIC_NUM>(?<![\w.,])\d{1,12}(?:[.,]\d{1,12}){0,5}\s*(?:%|"
    r"(?:(?:tỷ|tỉ|triệu|nghìn|ngàn)\s*)?(?:đồng|vnd|usd|người dùng|khách hàng|giao dịch|"
    r"lượt|đơn hàng|bản ghi|tài khoản|nhân viên|kỹ sư|chứng từ|quy trình|chi nhánh|giờ|"
    r"tài liệu|sáng kiến|trạm|hệ thống|tb|gb|pb)\b))",
    re.I,
)
FINANCE = re.compile(
    r"\b(?:nguyên giá|khấu hao|hao mòn|số dư đầu kỳ|số dư cuối kỳ|tài sản cố định|"
    r"lợi nhuận sau thuế|thuế thu nhập doanh nghiệp|nợ phải trả|bảng cân đối kế toán)\b"
)


def preview_text(req):
    """Unverified plain text preview. No PDF, assessment ID or database records are created."""
    rows = []
    page = 1
    for i, line in enumerate(req.text.splitlines(), 1):
        text = line.strip()
        marker = re.fullmatch(r"(?:-+|#+|<!--)?\s*(?:trang|page)\s+(\d{1,6})\s*(?:-+|-->)?", text, re.I)
        if marker:
            page = max(1, int(marker[1]))
            continue
        if not text:
            continue
        if len(text) > 1600:
            parts = re.split(r"(?<=[.!?;])\s+", text)
        else:
            parts = [text]
        for part in parts:
            if len(part) > 1600:
                raise ValueError(
                    f"Dòng {i} quá dài. Hãy tách thành các câu ngắn hơn hoặc dùng OCR đầy đủ"
                )
            rows.append(
                dict(
                    id=str(len(rows)),
                    page=page,
                    line=i,
                    raw=part,
                    text=part,
                    kind="paragraph",
                    multi=True,
                    review=True,
                )
            )
            if len(rows) > 12000:
                raise ValueError("Văn bản quá dài để xem thử. Hãy chọn nguồn OCR có biên nhận")
    if not rows:
        raise ValueError("Cần nội dung văn bản")
    scores = assess(rows, req.year, dict(approved=[], keywords=[]), req.industry)
    for hint in scores.values():
        for item in hint["evidence"]:
            r = rows[int(item["id"])]
            item.update(line=r["line"], quote=r["raw"])
    weights = make()
    result = totals({k: h["score"] for k, h in scores.items()}, weights)
    return dict(
        mode="TEXT_PREVIEW",
        verified=False,
        year=req.year,
        industry=req.industry,
        weights=weights,
        rows=len(rows),
        scores=scores,
        machine=result,
        code_hash=CODE_HASH,
        config_hash=CONFIG_HASH,
    )


def entities(raw):
    """Split using exact strings so the browser can render marks without HTML or offset conversion."""
    parts = []
    pos = 0
    for match in TERM.finditer(raw):
        word = match.group()
        if word.casefold() in {"ai", "bi", "mes", "sap", "soc"} and word != word.upper():
            continue
        if match.start() > pos:
            parts.append([None, raw[pos : match.start()]])
        parts.append([match.lastgroup, word])
        pos = match.end()
    if pos < len(raw):
        parts.append([None, raw[pos:]])
    return parts


def tags(parts):
    return list(dict.fromkeys(kind for kind, _ in parts if kind))


@lru_cache(maxsize=4)
def index_rows(file, stamp, codes):
    # The corpus for each report ID is immutable. Only keep lightweight search data in this cache.
    from . import corpus

    refs = defaultdict(list)
    for code, eid in codes:
        refs[eid].append(code)
    result = []
    counts = Counter()
    for eid, row in corpus(file).items():
        raw = row["raw"]
        t = norm(raw)
        labels = tags(entities(raw))
        if refs.get(eid):
            kind = "candidate"
        elif EXCLUDE.search(t) or OTHER.search(t) or FINANCE.search(t):
            kind = "noise"
        else:
            kind = "other"
        counts[kind] += 1
        if row.get("review"):
            counts["warning"] += 1
        result.append((eid, row["page"], fold(t), kind, labels, refs.get(eid, [])))
    return result, dict(counts)


def segments(app, record, query, group, entity, code, page, offset, limit):
    if entity and entity not in TYPES or code and code not in IND:
        raise ValueError("Bộ lọc chỉ báo hoặc thực thể không hợp lệ")
    p = record["payload"]
    if page and page > p["pages"]:
        raise ValueError("Trang ngoài báo cáo")
    pairs = tuple((k, e["id"]) for k, h in p["scores"].items() for e in h["evidence"])
    rid = record["id"]
    rows = app.rows(rid)
    file = app.s.evidence / (rid + ".json.gz")
    indexed, counts = index_rows(file, file.stat().st_mtime_ns, pairs)
    q = fold(norm(query))
    total = 0
    items = []
    for eid, n, searchable, kind, labels, refs in indexed:
        if (
            (page and page != n)
            or (q and q not in searchable)
            or (entity and entity not in labels)
            or (code and code not in refs)
            or (group == "warning" and not rows[eid].get("review"))
            or (group not in ("all", "warning") and group != kind)
        ):
            continue
        if offset <= total < offset + limit:
            r = rows[eid]
            items.append(
                dict(
                    id=eid,
                    page=n,
                    kind=r["kind"],
                    group=kind,
                    review=bool(r.get("review")),
                    codes=refs,
                    parts=entities(r["raw"]),
                )
            )
        total += 1
    return dict(id=rid, total=total, counts=counts, size=len(rows), offset=offset, items=items)


@lru_cache(maxsize=4)
def native_pages(worker, path, sha, policy, view, request):
    regions = json.loads(request)
    out = {}
    for i in range(0, len(regions), 8):
        result = worker.ask(
            "page_texts", pdf=str(path), sha=sha, policy=policy, view=view, regions=regions[i : i + 8]
        )
        for key, (raw, clipped) in result.items():
            clean = norm(raw or "")
            if len(clean) >= 10 and "\ufffd" not in clean and sum(ch.isalpha() for ch in clean) >= 5:
                out[key] = (raw, clipped)
    return out


def unit_risk(row):
    """Flag ambiguous monetary units without converting any value."""
    if not row or not row.get("cells"):
        return False
    unit = row.get("unit") or {}
    text = norm(unit.get("text") or "")
    pattern = r"\b(?:(?:nghìn|ngàn|triệu|tỷ|tỉ)\s+)?(?:đồng|vnd)\b"
    headers = [norm(c.get("header") or "") for c in row["cells"] if re.search(r"\d", c.get("raw") or "")]
    explicit = set(re.findall(pattern, text))
    units = explicit.union(*(re.findall(pattern, h) for h in headers))
    return bool(
        unit.get("inferred")
        or not explicit
        or len(units) != 1
        or any(re.search(r"\b(?:usd|eur|cổ phiếu|người)\b|%", h) for h in [text, *headers])
    )


def uncertain_cells(row):
    """Touching edges are not an overlap. Never infer missing cell text or coordinates."""
    boxes = []
    for cell in row.get("cells") or []:
        box = cell.get("bbox")
        if not box or len(box) != 4 or not (cell.get("raw") or "").strip():
            return True
        left, top, right, bottom = box
        if (
            left >= right
            or top >= bottom
            or any(
                max(left, x1) < min(right, x2) and max(top, y1) < min(bottom, y2)
                for x1, y1, x2, y2 in boxes
            )
        ):
            return True
        boxes.append(box)
    return False


def verify(app, record):
    p = record["payload"]
    rows = app.rows(record["id"])
    regions = []
    for key, h in p["scores"].items():
        if h["score"] and h["evidence"]:
            ev = h["evidence"][0]
            regions.append([key, p["geometry"][ev["page"] - 1], rows[ev["id"]].get("bbox")])
    texts = {}
    path = app.find_pdf(p)
    error = None
    if not path:
        error = "Chưa có PDF khớp SHA-256."
    elif regions:
        try:
            texts = native_pages(
                app.images, path, p["sha"], p.get("policy", "original_v1"), p.get("view"), dump(regions)
            )
        except (OSError, ValueError, RuntimeError, KeyError):
            error = "Không đọc được lớp chữ của PDF đã xác minh."
    out = {}
    for key, h in p["scores"].items():
        e = h["evidence"][0] if h["evidence"] else None
        row = rows.get(e["id"]) if e else None
        pg = e["page"] if e else None
        active = bool(h["score"])
        raw = row["raw"] if row else ""
        quote = rule = pdf_text = similarity = None
        differences = []
        linked = bool(row and pg == row["page"] and raw.strip())
        if active and linked:
            if key in texts:
                native, clipped = texts[key]
                source, target = norm(raw), norm(native)
                quote = source in target
                if clipped:
                    pdf_text = native
                    if max(len(source), len(target)) <= 3500:
                        comparison = SequenceMatcher(None, source, target, autojunk=False)
                        similarity = comparison.ratio()
                        if not quote:
                            for op, i, j, a, b in comparison.get_opcodes():
                                if op != "equal":
                                    differences.append(
                                        dict(
                                            before=source[max(0, i - 24) : i],
                                            ocr=source[i:j],
                                            pdf=target[a:b],
                                            after=source[j : j + 24],
                                        )
                                    )
                                    if len(differences) >= 8:
                                        break
            if (
                not row.get("cells")
                and p.get("code_hash") == CODE_HASH
                and p.get("config_hash") == CONFIG_HASH
            ):
                rule = any(v == h["score"] for v, _ in score(key, raw, record["year"]))
        uncertain_unit = key == "ST2" and unit_risk(row)
        warning = bool(
            e
            and (
                e.get("review")
                or str(pg) in p["warnings"]
                or str(pg) in p.get("region_warnings", {})
                or uncertain_unit
                or not row
                or not row.get("bbox")
                or uncertain_cells(row)
                or (key in texts and not texts[key][1])
            )
        )
        if h["score"] is None:
            flag = "MISSING"
        elif not active:
            flag = "NO_EVIDENCE"
        elif not linked or quote is False:
            flag = "QUOTE_RISK"
        elif rule is False:
            flag = "SCORE_MISMATCH"
        elif warning or quote is None or rule is None:
            flag = "CHECK"
        else:
            flag = "VERIFIED"
        out[key] = dict(
            flag=flag,
            unit_risk=uncertain_unit,
            text_raw=raw,
            cells=row.get("cells", []) if row else [],
            bbox=row.get("bbox") if row else None,
            page=pg,
            quote=quote,
            pdf_text=pdf_text,
            similarity=similarity,
            differences=differences,
            rule=rule,
            linked=linked,
            warning=warning,
            rank=e.get("rank") if e else None,
            entities=[[kind, word] for kind, word in entities(raw) if kind],
        )
    return dict(
        id=record["id"],
        fields=out,
        pdf_error=error,
        pages_checked=len({out[k]["page"] for k in texts}),
        active=sum(bool(h["score"]) for h in p["scores"].values()),
        checked=sum(v["quote"] is not None for v in out.values()),
        matched=sum(v["quote"] is True for v in out.values()),
    )
