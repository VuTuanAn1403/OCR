"""Command and storage boundaries on synthetic fixtures only."""

import json

import pytest
from report_app import cli
from report_app.persistence import connection
from report_app.reconciliation import files, reconcile
from test_phase0 import synthetic_app as synthetic_app
from test_reconciliation import remove_marker, snapshot


@pytest.fixture
def isolated_cli(monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        pytest.fail("The reconcile command must bypass application startup")

    monkeypatch.setattr(cli, "Settings", forbidden)
    monkeypatch.setattr(cli, "App", forbidden)
    monkeypatch.setenv("DATA_ROOT", str(tmp_path / "unrelated"))
    yield
    assert not (tmp_path / "unrelated").exists()


@pytest.mark.parametrize("flags", [[], ["--apply"], ["--dry-run", "--trial"], ["--tri"]])
def test_requires_explicit_mode(isolated_cli, tmp_path, flags):
    with pytest.raises(SystemExit) as error:
        cli.main(["reconcile", "--data-root", str(tmp_path), "--run-id", "first", *flags])
    assert error.value.code == 2


def test_cli_offline(isolated_cli, synthetic_app, capsys):
    app = synthetic_app
    s = app.s
    app.analyze([s.raw], "first")
    remove_marker(s)
    before = snapshot(s.data)
    args = ["reconcile", "--data-root", str(s.data), "--run-id"]
    for mode in ("--dry-run", "--trial"):
        assert cli.main([*args, "first", mode]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == "eligible"
        assert ("trial" in result) == (mode == "--trial")
    assert cli.main([*args, "unknown", "--trial"]) == 1
    assert json.loads(capsys.readouterr().out)["issues"] == ["RUN_UNKNOWN"]
    assert cli.main([*args, "../first", "--trial"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "blocked"
    assert snapshot(s.data) == before


def test_refuses_default_root(monkeypatch, tmp_path, isolated_cli):
    monkeypatch.setattr(files, "BASE", tmp_path)
    root = tmp_path / "data"
    with pytest.raises(ValueError, match="UNSAFE_ROOT"):
        reconcile(root, "first", trial=True)
    assert not root.exists()


@pytest.mark.parametrize("suffix", ["-journal", "-shm", "-wal"])
def test_refuses_sidecars(synthetic_app, suffix):
    s = synthetic_app.s
    s.db.with_name(s.db.name + suffix).touch()
    before = snapshot(s.data)
    with pytest.raises(ValueError, match="STORE_BUSY"):
        reconcile(s.data, "first", trial=True)
    assert snapshot(s.data) == before


def test_schema_drift(synthetic_app):
    app = synthetic_app
    app.analyze([app.s.raw], "first")
    remove_marker(app.s)
    with connection(app.s, True) as db:
        db.execute(
            "CREATE TRIGGER unexpected AFTER INSERT ON closed_runs BEGIN DELETE FROM exposure; END"
        )
    before = snapshot(app.s.data)
    result = reconcile(app.s.data, "first", trial=True)
    assert result["issues"] == ["SCHEMA"] and "trial" not in result
    assert snapshot(app.s.data) == before


def test_refuses_linked_database(synthetic_app, tmp_path):
    s = synthetic_app.s
    (tmp_path / "second-name").hardlink_to(s.db)
    with pytest.raises(ValueError, match="SPECIAL_FILE"):
        reconcile(s.data, "first", trial=True)
