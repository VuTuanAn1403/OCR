"""Reconcile synthetic SQLite 001 stores without publishing any changes."""

import gzip
import json

import pytest
from openpyxl import load_workbook
from report_app import exports, services
from report_app.core import atomic, dump, read, sha
from report_app.persistence import connection, report, report_raw
from report_app.reconciliation import reconcile
from test_phase0 import cancel_second_run, history, record_decisions
from test_phase0 import synthetic_app as synthetic_app


def snapshot(root):
    return {
        path.relative_to(root): (sha(path), path.stat().st_mtime_ns) if path.is_file() else None
        for path in root.rglob("*")
    }


def remove_marker(settings):
    with connection(settings, True) as db:
        assert db.execute("delete from closed_runs where id='first'").rowcount == 1


def rehash(path):
    manifest = path.parent / "export_manifest.json"
    meta = read(manifest)
    meta["hashes"][path.name] = sha(path)
    atomic(manifest, meta)


def legacy_export(folder):
    summary = folder / "dti_summary.json"
    body = read(summary)
    for document in body["documents"]:
        document.pop("provenance")
    atomic(summary, body)
    rehash(summary)
    decisions = folder / "review_decisions.jsonl"
    events = [json.loads(line) for line in decisions.read_bytes().splitlines()]
    assert len(events) == 4
    for event in events:
        event.pop("provenance")
    atomic(decisions, "".join(dump(event) + "\n" for event in events).encode())
    rehash(decisions)


def test_legacy_three_runs_trial_is_idempotent_and_private(synthetic_app, monkeypatch):
    app = synthetic_app
    s = app.s
    sources = [dict(id=k, name=f"{k}_Report_2024.pdf") for k in "ABCDEFGHIJ"]
    for source in sources:
        (s.pdf / source["name"]).write_bytes(b"%PDF-synthetic-" + source["id"].encode())
    monkeypatch.setattr(app.bridge, "discover", lambda _: sources)
    for run in ("first", "second", "third"):
        result = app.analyze([s.raw], run)
        assert len(result["ids"]) == 10 and result["errors"] == []
        if run == "first":
            assert exports.export(app, run)["revision"] == 0
            record_decisions(app, result["ids"][0])
            assert exports.export(app, run)["revision"] == 4
            legacy_export(s.exports / run / "4")
    remove_marker(s)
    original = history(s)
    assert len(original["reports"]) == 30
    assert len({row["sha"] for row in original["reports"]}) == 10
    assert original["closed_runs"] == [{"id": "second"}, {"id": "third"}]
    before = snapshot(s.data)
    for run, expected in (("first", "eligible"), ("second", "closed"), ("third", "closed")):
        dry = reconcile(s.data, run)
        assert dry["status"] == expected and dry["issues"] == [], dry
        assert dry["report_count"] == 10 and dry["run_id"] == run
        assert "trial" not in dry
        assert snapshot(s.data) == before
        for _ in range(2):
            result = reconcile(s.data, run, trial=True)
            assert result["status"] == expected and result["issues"] == []
            trial = result["trial"]
            assert trial["first_inserted"] == int(run == "first")
            assert trial["second_inserted"] == 0
            assert trial["preserved"] is True and trial["rollback_verified"] is True
            assert snapshot(s.data) == before
    assert history(s) == original


def assert_blocked(settings, issue, run="first"):
    before = snapshot(settings.data)
    result = reconcile(settings.data, run, trial=True)
    assert result["status"] == "blocked"
    assert issue in result["issues"]
    assert "trial" not in result
    assert snapshot(settings.data) == before


@pytest.fixture
def reviewed(synthetic_app):
    app = synthetic_app
    result = app.analyze([app.s.raw], "first")
    assert result["errors"] == []
    first, second = result["ids"]
    record_decisions(app, first)
    return app, first, second


@pytest.fixture
def legacy_f1(reviewed, monkeypatch):
    # Recreate the old post-commit failure independently of the current write path.
    app, first, second = reviewed
    cancel_second_run(app, monkeypatch)
    s = app.s
    folder = s.runs / "first"
    errors = [dict(source="B", error="injected report JSON failure")]
    with connection(s, True) as db:
        assert report_raw(db, first)["source_id"] == "A"
        assert report_raw(db, second)["source_id"] == "B"
        db.execute("update runs set errors=? where id='first'", (dump(errors),))
    (folder / f"{second}.json").unlink()
    for path in (folder / "manifest.json", s.logs / "dti" / "first.json"):
        atomic(path, {**read(path), "ids": [first], "errors": errors})
    return s


