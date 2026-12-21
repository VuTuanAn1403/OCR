"""The first catalog read must not authorize subsequent reads of a damaged run."""

import json
import os

import pytest
from fastapi.testclient import TestClient
from report_app.main import create_app
from report_app.persistence import connection
from test_flow import app as app


@pytest.mark.parametrize(
    "artifact", ["manifest", "log", "report", "evidence", "other_report", "extra", "replace", "missing"]
)
def test_catalog_rechecks_before_exposure(app, artifact):
    s = app.s
    rid = app.rids[0]
    paths = {
        "manifest": s.runs / "first" / "manifest.json",
        "log": s.logs / "dti" / "first.json",
        "report": s.runs / "first" / f"{rid}.json",
        "evidence": s.evidence / f"{rid}.json.gz",
    }
    other = s.runs / "first" / f"{app.rids[1]}.json"
    paths.update(other_report=other, extra=other.with_name("extra.json"), replace=other, missing=other)
    app.close()
    s.phase4 = True
    headers = {"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "reader", "X-DTI-Client": "local"}
    with TestClient(create_app(s, phase2=True), headers=headers) as c:
        url = "/api/v1/catalog"
        assert c.get(url).json()["page"]["total"] == 2
        path = paths[artifact]
        original = path.read_bytes() if path.exists() else None
        if artifact == "missing":
            path.unlink()
        elif artifact == "replace":
            tmp = s.data / "replacement"
            tmp.write_bytes(b"!" * len(original))
            path.rename(s.data / "old-report")
            tmp.replace(path)
        elif original is None:
            path.write_bytes(b"{}")
        else:
            stamp = path.stat()
            path.write_bytes(b"!" * len(original))
            os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        try:
            assert c.get(url, params={"focus": rid, "scope": "all"}).status_code in (404, 409)
            assert not c.get("/api/v1/dashboard", headers={"X-DTI-Reviewer": ""}).json()["documents"]
            with connection(c.app.state.service.s) as db:
                assert not db.execute("SELECT 1 FROM exposure").fetchone()
        finally:
            if original is None:
                path.unlink()
            else:
                path.write_bytes(original)
        assert c.get(url, params={"focus": rid}).json()["page"]["total"] == 2


def test_catalog_invalidates_on_sqlite_commit(app):
    app.close()
    app.s.phase4 = True
    headers = {"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "reader", "X-DTI-Client": "local"}
    with TestClient(create_app(app.s, phase2=True), headers=headers) as c:
        url = "/api/v1/catalog"
        assert c.get(url).json()["page"]["total"] == 2
        assert c.get(url).json()["page"]["total"] == 2
        with connection(c.app.state.service.s, True) as db:
            db.execute("UPDATE reports SET company='changed' WHERE id=?", (app.rids[1],))
        assert c.get(url, params={"focus": app.rids[0]}).status_code == 404


def test_catalog_fallback_and_open_writer(app, monkeypatch):
    from report_app.services import catalog

    app.close()
    s = app.s
    s.phase4 = True
    headers = {"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "reader", "X-DTI-Client": "local"}
    with TestClient(create_app(s, phase2=True), headers=headers) as c:
        url = "/api/v1/catalog"
        assert c.get(url).json()["page"]["total"] == 2
        path = s.evidence / f"{app.rids[1]}.json.gz"
        original = path.read_bytes()
        with path.open("r+b", buffering=0) as writer:
            writer.write(b"!")
            assert c.get(url).json()["page"]["total"] == 0
        path.write_bytes(original)
        monkeypatch.setattr(catalog, "watch_publications", lambda: None)
        assert c.get(url).json()["page"]["total"] == 2
        path.write_bytes(b"!" * len(original))
        assert c.get(url).json()["page"]["total"] == 0


def test_catalog_revalidates_reformatted_report_without_hiding_run(app):
    app.close()
    s = app.s
    s.phase4 = True
    headers = {"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "reader", "X-DTI-Client": "local"}
    with TestClient(create_app(s, phase2=True), headers=headers) as c:
        url = "/api/v1/catalog"
        first = c.get(url).json()
        assert first["page"]["total"] == 2
        path = s.runs / "first" / f"{app.rids[1]}.json"
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        for _ in range(2):
            assert c.get(url).json()["documents"] == first["documents"]
        # Valid JSON with different data must still invalidate the whole publication.
        doc = json.loads(original)
        doc["company"] = "changed"
        path.write_text(json.dumps(doc), encoding="utf-8")
        for _ in range(2):
            assert c.get(url).json()["page"]["total"] == 0
        path.write_bytes(original)
        assert c.get(url).json()["documents"] == first["documents"]
