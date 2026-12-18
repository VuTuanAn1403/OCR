"""MP table 3.5, computed on one run. Only locked independent scores are used as targets."""

import json
import statistics as stats
from collections import defaultdict

from dti_engine.contracts import IND
from dti_engine.weighting import ranks, totals

from ..blind import agreement
from ..persistence import connection, decisions, many, report
from .inspection import verify


def correlation(xs, ys):
    if len(xs) < 2 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    return max(-1.0, min(1.0, stats.correlation(xs, ys)))


def scale_metrics(values):
    """Corrected item-total correlation excludes the item from the sum."""
    alpha = None
    correlations = dict.fromkeys(IND)
    if len(values) >= 2:
        sums = list(map(sum, values))
        columns = list(zip(*values, strict=True))
        total = stats.variance(sums)
        if total:
            alpha = len(IND) / (len(IND) - 1) * (1 - sum(stats.variance(col) for col in columns) / total)
        for key, col in zip(IND, columns, strict=True):
            correlations[key] = correlation(col, [s - v for s, v in zip(sums, col, strict=True)])
    return alpha, correlations


def compare_scores(answers):
    a = [i for pair in answers for i in pair[0]]
    b = [i for pair in answers for i in pair[1]]
    output = agreement(a, b)
    valid = [(i, j) for i, j in zip(a, b, strict=True) if i is not None and j is not None]
    tp = sum(i > 0 and j > 0 for i, j in valid)
    actual = sum(i > 0 for i, _ in valid)
    predicted = sum(j > 0 for _, j in valid)
    return dict(
        output,
        exact=sum(i == j for i, j in valid),
        f1=2 * tp / (actual + predicted) if actual + predicted else None,
        recall=tp / actual if actual else None,
        precision=tp / predicted if predicted else None,
    )


def run_quotes(app, current):
    with connection(app.s) as db:
        ids = many(db, "select id from reports where run=? order by id", current["run"])
    by_id = {}
    for item in ids:
        with connection(app.s) as db:
            r = report(db, item["id"])
        if not any(h["score"] for h in r["payload"]["scores"].values()):
            by_id[r["id"]] = dict(active=0, checked=0, matched=0, pdf_error=None)
            continue
        try:
            v = verify(app, r)
        except (OSError, KeyError, ValueError):
            v = dict(
                active=sum(bool(h["score"]) for h in r["payload"]["scores"].values()),
                checked=0,
                matched=0,
                pdf_error="Thiếu dữ liệu để đối chiếu",
            )
        by_id[r["id"]] = {k: v[k] for k in ("active", "checked", "matched", "pdf_error")}
    totals = {k: sum(row[k] for row in by_id.values()) for k in ("active", "checked", "matched")}
    return dict(
        run=current["run"],
        reports=by_id,
        **totals,
        ratio=totals["matched"] / totals["checked"] if totals["checked"] else None,
    )


def run_validation(app, current):
    run = current["run"]
    complete, pairs, ranked, reports = [], [], [], []
    groups = defaultdict(list)
    gold = hits = positives = 0
    seen = set()
    with connection(app.s) as db:
        items = many(
            db,
            """select reports.id, adjudicated.result from reports
            left join adjudicated on reports.id = adjudicated.report
            where reports.run=? order by company,year,id""",
            run,
        )
        for x in items:
            r = report(db, x["id"])
            p, w = r["payload"], r["weights"]
            machine = {k: s["score"] for k, s in p["scores"].items()}
            final = {k: s["score"] for k, s in decisions(db, r["id"]).items()}
            saved = json.loads(x["result"]) if x["result"] else None
            target = {k: v["score"] for k, v in saved["values"].items()} if saved else {}
            mt = totals(machine, w)["total"]
            approved = totals(final, w)
            gt = totals(target, w)["total"]
            matches = [
                (target[k], machine[k])
                for k in target
                if target[k] is not None and machine[k] is not None
            ]
            key = (r["company"], r["year"])
            reason = None
            if saved:
                if p["rubric"] != current["payload"]["rubric"] or w != current["weights"]:
                    reason = "Khác thang hoặc trọng số"
                elif key in seen or r["sha"] in seen:
                    reason = "Trùng PDF hoặc doanh nghiệp và năm"
                else:
                    gold += 1
                    seen.update([key, r["sha"]])
                    pair = ([target[k] for k in IND], [machine[k] for k in IND])
                    pairs.append(pair)
                    groups[(r["year"], r["industry"])].append(pair)
                    if gt is not None:
                        complete.append(pair[0])
                        if mt is not None:
                            ranked.append((gt, mt))
                    positives += saved["positives"]
                    hits += saved["top5_matches"]
            reports.append(
                dict(
                    id=r["id"],
                    company=r["company"],
                    year=r["year"],
                    industry=r["industry"],
                    machine=mt,
                    reviewed=approved["total"],
                    reviewed_count=approved["valid"],
                    independent=gt,
                    has_labels=bool(saved),
                    excluded=reason,
                    pairs=len(matches),
                    exact=sum(i == j for i, j in matches),
                )
            )
    alpha, corr = scale_metrics(complete)
    rho = correlation(*[ranks(xs) for xs in zip(*ranked)]) if ranked else None
    return dict(
        run=run,
        version=current["weights"]["version"],
        gold=gold,
        complete=len(complete),
        ranked=len(ranked),
        alpha=alpha,
        correlations=corr,
        rho=rho,
        cr=current["weights"]["consensus"]["pillars"]["cr"],
        source=current["weights"]["source"],
        metrics=compare_scores(pairs),
        hits=hits,
        positives=positives,
        top5=hits / positives if positives else None,
        groups=[
            dict(year=yr, industry=sector, reports=len(answers), **compare_scores(answers))
            for (yr, sector), answers in sorted(groups.items())
        ],
        reports=reports,
    )