def test_f1_missing_json_blocks_even_with_a_closed_marker(legacy_f1):
    assert_blocked(legacy_f1, "REPORT_FILES")
    remove_marker(legacy_f1)
    assert_blocked(legacy_f1, "REPORT_FILES")


def test_cancelled_run(synthetic_app, monkeypatch):
    app = synthetic_app
    rid = cancel_second_run(app, monkeypatch)
    with connection(app.s) as db:
        run = report(db, rid)["run"]
    assert_blocked(app.s, "RUN_INCOMPLETE", run)


@pytest.fixture
def unmarked(synthetic_app):
    app = synthetic_app
    result = app.analyze([app.s.raw], "first")
    assert result["errors"] == []
    remove_marker(app.s)
    return app.s, result["ids"]


@pytest.mark.parametrize("field", ["sha", "receipt", "id"])
def test_report_identity(unmarked, field):
    s, (first, second) = unmarked
    folder = s.runs / "first"
    path = folder / f"{first}.json"
    other = read(folder / f"{second}.json")
    atomic(path, {**read(path), field: other[field]})
    assert_blocked(s, "REPORT_CONTENT")


@pytest.mark.parametrize("field", ["sha", "receipt"])
def test_payload_identity(unmarked, field):
    s, (first, second) = unmarked
    with connection(s, True) as db:
        payload = report_raw(db, first)["payload"]
        payload[field] = report_raw(db, second)[field]
        db.execute("update reports set payload=? where id=?", (dump(payload), first))
    assert_blocked(s, "REPORT_CONTENT")


@pytest.mark.parametrize(
    "case", ["duplicate", "unknown", "truncated", "malformed", "duplicate-key", "log"]
)
def test_publication_records(unmarked, case):
    s, ids = unmarked
    manifest = s.runs / "first" / "manifest.json"
    log = s.logs / "dti" / "first.json"
    if case == "malformed":
        atomic(manifest, b"{")
    elif case == "duplicate-key":
        atomic(manifest, b'{"run":"wrong",' + manifest.read_bytes()[1:])
    elif case == "log":
        atomic(log, {**read(log), "ids": ids[:1]})
    else:
        invalid = {"duplicate": ids + ids[:1], "unknown": [ids[0], "0" * 32], "truncated": ids[:1]}
        # A matching log must not rescue a bad manifest.
        for path in (manifest, log):
            atomic(path, {**read(path), "ids": invalid[case]})
    assert_blocked(s, "RUN_LOG" if case == "log" else "MANIFEST")


@pytest.mark.parametrize("case", ["missing", "corrupt", "duplicate", "unresolved"])
def test_evidence(unmarked, case):
    s, (first, _) = unmarked
    path = s.evidence / f"{first}.json.gz"
    if case == "missing":
        path.unlink()
    elif case == "corrupt":
        atomic(path, b"invalid gzip")
    else:
        rows = json.loads(gzip.decompress(path.read_bytes()))
        rows[0]["id"] = rows[1]["id"] if case == "duplicate" else "unknown"
        atomic(path, gzip.compress(dump(rows).encode()))
    assert_blocked(s, "EVIDENCE")


@pytest.mark.parametrize("field", ["pages", "keywords"])
def test_missing_summary_fields(unmarked, field):
    s, (first, _) = unmarked
    with connection(s, True) as db:
        payload = report_raw(db, first)["payload"]
        del payload[field]
        db.execute("update reports set payload=? where id=?", (dump(payload), first))
    assert_blocked(s, "REPORT_CONTENT")


@pytest.mark.parametrize(
    "manual", ["garbage", "{}", '{"page":2,"text":"x"}', '{"page":1,"text":"x","region":[1,1,0,0]}']
)
def test_invalid_manual_review(reviewed, manual):
    app, _, _ = reviewed
    remove_marker(app.s)
    with connection(app.s, True) as db:
        db.execute("update reviews set evidence='[]', transcription=? where score=2", (manual,))
    assert_blocked(app.s, "REVIEW_HISTORY")


