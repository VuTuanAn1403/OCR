"""Stopped, disposable schema 001 stores only. Never derive paths from the environment."""

import json
from contextlib import closing

import pytest
from dti_engine.contracts import IND
from report_app import backup as snapshots
from report_app import cli, exports
from report_app.backup import backup, restore, verify
from report_app.core import Settings, atomic, read, sha
from report_app.persistence import connection
from report_app.reconciliation import reconcile
from report_app.services import App, weights
from test_phase0 import cancel_second_run, history, record_decisions
from test_phase0 import synthetic_app as synthetic_app


def _files(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()}


def _settings(root):
    return Settings(isolated=True, DATA_ROOT=root, OCR_REPO_ROOT=root / "stub")


def test_backup_round_trip_and_isolated_rollback(synthetic_app, tmp_path, monkeypatch):
    app = synthetic_app
    s = app.s
    # A has an adjudication and two ballots. Only B and C can be weight references.
    sources = [dict(id=k, name=f"{k}_Report_2024.pdf") for k in "ABC"]
    (s.pdf / sources[-1]["name"]).write_bytes(b"%PDF-synthetic-C")
    monkeypatch.setattr(app.bridge, "discover", lambda _: sources)
    first, *refs = app.analyze([s.raw], "first")["ids"]
    assert len(refs) == 2
    assert exports.export(app, "first")["revision"] == 0
    record_decisions(app, first)
    for score, rid in enumerate(refs):
        app.review_batch(
            rid,
            [
                dict(
                    code=code,
                    reviewer="ref",
                    reason="test",
                    score=score,
                    evidence=["p1"],
                    row_version=0,
                    coverage_checked=True,
                )
                for code in IND
            ],
        )
    weights.freeze(app, refs, "pilot", "manager")
    latest = exports.export(app, "first")
    assert latest["revision"] == 40
    expected_history = history(s)
    assert len(expected_history["blind"]) == 2
    assert len(expected_history["adjudicated"]) == 1
    assert len(expected_history["exposure"]) == 3
    app.close()

    source = _files(s.data)
    snapshot = tmp_path / "archive"
    result = backup(s.data, snapshot)
    assert result["status"] == "ok" and result["pending_runs"] == []
    assert result["counts"]["reviews"] == 40
    assert result["counts"]["exports"] == 2
    assert result["counts"]["weights"] == 1
    manifest = read(snapshot / "manifest.json")
    assert manifest["format"] == "dti-backup-1"
    files = {
        k: v for k, v in source.items() if k not in {".dti-owner.lock", "database/dti.sqlite.owner.lock"}
    }
    assert manifest["files"] == _files(snapshot / "store") == files
    assert len(files) == result["files"]
    assert sum(p.endswith("package.zip") for p in files) == 2
    assert "logs/dti/first.json" in files and "dti/weights/pilot/weights.json" in files
    intact = _files(snapshot)
    assert verify(snapshot)["counts"] == result["counts"]

    root = tmp_path / "restored"
    assert restore(snapshot, root)["status"] == "ok"
    assert _files(root) == files
    for _ in range(2):
        with closing(App(_settings(root))) as reopened:
            assert history(reopened.s) == expected_history
            assert reopened.detail(first)["has_pdf"]
            assert reopened.lookup_weight("pilot") == read(reopened.s.weights / "pilot/weights.json")
            assert {row["revision"] for row in exports.list_exports(reopened.s)} == {0, 40}
            assert exports.export(reopened, "first") == latest
            with connection(reopened.s) as db:
                assert db.execute("pragma integrity_check").fetchone()[0] == "ok"
                assert not db.execute("pragma foreign_key_check").fetchall()

    # A post-restore write must not leak to the original, snapshot or rollback store.
    with closing(App(_settings(root))) as changed:
        changed.review(
            first, dict(code="OP1", row_version=1, reviewer="judge", score=None, reason="updated")
        )
        assert len(history(changed.s)["reviews"]) == 41
    rollback = tmp_path / "rollback"
    restore(snapshot, rollback)
    with closing(App(_settings(rollback))) as original:
        assert history(original.s) == expected_history
    assert _files(s.data) == source
    assert _files(snapshot) == intact


