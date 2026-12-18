import math
import statistics as st
from collections import defaultdict

from ..contracts import AHP, IND, PILLARS, RUBRIC


def normalized(x):
    s = sum(x)
    if not math.isfinite(s) or s <= 1e-12 or any(y < 0 or not math.isfinite(y) for y in x):
        raise ValueError("Tổng thông tin bằng 0 hoặc trọng số không hợp lệ")
    return [y / s for y in x]


def ahp(m, n):
    if len(m) != n or any(len(row) != n for row in m):
        raise ValueError("Sai kích thước ma trận AHP")
    if any(
        type(x) not in (int, float) or not math.isfinite(x) or not 1 / 9 - 1e-8 <= x <= 9
        for row in m
        for x in row
    ):
        raise ValueError("Sai giá trị so sánh AHP")
    for i, row in enumerate(m):
        for j, x in enumerate(row):
            if (
                not isinstance(x, (int, float))
                or not math.isfinite(x)
                or x <= 0
                or abs(x * m[j][i] - 1) > 1e-6
            ):
                raise ValueError("Ma trận AHP không đối nghịch")
    cols = list(map(sum, zip(*m)))
    w = [st.mean(x / s for x, s in zip(row, cols)) for row in m]
    eigen = st.mean(sum(x * y for x, y in zip(row, w)) / w[i] for i, row in enumerate(m))
    cr = max(0, eigen - n) / (n - 1) / {3: 0.58, 6: 1.24}[n]
    if cr >= 0.1:
        raise ValueError("CR phải nhỏ hơn 0,10")
    return w, cr


def ranks(xs):
    from collections import Counter

    offset = 0
    rank = {}
    for value, count in sorted(Counter(xs).items()):
        rank[value] = offset + (count + 1) / 2
        offset += count
    return [rank[x] for x in xs]


def kendall(ws):
    if len(ws) < 2:
        return None
    m, n = len(ws), len(ws[0])
    scores = [ranks([round(x, 12) for x in w]) for w in ws]
    den = m * sum(sum((x - (n + 1) / 2) ** 2 for x in r) for r in scores)
    return sum((sum(col) - m * (n + 1) / 2) ** 2 for col in zip(*scores)) / den if den else None


def aggregate(ballots):
    local = {}
    check = {}
    if not ballots:
        ballots = [AHP]
    for k in ["pillars", *PILLARS]:
        n = 6 if k == "pillars" else 3
        mats = [b["matrices"][k] for b in ballots]
        ws, crs = zip(*(ahp(a, n) for a in mats))
        group = [[st.geometric_mean(v) for v in zip(*line)] for line in zip(*mats)]
        local[k], cr = ahp(group, n)
        opposed = []
        for i in range(n):
            for j in range(i + 1, n):
                a = [m[i][j] for m in mats]
                if min(a) < 1 < max(a) and max(a) / min(a) >= 4:
                    opposed.append([i, j, max(a) / min(a)])
        check[k] = dict(cr=cr, individual=crs, W=kendall(ws), opposed=opposed)
    return normalized([w * x for w, k in zip(local["pillars"], PILLARS) for x in local[k]]), check


def objective(rows, method="entropy", c=1.0):
    n = len(rows)
    if n < 2:
        raise ValueError("Thiếu hai doanh nghiệp cùng năm")
    if any(
        len(row) != 18 or any(not isinstance(x, (float, int)) or not 0 <= x <= 3 for x in row)
        for row in rows
    ):
        raise ValueError("Cần 18 điểm hợp lệ")
    cols = list(zip(*rows))
    if len(cols) != 18 or not any(max(x) != min(x) for x in cols):
        raise ValueError("Cần 18 chỉ báo và có biến thiên")
    dev = [st.stdev(x) / 3 for x in cols]
    if method == "sd":
        return normalized(dev)
    if method == "critic":
        return normalized(
            [
                s * sum(1 - max(-1, min(1, st.correlation(x, y))) for y, v in zip(cols, dev) if v)
                if s
                else 0
                for x, s in zip(cols, dev)
            ]
        )
    result = []
    for x in cols:
        p = normalized([a + c for a in x])
        result.append(
            max(0, 1 + sum(q * math.log(q) for q in p) / math.log(n))
            + (0.005 if method == "original" else 0)
        )
    return normalized(result)


