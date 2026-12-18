import math
import re
from collections import Counter

from ..contracts import IND, MAPPING, fold, norm
from ..scoring import EXCLUDE, OTHER, TOPICS, score
from ..source import context


def tokens(s):
    return re.findall(r"\w+", s)


def terms_regex(terms):
    return re.compile(
        r"(?<!\w)(?:"
        + "|".join(re.escape(s) for s in sorted(terms, key=lambda x: (-len(x), x)))
        + r")(?!\w)"
    )


def assess(rows, year, info, industry="UNKNOWN"):
    texts = [norm(r["text"]) for r in rows]
    stripped = [fold(s) for s in texts]
    words = [Counter(tokens(t)) for t in texts]
    df = Counter()
    for w in words:
        df.update(w.keys())
    avg = sum(sum(c.values()) for c in words) / max(1, len(rows)) or 1
    idf = {w: math.log(1 + (len(rows) - n + 0.5) / (n + 0.5)) for w, n in df.items()}
    freq = Counter(t for t in texts if len(t) < 95)
    result = {}
    for code, spec in IND.items():
        terms = {norm(w) for w in spec["terms"] + spec["industry"].get(industry, [])}
        broader = {norm(w) for w, codes in MAPPING.items() if code in codes}
        aliases = {
            norm(r["observed_text"]) for r in info["approved"] if norm(r["keyword"]) in broader | terms
        }
        pattern = terms_regex(terms | broader | aliases)
        accent = terms_regex({fold(t) for t in terms | broader if len(t.split()) >= 2})
        query = set(tokens(" ".join(sorted(terms | broader))))
        seed = {
            c["page_number"]
            for k in info["keywords"]
            if norm(k["name"]) in broader
            for c in k["citations"]
        }
        found = []
        positive = set()
        negative = set()
        for i, t in enumerate(texts):
            if len(t) < 3 or freq[t] >= 5 or EXCLUDE.search(t) or OTHER.search(t):
                continue
            match = pattern.search(t) or TOPICS[code].search(t)
            soft = None if match else accent.search(stripped[i])
            if not match and not soft:
                continue
            w = words[i]
            k1 = 1.2 * (0.25 + 0.75 * sum(w.values()) / avg)
            rank = sum(idf[q] * w[q] * 2.2 / (w[q] + k1) for q in sorted(w.keys() & query))
            r = rows[i]
            values = score(code, r["text"], year) if match else []
            if match and code == "ST2" and r.get("cells") and not r["review"]:
                # A numeric cell belongs to the project only when the row label,
                # reporting year, budget status and explicit unit are all known.
                unit = r.get("unit") or {}
                if not unit.get("inferred") and re.search(
                    r"triệu đồng|tỷ đồng|vnd|đồng", norm(unit.get("text", ""))
                ):
                    project = next(
                        (c["raw"] for c in r["cells"] if TOPICS[code].search(norm(c["raw"]))), None
                    )
                    for c in r["cells"]:
                        header = norm(c["header"])
                        if (
                            project
                            and str(year) in header
                            and re.fullmatch(r"[1-9][\d,. ]*", c["raw"].strip())
                            and re.search("đã phê duyệt|đã duyệt|thực chi|đã giải ngân", header)
                        ):
                            values.extend(
                                score(
                                    code, f"{project} ngân sách {header} {c['raw']} {unit['text']}", year
                                )
                            )
            name = TOPICS[code].search(t)
            topic = name.group() if name else None
            for v, _ in values:
                if v < 0:
                    negative.add(topic)
                if v >= 2:
                    positive.add(topic)
            value, reason = max(
                values,
                default=(
                    0,
                    "Ứng viên bỏ dấu, cần đọc bản gốc"
                    if soft
                    else "Cần kiểm tra ngữ cảnh trước khi cho điểm",
                ),
            )
            if value < 0:
                rank += 1
            found.append(
                dict(
                    id=r["id"],
                    value=value,
                    reason=reason,
                    rank=round(rank + (2 if match else 0) + (r["page"] in seed), 5),
                    match=(match or soft).group(),
                    page=r["page"],
                    review=r["review"],
                    context=context(rows, i),
                )
            )
        conflict = bool(negative & positive)
        found.sort(key=lambda x: (-x["value"], -x["rank"], x["page"], x["id"]))
        if conflict:
            opp = next((a for a in found if a["value"] == -1), None)
            if opp:
                found.remove(opp)
                found.insert(1, opp)
        best = []
        occupied = set()
        for a in found:
            if a["id"] in occupied and a["value"] != -1:
                continue
            best.append(a)
            occupied.update(a["context"])
            if len(best) == 5:
                break
        val = max(0, best[0]["value"]) if best else 0
        reason = best[0]["reason"] if val else "Không thấy dẫn chứng đủ điều kiện trong phần đã quét"
        if conflict:
            val = None
            reason = "Mâu thuẫn vận hành, cần kiểm tra chủ thể và kỳ"
        result[code] = dict(score=val, reason=reason, evidence=best)
    return result
