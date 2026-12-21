import json
from datetime import date

from dti_engine.contracts import IND, RUBRIC
from dti_engine.weighting import aggregate, make, sensitivity, totals

from ..core import atomic, digest, dump, now, safe
from ..persistence import Conflict, connection, decisions, many, one, report


def compare(app, version):
    """Project approved values onto the same weights without mutating saved scores."""
    weights = app.lookup_weight(safe(version))
    result = []
    with connection(app.s) as db:
        for item in many(db, "select distinct report as id from reviews"):
            try:
                r = report(db, item["id"])
            except Conflict:
                continue
            if r["payload"]["rubric"] != weights["rubric"]:
                continue
            approved = decisions(db, r["id"])
            view = totals({k: e["score"] for k, e in approved.items()}, weights)
            if view["valid"] == 18:
                result.append(
                    dict(
                        id=r["id"],
                        company=r["company"],
                        year=r["year"],
                        run=r["run"],
                        reviewed=view,
                        source_version=r["weights"]["version"],
                        version=weights["version"],
                    )
                )
    return result


def ballot(s, b):
    if (
        not isinstance(b.get("source"), str)
        or b["source"].strip().upper() == "DEMO"
        or not b.get("matrices")
    ):
        raise ValueError("Cần mã chuyên gia, nguồn khảo sát, ngày và bảy ma trận thật")
    if not all(isinstance(b.get(k), str) and b[k].strip() for k in ("rater", "source", "date")):
        raise ValueError("Cần mã chuyên gia, nguồn khảo sát và ngày hợp lệ")
    date.fromisoformat(b["date"])
    if b.get("order") != list(IND):
        raise ValueError("Thứ tự mã không khớp")
    b = dict(b, rater=b["rater"].strip().casefold())
    try:
        _, check = aggregate([b])
    except (KeyError, TypeError, IndexError, OverflowError) as exc:
        raise ValueError("Bảy ma trận AHP không hợp lệ") from exc
    with connection(s, True) as db:
        db.execute("insert into ballots values(?,?,?)", (b["rater"], dump(b), digest(b)))
    return check


def preview(app, ids, survey=False):
    refs = []
    hashes = set()
    names = set()
    with connection(app.s) as db:
        ballots = (
            [json.loads(x["ballot"]) for x in many(db, "select * from ballots order by rater")]
            if survey
            else []
        )
        if survey and len(ballots) < 2:
            raise ValueError("Cần ít nhất hai phiếu khảo sát")
        for rid in sorted(set(ids)):
            r = report(db, rid)
            final = decisions(db, rid)
            if (
                r["payload"]["rubric"] != RUBRIC
                or len(final) != 18
                or any(e["score"] is None for e in final.values())
            ):
                raise ValueError("Chọn báo cáo cùng thang và đã duyệt đủ 18 điểm")
            pair = (r["company"], r["year"])
            if r["sha"] in hashes or pair in names:
                raise ValueError("Trùng PDF hoặc mã và năm")
            if db.execute(
                "select 1 from blind where report in (select id from reports where company=? OR sha=?)",
                (r["company"], r["sha"]),
            ).fetchone():
                raise ValueError("Doanh nghiệp trong tập chấm độc lập")
            hashes.add(r["sha"])
            names.add(pair)
            refs.append(
                dict(
                    id=rid,
                    company=r["company"],
                    year=r["year"],
                    industry=r["industry"],
                    sha=r["sha"],
                    receipt=r["receipt"],
                    revision=max(e["revision"] for e in final.values()),
                    values=[final[k]["score"] for k in IND],
                )
            )
    if not refs:
        raise ValueError("Chọn báo cáo tham chiếu")
    w = make(refs, ballots)
    return dict(
        w,
        refs=refs,
        preview_id=digest([refs, ballots]),
        ballots=[digest(b) for b in ballots],
        sensitivity=sensitivity(refs, w),
        zero_share=sum(x == 0 for r in refs for x in r["values"]) / (18 * len(refs)),
    )


def freeze(app, ids, version, reviewer, survey=False, preview_id=None):
    safe(version)
    if version in ("preview", "provisional") or not reviewer.strip():
        raise ValueError("Tên phiên bản hoặc người chốt chưa hợp lệ")
    w = preview(app, ids, survey)
    if preview_id is not None and preview_id != w["preview_id"]:
        raise Conflict("Điểm hoặc phiếu khảo sát đã thay đổi. Hãy xem trước lại")
    if survey and any(c["opposed"] or c["W"] is None or c["W"] < 0.5 for c in w["consensus"].values()):
        raise ValueError("Phiếu bất đồng, cần rà soát")
    w.update(version=version, reviewer=reviewer, created=now())
    folder = app.s.weights / version
    with connection(app.s, True) as db:
        if survey and w["ballots"] != [
            x["checksum"] for x in many(db, "select checksum from ballots order by rater")
        ]:
            raise Conflict("Phiếu khảo sát đã thay đổi. Hãy xem trước lại")
        for r in w["refs"]:
            if db.execute(
                "select 1 from blind join reports on reports.id=blind.report where reports.company=? OR reports.sha=?",
                (r["company"], r["sha"]),
            ).fetchone():
                raise Conflict("Doanh nghiệp đã được phân công chấm độc lập")
            if (
                one(db, "select max(revision) as rev from reviews where report=?", r["id"])["rev"]
                != r["revision"]
            ):
                raise Conflict("Điểm đã thay đổi, xem lại trọng số")
        if folder.exists():
            raise Conflict("Phiên bản đã có")
        db.execute("insert into weights values(?,?,?)", (version, dump(w), digest(w)))
        atomic(folder / "weights.json", w)
    return w