def test_legacy_marker_rehearsal_never_migrates_source_or_restore(synthetic_app, tmp_path):
    app = synthetic_app
    app.analyze([app.s.raw], "first")
    with connection(app.s, True) as db:
        db.execute("DELETE FROM closed_runs WHERE id='first'")
    original = history(app.s)
    app.close()
    root = app.s.data
    before = _files(root)
    snapshot, restored = tmp_path / "copy", tmp_path / "restored"
    assert backup(root, snapshot)["pending_runs"] == ["first"]
    assert verify(snapshot)["pending_runs"] == ["first"]
    assert restore(snapshot, restored)["pending_runs"] == ["first"]
    restored_files = _files(restored)
    trial = reconcile(restored, "first", trial=True)
    assert trial["status"] == "eligible"
    assert trial["trial"]["first_inserted"] == 1
    assert trial["trial"]["second_inserted"] == 0
    assert trial["trial"]["rollback_verified"]
    assert _files(restored) == restored_files
    for _ in range(2):
        with closing(App(_settings(restored))) as reopened:
            assert reopened.list() == []
            assert history(reopened.s) == original
    assert _files(root) == before


def test_closed_cancelled_run_keeps_its_exact_result(synthetic_app, tmp_path, monkeypatch):
    app = synthetic_app
    rid = cancel_second_run(app, monkeypatch)
    expected = history(app.s)
    app.close()
    snapshot, restored = tmp_path / "copy", tmp_path / "restored"
    assert backup(app.s.data, snapshot)["pending_runs"] == []
    restore(snapshot, restored)
    with closing(App(_settings(restored))) as reopened:
        assert history(reopened.s) == expected
        assert [row["id"] for row in reopened.list()] == [rid]


@pytest.fixture
def stopped(synthetic_app):
    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    app.close()
    return app.s, rid


def test_cli_explicit_stores_only(stopped, tmp_path, monkeypatch, capsys):
    s, _ = stopped
    snapshot, target = tmp_path / "backup", tmp_path / "restore"
    monkeypatch.setattr(cli, "Settings", lambda *a, **k: pytest.fail("CLI opened a default store"))
    commands = [
        ["backup", "--data-root", str(s.data), "--destination", str(snapshot)],
        ["verify-backup", "--snapshot", str(snapshot)],
        ["restore", "--snapshot", str(snapshot), "--destination", str(target)],
    ]
    for args in commands:
        assert cli.main(args) == 2
        capsys.readouterr()
        assert cli.main(["--client-contract", "dti-1.5", *args]) == 0
        assert json.loads(capsys.readouterr().out)["status"] == "ok"
    before = _files(target)
    assert cli.main(["--client-contract", "dti-1.5", *commands[-1]]) == 2
    assert _files(target) == before


def test_backup_refuses_live_owner_without_disturbing_it(synthetic_app, tmp_path):
    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    before = _files(app.s.data)
    target = tmp_path / "copy"
    with pytest.raises(ValueError):
        backup(app.s.data, target)
    assert not target.exists()
    assert _files(app.s.data) == before
    assert app.detail(rid, "owner")["id"] == rid


@pytest.mark.parametrize(
    "case", ["pending", "wal", "journal", "shm", "hardlink", "json", "evidence", "pdf", "job"]
)
def test_inconsistent_source_is_never_published(stopped, tmp_path, case):
    s, rid = stopped
    if case == "pending":
        atomic(s.logs / "dti/.pending/unfinished.json", {})
    elif case in {"wal", "journal", "shm"}:
        s.db.with_name(s.db.name + "-" + case).touch()
    elif case == "hardlink":
        (tmp_path / "external").write_bytes(b"outside")
        (s.data / "linked-file").hardlink_to(tmp_path / "external")
    elif case == "json":
        (s.runs / "first" / f"{rid}.json").unlink()
    elif case == "evidence":
        atomic(s.evidence / f"{rid}.json.gz", b"invalid")
    elif case == "pdf":
        atomic(s.pdf / "A_Report_2024.pdf", b"%PDF-changed")
    elif case == "job":
        with closing(App(_settings(s.data))) as app, connection(app.s, True) as db:
            db.execute("INSERT INTO jobs VALUES('j','{}','RUNNING','live','t','t',NULL)")
    before = _files(s.data)
    target = tmp_path / "backup"
    with pytest.raises(ValueError):
        backup(s.data, target)
    assert not target.exists()
    assert _files(s.data) == before


@pytest.mark.parametrize("damage", ["extra", "missing", "hash", "rehashed", "path", "counts"])
def test_rejects_modified_snapshot_before_restoring(stopped, tmp_path, damage):
    s, rid = stopped
    snapshot, target = tmp_path / "backup", tmp_path / "restore"
    backup(s.data, snapshot)
    manifest_path = snapshot / "manifest.json"
    manifest = read(manifest_path)
    key = f"dti/runs/first/{rid}.json"
    path = snapshot / "store" / key
    if damage == "extra":
        (snapshot / "store/unlisted").write_bytes(b"extra")
    elif damage == "missing":
        path.unlink()
    elif damage in {"hash", "rehashed"}:
        atomic(path, dict(read(path), company="WRONG"))
        if damage == "rehashed":
            manifest["files"][key] = sha(path)
    elif damage == "path":
        manifest["files"]["../outside"] = manifest["files"].pop(key)
    elif damage == "counts":
        manifest["counts"]["reports"] += 1
    atomic(manifest_path, manifest)
    before = _files(snapshot)
    with pytest.raises(ValueError):
        verify(snapshot)
    with pytest.raises(ValueError):
        restore(snapshot, target)
    assert not target.exists()
    assert not (tmp_path / "outside").exists()
    assert _files(snapshot) == before


