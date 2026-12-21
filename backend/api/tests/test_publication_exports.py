"""Export publication and retry boundaries on isolated SQLite 001 stores."""

import pytest
from openpyxl import load_workbook
from report_app import exports
from report_app.core import atomic, read, sha
from report_app.persistence import Conflict, connection, many
from test_phase0 import synthetic_app as synthetic_app

FILES = {"dti_summary.json", "dti_report.xlsx", "review_decisions.jsonl", "export_manifest.json"}


@pytest.fixture
def published(synthetic_app):
    app = synthetic_app
    result = app.analyze([app.s.raw], "first")
    assert not result["errors"] and len(result["ids"]) == 2
    return app, result["ids"]


def registered(settings):
    with connection(settings) as db:
        return many(db, "select * from exports where run='first' order by revision")


def snapshot(folder):
    return {p.name: (sha(p), p.stat().st_mtime_ns) for p in folder.iterdir()}


def review(app, rid):
    app.review(rid, dict(code="OP1", reviewer="judge", score=None, reason="unclear", row_version=0))


@pytest.mark.parametrize("reuse", [False, True], ids=["new", "reuse"])
@pytest.mark.parametrize("case", ["missing-json", "wrong-receipt", "manifest-ids", "missing-marker"])
def test_invalid_publication_blocks_exports(published, case, reuse):
    app, (first, second) = published
    s = app.s
    folder = s.runs / "first"
    target = s.exports / "first" / "0"
    if reuse:
        old = exports.export(app, "first")
        assert exports.list_exports(s) == [dict(old, stale=0)]
        before = snapshot(target)
        assert before.keys() == FILES

    path = folder / f"{second}.json"
    if case == "missing-json":
        path.unlink()
    elif case == "wrong-receipt":
        other = read(folder / f"{first}.json")["receipt"]
        assert other != read(path)["receipt"]
        atomic(path, dict(read(path), receipt=other))
    elif case == "manifest-ids":
        manifest = folder / "manifest.json"
        atomic(manifest, dict(read(manifest), ids=[first, "0" * 32]))
    else:
        with connection(s, True) as db:
            assert db.execute("delete from closed_runs where id='first'").rowcount == 1

    assert exports.list_exports(s) == []
    if reuse:
        for name in FILES:
            with pytest.raises(Conflict):
                exports.file_for(s, old["id"], name)
    with pytest.raises(Conflict):
        exports.export(app, "first")
    if reuse:
        assert registered(s) == [old]
        assert snapshot(target) == before
    else:
        assert registered(s) == []
        assert not target.exists()


def test_revision_change_before_rename_preserves_previous_export(published, monkeypatch):
    app, (first, second) = published
    s = app.s
    old = exports.export(app, "first")
    parent = s.exports / "first"
    before = snapshot(parent / "0")
    review(app, first)

    def write_then_review(path, content):
        atomic(path, content)
        if path.name == "export_manifest.json":
            assert content["db_revision"] == 1
            review(app, second)

    with monkeypatch.context() as patch:
        patch.setattr(exports, "atomic", write_then_review)
        with pytest.raises(Conflict):
            exports.export(app, "first")
    assert not (parent / "1").exists()
    assert registered(s) == [old]
    assert exports.list_exports(s) == [dict(old, stale=1)]
    assert read(exports.file_for(s, old["id"], "dti_summary.json"))["db_revision"] == 0
    assert snapshot(parent / "0") == before
    current = exports.export(app, "first")
    assert current["revision"] == 2
    assert registered(s) == [old, current]


@pytest.fixture
def unregistered_export(published):
    app, (first, _) = published
    s = app.s
    review(app, first)
    original = exports.export(app, "first")
    folder = s.exports / "first" / "1"
    assert {p.name for p in folder.iterdir()} == FILES

    # Reproduce the durable state after rename but before SQLite commits the registration.
    with connection(s, True) as db:
        assert db.execute("delete from exports where id=?", (original["id"],)).rowcount == 1
    assert exports.list_exports(s) == []
    with pytest.raises(KeyError):
        exports.file_for(s, original["id"], "dti_summary.json")
    return app, original, folder


def test_retry_after_rename_registers_existing_files_once(unregistered_export):
    app, original, folder = unregistered_export
    s = app.s
    before = snapshot(folder)
    recovered = exports.export(app, "first")
    assert recovered == dict(original, id=recovered["id"])
    assert exports.export(app, "first") == recovered
    assert registered(s) == [recovered]
    assert exports.list_exports(s) == [dict(recovered, stale=0)]
    for name in FILES:
        assert exports.file_for(s, recovered["id"], name) == folder / name
    assert snapshot(folder) == before


def test_retry_refuses_rehashed_summary_with_wrong_ids(unregistered_export):
    app, _, folder = unregistered_export
    summary = folder / "dti_summary.json"
    body = read(summary)
    first, second = body["documents"]
    second["id"] = first["id"]
    atomic(summary, body)
    manifest = folder / "export_manifest.json"
    meta = read(manifest)
    meta["hashes"][summary.name] = sha(summary)
    atomic(manifest, meta)
    before = snapshot(folder)
    with pytest.raises(Conflict):
        exports.export(app, "first")
    assert registered(app.s) == []
    assert snapshot(folder) == before


@pytest.mark.parametrize("sheet,cell,value", [("Indicators_18", "G2", 99), ("DTI_Summary", "C2", "X")])
def test_retry_refuses_rehashed_wrong_cell(unregistered_export, sheet, cell, value):
    app, _, folder = unregistered_export
    path = folder / "dti_report.xlsx"
    workbook = load_workbook(path)
    workbook[sheet][cell] = value
    workbook.save(path)
    workbook.close()
    manifest = folder / "export_manifest.json"
    meta = read(manifest)
    meta["hashes"][path.name] = sha(path)
    atomic(manifest, meta)
    before = snapshot(folder)
    with pytest.raises(Conflict):
        exports.export(app, "first")
    assert registered(app.s) == []
    assert snapshot(folder) == before


def test_unknown_directory_is_never_replaced_or_registered(published):
    app, _ = published
    s = app.s
    folder = s.exports / "first" / "0"
    folder.mkdir(parents=True)
    (folder / "unrelated.txt").write_bytes(b"keep")
    before = snapshot(folder)
    with pytest.raises(Conflict):
        exports.export(app, "first")
    assert registered(s) == []
    assert snapshot(folder) == before
