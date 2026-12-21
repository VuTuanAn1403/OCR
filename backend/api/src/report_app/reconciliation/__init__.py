"""Read-only reconciliation of a stopped, synthetic schema 001 store."""

import sqlite3
from contextlib import closing
from pathlib import Path

from ..core import safe, sha
from .files import checked_path, offline_root
from .trial import is_supported, rehearse


def _fingerprint(root):
    path = checked_path(root, root / "database/dti.sqlite")
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            path.with_name(path.name + suffix).lstat()
        except FileNotFoundError:
            continue
        raise ValueError("STORE_BUSY")
    return path, sha(path)


def _inspect(db, root, run_id, trial):
    from .records import check_records

    blocked = dict(run_id=run_id, status="blocked", report_count=0)
    if not is_supported(db):
        return dict(blocked, issues=["SCHEMA"])
    if [row[0] for row in db.execute("PRAGMA integrity_check")] != ["ok"] or db.execute(
        "PRAGMA foreign_key_check"
    ).fetchone():
        return dict(blocked, issues=["DATABASE_INTEGRITY"])
    run = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    if not run:
        return dict(blocked, issues=["RUN_UNKNOWN"])
    reports = {r["id"]: r for r in db.execute("SELECT * FROM reports WHERE run=?", (run_id,))}
    blocked["report_count"] = len(reports)
    try:
        issues = check_records(db, root, run, reports)
    except (ValueError, LookupError, TypeError, AttributeError, ArithmeticError, RecursionError):
        return dict(blocked, issues=["INVALID_RECORD"])
    if issues:
        return dict(blocked, issues=issues)
    closed = db.execute("SELECT 1 FROM closed_runs WHERE id=?", (run_id,)).fetchone()
    result = dict(blocked, status="closed" if closed else "eligible", issues=[])
    if trial:
        result["trial"] = rehearse(db, run_id)
    return result


def reconcile(root: Path, run_id: str, *, trial=False) -> dict:
    """No default store, no Settings, no application startup and no disk migration."""
    safe(run_id)
    try:
        root = offline_root(root)
        path, fingerprint = _fingerprint(root)
        uri = path.as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA temp_store=MEMORY")
            result = _inspect(db, root, run_id, trial)
        if _fingerprint(root) != (path, fingerprint):
            raise ValueError("STORE_CHANGED")
        return result
    except (OSError, sqlite3.Error) as exc:
        raise ValueError("STORE_UNREADABLE") from exc
