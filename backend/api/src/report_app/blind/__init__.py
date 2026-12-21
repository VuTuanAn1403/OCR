import json
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from dti_engine.contracts import IND, RUBRIC, norm

from ..core import dump, now, safe, uid, validate_region
from ..persistence import Conflict, connection, many, one, report
from ..reconciliation.files import checked_path
from .archive import check_package


def agreement(a, b):
    pairs = [(i, j) for i, j in zip(a, b, strict=True) if i is not None and j is not None]
    mat = [[pairs.count((x, y)) for y in range(4)] for x in range(4)]
    n = len(pairs)
    left = [sum(row) for row in mat]
    right = list(map(sum, zip(*mat)))
    denom = sum((x - y) ** 2 * left[x] * right[y] for x in range(4) for y in range(4))
    return dict(
        n=n,
        missing=len(a) - n,
        matrix=mat,
        kappa=1 - n * sum((x - y) ** 2 for x, y in pairs) / denom if denom else None,
        mae=sum(abs(x - y) for x, y in pairs) / n if n else None,
    )


def check(db, r, who):
    if db.execute("select 1 from exposure where sha=? and rater=?", (r["sha"], who)).fetchone():
        raise Conflict("Người chấm đã xem gợi ý cho báo cáo này")
    for v in many(db, "select body from weights"):
        if any(
            x["company"] == r["company"] or x["sha"] == r["sha"] for x in json.loads(v["body"])["refs"]
        ):
            raise Conflict("Doanh nghiệp đã dùng trong tập tham chiếu")


def form_html(key, who, checksum, p, rows):
    neutral = {k: dict(name=v["name"], levels=v["levels"]) for k, v in IND.items()}
    texts = [""] * p["pages"]
    for row in rows.values():
        texts[row["page"] - 1] += row["raw"] + "\n"
    payload = dict(package=key, rater=who, rubric=RUBRIC, sha=checksum, indicators=neutral, pages=texts)
    return (
        Path(__file__)
        .with_name("form.html")
        .read_text(encoding="utf8")
        .replace("__DATA__", dump(payload).replace("<", r"\u003c"))
    )


def package(app, rid, rater):
    who = norm(rater)
    if not who:
        raise ValueError("Thiếu người chấm")
    with connection(app.s) as db:
        r = report(db, rid)
        check(db, r, who)
        p = r["payload"]
        path = app.find_pdf(p)
        if not path:
            raise ValueError("Thiếu PDF gốc")
        old = many(db, "select * from blind where report=?", rid)
        cur = next((x for x in old if x["rater"] == who), None)
        if cur:
            key = safe(cur["id"])
        elif len(old) >= 2:
            raise ValueError("Đã có hai người chấm")
        else:
            key = uid()
    folder = app.s.blind / key
    target = folder / "package.zip"
    html = form_html(key, who, r["sha"], p, app.rows(rid))
    if cur:
        # Preserve missing or corrupt packages for investigation. Never regenerate in place.
        try:
            checked_path(app.s.data, target)
            check_package(target, html.encode("utf-8"), p["pages"])
        except (OSError, ValueError) as exc:
            raise ValueError("BLIND_PACKAGE") from exc
        return key, target
    # Render without a writer lock. Publish before committing the new assignment.
    with TemporaryDirectory(dir=app.s.blind) as scratch:
        tmp = Path(scratch) / "package.zip"
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("index.html", html)
            for g in p["geometry"]:
                png, _ = app.images.render(p, path, g, dpi=105)
                z.writestr(f"pages/{g['page']}.png", png)
        with connection(app.s, True) as db:
            current = report(db, rid)
            if current["sha"] != r["sha"]:
                raise Conflict("Hồ sơ đã thay đổi")
            check(db, current, who)
            raters = many(db, "select rater from blind where report=?", rid)
            if len(raters) >= 2 or any(row["rater"] == who for row in raters):
                raise Conflict("Phân công đã thay đổi. Hãy tải lại.")
            db.execute("insert into blind values(?,?,?,?,?)", (key, rid, who, None, now()))
            folder.mkdir()
            tmp.replace(target)
    return key, target


