import json
from contextlib import closing

import pytest
from report_app import cli, closures
from report_app.backup import backup, restore, verify
from report_app.core import sha
from report_app.persistence import connection
from report_app.services import App
from test_backup import _files, _settings
from test_phase0 import history
from test_phase0 import synthetic_app as synthetic_app


@pytest.fixture
def pending(synthetic_app, tmp_path):
    app = synthetic_app
    app.analyze([app.s.raw], "first")
    expected = history(app.s)
    with connection(app.s, True) as db:
        db.execute("DELETE FROM closed_runs WHERE id='first'")
    app.close()
    root = app.s.data
    before = _files(root)
    snapshot = tmp_path / "snapshot"
    assert backup(root, snapshot)["pending_runs"] == ["first"]
    frozen = _files(snapshot)
    yield snapshot, tmp_path / "candidate", frozen["manifest.json"], expected
    assert _files(root) == before
    assert _files(snapshot) == frozen


def test_prepare_preserves_history_and_replays_without_inserts(pending, tmp_path):
    snapshot, target, digest, expected = pending
    result = closures.prepare(snapshot, target, digest, ["first"])
    assert result["status"] == "ok"
    assert result["inserted"] == 1
    assert result["run_ids"] == ["first"]
    assert isinstance(result["external_references"], int)
    assert result["external_references"] == 0
    assert verify(snapshot)["pending_runs"] == ["first"]

    copy = tmp_path / "prepared"
    assert backup(target, copy)["pending_runs"] == []
    replay = tmp_path / "replay"
    again = closures.prepare(copy, replay, sha(copy / "manifest.json"), ["first"])
    assert again["inserted"] == 0
    assert again["external_references"] == result["external_references"]
    for name in ("restore1", "restore2"):
        restored = tmp_path / name
        assert restore(copy, restored)["pending_runs"] == []
        assert history(_settings(restored)) == expected
    for root in (target, replay):
        with closing(App(_settings(root))) as reopened:
            assert history(reopened.s) == expected
            assert reopened.list()


def test_prepare_only_requested_pending_runs(synthetic_app, tmp_path):
    app = synthetic_app
    app.analyze([app.s.raw], "first")
    app.analyze([app.s.raw], "second")
    expected = history(app.s)
    first, second = [row["id"] for row in expected["closed_runs"]]
    assert first == "first"
    with connection(app.s, True) as db:
        db.execute("DELETE FROM closed_runs")
    app.close()
    snapshot = tmp_path / "both"
    backup(app.s.data, snapshot)
    one = tmp_path / "one"
    assert closures.prepare(snapshot, one, sha(snapshot / "manifest.json"), [first])["inserted"] == 1
    partial = tmp_path / "partial"
    assert backup(one, partial)["pending_runs"] == [second]
    both = tmp_path / "candidate"
    result = closures.prepare(partial, both, sha(partial / "manifest.json"), [second, first])
    assert result["inserted"] == 1
    assert result["run_ids"] == [first, second]
    assert history(_settings(both)) == expected


@pytest.mark.parametrize("ids", [[], [""], [" "], ["first", "first"], ["first", "unknown"]])
def test_reject_invalid_selection_atomically(pending, ids):
    snapshot, target, digest, _ = pending
    with pytest.raises(ValueError):
        closures.prepare(snapshot, target, digest, ids)
    assert not target.exists()


def test_reject_occupied_destination(pending):
    snapshot, target, digest, _ = pending
    target.mkdir()
    (target / "existing").write_bytes(b"keep")
    before = _files(target)
    with pytest.raises(ValueError):
        closures.prepare(snapshot, target, digest, ["first"])
    assert _files(target) == before


def test_failed_publish_can_retry(pending, monkeypatch):
    snapshot, target, digest, expected = pending

    def interrupt(stage, destination):
        assert stage.is_dir()
        assert destination == target
        raise OSError("interrupted")

    before = set(target.parent.iterdir())
    with monkeypatch.context() as patch:
        patch.setattr(closures, "_publish", interrupt)
        with pytest.raises(ValueError):
            closures.prepare(snapshot, target, digest, ["first"])
    assert set(target.parent.iterdir()) == before
    assert closures.prepare(snapshot, target, digest, ["first"])["inserted"] == 1
    assert history(_settings(target)) == expected


def test_cli_requires_exact_manifest_hash(pending, capsys, monkeypatch):
    snapshot, target, digest, _ = pending
    monkeypatch.setattr(cli, "Settings", lambda *a, **k: pytest.fail("Opened default store"))
    args = [
        "--client-contract",
        "dti-1.5",
        "prepare-closures",
        "--snapshot",
        str(snapshot),
        "--destination",
        str(target),
        "--run-id",
        "first",
        "--manifest-sha256",
    ]
    with pytest.raises(ValueError):
        closures.prepare(snapshot, target, "0" * 64, ["first"])
    assert cli.main([*args, "0" * 64]) == 2
    capsys.readouterr()
    assert not target.exists()
    assert cli.main([*args, digest]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "ok"
    assert result["inserted"] == 1
    assert result["run_ids"] == ["first"]


def test_stage_cutover_pinned_delta_and_replay(pending, tmp_path, capsys):
    baseline, candidate, pin, expected = pending
    closures.prepare(baseline, candidate, pin, ["first"])
    updated = tmp_path / "updated"
    backup(candidate, updated)
    dest = tmp_path / "cutover"
    args = [
        "--client-contract",
        "dti-1.5",
        "stage-cutover",
        "--baseline",
        str(baseline),
        "--baseline-sha256",
        pin,
        "--snapshot",
        str(updated),
        "--manifest-sha256",
        sha(updated / "manifest.json"),
        "--destination",
        str(dest),
        "--run-id",
        "first",
    ]
    for i, value in ((1, "old"), (6, "0" * 64), (10, "0" * 64), (-1, "other")):
        invalid = args.copy()
        invalid[i] = value
        assert cli.main(invalid) == 2
        assert not dest.exists()
    capsys.readouterr()
    assert cli.main(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "staged" and result["activated"] is False
    assert result["replay_inserted"] == 0 and result["approved"] == 1
    assert history(_settings(dest)) == expected
    assert cli.main(args) == 2


@pytest.mark.parametrize("issue", ["CONTENT_DELTA", "LOGICAL_DELTA"])
def test_stage_cutover_refuses_unapproved_delta(pending, tmp_path, issue):
    from report_app.cutover import stage_cutover

    baseline, candidate, pin, _ = pending
    closures.prepare(baseline, candidate, pin, ["first"])
    if issue == "CONTENT_DELTA":
        (candidate / "extra.txt").write_text("unapproved")
    else:
        with closing(App(_settings(candidate))) as service, connection(service.s, True) as db:
            db.execute("INSERT INTO exposure SELECT sha,'extra-reader' FROM reports LIMIT 1")
    updated = tmp_path / "updated"
    backup(candidate, updated)
    dest = tmp_path / "cutover"
    with pytest.raises(ValueError, match=issue):
        stage_cutover(baseline, pin, updated, sha(updated / "manifest.json"), dest, ["first"])
    assert not dest.exists()
