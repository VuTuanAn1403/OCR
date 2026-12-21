"""Crash and visibility controls for F1. All paths belong to pytest's synthetic store."""

import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from report_app import blind, cli, exports, services
from report_app.core import Settings, atomic, dump, read, sha
from report_app.main import create_app
from report_app.persistence import Conflict, StoreConnection, connection
from report_app.services import App, publication
from test_phase0 import synthetic_app as synthetic_app


def _crash(root, stage):
    from test_phase0 import synthetic_app

    with pytest.MonkeyPatch.context() as patch:
        fixture = synthetic_app.__wrapped__(root, patch)
        app = next(fixture)
        write = services.atomic
        execute = StoreConnection.execute
        replace = Path.replace

        def stop_replace(path, target):
            if stage == "manifest-temp" and target.name == "manifest.json":
                os._exit(79)
            return replace(path, target)

        def interrupt(path, value):
            if stage == "before-manifest" and path.name == "manifest.json":
                os._exit(79)
            write(path, value)
            if stage == "report" and path.parent == app.s.runs / "first":
                os._exit(79)
            if stage == "manifest" and path.name == "manifest.json":
                os._exit(79)
            if stage == "log" and path.name == "first.json":
                os._exit(79)

        def stop_export(db, sql, *args):
            if stage == "export" and sql.lower().startswith("insert into exports"):
                os._exit(79)
            return execute(db, sql, *args)

        patch.setattr(services, "atomic", interrupt)
        patch.setattr(Path, "replace", stop_replace)
        if stage == "before-finish":
            patch.setattr(publication, "finish", lambda *args: os._exit(79))
        patch.setattr(StoreConnection, "execute", stop_export)
        app.analyze([app.s.raw], "first")
        exports.export(app, "first")
        pytest.fail("Fault was not reached")


@pytest.mark.parametrize(
    "stage", ["report", "before-finish", "before-manifest", "manifest-temp", "manifest", "log", "export"]
)
def test_hard_stop_and_two_reopens(tmp_path, stage):
    child = subprocess.run(
        [
            sys.executable,
            "-B",
            "-X",
            "utf8",
            "-c",
            "import sys; from pathlib import Path; from test_publication import _crash; "
            "_crash(Path(sys.argv[1]),sys.argv[2])",
            str(tmp_path),
            stage,
        ],
        cwd=Path(__file__).parent,
        timeout=60,
    )
    assert child.returncode == 79
    s = Settings(isolated=True, DATA_ROOT=tmp_path / "store", OCR_REPO_ROOT=tmp_path / "stub")
    folder = s.runs / "first"
    with connection(s) as db:
        assert not db.execute("SELECT * FROM exports").fetchall()
        assert bool(db.execute("SELECT * FROM closed_runs").fetchone()) == (stage == "export")
    ids = {p.stem for p in folder.glob("*.json") if p.stem != "manifest"}
    assert len(ids) == (1 if stage == "report" else 2)
    first_export = None
    for _ in range(2):
        with closing(App(s)) as app:
            if stage == "report":
                # The process died before the first DB commit. A file cannot authorize itself.
                assert app.list() == []
                with pytest.raises(KeyError):
                    app.detail(next(iter(ids)), "qa")
                with pytest.raises(Conflict):
                    exports.export(app, "first")
                continue
            assert {row["id"] for row in app.list()} == ids
            assert set(read(folder / "manifest.json")["ids"]) == ids
            assert set(read(s.logs / "dti/first.json")["ids"]) == ids
            entry = exports.export(app, "first")
            first_export = first_export or entry
            assert entry == first_export
            assert len(exports.list_exports(s)) == 1
            with connection(s) as db:
                assert db.execute("PRAGMA foreign_key_check").fetchall() == []
                assert db.execute("SELECT count(*) FROM closed_runs").fetchone()[0] == 1
                assert db.execute("SELECT count(*) FROM reports").fetchone()[0] == 2


REQUIRED_FIELDS = ("pages", "n_rows", "approved", "original", "metadata_source", "warning_count")