def validate(values, pages):
    if not isinstance(values, dict) or set(values) != set(IND):
        raise ValueError("Cần đủ 18 chỉ báo")
    for x in values.values():
        if (
            not isinstance(x, dict)
            or "score" not in x
            or not isinstance(x.get("reason"), str)
            or not isinstance(x.get("quote", ""), str)
        ):
            raise ValueError("Thiếu điểm, lý do hoặc trích dẫn không hợp lệ")
        n = x["score"]
        validate_region(x.get("region"))
        if x.get("region") is not None and (
            type(x.get("page")) is not int or not 1 <= x["page"] <= pages
        ):
            raise ValueError("Vùng ảnh cần trang hợp lệ")
        if (n is not None and (type(n) is not int or not 0 <= n <= 3)) or not x.get(
            "reason", ""
        ).strip():
            raise ValueError("Thiếu lý do hoặc sai thang chấm")
        if n and (
            type(x.get("page")) is not int
            or not 1 <= x["page"] <= pages
            or not x.get("quote", "").strip()
        ):
            raise ValueError("Điểm dương cần số trang và trích dẫn")


def import_form(app, form, expected_report=None):
    with connection(app.s, True) as db:
        b = one(db, "select * from blind where id=?", form["package"])
        r = report(db, b["report"])
        if expected_report is not None and b["report"] != expected_report:
            raise Conflict("Phiếu thuộc báo cáo khác. Hãy chọn đúng báo cáo trước khi nhập")
        check(db, r, b["rater"])
        if (form["rater"], form["sha"], form["rubric"]) != (b["rater"], r["sha"], RUBRIC):
            raise Conflict("Sai gói chấm")
        validate(form["values"], r["payload"]["pages"])
        if b["submission"] and json.loads(b["submission"]) != form["values"]:
            raise Conflict("Đã khóa phiếu")
        db.execute("update blind set submission=? where id=?", (dump(form["values"]), b["id"]))
        return stats(db, r["id"])


def stats(db, rid):
    report(db, rid)
    forms = many(
        db, "select * from blind where report=? and submission is not null order by created", rid
    )
    if len(forms) < 2:
        return {"count": len(forms)}
    a, b = [json.loads(x["submission"]) for x in forms]
    result = db.execute("select result from adjudicated where report=?", (rid,)).fetchone()
    return dict(
        count=2,
        adjudicated=json.loads(result["result"]) if result else None,
        agreement=agreement([a[k]["score"] for k in IND], [b[k]["score"] for k in IND]),
        forms=[a, b],
    )


def adjudicate(app, rid, values, reviewer):
    with connection(app.s, True) as db:
        r = report(db, rid)
        s = stats(db, rid)
        if s.get("adjudicated"):
            raise Conflict("Báo cáo đã có kết quả phân xử được khóa")
        if (
            not reviewer.strip()
            or norm(reviewer) == norm("Chuyên gia")
            or db.execute(
                "select 1 from blind join reports on reports.id=blind.report where reports.sha=? and blind.rater=?",
                (r["sha"], norm(reviewer)),
            ).fetchone()
        ):
            raise Conflict("Cần người phân xử khác hai người chấm")
        if s["count"] != 2:
            raise ValueError("Cần hai phiếu")
        validate(values, r["payload"]["pages"])
        p = r["payload"]
        metrics = agreement([values[k]["score"] for k in IND], [p["scores"][k]["score"] for k in IND])
        rows = app.rows(rid)
        positives = [k for k in IND if values[k]["score"]]
        hit = sum(
            any(
                e["page"] == values[k]["page"] and norm(values[k]["quote"]) in norm(rows[e["id"]]["raw"])
                for e in p["scores"][k]["evidence"]
            )
            for k in positives
        )
        result = dict(
            values=values,
            reviewer=reviewer,
            created=now(),
            inter=s["agreement"],
            machine=metrics,
            valid_pair_share=metrics["n"] / len(IND),
            top5_fraction=hit / len(positives) if positives else None,
            top5_matches=hit,
            positives=len(positives),
        )
        db.execute("insert into adjudicated values(?,?)", (rid, dump(result)))
        app.viewed(db, r, reviewer)
        return result
