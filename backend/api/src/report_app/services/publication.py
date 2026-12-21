"""Finish only durable, complete DTI publication requests. Never infer one from a legacy file."""

import logging
import os
import sqlite3
from collections import Counter
from contextlib import contextmanager

from ..core import atomic, digest, dump, now, safe, uid
from ..persistence import Conflict, connection, published_ids
from ..persistence.publication import verify_run
from ..reconciliation.files import canonical, checked_path, parse_json, read_json

logger = logging.getLogger(__name__)


def _pending(s, run):
    return s.logs / "dti" / ".pending" / f"{safe(run)}.json"


def reserve(s, identity, created, sources):
    run = identity["run"]
    # An existing directory can contain an interrupted or foreign publication.
    if os.path.lexists(s.logs / "dti" / f"{run}.json") or os.path.lexists(_pending(s, run)):
        raise Conflict("Đã có nhật ký của lượt phân tích")
    (s.runs / run).mkdir(exist_ok=False)
    intent = dict(identity=identity, created=created, sources=sources)
    atomic(_pending(s, run), dict(intent=intent, checksum=digest(intent)))


@contextmanager
def staged_files(s, run, rid, archive, body):
    evidence = s.evidence / (rid + ".json.gz")
    document = s.runs / run / (rid + ".json")
    if os.path.lexists(evidence) or os.path.lexists(document):
        raise Conflict("Đã có tệp của hồ sơ này")
    try:
        yield evidence, document
    except Exception:
        # A failed commit may have an ambiguous outcome. Never move a committed report.
        with connection(s) as db:
            committed = db.execute("SELECT 1 FROM reports WHERE id=?", (rid,)).fetchone()
        if not committed:
            for path, data, root in (
                (document, dump(body).encode(), s.runs),
                (evidence, archive, s.evidence),
            ):
                if path.is_file() and not path.is_symlink() and path.read_bytes() == data:
                    quarantine = root / ".unpublished"
                    quarantine.mkdir(exist_ok=True)
                    checked_path(root, quarantine)
                    path.rename(quarantine / f"{uid()}-{path.name}")
        raise


def _ensure(root, path, value, write):
    if not os.path.lexists(path):
        write(path, value)
    if canonical(read_json(checked_path(root, path))) != canonical(value):
        raise Conflict("Tệp đích không khớp với dữ liệu đã chuẩn bị")


def finish(s, run, write, result=None):
    pending = _pending(s, run)
    with connection(s, True) as db:
        # Serialize a concurrent reopen with the finalizer. Never adopt an unmarked legacy run.
        if db.execute("SELECT 1 FROM closed_runs WHERE id=?", (run,)).fetchone():
            published_ids(db, run)
            return
        record = read_json(checked_path(s.logs, pending))
        intent = record["intent"]
        entry = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
        rows = db.execute(
            "SELECT id,source_id FROM reports WHERE run=? ORDER BY rowid", (run,)
        ).fetchall()
        ids = [row["id"] for row in rows]
        # If interrupted before the final request, only a complete set of successes can be inferred.
        outcome = intent.get("result", result or dict(run=run, ids=ids, errors=[]))
        sources = [row["source_id"] for row in rows] + [e["source"] for e in outcome["errors"]]
        if (
            digest(intent) != record["checksum"]
            or intent["identity"]["run"] != run
            or outcome["run"] != run
            or outcome["ids"] != ids
            or Counter(intent["sources"]) != Counter(sources)
            or not sources
            or entry is None
            or entry["created"] != intent["created"]
            or entry["revision"] != 0
            or parse_json(entry["errors"]) not in ([], outcome["errors"])
        ):
            raise Conflict("Không thể xác minh yêu cầu công bố")
        if "result" not in intent:
            intent.update(result=outcome, finished=now())
            atomic(pending, dict(intent=intent, checksum=digest(intent)))
        db.execute("UPDATE runs SET errors=? WHERE id=?", (dump(outcome["errors"]), run))
        manifest = dict(intent["identity"], **outcome)
        folder = checked_path(s.runs, s.runs / run)
        _ensure(folder, folder / "manifest.json", manifest, write)
        _ensure(
            s.logs, s.logs / "dti" / f"{run}.json", dict(outcome, finished=intent["finished"]), write
        )
        verify_run(db, run)
        db.execute("INSERT INTO closed_runs VALUES(?)", (run,))
    # The commit is authoritative even if housekeeping is interrupted.
    try:
        pending.unlink()
    except OSError:
        logger.warning("Could not retire publication request for %s", run)


def recover(s):
    with connection(s) as db:
        runs = db.execute("SELECT id FROM runs EXCEPT SELECT id FROM closed_runs").fetchall()
    for row in runs:
        try:
            run = safe(row["id"])
            if _pending(s, run).is_file():
                outcome = None
                if getattr(s, "phase2", False) and run.startswith("web_"):
                    pending = read_json(checked_path(s.logs, _pending(s, run)))["intent"]
                    with connection(s) as db:
                        rows = db.execute(
                            "SELECT id,source_id FROM reports WHERE run=? ORDER BY rowid", (run,)
                        ).fetchall()
                    missing = Counter(pending["sources"]) - Counter(r["source_id"] for r in rows)
                    if missing:
                        outcome = dict(
                            run=run,
                            ids=[r["id"] for r in rows],
                            errors=[
                                dict(source=x, error="Gián đoạn trước khi lưu hồ sơ")
                                for x in missing.elements()
                            ],
                        )
                finish(s, run, atomic, outcome)
        except (OSError, sqlite3.Error, ValueError, TypeError, LookupError, RecursionError):
            logger.warning("Incomplete DTI publication remains unavailable: %s", row["id"])
