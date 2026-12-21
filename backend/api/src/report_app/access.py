"""Local client compatibility and assisted reads, shared by HTTP and CLI."""

import json

from dti_engine.contracts import norm

from . import blind
from .persistence import Conflict, connection, one, published_ids, report
from .persistence.publication import AccessDenied

CONTRACT = "dti-1.5"
SERVER_REVISION = "gd15-review-1"
UPGRADE = dict(code="CLIENT_UPGRADE_REQUIRED", detail="Hãy mở bản ứng dụng mới để tiếp tục.")


def identity(value):
    who = norm(value or "")
    if not who or who == norm("Chuyên gia") or len(value) > 100:
        raise ValueError("Cần mã người xem hợp lệ")
    return who


def same_viewer(viewer, claimed):
    if identity(viewer) != identity(claimed):
        raise Conflict("Người duyệt đã thay đổi. Hãy tải lại.")


def neutral(doc):
    return {k: doc[k] for k in ("id", "company", "year", "run")}


def public_weights(weights):
    """Only disclose aggregate fields used by the dashboard and assessment views."""
    fields = ("state", "version", "rubric", "source", "consensus", "years", "method", "a", "e", "w")
    return {key: weights[key] for key in fields if key in weights}


def _blocked(db, who):
    return {
        r[0]
        for r in db.execute(
            "SELECT DISTINCT r.sha FROM blind b JOIN reports r ON r.id=b.report WHERE b.rater=?", (who,)
        )
    }


def dashboard_documents(db, documents, viewer, bulk):
    if not viewer:
        return [neutral(d) for d in documents], set()
    who = identity(viewer)
    blocked = _blocked(db, who)
    viewed = {r[0] for r in db.execute("SELECT sha FROM exposure WHERE rater=?", (who,))}
    hashes = dict(db.execute("SELECT id,sha FROM reports"))
    rows, hidden_runs, new = [], set(), set()
    if blocked:
        for row in db.execute("SELECT id,weights FROM runs JOIN closed_runs USING(id)"):
            if any(ref["sha"] in blocked for ref in json.loads(row["weights"]).get("refs", [])):
                hidden_runs.add(row["id"])
    for d in documents:
        sha = hashes[d["id"]]
        if sha in blocked:
            hidden_runs.add(d["run"])
        if sha in blocked or (not bulk and sha not in viewed):
            rows.append(dict(neutral(d), source_id=d["source_id"], restricted=True))
        else:
            rows.append(d)
            if sha not in viewed:
                new.add(sha)
    if new:
        db.executemany("INSERT INTO exposure VALUES(?,?)", [(h, who) for h in sorted(new)])
    return rows, hidden_runs


def record_exposures(db, hashes, who):
    """Record authorized reads in the caller's transaction without upgrading repeat reads to writes."""
    requested = sorted(set(hashes))
    for start in range(0, len(requested), 500):
        batch = requested[start : start + 500]
        slots = ",".join("?" for _ in batch)
        seen = {
            row[0]
            for row in db.execute(
                f"SELECT sha FROM exposure WHERE rater=? AND sha IN ({slots})", (who, *batch)
            )
        }
        missing = [(h, who) for h in batch if h not in seen]
        if missing:
            db.executemany("INSERT INTO exposure VALUES(?,?)", missing)


def _expose(db, hashes, viewer):
    who = identity(viewer)
    if _blocked(db, who).intersection(hashes):
        raise AccessDenied("Không thể cấp dữ liệu hỗ trợ cho người chấm độc lập")
    record_exposures(db, hashes, who)


def authorize_ids(app, ids, viewer):
    with connection(app.s, True, deferred=True) as db:
        _expose(db, {report(db, rid)["sha"] for rid in set(ids)}, viewer)


def authorize_run(app, viewer, *, rid=None, run=None, export_id=None):
    """Never commit a subset of exposures for a composite result."""
    with connection(app.s, True, deferred=True) as db:
        current = None
        if rid is not None:
            current = report(db, rid)
            run = current["run"]
        elif export_id is not None:
            run = one(db, "SELECT run FROM exports WHERE id=?", export_id)["run"]
        published_ids(db, run)
        hashes = {r[0] for r in db.execute("SELECT sha FROM reports WHERE run=?", (run,))}
        if rid is None:
            # Export JSON embeds the original reference decisions, including
            # reports from different runs. Check these before releasing any file.
            weights = json.loads(one(db, "SELECT weights FROM runs WHERE id=?", run)["weights"])
            for ref in weights.get("refs", []):
                if report(db, ref["id"])["sha"] != ref["sha"]:
                    raise Conflict("Hồ sơ tham chiếu không khớp")
                hashes.add(ref["sha"])
        _expose(db, hashes, viewer)
        return current


def blind_status(app, rid, viewer):
    who = identity(viewer)
    with connection(app.s, True, deferred=True) as db:
        row = report(db, rid)
        if row["sha"] in _blocked(db, who):
            submitted = db.execute(
                "SELECT 1 FROM blind WHERE report=? AND rater=? AND submission IS NOT NULL",
                (rid, who),
            ).fetchone()
            return dict(submitted=bool(submitted))
        result = blind.stats(db, rid)
        if result.get("adjudicated") and norm(result["adjudicated"]["reviewer"]) != who:
            return dict(count=result["count"])
        if result["count"] == 2:
            _expose(db, {row["sha"]}, who)
        return result


def compare(app, version, viewer):
    from .services import weights

    rows = weights.compare(app, version)
    authorize_ids(app, [r["id"] for r in rows], viewer)
    return rows
