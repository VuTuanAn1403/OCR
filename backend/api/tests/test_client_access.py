"""Compatibility, exposure and blind review checks on synthetic stores."""

import json
from urllib.parse import quote

import pytest
from dti_engine.contracts import IND, RUBRIC
from fastapi.testclient import TestClient
from report_app import blind, cli, exports
from report_app.core import sha
from report_app.main import create_app
from report_app.persistence import connection
from test_phase0 import synthetic_app as synthetic_app


def client_headers(viewer):
    return {
        "X-Client-Contract": "dti-1.5",
        "X-DTI-Reviewer": quote(viewer, safe=""),
        "X-DTI-Client": "local",
    }


def files(app):
    return {str(p.relative_to(app.s.data)): sha(p) for p in app.s.data.rglob("*") if p.is_file()}


@pytest.mark.parametrize("version", [None, "dti-1.4", "unknown"])
def test_legacy_access_has_no_side_effects(synthetic_app, version):
    app = synthetic_app
    rid = app.analyze([app.s.raw], "first")["ids"][0]
    headers = client_headers("legacy")
    headers.pop("X-Client-Contract")
    if version:
        headers["X-Client-Contract"] = version
    api = create_app(service=app)
    with TestClient(api, headers=headers) as client:
        before = files(app)
        data = client.get("/api/v1/dashboard?scope=all").json()
        assert data["documents"] == client.get("/api/v1/documents").json()
        assert len(data["documents"]) == 2
        assert all(set(d) == {"id", "company", "year", "run"} for d in data["documents"])
        assert not any(data[k] for k in ("weights", "exports", "ballots", "runs"))
        for path, methods in api.openapi()["paths"].items():
            for method in methods:
                if method == "get" and path in {"/api/v1/dashboard", "/api/v1/documents"}:
                    continue
                url = path.replace("{id}", rid).replace("{page}", "1") + "?reviewer=legacy"
                response = client.request(method, url, json={"run": "first"})
                assert response.status_code == 409, (path, response.text)
                assert response.json()["code"] == "CLIENT_UPGRADE_REQUIRED"
        assert files(app) == before


def test_old_cli_cannot_start_recovery_or_open_store(monkeypatch, capsys):
    monkeypatch.setattr(cli, "Settings", lambda: pytest.fail("Opened store before compatibility check"))
    for prefix in (
        [],
        ["--client-contract", "old"],
        ["--client-contract", "dti-1.5", "--client-contract", "old"],
    ):
        for command in (
            ["serve"],
            ["documents"],
            ["assessment", "--reviewer", "r", "--id", "A"],
            ["analyze", "--from", "never"],
        ):
            assert cli.main(prefix + command) == 2
            assert json.loads(capsys.readouterr().err)["code"] == "CLIENT_UPGRADE_REQUIRED"


def test_current_access_checks_every_sha_including_repeated_pdf(synthetic_app, monkeypatch):
    app = synthetic_app
    a, b = app.analyze([app.s.raw], "first")["ids"]
    other_a, other_b = app.analyze([app.s.raw], "other")["ids"]
    item = exports.export(app, "other")
    blind.package(app, b, "Thử nghiệm")
    with TestClient(create_app(service=app), headers=client_headers("THỬ NGHIỆM")) as client:
        assert client.get("/api/v1/assessments/" + other_a + "?reviewer=another").status_code == 409
        data = client.get("/api/v1/dashboard").json()
        assert all(row["restricted"] and "machine" not in row for row in data["documents"])
        assert not data["exports"]
        for suffix in (
            f"assessments/{other_b}?reviewer={quote('Thử nghiệm')}",
            f"assessments/{other_b}/search?q=erp",
            f"documents/{other_b}/keywords",
            f"documents/{other_b}/pdf",
            f"documents/{other_b}/pages/1/image",
            f"documents/{other_b}/pages/1/text",
            f"evidence/{other_b}/crop?eid=p1",
            f"assessments/{other_a}/validation?reviewer={quote('Thử nghiệm')}",
            f"assessments/{a}/run-verification?reviewer={quote('Thử nghiệm')}",
            f"exports/{item['id']}?name=dti_report.xlsx",
            f"exports/{item['id']}?name=review_decisions.jsonl",
        ):
            response = client.get("/api/v1/" + suffix)
            assert response.status_code == 409, (suffix, response.text[:240])
        assert client.post("/api/v1/exports", json={"run": "first"}).status_code == 409
        with connection(app.s) as db:
            assert not db.execute("SELECT * FROM exposure").fetchall()
        bulk = client.get("/api/v1/dashboard?scope=all").json()
        assert {r["id"] for r in bulk["documents"] if "machine" in r} == {a, other_a}
        with connection(app.s) as db:
            assert db.execute("SELECT COUNT(*) FROM exposure").fetchone()[0] == 1
        ok = client_headers("allowed")
        assert client.get(f"/api/v1/exports/{item['id']}", headers=ok).status_code == 200
        with connection(app.s) as db:
            assert db.execute("SELECT COUNT(*) FROM exposure WHERE rater='allowed'").fetchone()[0] == 2
    app.close()
    monkeypatch.setattr(cli, "Settings", lambda: app.s)
    for command in (
        ["export", "--run-id", "other"],
        ["validate", "--id", a],
        ["search", "--id", other_b, "--query", "ERP"],
    ):
        assert cli.main(["--client-contract", "dti-1.5", *command, "--reviewer", "Thử nghiệm"]) == 2