def test_rejects_nested_or_occupied_destinations(stopped, tmp_path):
    s, _ = stopped
    snapshot = tmp_path / "backup"
    backup(s.data, snapshot)
    for operation, source in ((backup, s.data), (restore, snapshot)):
        before = _files(source)
        for dest in (source, source / "nested", s.data, snapshot):
            with pytest.raises(ValueError):
                operation(source, dest)
        assert _files(source) == before
        assert not (source / "nested").exists()


def test_fault_before_publish_leaves_no_visible_target_and_retry_works(stopped, tmp_path, monkeypatch):
    s, _ = stopped
    snapshot, restored = tmp_path / "backup", tmp_path / "restore"
    before = _files(s.data)
    for operation, source, target in ((backup, s.data, snapshot), (restore, snapshot, restored)):

        def interrupt(stage, destination):
            assert stage.is_dir() and destination == target
            raise OSError("disk full")

        with monkeypatch.context() as patch:
            patch.setattr(snapshots, "_publish", interrupt)
            with pytest.raises(ValueError):
                operation(source, target)
        assert not target.exists()
        assert operation(source, target)["status"] == "ok"
    assert _files(s.data) == before


@pytest.mark.parametrize(
    "marker", ["database/dti.sqlite", ".dti-owner.lock", "database/dti.sqlite.owner.lock"]
)
def test_no_publication_inside_another_store(stopped, tmp_path, marker):
    s, _ = stopped
    snap = tmp_path / "valid-snapshot"
    backup(s.data, snap)
    other = tmp_path / "other"
    dest = other / "nested" / "deep" / "new"
    dest.parent.mkdir(parents=True)
    flag = other / marker
    flag.parent.mkdir(exist_ok=True)
    flag.write_bytes(b"untouched")
    before = _files(other)
    for operation, src in ((restore, snap), (backup, s.data)):
        with pytest.raises(ValueError, match="UNSAFE_DESTINATION"):
            operation(src, dest)
        assert not dest.exists() and _files(other) == before


@pytest.mark.parametrize(
    "damage", ["invalid", "empty", "wrong-form", "extra", "page", "duplicate", "crc"]
)
def test_reject_bad_blind_package(synthetic_app, tmp_path, damage):
    import zipfile

    from report_app import blind

    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    _, path = blind.package(app, rid, "first")
    _, other = blind.package(app, rid, "second")
    app.close()
    with zipfile.ZipFile(path) as z:
        members = {name: z.read(name) for name in z.namelist()}
    if damage == "wrong-form":
        with zipfile.ZipFile(other) as z:
            members["index.html"] = z.read("index.html")
    if damage == "empty":
        members.clear()
    if damage == "extra":
        members["../other"] = b"extra"
    if damage == "page":
        members["pages/1.png"] = b"not an image"
    with zipfile.ZipFile(path, "w") as z:
        for name, body in members.items():
            z.writestr(name, body)
        if damage == "duplicate":
            with pytest.warns(UserWarning, match="Duplicate"):
                z.writestr("index.html", members["index.html"])
    if damage == "invalid":
        path.write_bytes(b"not a zip")
    if damage == "crc":
        data = bytearray(path.read_bytes())
        data[data.index(members["pages/1.png"]) + 20] ^= 1
        path.write_bytes(data)
    before = _files(app.s.data)
    with pytest.raises(ValueError, match="BLIND_PACKAGE"):
        backup(app.s.data, tmp_path / "broken")
    assert not (tmp_path / "broken").exists()
    assert _files(app.s.data) == before


def test_reject_swapped_ballot_zip_even_if_manifest_matches(synthetic_app, tmp_path):
    from report_app import blind

    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    _, first = blind.package(app, rid, "alpha")
    _, second = blind.package(app, rid, "beta")
    app.close()
    snap = tmp_path / "snapshot"
    backup(app.s.data, snap)
    name = first.relative_to(app.s.data).as_posix()
    target = snap / "store" / name
    target.write_bytes(second.read_bytes())
    manifest = read(snap / "manifest.json")
    manifest["files"][name] = sha(target)
    atomic(snap / "manifest.json", manifest)
    with pytest.raises(ValueError, match="BLIND_PACKAGE"):
        verify(snap)
    with pytest.raises(ValueError, match="BLIND_PACKAGE"):
        restore(snap, tmp_path / "restored")
    assert not (tmp_path / "restored").exists()