def test_manual_review_without_extracted_rows(synthetic_app, monkeypatch):
    app = synthetic_app
    monkeypatch.setattr(services, "extract", lambda *args: ([], [], {1: ["No rows"]}))
    first = app.analyze([app.s.raw], "first")["ids"][0]
    app.review(
        first,
        dict(
            code="IN2",
            reviewer="judge",
            score=2,
            reason="ERP",
            row_version=0,
            transcription=dict(page=1, text="ERP", region=[0.1, 0.1, 0.7, 0.3]),
        ),
    )
    remove_marker(app.s)
    result = reconcile(app.s.data, "first", trial=True)
    assert result["status"] == "eligible", result


def test_review_sequence(reviewed):
    app, first, _ = reviewed
    remove_marker(app.s)
    with connection(app.s, True) as db:
        db.execute("update reviews set row_version=3 where report=? and row_version=2", (first,))
    assert_blocked(app.s, "REVIEW_HISTORY")


@pytest.mark.parametrize(
    ("case", "issue"),
    [
        ("hash", "EXPORT_HASH"),
        ("old-ids", "EXPORT_IDS"),
        ("receipt", "EXPORT_SUMMARY"),
        ("event", "EXPORT_HISTORY"),
        ("locator", "EXPORT_HISTORY"),
        ("raw", "EXPORT_HISTORY"),
        ("stale-xlsx", "EXPORT_XLSX"),
        ("wrong-cell", "EXPORT_XLSX"),
        ("orphan", "EXPORT_ORPHAN"),
    ],
)
def test_conflicting_export(synthetic_app, case, issue):
    app = synthetic_app
    s = app.s
    first, _ = app.analyze([s.raw], "first")["ids"]
    exports.export(app, "first")
    record_decisions(app, first)
    exports.export(app, "first")
    remove_marker(s)
    folder = s.exports / "first" / "4"
    if case == "orphan":
        (folder.parent / "5").mkdir()
    elif case == "hash":
        path = folder / "dti_report.xlsx"
        atomic(path, path.read_bytes() + b"changed")
    elif case == "wrong-cell":
        path = folder / "dti_report.xlsx"
        book = load_workbook(path)
        book["Indicators_18"]["G2"] = 99
        book.save(path)
        book.close()
        rehash(path)
    elif case == "stale-xlsx":
        path = folder / "dti_report.xlsx"
        atomic(path, (folder.parent / "0" / path.name).read_bytes())
        rehash(path)
    elif case == "raw":
        path = s.evidence / f"{first}.json.gz"
        rows = json.loads(gzip.decompress(path.read_bytes()))
        rows[0]["raw"] = "different source text"
        atomic(path, gzip.compress(dump(rows).encode()))
    elif case in ("event", "locator"):
        path = folder / "review_decisions.jsonl"
        events = [json.loads(line) for line in path.read_bytes().splitlines()]
        if case == "event":
            events[0]["reason"] = "changed"
        else:
            events[1]["locators"][0]["id"] = "changed"
        atomic(path, "".join(dump(event) + "\n" for event in events).encode())
        rehash(path)
    else:
        path = (folder.parent / "0" if case == "old-ids" else folder) / "dti_summary.json"
        body = read(path)
        if case == "old-ids":
            body["documents"][0]["id"] = body["documents"][1]["id"]
        else:
            body["documents"][0]["receipt"] = "0" * 64
        atomic(path, body)
        rehash(path)
    assert_blocked(s, issue)


def test_missing_store_never_initialized(tmp_path):
    with pytest.raises(ValueError):
        reconcile(tmp_path / "absent", "first", trial=True)
    assert not list(tmp_path.iterdir())


def test_uncheckpointed_wal_refused(unmarked):
    s, _ = unmarked
    with connection(s, True) as db:
        db.execute("insert into closed_runs values('first')")
        db.commit()
        assert s.db.with_name(s.db.name + "-wal").stat().st_size > 0
        before = snapshot(s.data)
        with pytest.raises(ValueError):
            reconcile(s.data, "first", trial=True)
        assert snapshot(s.data) == before