def test_blind_receipt_never_reveals_peer_or_machine(synthetic_app):
    app = synthetic_app
    rid = app.analyze([app.s.raw], "pair")["ids"][0]
    values = {code: dict(score=0, reason="test") for code in IND}
    url = "/api/v1/blind-packages/"
    with TestClient(create_app(service=app)) as client:
        for user in ("first", "second"):
            key, _ = blind.package(app, rid, user)
            payload = dict(
                package=key, sha=app.detail(rid)["sha"], rater=user, rubric=RUBRIC, values=values
            )
            response = client.post(url + "import", headers=client_headers(user), json=payload)
            assert response.json() == {"submitted": True}
            assert client.get(url + rid, headers=client_headers(user)).json() == {"submitted": True}
        assert "forms" in client.get(url + rid, headers=client_headers("judge")).json()
        blind.adjudicate(app, rid, values, "judge")
        for user in ("first", "second"):
            assert client.get(url + rid, headers=client_headers(user)).json() == {"submitted": True}
        assert "adjudicated" in client.get(url + rid, headers=client_headers("judge")).json()
        assert client.get(url + rid, headers=client_headers("someone")).json() == {"count": 2}


def test_launcher_rejects_stale_listener_and_redirect(synthetic_app):
    import runpy
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from pathlib import Path
    from threading import Thread

    ready = runpy.run_path(str(Path(__file__).parents[2] / "scripts" / "launch.py"))["is_ready"]
    with TestClient(create_app(service=synthetic_app)) as client:
        current = client.get("/openapi.json")
    stale = {"X-Server-Contract": "dti-1.5"}
    replies = [
        (200, {}, current.content),
        (200, stale, current.content),
        (200, dict(current.headers), b"null"),
        (302, {"Location": "/new"}, b""),
        (200, dict(current.headers), current.content),
    ]
    paths = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            status, headers, body = replies[0]
            self.send_response(status)
            for name, value in headers.items():
                if name.lower() in ("location", "x-server-contract", "x-server-revision"):
                    self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            for expected in [False, False, False, False, True]:
                assert ready(f"http://127.0.0.1:{server.server_port}") is expected
                replies.pop(0)
        finally:
            server.shutdown()
            worker.join(5)
    assert paths == ["/openapi.json"] * 5