@pytest.mark.parametrize(
    "target", ["document", "evidence", "manifest", "log", "marker", "legacy-gzip", *REQUIRED_FIELDS]
)
def test_damage_blocks_readers_and_writes(synthetic_app, monkeypatch, capsys, target):
    app = synthetic_app
    s = app.s
    good = app.analyze([s.raw], "good")["ids"]
    rid, other = app.analyze([s.raw], "damaged")["ids"]
    folder = s.runs / "damaged"
    if target in REQUIRED_FIELDS or target == "legacy-gzip":
        with connection(s, True) as db:
            payload = json.loads(
                db.execute("SELECT payload FROM reports WHERE id=?", (rid,)).fetchone()[0]
            )
            if target in REQUIRED_FIELDS:
                del payload[target]
            else:
                del payload["evidence_sha256"]
                atomic(s.evidence / f"{rid}.json.gz", b"corrupt")
            db.execute("UPDATE reports SET payload=? WHERE id=?", (dump(payload), rid))
    elif target == "marker":
        with connection(s, True) as db:
            db.execute("DELETE FROM closed_runs WHERE id='damaged'")
    else:
        path = {
            "document": folder / f"{other}.json",
            "evidence": s.evidence / f"{other}.json.gz",
            "manifest": folder / "manifest.json",
            "log": s.logs / "dti/damaged.json",
        }[target]
        atomic(path, b"broken")
    with TestClient(
        create_app(service=app), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "qa"}
    ) as client:
        dashboard = client.get("/api/v1/dashboard").json()
        assert {x["id"] for x in dashboard["documents"]} == set(good)
        assert [x["id"] for x in dashboard["runs"]] == ["good"]
        link = f"/api/v1/assessments/{rid}"
        for url in (link + "?reviewer=qa", link + "/search?q=ERP", f"/api/v1/documents/{rid}/keywords"):
            assert client.get(url).status_code == 409
        assert (
            client.post(
                link + "/reviews",
                headers={"X-DTI-Client": "local"},
                json=dict(code="IN2", score=None, reason="test", reviewer="qa", row_version=0),
            ).status_code
            == 409
        )
    with pytest.raises(Conflict):
        blind.package(app, rid, "blind")
    app.close()
    monkeypatch.setattr(cli, "Settings", lambda: s)
    capsys.readouterr()
    assert cli.main(["--client-contract", "dti-1.5", "documents"]) == 0
    assert {r["id"] for r in json.loads(capsys.readouterr().out)} == set(good)
    with connection(Settings(isolated=True, DATA_ROOT=s.data)) as db:
        for table in ["exposure", "reviews", "blind"]:
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM reports").fetchone()[0] == 4


def test_no_visibility_until_final_marker(synthetic_app, monkeypatch):
    app = synthetic_app
    checked = []

    def observe(path, value):
        atomic(path, value)
        if path.name == "first.json":
            checked.append(value["ids"])
            assert not app.list()
            with pytest.raises(Conflict):
                app.detail(value["ids"][0])
            with pytest.raises(Conflict):
                exports.export(app, "first")

    monkeypatch.setattr(services, "atomic", observe)
    result = app.analyze([app.s.raw], "first")
    assert checked == [result["ids"]]
    assert {row["id"] for row in app.list()} == set(result["ids"])


def test_failure_after_document_rename_preserves_other_reports(synthetic_app, monkeypatch):
    app = synthetic_app
    failed = []

    def after_rename(path, value):
        atomic(path, value)
        if path.parent == app.s.runs / "first" and value.get("company") == "B":
            failed.append(value["id"])
            raise OSError("after rename")

    monkeypatch.setattr(services, "atomic", after_rename)
    result = app.analyze([app.s.raw], "first")
    assert len(failed) == 1 and len(result["ids"]) == 1
    assert result["errors"] == [dict(source="B", error="after rename")]
    assert [r["company"] for r in app.list()] == ["A"]
    assert not (app.s.evidence / f"{failed[0]}.json.gz").exists()
    assert not (app.s.runs / "first" / f"{failed[0]}.json").exists()
    assert exports.export(app, "first")["revision"] == 0


def test_recovery_does_not_overwrite_foreign_manifest(synthetic_app, monkeypatch):
    app = synthetic_app
    path = app.s.runs / "first/manifest.json"

    def disk_full(dest, value):
        if dest == path:
            raise OSError("disk full")
        atomic(dest, value)

    with monkeypatch.context() as patch:
        patch.setattr(services, "atomic", disk_full)
        with pytest.raises(OSError, match="disk full"):
            app.analyze([app.s.raw], "first")
    atomic(path, {"run": "unrelated"})
    before = sha(path)
    app.close()
    for _ in range(2):
        with closing(App(app.s)) as reopened:
            assert reopened.list() == []
            assert sha(path) == before
            with pytest.raises(Conflict):
                exports.export(reopened, "first")
