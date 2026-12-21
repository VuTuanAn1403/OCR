"""Exercise the per-source actions and receipt-bound warning checks on synthetic data."""

import json

import pytest
from report_app import exports
from test_phase2 import app as app
from test_phase2 import client, draft, intent, save


def test_regions_and_import(app, monkeypatch):
    from report_app.drafts import initialize
    from report_app.persistence import Conflict

    app.s.phase2 = True
    initialize(app.s)
    verify = app.bridge.verify

    def annotated(*args):
        info, doc, ex, v = verify(*args)
        v["warnings"] = [
            "Page 1: Docling unavailable or failed; heuristic fallback used",
            "Page 1: harmless",
        ]
        return info, doc, ex, v

    monkeypatch.setattr(app.bridge, "verify", annotated)
    run = app.analyze([app.s.raw], "extra")
    again = app.analyze([app.s.raw], "again")
    app.rids = run["ids"]
    app.close()
    with client(app) as c:
        service = c.app.state.service
        detail = c.get(f"http://testserver/api/v1/assessments/{app.rids[0]}?reviewer=r1").json()
        assert len(detail["review_regions"]) == 1
        data = draft(
            "ST1", score=0, evidence=[], coverage_checked=True, coverage_token=detail["coverage_token"]
        )
        saved = save(c, "ST1", data)
        body = intent(saved)
        assert c.post("review-requests", json=body).status_code == 200
        assert c.post("reviews", json=body).status_code == 400
        data.update(operation_id="fixed", draft_version=1)
        data["content"]["checked_regions"] = [detail["review_regions"][0]["id"]]
        body = intent(save(c, "ST1", data))
        body["request_id"] = "confirm2"
        assert c.post("review-requests", json=body).status_code == 200
        assert c.post("reviews", json=body).status_code == 200
        checked = c.get(f"http://testserver/api/v1/assessments/{app.rids[0]}?reviewer=r1").json()
        assert checked["history"][0]["coverage_proof"]["checked_regions"] == [
            detail["review_regions"][0]["id"]
        ]
        exports.export(service, "extra", 1)
        events = [
            json.loads(x)
            for x in next(service.s.exports.rglob("review_decisions.jsonl"))
            .read_text(encoding="utf8")
            .splitlines()
        ]
        rid = again["ids"][0]
        with pytest.raises(Conflict):
            exports.import_reviews(service, rid, [dict(events[0], coverage_proof=None)])
        assert exports.import_reviews(service, rid, events)["imported"] == 1
        assert exports.import_reviews(service, rid, events)["skipped"] == 1
        exports.export(service, "again", 1)


def test_retry_selection(app, monkeypatch):
    from report_app.core import sha
    from report_app.jobs import outcomes

    s = app.s
    pdfs = list(s.pdf.glob("*.pdf"))
    assert len(pdfs) == 2
    folder = s.raw / "web_abc"
    folder.mkdir()
    (folder / "A").mkdir()
    receipt = folder / "A/COMPLETED.json"
    receipt.write_bytes(b"ok")
    records = [dict(id=k, pdf_sha256=sha(pdf)) for k, pdf in zip("AB", pdfs)]
    (folder / "batch_input_manifest.json").write_text(json.dumps(dict(documents=records)))
    monkeypatch.setattr(
        outcomes,
        "published",
        lambda folder: dict(
            A=dict(outcome="SUCCEEDED", completion_sha256=sha(receipt)), B=dict(outcome="FAILED")
        ),
    )
    req = dict(mode="pipeline", path=str(s.pdf))
    req["inputs"] = outcomes.snapshot(s, req)
    state, _, res = outcomes.outcome(s, "abc", req, "CANCELLED", "cancel", None)
    job = dict(id="abc", request=json.dumps(req), result=json.dumps(res))
    assert outcomes.retry_request(s, job, "A")["mode"] == "analyze"
    assert outcomes.retry_request(s, job, "B")["path"] == str(pdfs[1])
    receipt.write_bytes(b"bad")
    with pytest.raises(ValueError):
        outcomes.retry_request(s, job, "A")


def test_cancelled_analysis_retains_omitted_input(app, monkeypatch):
    from report_app.jobs import outcomes

    s = app.s
    batch = s.raw / "partial"
    batch.mkdir()
    req = dict(
        mode="analyze",
        path=str(batch),
        published=True,
        inputs=[dict(id=k, path=str(batch / k)) for k in "AB"],
    )
    monkeypatch.setattr(outcomes, "published", lambda _: {"A": {"outcome": "FAILED"}})
    state, _, result = outcomes.outcome(s, "abc", req, "CANCELLED", "stop", None)
    assert state == "CANCELLED"
    assert [x["input_id"] for x in result["items"]] == ["A", "B"]
    assert not any(x["retry"] for x in result["items"])


def test_nested_source_is_selected_by_batch(app):
    from report_app.routes.v1.documents import choices

    base = app.s.raw / "collection"
    for name in ["a", "b"]:
        batch = base / name
        batch.mkdir(parents=True)
        (batch / "batch_input_manifest.json").write_text("{}")
    paths = {item["path"] for item in choices(app.s).values()}
    assert str(base) not in paths
    assert {str(base / name) for name in ["a", "b"]} <= paths
