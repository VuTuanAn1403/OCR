import json
import sqlite3
from contextlib import contextmanager, nullcontext
from copy import copy

from ..core import BASE
from .owner import StoreOwner
from .publication import Conflict, StoreBusy, published_ids


class StoreConnection(sqlite3.Connection):
    """Publication checks are shared only within a single connection/transaction."""


def owned_settings(settings):
    # A previous service must never inherit the lease of a reopened store.
    s = copy(settings)
    s.owner = StoreOwner(s)
    return s


def _lease(s):
    if not hasattr(s, "owner"):
        raise Conflict("Cần quyền ghi kho dữ liệu")
    return s.owner.transaction(s)


@contextmanager
def connection(settings, write=False, *, deferred=False):
    with _lease(settings) if write or hasattr(settings, "owner") else nullcontext():
        with _transaction(settings, write, deferred) as db:
            yield db


@contextmanager
def _transaction(settings, write, deferred, *, reuse=None):
    # SQLite needs a writable file handle on the last owner connection to
    # checkpoint WAL. Enforce read-only SQL separately on every read path.
    owned = hasattr(settings, "owner")
    path = settings.db if owned else settings.db.as_uri() + "?mode=ro"
    db = reuse or sqlite3.connect(path, uri=not owned, timeout=15, factory=StoreConnection)
    db.settings = settings
    db.publications = {}
    db.row_factory = sqlite3.Row
    try:
        db.execute("pragma foreign_keys=ON")
        if not write or reuse is not None:
            db.execute("PRAGMA query_only=OFF" if write else "PRAGMA query_only=ON")
        db.execute("BEGIN IMMEDIATE" if write and not deferred else "BEGIN")
        yield db
        db.commit()
    except sqlite3.OperationalError as exc:
        db.rollback()
        if getattr(exc, "sqlite_errorcode", 0) & 255 == sqlite3.SQLITE_BUSY:
            raise StoreBusy("Kho đang bận hoặc dữ liệu vừa thay đổi. Hãy thử lại.") from exc
        raise
    except BaseException:
        db.rollback()
        raise
    finally:
        if reuse is None:
            db.close()


def init(s):
    with _lease(s):
        s.prepare()
        _initialize(s)


def _initialize(s):
    db = sqlite3.connect(s.db)
    try:
        if (
            not getattr(s, "phase2", False)
            and db.execute("SELECT 1 FROM sqlite_master WHERE name='review_requests'").fetchone()
        ):
            raise Conflict("Kho thử GĐ2 cần máy chủ tương thích")
        db.execute("PRAGMA journal_mode=WAL")
        schema = (BASE / "api/migrations/001_init.sql").read_text(encoding="utf-8")
        db.executescript("BEGIN IMMEDIATE;\n" + schema)
        db.commit()
    finally:
        db.close()


def one(db, sql, *params):
    row = db.execute(sql, params).fetchone()
    if row is None:
        raise KeyError("Không tìm thấy dữ liệu")
    return dict(row)


def many(db, sql, *params):
    return [dict(r) for r in db.execute(sql, params)]


def report_raw(db, id):
    return decode_report(one(db, "select * from reports where id=?", id))


def decode_report(r):
    for k in ("payload", "weights"):
        r[k] = json.loads(r[k])
    return r


def catalog_rows(db, visible):
    # Use the same last-revision rule as decisions(), without per-document SQL.
    scores = {}
    for event in db.execute("SELECT report,code,score FROM reviews ORDER BY revision"):
        scores.setdefault(event["report"], {})[event["code"]] = event
    for row in db.execute("SELECT * FROM reports ORDER BY created DESC"):
        if row["run"] in visible:
            yield decode_report(dict(row)), scores.get(row["id"], {})


def report(db, id):
    record = one(db, "select run from reports where id=?", id)
    if id not in published_ids(db, record["run"]):
        raise Conflict("Hồ sơ chưa được công bố")
    return report_raw(db, id)


def reviews(db, id):
    rows = many(db, "select * from reviews where report=? order by revision", id)
    for e in rows:
        e["evidence"] = json.loads(e["evidence"])
    return rows


def decisions(db, id):
    return {e["code"]: e for e in reviews(db, id)}
