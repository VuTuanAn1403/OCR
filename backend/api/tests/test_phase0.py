"""Phase 0 controls for SQLite 001 using synthetic OCR responses."""

import base64
import json
from contextlib import closing

import pytest
from dti_engine.contracts import IND, RUBRIC
from openpyxl import load_workbook
from report_app import blind, exports, jobs, services
from report_app.core import Settings, atomic, digest, read, sha
from report_app.persistence import Conflict, connection, many, one
from report_app.services import App


@pytest.fixture
def synthetic_app(tmp_path, monkeypatch):
    settings = Settings(isolated=True, DATA_ROOT=tmp_path / "store", OCR_REPO_ROOT=tmp_path / "stub")
    sources = [dict(id=key, name=f"{key}_Report_2024.pdf") for key in ("A", "B")]
    for source in sources:
        (settings.pdf / source["name"]).write_bytes(b"%PDF-synthetic-" + source["id"].encode())

    def verify(source, _roots):
        pdf = settings.pdf / source["name"]
        info = dict(
            sha=sha(pdf),
            receipt=digest(source),
            original=str(pdf),
            keywords=[],
            approved=[],
            pages=1,
            ocr_status="NEEDS_REVIEW",
        )
        items, chunks = [], []
        for n, text in enumerate(("Đã vận hành hệ thống ERP.", "ERP dùng tại chi nhánh."), 1):
            box = [10, 20 * n, 200, 20 * n + 10]
            block = f"block-{n}"
            content = dict(text_raw=text, text_corrected=text)
            items.append(dict(id=block, source_id=f"ocr-{n}", bbox=box, **content))
            chunks.append(
                dict(
                    chunk_id=f"p{n}",
                    section_id="s",
                    spans=[dict(block_ids=[block], page=1, bbox=box)],
                    type="paragraph",
                    needs_review=True,
                    **content,
                )
            )
        page = dict(
            page=1,
            width=300,
            height=500,
            coordinate_space="pdf_points_top_left",
            transforms=[],
            items=items,
            rejected_ocr_lines=["synthetic"],
        )
        return info, dict(chunks=chunks, tables=[]), dict(pages=[page]), {}

    with closing(App(settings)) as app:
        monkeypatch.setattr(app.bridge, "discover", lambda _: sources)
        monkeypatch.setattr(app.bridge, "verify", verify)
        # A real 1x1 PNG lets offline backup verify page bytes without an OCR worker.
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
        monkeypatch.setattr(app.images, "render", lambda *args, **kwargs: (png, True))
        yield app


def record_decisions(app, rid):
    detail = app.detail(rid)
    assert len(IND) == 18 and detail["scores"].keys() == IND.keys()
    assert detail["coverage"]["1"]

    def ballot(score):
        values = {code: dict(score=None, reason="unreadable") for code in IND}
        values["ST2"] = dict(score=0, reason="absent")
        values["IN2"] = dict(score=score, reason="ERP", page=1, quote="ERP")
        return values

    for rater, score in (("blind-1", 1), ("blind-2", 2)):
        key, _ = blind.package(app, rid, rater)
        form = dict(package=key, rater=rater, sha=detail["sha"], rubric=RUBRIC, values=ballot(score))
        blind.import_form(app, form, rid)
    with pytest.raises(Conflict):
        blind.adjudicate(app, rid, ballot(1), "blind-1")
    blind.adjudicate(app, rid, ballot(2), "judge")

    # Assisted decisions follow adjudication so the judge has no exposure before the verdict.
    app.review(rid, dict(code="IN2", reviewer="judge", score=None, reason="unclear", row_version=0))
    app.review_batch(
        rid,
        [
            dict(
                code="IN2",
                reviewer="judge",
                score=2,
                reason="ERP",
                row_version=1,
                evidence=["p1", "p2"],
                transcription=dict(page=1, region=[0.1, 0.1, 0.7, 0.3], text="ERP"),
            ),
            dict(
                code="ST2",
                reviewer="judge",
                score=0,
                reason="absent",
                row_version=0,
                coverage_checked=True,
            ),
            dict(code="OP1", reviewer="judge", score=None, reason="unclear", row_version=0),
        ],
    )


def cancel_second_run(app, monkeypatch):
    # Execute the queue inline to inject cancellation exactly after A, without a timing race.
    with closing(jobs.Jobs(app)) as queue, monkeypatch.context() as patch:
        import_one = app.import_one
        job = "1234567890abcdef"

        def import_then_cancel(*args):
            rid = import_one(*args)
            queue.cancel(job)
            return rid

        patch.setattr(jobs, "uid", lambda: job)
        patch.setattr(queue.pool, "submit", lambda work, *args: work(*args))
        patch.setattr(app, "import_one", import_then_cancel)
        queue.submit(dict(mode="analyze", path=app.s.raw))
    with connection(app.s) as db:
        assert one(db, "select state from jobs where id=?", job)["state"] == "CANCELLED"
    manifest = read(app.s.runs / ("web_" + job[:12]) / "manifest.json")
    assert manifest["cancelled"] and [e["source"] for e in manifest["errors"]] == ["B"]
    (repeated,) = manifest["ids"]
    return repeated


def history(settings):
    # Preserve generated IDs and timestamps verbatim within the same store.
    with connection(settings) as db:
        assert not many(db, "pragma foreign_key_check")
        return {
            "reviews": many(db, "select * from reviews order by revision"),
            "runs": many(db, "select id, revision, errors from runs order by id"),
            "closed_runs": many(db, "select id from closed_runs order by id"),
            "reports": many(db, "select id, run, source_id, sha, receipt from reports order by id"),
            "blind": many(db, "select * from blind order by report, rater"),
            "adjudicated": many(db, "select * from adjudicated order by report"),
            "exposure": many(db, "select * from exposure order by sha, rater"),
            "jobs": many(db, "select * from jobs order by id"),
        }