def panel(refs, method="entropy", c=1.0, mode="annual"):
    by = defaultdict(list)
    for r in refs:
        by[r["year"]].append(r["values"])
    if mode == "pooled":
        return objective([r["values"] for r in refs], method, c), {}
    if mode == "base":
        return objective(by[max(by)], method, c), {}
    if mode == "company":
        firms = defaultdict(list)
        for r in refs:
            firms[r["company"]].append(r["values"])
        return objective([[st.mean(a) for a in zip(*rows)] for rows in firms.values()], method, c), {}
    annual = {}
    used = []
    for year, rows in sorted(by.items()):
        try:
            v = objective(rows, method, c)
            annual[year] = {"n": len(rows), "e": v}
            used.append(v)
        except ValueError as e:
            annual[year] = {"n": len(rows), "excluded": str(e)}
    if not used:
        raise ValueError("Không có năm đủ hai doanh nghiệp đã duyệt và có biến thiên")
    return normalized([st.mean(col) for col in zip(*used)]), annual


def make(refs=None, ballots=None):
    a, check = aggregate(ballots)
    e, years = panel(refs) if refs else ([1 / 18] * 18, {})
    w = [(x + y) / 2 for x, y in zip(a, e)]
    return dict(
        state="FROZEN_PILOT" if refs else "PROVISIONAL",
        version="preview" if refs else "provisional",
        rubric=RUBRIC,
        source="SURVEY" if ballots else "DEMO",
        consensus=check,
        years=years,
        method="entropy-c1-annual" if refs else "uniform",
        a=dict(zip(IND, a)),
        e=dict(zip(IND, e)),
        w=dict(zip(IND, w)),
    )


def totals(scores, weights):
    w = weights["w"]
    if (
        set(w) != set(IND)
        or not all(math.isfinite(x) and x >= 0 for x in w.values())
        or abs(sum(w.values()) - 1) > 1e-8
    ):
        raise ValueError("Sai bộ trọng số")
    known = {k: v for k, v in scores.items() if v is not None}
    if any(k not in IND or type(v) is not int or not 0 <= v <= 3 for k, v in known.items()):
        raise ValueError("Điểm phải là số nguyên từ 0 đến 3")
    parts = {k: w[k] * v * 100 / 3 for k, v in known.items()}
    pillars = {}
    for p in PILLARS:
        ks = [k for k in IND if k.startswith(p)]
        denominator = sum(w[k] for k in ks)
        pillars[p] = (
            sum(parts[k] for k in ks) / denominator
            if denominator and all(k in parts for k in ks)
            else None
        )
    return dict(
        total=sum(parts.values()) if len(known) == 18 else None,
        pillars=pillars,
        contributions=parts,
        valid=len(known),
    )


def sensitivity(refs, weights):
    rows = [r["values"] for r in refs]
    a = [weights["a"][k] for k in IND]

    def scores(w):
        return [100 * sum(x * y for x, y in zip(row, w)) / 3 for row in rows]

    base = scores([weights["w"][k] for k in IND])
    out = []

    def add(name, vec):
        s = scores(vec)
        delta = [abs(x - y) for x, y in zip(base, s)]
        ra, rb = ranks(base), ranks(s)
        out.append(
            dict(
                name=name,
                median=st.median(delta),
                max=max(delta),
                changed=sum(x != y for x, y in zip(ra, rb)),
                rho=st.correlation(ra, rb) if len(set(ra)) > 1 and len(set(rb)) > 1 else None,
                max_weight=max(vec),
            )
        )

    add("AHP", a)
    add("Đều", [1 / 18] * 18)
    for mode in ("annual", "base", "company", "pooled"):
        for method, c in [
            ("original", 0.0001),
            ("entropy", 0.5),
            ("entropy", 1),
            ("entropy", 2),
            ("sd", 1),
            ("critic", 1),
        ]:
            name = f"{mode} · {method}" + (str(c) if method == "entropy" else "")
            try:
                e, _ = panel(refs, method, c, mode)
            except ValueError as exc:
                out.append(dict(name=name, error=str(exc)))
                continue
            add(name, [(x + y) / 2 for x, y in zip(a, e)])
    for field in ("company", "year"):
        for v in sorted({r[field] for r in refs}):
            name = f"Bỏ {v}"
            try:
                e, _ = panel([r for r in refs if r[field] != v])
            except ValueError as exc:
                out.append(dict(name=name, error=str(exc)))
                continue
            add(name, [(x + y) / 2 for x, y in zip(a, e)])
    return out