def test_reference_scores_stay_private_across_runs(synthetic_app, monkeypatch):
    from report_app.services import weights

    app = synthetic_app
    refs = app.analyze([app.s.raw], "refs")["ids"]
    for score, rid in enumerate(refs):
        app.review_batch(
            rid,
            [
                dict(
                    code=code,
                    reviewer="judge",
                    reason="sample",
                    score=score,
                    evidence=["p1"],
                    row_version=0,
                    coverage_checked=True,
                )
                for code in IND
            ],
        )
    frozen = weights.freeze(app, refs, "pilot", "manager")
    by_id = {ref["id"]: ref for ref in frozen["refs"]}
    assert by_id[refs[1]]["values"] == [1] * 18
    (app.s.pdf / "C_Report_2024.pdf").write_bytes(b"%PDF-synthetic-C")
    monkeypatch.setattr(app.bridge, "discover", lambda _: [dict(id="C", name="C_Report_2024.pdf")])
    result = app.analyze([app.s.raw], "using", "pilot")["ids"][0]
    item = exports.export(app, "using")
    # A historical assignment can predate the exclusion rule.
    with connection(app.s, True) as db:
        db.execute("INSERT INTO blind VALUES(?,?,?,NULL,?)", ("legacy", refs[0], "blind", "old"))
    with TestClient(create_app(service=app), headers=client_headers("blind")) as client:
        dash = client.get("/api/v1/dashboard").json()
        assert item["id"] not in [row["id"] for row in dash["exports"]]
        response = client.get(f"/api/v1/assessments/{result}?reviewer=blind")
        assert response.status_code == 200, response.text
        detail = response.json()
        for public in (dash["weights"][-1], detail["weights"]):
            assert public["w"] == frozen["w"]
            assert not {"refs", "sensitivity", "zero_share", "preview_id", "ballots"} & public.keys()
        assert client.get(f"/api/v1/exports/{item['id']}").status_code == 409
        assert client.post("/api/v1/exports", json={"run": "using"}).status_code == 409
        with connection(app.s) as db:
            assert not db.execute(
                "SELECT 1 FROM exposure WHERE sha=? AND rater='blind'", (by_id[refs[1]]["sha"],)
            ).fetchone()
        assert (
            client.get(f"/api/v1/exports/{item['id']}", headers=client_headers("allowed")).status_code
            == 200
        )
        with connection(app.s) as db:
            assert db.execute("SELECT count(*) FROM exposure WHERE rater='allowed'").fetchone()[0] == 3


@pytest.mark.parametrize("endpoint", ["image", "verification", "validation", "blind"])
def test_repeat_reads_do_not_contend_for_sqlite_writer(synthetic_app, endpoint):
    from test_phase0 import record_decisions

    app = synthetic_app
    rid, other = app.analyze([app.s.raw], "first")["ids"]
    if endpoint == "blind":
        record_decisions(app, rid)
    urls = {
        "image": f"/api/v1/documents/{rid}/pages/1/image",
        "verification": f"/api/v1/assessments/{rid}/verification?reviewer=judge",
        "validation": f"/api/v1/assessments/{rid}/validation?reviewer=judge",
        "blind": f"/api/v1/blind-packages/{rid}",
    }
    with TestClient(create_app(service=app), headers=client_headers("judge")) as client:
        # Record both hashes, then hold the only WAL writer while reading the same data.
        assert client.get(f"/api/v1/assessments/{rid}?reviewer=judge").status_code == 200
        assert client.get(f"/api/v1/assessments/{other}?reviewer=judge").status_code == 200
        with connection(app.s, True) as writer:
            before = writer.execute("SELECT COUNT(*) FROM exposure WHERE rater='judge'").fetchone()[0]
            assert before == 2
            response = client.get(urls[endpoint])
            assert response.status_code == 200, response.text
            if endpoint == "blind":
                assert response.json()["adjudicated"]["reviewer"] == "judge"
            assert (
                writer.execute("SELECT COUNT(*) FROM exposure WHERE rater='judge'").fetchone()[0]
                == before
            )


def test_run_validation_never_skips_unseen_or_blind_sha(synthetic_app):
    app = synthetic_app
    rid, other = app.analyze([app.s.raw], "first")["ids"]
    blind.package(app, other, "isolated")
    with TestClient(create_app(service=app)) as client:
        for who in ("isolated", "allowed"):
            headers = client_headers(who)
            root = f"/api/v1/assessments/{rid}"
            assert client.get(root + f"?reviewer={who}", headers=headers).status_code == 200
            with connection(app.s, True):
                response = client.get(root + f"/validation?reviewer={who}", headers=headers)
                assert response.status_code == 409
            response = client.get(root + f"/validation?reviewer={who}", headers=headers)
            assert response.status_code == (409 if who == "isolated" else 200)
            with connection(app.s) as db:
                count = db.execute("SELECT COUNT(*) FROM exposure WHERE rater=?", (who,)).fetchone()[0]
                assert count == (1 if who == "isolated" else 2)
