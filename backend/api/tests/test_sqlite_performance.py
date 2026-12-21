"""Synthetic checks for lock duration, stale snapshots and the publication fast path."""

import os
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event

import pytest
from report_app.core import Settings
from report_app.persistence import Conflict, StoreConnection, connection
from report_app.services import App
from test_phase0 import synthetic_app as synthetic_app


def test_dashboard_batches_documents_and_keeps_last_review(synthetic_app, monkeypatch):
    app = synthetic_app
    ids = app.analyze([app.s.raw], "batch")["ids"]
    for score, version in [(None, 0), (0, 1)]:
        app.review(
            ids[0],
            dict(
                code="IN2",
                reviewer="r",
                score=score,
                reason="test",
                coverage_checked=True,
                row_version=version,
            ),
        )
    expected = {rid: app.detail(rid) for rid in ids}
    selects = []
    execute = StoreConnection.execute

    def count(db, sql, *args):
        if sql.lower().startswith("select"):
            selects.append(sql)
        return execute(db, sql, *args)

    monkeypatch.setattr(StoreConnection, "execute", count)
    documents = app.list()
    assert len(selects) <= 6  # Four run checks, then reviews and reports.
    assert {doc["id"] for doc in documents} == set(ids)
    for doc in documents:
        for key in ("count", "reviewed", "machine"):
            assert doc[key] == expected[doc["id"]][key]


@pytest.mark.parametrize("artifact", ["json", "archive", "payload", "manifest"])
def test_warm_cache_rejects_damaged_sibling(synthetic_app, artifact):
    app = synthetic_app
    s = app.s
    rid, other = app.analyze([s.raw], "warm")["ids"]
    assert len(app.list()) == 2
    assert app.detail(rid)["id"] == rid
    folder = s.runs / "warm"
    if artifact == "payload":
        with connection(s, True) as db:
            db.execute("UPDATE reports SET company='wrong' WHERE id=?", (other,))
    else:
        path = {
            "json": folder / f"{other}.json",
            "archive": s.evidence / f"{other}.json.gz",
            "manifest": folder / "manifest.json",
        }[artifact]
        stamp = path.stat()
        data = path.read_bytes()
        if artifact == "manifest":
            prefix, config = data.split(b'"config":"')
            first = b"a" if config[:1] != b"a" else b"b"
            data = prefix + b'"config":"' + first + config[1:]
        else:
            data = b"!" + data[1:]
        path.write_bytes(data)
        os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        assert path.stat().st_size == stamp.st_size
    assert app.list() == []
    with pytest.raises(Conflict):
        app.detail(rid, "viewer")
    with connection(s) as db:
        assert not db.execute("SELECT * FROM exposure").fetchall()


def test_blind_assignment_can_commit_while_detail_checks_publication(synthetic_app, monkeypatch):
    app = synthetic_app
    rid = app.analyze([app.s.raw], "race")["ids"][0]
    ready, proceed = Event(), Event()
    original = App.viewed

    def pause(db, row, rater):
        ready.set()
        assert proceed.wait(10)
        original(db, row, rater)

    monkeypatch.setattr(App, "viewed", staticmethod(pause))
    with ThreadPoolExecutor(max_workers=1) as workers:
        future = workers.submit(app.detail, rid, "viewer")
        try:
            assert ready.wait(10)
            with connection(app.s, True) as db:
                db.execute("INSERT INTO blind VALUES('p',?,'viewer',NULL,'now')", (rid,))
                with connection(app.s) as reader:
                    assert not reader.execute("SELECT * FROM blind").fetchall()
        finally:
            proceed.set()
        with pytest.raises(Conflict):
            future.result(timeout=10)
    with pytest.raises(Conflict):
        app.inspection_record(rid, "viewer")
    with connection(app.s) as db:
        assert not db.execute("SELECT * FROM exposure").fetchall()
        assert db.execute("SELECT count(*) FROM blind").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError):
            db.execute("DELETE FROM blind")


def test_shutdown_holds_store_until_transaction_finishes(tmp_path):
    settings = Settings(isolated=True, DATA_ROOT=tmp_path)
    app = App(settings)
    with connection(app.s, True) as db:
        db.execute("INSERT INTO pdf_roots VALUES('retained')")
        app.close()
        with pytest.raises(Conflict):
            with closing(App(settings)):
                pytest.fail("Store released before commit")
        with pytest.raises(Conflict), connection(app.s, True):
            pytest.fail("Shutting down application started another write")
    with closing(App(settings)) as successor, connection(successor.s) as db:
        assert db.execute("SELECT path FROM pdf_roots").fetchone()[0] == "retained"


def test_kill_inside_schema_setup_rolls_back_and_reopens_twice(tmp_path):
    child = """
import os, sqlite3, sys
from report_app.core import Settings
from report_app.services import App

connect = sqlite3.connect
def stop(sql):
    if 'CREATE TABLE IF NOT EXISTS reviews' in sql:
        os._exit(78)
def watch(*args, **kwargs):
    db = connect(*args, **kwargs)
    db.set_trace_callback(stop)
    return db
sqlite3.connect = watch
App(Settings(isolated=True, DATA_ROOT=sys.argv[1]))
"""
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", child, str(tmp_path)], timeout=30)
    assert result.returncode == 78
    settings = Settings(isolated=True, DATA_ROOT=tmp_path)
    with connection(settings) as db:
        assert not db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    for _ in range(2):
        with closing(App(settings)) as app, connection(app.s) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert not db.execute("PRAGMA foreign_key_check").fetchall()
            assert not db.execute("SELECT * FROM reviews").fetchall()
