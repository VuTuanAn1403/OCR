"""Rehearse the 001 marker backfill exclusively in a disposable database."""

import hashlib
import sqlite3
from contextlib import closing

from ..core import BASE


def _schema(db):
    return [
        tuple(row) for row in db.execute("SELECT type,name,sql FROM sqlite_master ORDER BY type,name")
    ]


def is_supported(db, *, allow_phase2=False):
    # Reject unknown schema variants, including triggers, before any rehearsal.
    with closing(sqlite3.connect(":memory:")) as reference:
        reference.executescript((BASE / "api/migrations/001_init.sql").read_text(encoding="utf-8"))
        if (
            allow_phase2
            and db.execute("SELECT 1 FROM sqlite_master WHERE name='review_requests'").fetchone()
        ):
            from ..drafts import create_schema

            create_schema(reference)
        return _schema(db) == _schema(reference)


def _state(db):
    markers = {row[0] for row in db.execute("SELECT id FROM closed_runs")}
    history = hashlib.sha256()
    for kind, table, _ in _schema(db):
        if kind == "table" and table != "closed_runs":
            history.update(table.encode())
            for row in db.execute(f'SELECT rowid,* FROM "{table}" ORDER BY rowid'):
                history.update(repr(tuple(row)).encode())
    return markers, history.digest()


def rehearse(source, run_id):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        source.backup(db)
        if not is_supported(db) or any(row[2] for row in db.execute("PRAGMA database_list")):
            raise ValueError("TRIAL_TARGET")
        markers, history = _state(db)
        expected = (markers | {run_id}, history)
        sql = "INSERT INTO closed_runs(id) VALUES (?) ON CONFLICT(id) DO NOTHING"
        db.execute("BEGIN")
        db.execute(sql, (run_id,))
        if _state(db) != expected:
            raise ValueError("TRIAL_DELTA")
        db.rollback()
        if _state(db) != (markers, history):
            raise ValueError("TRIAL_ROLLBACK")

        counts = []
        for _ in range(2):
            with db:
                counts.append(db.execute(sql, (run_id,)).rowcount)
            if _state(db) != expected or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("TRIAL_HISTORY")
        if counts != [int(run_id not in markers), 0]:
            raise ValueError("TRIAL_REPLAY")
        return dict(
            first_inserted=counts[0], second_inserted=counts[1], preserved=True, rollback_verified=True
        )
