import json
import sqlite3
from contextlib import contextmanager

from ..core import BASE


@contextmanager
def connection(settings, write=False):
    db = sqlite3.connect(settings.db, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute("pragma foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def init(s):
    db = sqlite3.connect(s.db)
    try:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript((BASE / "api/migrations/001_init.sql").read_text(encoding="utf-8"))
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


def report(db, id):
    r = one(db, "select * from reports where id=?", id)
    for k in ("payload", "weights"):
        r[k] = json.loads(r[k])
    return r


def reviews(db, id):
    rows = many(db, "select * from reviews where report=? order by revision", id)
    for e in rows:
        e["evidence"] = json.loads(e["evidence"])
    return rows


def decisions(db, id):
    return {e["code"]: e for e in reviews(db, id)}


class Conflict(ValueError):
    pass