@pytest.fixture
def store_001(synthetic_app, monkeypatch, request):
    app = synthetic_app
    fail_json = request.param
    folder = app.s.runs / "first"
    failed = []

    def write(path, content):
        if fail_json and path.parent == folder and content.get("company") == "B":
            failed.append(content["id"])
            raise OSError("injected report JSON failure")
        atomic(path, content)

    with monkeypatch.context() as patch:
        patch.setattr(services, "atomic", write)
        result = app.analyze([app.s.raw], "first")
    manifest = read(folder / "manifest.json")
    assert manifest["ids"] == result["ids"]
    errors = [dict(source="B", error="injected report JSON failure")] if fail_json else []
    assert manifest["errors"] == result["errors"] == errors
    assert len(failed) == int(fail_json)
    published = set(manifest["ids"])
    assert len(manifest["ids"]) == len(published) == (1 if fail_json else 2)
    assert all(read(folder / f"{rid}.json")["id"] == rid for rid in published)
    assert all(not (folder / f"{rid}.json").exists() for rid in failed)

    first = manifest["ids"][0]
    record_decisions(app, first)
    repeated = cancel_second_run(app, monkeypatch)
    return app, first, repeated, failed


@pytest.mark.parametrize(
    "store_001", [False, True], indirect=True, ids=["control", "missing-report-json"]
)
def test_001_history_after_export_and_reopen(store_001):
    app, first, repeated, _ = store_001
    assert first != repeated and app.detail(first)["sha"] == app.detail(repeated)["sha"]
    assert not app.detail(repeated)["history"]
    with pytest.raises(Conflict):
        app.detail(repeated, "blind-1")

    before = history(app.s)
    assert [(e["code"], e["score"], e["row_version"]) for e in before["reviews"]] == [
        ("IN2", None, 1),
        ("IN2", 2, 2),
        ("ST2", 0, 1),
        ("OP1", None, 1),
    ]
    assert json.loads(before["reviews"][1]["evidence"]) == ["p1", "p2"]
    assert json.loads(before["reviews"][1]["transcription"])["region"] == [0.1, 0.1, 0.7, 0.3]
    assert [row["rater"] for row in before["blind"]] == ["blind-1", "blind-2"]
    forms = [json.loads(row["submission"]) for row in before["blind"]]
    assert all(form.keys() == IND.keys() for form in forms)
    assert [form["IN2"]["score"] for form in forms] == [1, 2]
    assert json.loads(before["adjudicated"][0]["result"])["reviewer"] == "judge"
    assert before["exposure"] == [dict(sha=app.detail(first)["sha"], rater="judge")]

    assert exports.export(app, "first")["revision"] == 4
    assert history(app.s) == before
    app.close()
    for _ in range(2):
        with closing(App(app.s)) as reopened:
            assert history(reopened.s) == before


def assert_publication(app, manifest, failed):
    folder = app.s.runs / "first"
    assert read(folder / "manifest.json") == manifest
    log = read(app.s.logs / "dti" / "first.json")
    assert log["ids"] == manifest["ids"] and log["errors"] == manifest["errors"]
    published = set(manifest["ids"])
    assert {p.stem for p in folder.glob("*.json")} == published | {"manifest"}

    with connection(app.s) as db:
        run = one(db, "select errors from runs where id='first'")
        assert json.loads(run["errors"]) == manifest["errors"]
        stored = many(db, "select id, source_id from reports where run='first'")
    assert {row["id"] for row in stored} == published
    assert {row["source_id"] for row in stored} == ({"A"} if failed else {"A", "B"})
    listed = [row["id"] for row in app.list() if row["run"] == "first"]
    assert len(listed) == len(published) and set(listed) == published
    for row in stored:
        rid = row["id"]
        doc = read(folder / f"{rid}.json")
        detail = app.detail(rid)
        assert detail["id"] == doc["id"] == rid
        assert detail["company"] == doc["company"] == row["source_id"]
        assert detail["sha"] == doc["sha"] and detail["receipt"] == doc["receipt"]
        assert {match["id"] for match in app.search(rid, "ERP")} == {"p1", "p2"}
    for rid in failed:
        with pytest.raises((KeyError, Conflict)):
            app.detail(rid)
        with pytest.raises((KeyError, Conflict)):
            app.search(rid, "ERP")

    export = exports.export(app, "first")
    summary = read(exports.file_for(app.s, export["id"], "dti_summary.json"))
    assert summary["errors"] == manifest["errors"]
    exported = [row["id"] for row in summary["documents"]]
    assert len(exported) == len(published) and set(exported) == published
    workbook = exports.file_for(app.s, export["id"], "dti_report.xlsx")
    with closing(load_workbook(workbook, read_only=True)) as book:
        rows = book["DTI_Summary"].iter_rows(min_row=2, values_only=True)
        assert [row[9] for row in rows] == exported


@pytest.mark.parametrize(
    "store_001", [False, True], indirect=True, ids=["control", "missing-report-json"]
)
def test_001_publication(store_001):
    app, _, _, failed = store_001
    manifest = read(app.s.runs / "first" / "manifest.json")
    snapshot = history(app.s)
    assert len(snapshot["closed_runs"]) == len(snapshot["runs"]) == 2
    assert_publication(app, manifest, failed)
    assert history(app.s) == snapshot
    app.close()
    for _ in range(2):
        with closing(App(app.s)) as reopened:
            assert_publication(reopened, manifest, failed)
            assert history(reopened.s) == snapshot