@pytest.mark.parametrize("damage", ["intact", "missing", "invalid"])
def test_orphan_assignment_blocks_every_snapshot_step(synthetic_app, tmp_path, damage):
    import sqlite3

    from report_app import blind

    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    key, path = blind.package(app, rid, "alpha")
    app.close()
    root = app.s.data
    snap = tmp_path / "good"
    backup(root, snap)
    name = path.relative_to(root)
    database = app.s.db.relative_to(root)

    for store in (root, snap / "store"):
        with closing(sqlite3.connect(store / database)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            assert db.execute("UPDATE blind SET report=NULL WHERE id=?", (key,)).rowcount == 1
            db.commit()
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        if damage == "missing":
            (store / name).unlink()
        elif damage == "invalid":
            (store / name).write_bytes(b"broken")
    # A consistent byte inventory must not hide a broken relationship.
    manifest = read(snap / "manifest.json")
    manifest["files"] = _files(snap / "store")
    atomic(snap / "manifest.json", manifest)
    before = _files(root), _files(snap)
    for operation, args in (
        (backup, (root, tmp_path / "bad")),
        (verify, (snap,)),
        (restore, (snap, tmp_path / "restored")),
    ):
        with pytest.raises(ValueError, match="BLIND_ASSIGNMENT"):
            operation(*args)
    assert not (tmp_path / "bad").exists()
    assert not (tmp_path / "restored").exists()
    assert (_files(root), _files(snap)) == before


@pytest.mark.parametrize("damage", ["invalid", "swapped", "missing", "bad-page"])
def test_reissue_checks_assigned_zip_before_return(synthetic_app, damage):
    import zipfile

    from report_app import blind

    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    key, path = blind.package(app, rid, "alpha")
    other_key, other = blind.package(app, rid, "beta")
    before = _files(app.s.blind)
    assert blind.package(app, rid, "ALPHA") == (key, path)
    assert _files(app.s.blind) == before
    if damage == "invalid":
        path.write_bytes(b"broken")
    elif damage == "swapped":
        path.write_bytes(other.read_bytes())
    elif damage == "missing":
        path.unlink()
    else:
        with zipfile.ZipFile(path) as z:
            html = z.read("index.html")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("index.html", html)
            z.writestr("pages/1.png", b"malformed")
    damaged = _files(app.s.blind)
    with pytest.raises(ValueError, match="BLIND_PACKAGE"):
        blind.package(app, rid, "alpha")
    assert _files(app.s.blind) == damaged
    assert blind.package(app, rid, "beta") == (other_key, other)
    with connection(app.s) as db:
        assert {row[0] for row in db.execute("SELECT id FROM blind")} == {key, other_key}


def test_reissue_http_does_not_serve_corrupt_archive(synthetic_app):
    from fastapi.testclient import TestClient
    from report_app import blind
    from report_app.main import create_app

    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    _, path = blind.package(app, rid, "alpha")
    headers = {"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "alpha", "X-DTI-Client": "local"}
    with TestClient(create_app(service=app), headers=headers) as client:
        url = "/api/v1/blind-packages/export"
        body = {"id": rid, "rater": "alpha"}
        response = client.post(url, json=body)
        assert response.status_code == 200 and response.content == path.read_bytes()
        path.write_bytes(b"damaged-archive")
        response = client.post(url, json=body)
        assert response.status_code == 400
        assert response.json()["detail"] == "BLIND_PACKAGE"
        assert "content-disposition" not in response.headers
        assert path.read_bytes() == b"damaged-archive"


def test_first_render_failure_leaves_no_assignment_and_can_retry(synthetic_app, tmp_path, monkeypatch):
    from report_app import blind

    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]

    def transient(*args, **kwargs):
        raise OSError("temporary render error")

    with monkeypatch.context() as patch:
        patch.setattr(app.images, "render", transient)
        with pytest.raises(OSError, match="temporary render"):
            blind.package(app, rid, "alpha")
    with connection(app.s) as db:
        assert not db.execute("SELECT 1 FROM blind").fetchone()
    assert not list(app.s.blind.iterdir())
    key, path = blind.package(app, rid, "alpha")
    assert blind.package(app, rid, "alpha") == (key, path)
    app.close()
    assert backup(app.s.data, tmp_path / "retry")["counts"]["blind"] == 1
