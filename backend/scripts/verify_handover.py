"""Focused Windows handover check. Run with the installed bundle interpreter and scripts path."""

from pathlib import Path
from tempfile import TemporaryDirectory

from cpu_demo import open_demo, readonly
from fastapi.testclient import TestClient
from lab import open_lab
from report_app import backup, services
from report_app.core import Settings
from report_app.persistence import Conflict

headers = {"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "reviewer", "X-DTI-Client": "local"}


def ok(r):
    assert r.status_code == 200, (r.status_code, r.text[:180])
    return r.json()


with TemporaryDirectory(prefix="handover-") as t:
    base = Path(t)
    with TestClient(open_lab(base / "lab"), headers=headers) as reader:
        assert ok(reader.get("/api/v1/catalog"))["runtime"] == {"workspace": "lab", "gpu": False}
        service = reader.app.state.service
        missing = service.s.raw / "incomplete"
        missing.mkdir()
        assert service.bridge.ask("discover", path=str(missing))[0]["source_error"]
    root = base / "data"
    with TestClient(open_demo(root), headers=headers) as c:
        assert c.get("/").status_code == 200
        page = ok(c.get("/api/v1/catalog"))
        assert page["page"]["total"] == 12
        rid = page["documents"][0]["id"]
        run = page["page"]["run"]
        nextpage = ok(c.get("/api/v1/catalog", params={"cursor": page["page"]["next"]}))
        assert len(nextpage["documents"]) == 2
        url = f"/api/v1/assessments/{rid}"
        d = ok(c.get(url + "?reviewer=reviewer"))
        assert d["has_pdf"]
        ev = d["scores"]["IN2"]["evidence"][0]
        pdf = c.get(f"/api/v1/documents/{rid}/pdf")
        assert pdf.headers["content-type"] == "application/pdf" and pdf.content.startswith(b"%PDF-")
        body = dict(
            draft_id="demo",
            operation_id="save",
            base_row_version=0,
            draft_version=0,
            content=dict(score=2, reason="ERP", evidence=[ev["id"]]),
        )
        assert (
            c.put(url + "/drafts/IN2", json=body, headers={"X-Client-Contract": "dti-1.5"}).status_code
            == 409
        )
        draft = ok(c.put(url + "/drafts/IN2", json=body))
        source = next(s for s in ok(c.get("/api/v1/sources")) if s["kind"] == "pdf")
        assert c.post("/api/v1/jobs", json=dict(mode="ocr", source=source["id"])).status_code == 400
    try:
        services.App(Settings(isolated=True, DATA_ROOT=root))
    except Conflict:
        pass
    else:
        raise AssertionError("old client")
    with TestClient(open_demo(root), headers=headers) as c:
        assert ok(c.get(url + "/drafts")) == [draft]
        req = dict(
            request_id="confirm",
            kind="single",
            refs=[{k: draft[k] for k in ("draft_id", "draft_version", "base_row_version", "code")}],
        )
        ok(c.post(url + "/review-requests", json=req))
        receipt = ok(c.post(url + "/reviews", json=req))
        assert receipt["run_revision"] == 1
        entry = ok(c.post("/api/v1/exports", json=dict(run=run, revision=1)))
        workbook = c.get("/api/v1/exports/" + entry["id"])
        assert workbook.content.startswith(b"PK") and workbook.headers["content-type"].endswith(
            "spreadsheetml.sheet"
        )
        for name, mime in (
            ("dti_summary.json", "application/json"),
            ("review_decisions.jsonl", "application/x-ndjson"),
        ):
            response = c.get("/api/v1/exports/" + entry["id"], params={"name": name})
            assert response.status_code == 200 and response.headers["content-type"].startswith(mime)
        assert ok(c.get("/api/v1/catalog?include_exports=true"))["exports"]
    backup.backup(root, base / "backup", phase2=True)
    with TestClient(readonly(base / "backup")) as c:
        assert len(ok(c.get("/api/v1/documents"))) == 12
        assert c.post(url + "/reviews", json=req).status_code == 404
        assert c.get(url + "/drafts").status_code == 404
    backup.restore(base / "backup", base / "restored", phase2=True)
    with TestClient(open_demo(base / "restored"), headers=headers) as c:
        assert ok(c.post(url + "/reviews", json=req)) == receipt
        assert len(ok(c.get(url + "?reviewer=reviewer"))["history"]) == 1
    print(
        "CPU: 12 reports, source PDF, draft, restart, confirm, export, backup, read-only, restore, replay OK"
    )
