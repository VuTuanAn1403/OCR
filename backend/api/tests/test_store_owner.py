"""One writer per synthetic store, including startup, crash recovery and HTTP races."""

import multiprocessing
import os
import runpy
import sqlite3
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi.testclient import TestClient
from report_app.core import BASE, Settings, dump
from report_app.jobs import Jobs
from report_app.main import create_app
from report_app.persistence import Conflict, connection
from report_app.services import App, publication
from test_phase0 import synthetic_app as synthetic_app


def _settings(root, **kwargs):
    return Settings(isolated=True, DATA_ROOT=root, OCR_REPO_ROOT=root / "stub", **kwargs)


def test_owner_excludes_either_shared_path_and_releases_partial_locks(tmp_path):
    root, other = tmp_path / "a", tmp_path / "b"
    first = App(_settings(root))
    with closing(first):
        for contender in (
            first.s,
            _settings(root / ".." / "a"),
            _settings(root, DATABASE_PATH=other / "test.sqlite"),
            _settings(other, DATABASE_PATH=first.s.db),
        ):
            with pytest.raises(Conflict), closing(App(contender)):
                pytest.fail("A second owner started")
        with pytest.raises(Conflict), connection(_settings(root), True):
            pytest.fail("Unowned settings started a write")
        # Both resources from failed attempts must be available to an unrelated store.
        with closing(App(_settings(other, DATABASE_PATH=other / "test.sqlite"))) as separate:
            assert separate.list() == []
        assert first.list() == []
    with closing(App(_settings(root))) as successor:
        first.close()
        with pytest.raises(Conflict), connection(first.s, True):
            pytest.fail("A stale service started a write")
        with pytest.raises(Conflict), closing(App(_settings(root))):
            pytest.fail("A second close unlocked the successor")
        assert successor.list() == []


def test_archive_apply_requires_ownership_before_prepare_or_sqlite(tmp_path, monkeypatch):
    script = BASE / "scripts/localize_archive.py"
    with closing(App(_settings(tmp_path))):
        monkeypatch.setattr(
            sys,
            "argv",
            [str(script), "--data", str(tmp_path), "--apply", "--client-contract", "dti-1.5"],
        )
        monkeypatch.setattr(Settings, "prepare", lambda s: pytest.fail("prepared before lock"))
        monkeypatch.setattr(sqlite3, "connect", lambda *a, **k: pytest.fail("opened before lock"))
        with pytest.raises(Conflict):
            runpy.run_path(str(script), run_name="__main__")


def test_failed_startup_releases_store(tmp_path, monkeypatch):
    def fail(_settings):
        raise RuntimeError("injected recovery failure")

    with monkeypatch.context() as patch:
        patch.setattr(publication, "recover", fail)
        with pytest.raises(RuntimeError, match="injected recovery failure") as failure:
            App(_settings(tmp_path))
    # Keep the traceback alive so this also tests explicit release without garbage collection.
    with closing(App(_settings(tmp_path))) as successor:
        assert failure.traceback
        assert successor.list() == []


def test_failed_lifespan_releases_store(tmp_path, monkeypatch):
    def fail(_jobs):
        raise RuntimeError("injected job recovery failure")

    server = create_app(_settings(tmp_path))
    with monkeypatch.context() as patch:
        patch.setattr(Jobs, "recover", fail)
        with pytest.raises(RuntimeError, match="injected job recovery failure"), TestClient(server):
            pytest.fail("Server started with failed recovery")
    with TestClient(
        create_app(_settings(tmp_path)),
        headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "jobs"},
    ) as client:
        assert client.get("/api/v1/jobs").json() == []


def _live_owner(root, pipe):
    app = App(_settings(root))
    with connection(app.s, True) as db:
        request = dump(dict(mode="analyze", name="fake"))
        db.executemany(
            "INSERT INTO jobs VALUES(?,?,?,'original','t','t',NULL)",
            [(state, request, state) for state in ("RUNNING", "QUEUED", "SUCCEEDED")],
        )
        # Count writes, even if an erroneous second recovery writes identical values.
        db.execute("CREATE TABLE transitions(job TEXT)")
        db.execute(
            "CREATE TRIGGER observe AFTER UPDATE ON jobs "
            "BEGIN INSERT INTO transitions VALUES(NEW.id); END"
        )
    pipe.send("ready")
    assert pipe.poll(60) and pipe.recv() == "crash"
    os._exit(79)


def test_live_jobs_survive_contenders_then_recover_once_after_owner_death(tmp_path, monkeypatch):
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    worker = ctx.Process(target=_live_owner, args=(tmp_path, child))
    worker.start()
    child.close()
    try:
        assert parent.poll(60) and parent.recv() == "ready"
        with monkeypatch.context() as patch:
            patch.setattr(sqlite3, "connect", lambda *a, **k: pytest.fail("SQLite opened before lock"))
            for _ in range(2):
                with (
                    pytest.raises(Conflict),
                    TestClient(
                        create_app(_settings(tmp_path)),
                        headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "jobs"},
                    ),
                ):
                    pytest.fail("Contender entered job recovery")
        with connection(_settings(tmp_path)) as db:
            assert db.execute("SELECT COUNT(*) FROM transitions").fetchone()[0] == 0
            assert dict(db.execute("SELECT id,state FROM jobs")) == {
                state: state for state in ("RUNNING", "QUEUED", "SUCCEEDED")
            }
        parent.send("crash")
        worker.join(30)
        assert worker.exitcode == 79
    finally:
        parent.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(30)
        worker.close()

    for _ in range(2):
        settings = _settings(tmp_path)
        with TestClient(
            create_app(settings), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "jobs"}
        ) as client:
            jobs = client.get("/api/v1/jobs")
            assert jobs.status_code == 200
            assert {item["id"]: item["state"] for item in jobs.json()} == {
                "RUNNING": "FAILED",
                "QUEUED": "FAILED",
                "SUCCEEDED": "SUCCEEDED",
            }
            with connection(settings) as db:
                assert [r[0] for r in db.execute("SELECT job FROM transitions ORDER BY job")] == [
                    "QUEUED",
                    "RUNNING",
                ]
                assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_two_http_reviews_of_same_version_commit_exactly_once(synthetic_app, monkeypatch):
    app = synthetic_app
    rid = app.analyze([app.s.raw], "race")["ids"][0]
    settings = _settings(app.s.data)
    app.close()
    ready = threading.Barrier(2, timeout=20)
    review = App.review

    def concurrent_review(self, *args, **kwargs):
        ready.wait()
        return review(self, *args, **kwargs)

    monkeypatch.setattr(App, "review", concurrent_review)
    with TestClient(
        create_app(settings), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "jobs"}
    ) as client:

        def post(reviewer):
            return client.post(
                f"/api/v1/assessments/{rid}/reviews",
                headers={"X-DTI-Client": "local", "X-DTI-Reviewer": reviewer},
                json=dict(code="IN2", reviewer=reviewer, score=None, reason="unknown", row_version=0),
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(post, ("alice", "bob")))
        assert sorted(r.status_code for r in responses) == [200, 409]
        winner = next(i for i, response in enumerate(responses) if response.status_code == 200)
        event = responses[winner].json()["event"]
        who = ("alice", "bob")[winner]

    with closing(App(settings)), connection(settings) as db:
        assert [tuple(row) for row in db.execute("SELECT event,reviewer,row_version FROM reviews")] == [
            (event, who, 1)
        ]
        assert db.execute("SELECT revision FROM runs WHERE id='race'").fetchone()[0] == 1
        assert [row[0] for row in db.execute("SELECT rater FROM exposure")] == [who]
