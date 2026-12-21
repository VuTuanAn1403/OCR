"""Exercise the real service, persistence and scoring on controlled OCR responses."""

import json
import os
import subprocess
import sys
import zipfile
from contextlib import closing

import pytest
from dti_engine.contracts import AHP, IND, RUBRIC
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from report_app import blind, exports
from report_app.core import Settings, sha
from report_app.main import create_app
from report_app.persistence import Conflict
from report_app.services import App, weights


@pytest.fixture
def app(tmp_path, monkeypatch):
    a = App(Settings(isolated=True, DATA_ROOT=tmp_path / "store"))

    def discover(_):
        for name in ("A", "B"):
            yield dict(id=name, name=name + "_BaoCao_2024.pdf")

    def verify(r, _):
        pdf = a.s.pdf / r["name"]
        pdf.write_bytes(b"%PDF-" + r["id"].encode())
        info = dict(
            sha=sha(pdf),
            receipt="f" * 64,
            original=str(pdf),
            keywords=[],
            approved=[],
            pages=1,
            ocr_status="NEEDS_REVIEW",
        )
        text = "Công ty đã vận hành hệ thống ERP tại chi nhánh."
        rect = [0, 0, 240, 10]
        item = dict(id="i", source_id="ocr-1", bbox=rect, text_raw=text, text_corrected=text)
        page = dict(
            page=1,
            width=300,
            height=500,
            coordinate_space="pdf_points_top_left",
            transforms=[],
            items=[item],
            rejected_ocr_lines=["test"],
        )
        chunk = dict(
            chunk_id="p",
            section_id="s",
            spans=[dict(block_ids=["i"], page=1, bbox=rect)],
            type="paragraph",
            text_raw=text,
            text_corrected=text,
            needs_review=True,
        )
        return info, dict(chunks=[chunk], tables=[]), dict(pages=[page]), {}

    monkeypatch.setattr(a.bridge, "discover", discover)
    monkeypatch.setattr(a.bridge, "verify", verify)
    monkeypatch.setattr(a.images, "render", lambda *args, **kw: (b"image", True))
    try:
        res = a.analyze([a.s.raw], "first")
        assert not res["errors"], res
        a.rids = res["ids"]
        yield a
    finally:
        a.close()


def decision(**data):
    return dict(
        dict(code="IN2", row_version=0, reviewer="r1", score=2, evidence=["p"], reason="=2+2"), **data
    )


def test_http_validation_and_conflicts(app):
    rid = app.rids[0]
    link = f"/api/v1/assessments/{rid}"
    with TestClient(
        create_app(service=app), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "r1"}
    ) as c:
        assert c.get("/api/v1/dashboard").status_code == 200
        assert (
            c.get(link + "?reviewer=abc", headers={"X-DTI-Reviewer": "abc"}).json()["scores"]["IN2"][
                "score"
            ]
            == 2
        )
        assert c.get(link + "/search?q=van%20hanh").json()[0]["sources"] == ["ocr-1"]
        assert c.get(f"/api/v1/documents/{rid}/pages/2/text").status_code == 400

        def save(**kwargs):
            return c.post(link + "/reviews", json=decision(**kwargs))

        assert save().status_code == 403
        c.headers["x-dti-client"] = "local"
        assert save(score=True).status_code == 422
        assert save(score=4).status_code == 422
        assert save(evidence=[]).status_code == 400
        assert save(evidence=["bad"]).status_code == 400
        assert save(score=0).status_code == 400
        assert save().json()["row_version"] == 1
        assert save().status_code == 409
        assert save(row_version=1, score=None, reason="Ảnh mờ").status_code == 200
        assert c.post("/api/v1/jobs", json={"source": "../../foo"}).status_code == 404
        assert (
            c.post("/api/v1/documents/register", json={"root": str(app.s.data.parent)}).status_code
            == 400
        )
        assert (
            c.post("/api/v1/documents/upload", files={"file": ("abc.pdf", b"not pdf")}).status_code
            == 400
        )
        c.headers["origin"] = "https://example.org"
        assert save().status_code == 403
    d = app.detail(rid)
    assert d["reviewed"]["total"] is None and len(d["history"]) == 2
    assert d["decisions"]["IN2"]["score"] is None and d["scores"]["IN2"]["score"] == 2


def test_export_history_and_reuse(app):
    rid = app.rids[0]
    first = exports.export(app, "first")
    app.review(rid, decision())
    app.review(rid, decision(row_version=1, score=1, reason="Chờ xác thực phạm vi"))
    app.review(
        rid, decision(code="ST2", score=1, evidence=[], transcription={"page": 1, "text": "Dự án số"})
    )
    current = exports.export(app, "first")
    assert first["revision"] == 0 and current["revision"] == 3
    assert exports.export(app, "first") == current
    assert {e["id"]: e["stale"] for e in exports.list_exports(app.s)} == {
        first["id"]: 1,
        current["id"]: 0,
    }

    def path(name):
        return exports.file_for(app.s, current["id"], name)

    wb = load_workbook(path("dti_report.xlsx"))
    assert len(wb.sheetnames) == 6 and wb["Indicators_18"].max_row == 37
    assert wb["Review_History"]["K2"].value == "'=2+2"
    assert wb["DTI_Summary"]["G2"].value is None
    wb.close()
    events = [
        json.loads(x) for x in path("review_decisions.jsonl").read_text(encoding="utf8").splitlines()
    ]
    new = app.analyze([app.s.raw], "next")["ids"][0]
    assert not app.detail(new)["decisions"]
    prev = next(x for x in app.detail(new)["previous"] if x["event"]["code"] == "IN2")
    assert prev["links"][0]["iou"] == 1 and prev["exact"]
    with pytest.raises(Conflict):
        exports.import_reviews(app, new, [dict(events[0], ocr_receipt_sha256="abc")])
    for changed in (
        {"provenance": dict(events[0]["provenance"], code_hash="stale")},
        {"provenance": dict(events[0]["provenance"], config_hash="stale")},
        {"provenance": None},
        {"machine_score": 0},
    ):
        with pytest.raises(Conflict):
            exports.import_reviews(app, new, [dict(events[0], **changed)])
    with pytest.raises(Conflict):
        exports.import_reviews(app, new, [events[0], dict(events[1], locators=[])])
    assert not app.detail(new)["decisions"]
    assert exports.import_reviews(app, new, events)["imported"] == 3
    assert exports.import_reviews(app, new, events)["skipped"] == 3
    with pytest.raises(Conflict):
        exports.import_reviews(app, new, [dict(events[0], reason="altered")])
    forwarded = dict(events[0], event="another-export", origin=events[0]["event"])
    assert exports.import_reviews(app, new, [forwarded]) == {"imported": 0, "skipped": 1}
    assert app.detail(new)["decisions"]["IN2"]["score"] == 1
    path("dti_summary.json").write_text("{}")
    with pytest.raises(Conflict):
        path("dti_summary.json")


def test_cli_shares_review_and_weight_services(app, tmp_path, monkeypatch, capsys):
    from report_app import cli

    app.close()
    monkeypatch.setattr(cli, "Settings", lambda: app.s)

    def invoke(*args):
        capsys.readouterr()
        assert cli.main(["--client-contract", "dti-1.5", *args]) == 0
        return json.loads(capsys.readouterr().out)

    a, b = app.rids
    assert {row["id"] for row in invoke("documents")} == {a, b}
    assert invoke("assessment", "--id", a, "--reviewer", "r1")["scores"]["IN2"]["score"] == 2
    assert invoke("search", "--reviewer", "r1", "--id", a, "--query", "van hanh")[0]["sources"] == [
        "ocr-1"
    ]
    assert invoke("blind-status", "--reviewer", "r1", "--id", a)["count"] == 0
    assert invoke("validate", "--id", a, "--reviewer", "r1")["metrics"]["n"] == 0
    file = tmp_path / "decision.json"
    file.write_text(json.dumps(decision()), encoding="utf8")
    assert invoke("review", "--id", a, "--file", str(file))["row_version"] == 1
    for i, rid in enumerate(app.rids):
        rows = [
            decision(code=k, score=i, coverage_checked=True, row_version=int(k == "IN2" and rid == a))
            for k in IND
        ]
        file.write_text(json.dumps({"reviews": rows}), encoding="utf8")
        assert invoke("review", "--id", rid, "--file", str(file))["saved"] == 18
    ids = ("--id", a, "--id", b)
    preview = invoke("weights-preview", "--reviewer", "r1", *ids)
    frozen = invoke(
        "weights-freeze",
        *ids,
        "--version",
        "demo",
        "--reviewer",
        "r1",
        "--preview-id",
        preview["preview_id"],
    )
    assert frozen["state"] == "FROZEN_PILOT"
    with closing(App(app.s)) as reopened:
        assert reopened.lookup_weight("demo")["w"] == frozen["w"]
    assert len(invoke("compare", "--reviewer", "r1", "--version", "demo")) == 2


def test_cli_redirected_json_is_utf8_on_legacy_codepage(app):
    app.close()
    env = dict(
        os.environ, PYTHONIOENCODING="cp1252", DATA_ROOT=str(app.s.data), DATABASE_PATH=str(app.s.db)
    )
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "report_app.cli",
            "--client-contract",
            "dti-1.5",
            "assessment",
            "--id",
            app.rids[0],
            "--reviewer",
            "r1",
        ],
        capture_output=True,
        env=env,
        check=True,
        timeout=30,
    )
    output = result.stdout.decode("utf-8")
    assert "vận hành" in output
    assert json.loads(output)["scores"]["IN2"]["score"] == 2


def test_job_can_be_found_beyond_recent_list(app):
    from report_app.persistence import connection

    request = json.dumps(dict(mode="ocr", name="A"))
    with connection(app.s, True) as db:
        db.executemany(
            "insert into jobs values(?,?,?,?,?,?,?)",
            [(f"job{i}", request, "SUCCEEDED", "ok", f"{i:03d}", f"{i:03d}", None) for i in range(81)],
        )
    with TestClient(
        create_app(service=app), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "r1"}
    ) as c:
        assert "job0" not in {j["id"] for j in c.get("/api/v1/jobs").json()}
        assert c.get("/api/v1/jobs/job0").json()["id"] == "job0"
        assert c.get("/api/v1/jobs/missing").status_code == 404


def test_cancel_mid_analysis_records_unfinished_documents(app):
    from report_app.core import Cancelled, read
    from report_app.persistence import connection

    def stop_after_first(message):
        if message.startswith("2/"):
            raise Cancelled()

    with pytest.raises(Cancelled):
        app.analyze([app.s.raw], "interrupted", progress=stop_after_first)
    result = read(app.s.runs / "interrupted" / "manifest.json")
    assert result["cancelled"] and len(result["ids"]) == 1
    assert result["errors"] == [{"source": "B", "error": "Đã hủy"}]
    with connection(app.s) as db:
        assert db.execute("select id from closed_runs where id='interrupted'").fetchone()
    assert not app.analyze([app.s.raw], "repeated")["errors"]


def test_freeze_is_immutable(app):
    ids = app.rids
    with pytest.raises(ValueError):
        weights.preview(app, ids)
    with pytest.raises(ValueError):
        weights.ballot(
            app.s, dict(AHP, source="DEMO", rater="guest", date="2024-01-05", order=list(IND))
        )
    for i, rid in enumerate(ids):
        for code in IND:
            app.review(rid, decision(code=code, score=i, coverage_checked=True))
    w = weights.freeze(app, ids, "trial", "reviewer")
    assert w["state"] == "FROZEN_PILOT" and len(w["refs"]) == 2
    app.review(ids[0], decision(row_version=1, score=2))
    assert app.lookup_weight("trial")["w"] == w["w"]
    assert app.lookup_weight()["version"] == "trial"
    projection = weights.compare(app, "trial")
    assert len(projection) == 2 and all(
        d["source_version"] == "provisional" and d["version"] == "trial" for d in projection
    )
    assert app.lookup_weight(str(app.s.weights / "trial" / "weights.json"))["w"] == w["w"]
    assert app.detail(ids[0])["state"] == "PROVISIONAL"
    with pytest.raises(Conflict):
        weights.freeze(app, ids, "trial", "reviewer")
    with pytest.raises(Conflict):
        blind.package(app, ids[0], "expert3")
    new = app.analyze([app.s.raw], "fresh", "trial")["ids"]
    assert app.detail(new[0])["version"] == "trial"
    assert app.detail(new[0])["reviewed"]["total"] is None


def test_blind_separation(app):
    rid = app.rids[0]
    d = app.detail(rid, "a")
    with pytest.raises(Conflict):
        blind.package(app, rid, "A")
    answers = []
    for i, name in enumerate(["b", "c"]):
        key, path = blind.package(app, rid, name)
        with zipfile.ZipFile(path) as archive:
            assert set(archive.namelist()) == {"index.html", "pages/1.png"}
            page = archive.read("index.html").decode()
            assert '"scores"' not in page and '"weights"' not in page and '"keywords"' not in page
        with pytest.raises(Conflict):
            app.detail(rid, name)
        answers.append(
            {
                k: dict(score=(n + i) % 4, reason="test", page=1, quote="hệ thống ERP")
                for n, k in enumerate(IND)
            }
        )
        form = dict(package=key, rater=name, sha=d["sha"], rubric=RUBRIC, values=answers[i])
        assert blind.import_form(app, form)["count"] == i + 1
        assert blind.import_form(app, form)["count"] == i + 1
    with pytest.raises(Conflict):
        blind.adjudicate(app, rid, answers[0], "c")
    v = blind.adjudicate(app, rid, answers[0], "independent")
    assert v["inter"]["n"] == 18 and v["inter"]["kappa"] < 1 and v["machine"]["n"] == 18
    assert not app.detail(rid)["history"]


def test_partial_and_persistent_paths(app, tmp_path, monkeypatch):
    folder = tmp_path / "extra"
    folder.mkdir()
    pdf = folder / "other.pdf"
    pdf.write_bytes(b"%PDF-alternate")
    with pytest.raises(ValueError):
        app.register([pdf])
    app.register_roots([folder])
    app.register([pdf])
    old = app.bridge.verify

    def partial(r, roots):
        if r["id"] == "A":
            raise ValueError("Sai SHA-256")
        return old(r, roots)

    monkeypatch.setattr(app.bridge, "verify", partial)
    res = app.analyze([app.s.raw], "partial")
    assert res["errors"][0]["source"] == "A" and len(res["ids"]) == 1
    assert app.detail(res["ids"][0])["company"] == "B"
    app.close()
    with closing(App(Settings(isolated=True, DATA_ROOT=app.s.data))) as reopened:
        info = {"original": str(tmp_path / "missing.pdf"), "sha": sha(pdf)}
        assert reopened.find_pdf(info) == pdf
        pdf.write_bytes(b"%PDF-different")
        assert reopened.find_pdf(info) is None


def test_mp_batch_is_atomic_and_preserves_existing(app):
    rid = app.rids[0]
    a = decision(code="IN2")
    b = decision(code="ST1", score=0, evidence=[], coverage_checked=True)
    with TestClient(
        create_app(service=app), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "r1"}
    ) as c:
        c.headers["x-dti-client"] = "local"

        def save(items):
            return c.post("/api/v1/assessments/" + rid + "/reviews/batch", json={"reviews": items})

        assert save([a, a]).status_code == 400
        assert save([a, dict(b, reviewer="other")]).status_code == 400
        assert save([a, dict(b, coverage_checked=False)]).status_code == 400
        assert save([a, dict(b, row_version=1)]).status_code == 409
        assert not app.detail(rid)["history"]
        assert save([a, b]).json()["saved"] == 2
        assert save([a, b]).status_code == 409
        assert app.detail(rid)["reviewed"]["valid"] == 2
        assert app.detail(rid)["reviewed"]["total"] is None
        assert save([]).status_code == 422


def test_mp_segments_entities_and_access(app, monkeypatch):
    from report_app.services.inspection import entities, tags

    text = "Hội đồng quản trị dự kiến triển khai hệ thống ERP cho 50% chi nhánh. Ai cũng được học."
    parts = entities(text)
    assert set(tags(parts)) == {"TECH_SYS", "PLAN_KW", "ORG_ROLE", "METRIC_NUM"}
    assert "".join(word for _, word in parts) == text
    assert not tags(entities("Ai cũng biết ai đang nói"))
    rid = app.rids[0]
    link = "/api/v1/assessments/" + rid + "/"
    blind.package(app, rid, "cg77")
    with TestClient(
        create_app(service=app), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "r1"}
    ) as c:
        c.headers["X-DTI-Reviewer"] = "cg77"
        for url in ["validation", "segments", "verification"]:
            assert c.get(link + url + "?reviewer=CG77").status_code == 409
        c.headers["X-DTI-Reviewer"] = "mp"
        q = link + "segments?reviewer=mp"
        data = c.get(q + "&q=van%20hanh&code=IN2&entity=TECH_SYS&group=candidate&page=1").json()
        assert data["total"] == 1 and data["items"][0]["id"] == "p"
        assert "IN2" in data["items"][0]["codes"]
        assert c.get(q + "&group=noise").json()["total"] == 0
        assert c.get(q + "&offset=1").json()["items"] == []
        assert c.get(q + "&limit=1000").status_code == 422
        assert c.get(q + "&page=2").status_code == 400
        assert c.get(q + "&entity=FAKE").status_code == 400
        with pytest.raises(Conflict):
            blind.package(app, rid, "mp")


def test_mp_verification_separates_pdf_and_ocr(app, monkeypatch):
    from report_app.services import inspection

    rid = app.rids[0]
    row = app.inspection_record(rid, "test")
    for native, truth in [
        (app.rows(rid)["p"]["raw"], True),
        ("Nội dung của một bản khác", False),
        ("", None),
    ]:
        monkeypatch.setattr(app.images, "ask", lambda *a, **kw: {"IN2": (native, True)})
        inspection.native_pages.cache_clear()
        x = inspection.verify(app, row)
        assert x["fields"]["IN2"]["quote"] is truth
        assert x["fields"]["IN2"]["rule"] is True
        assert x["fields"]["ST1"]["quote"] is None
        assert x["checked"] == int(truth is not None)
    monkeypatch.setattr(app, "find_pdf", lambda p: None)
    v = inspection.verify(app, row)
    assert v["pdf_error"] and v["matched"] == v["checked"] == 0


def test_mp_validation_independent_only_and_reopen(app):
    from report_app.services.validation import run_validation

    rid = app.rids[0]
    row = app.inspection_record(rid, "reviewer")
    app.review(rid, decision())
    v = run_validation(app, row)
    assert v["metrics"]["n"] == 0 and v["metrics"]["mae"] is None
    assert v["reports"][0]["reviewed_count"] == 1 and not v["reports"][0]["has_labels"]
    for i, rid in enumerate(app.rids):
        values = {
            k: dict(
                score=2 if k == "IN2" else i,
                reason="test",
                page=1,
                quote="hệ thống ERP" if k == "IN2" else "Đoạn riêng của " + k,
            )
            for k in IND
        }
        if i:
            values["ST1"]["score"] = None
        for person in ("a", "b"):
            key, _ = blind.package(app, rid, person)
            form = dict(
                package=key, sha=app.detail(rid)["sha"], rater=person, rubric=RUBRIC, values=values
            )
            with pytest.raises(Conflict):
                blind.import_form(app, form, app.rids[1 - i])
            blind.import_form(app, form, rid)
        blind.adjudicate(app, rid, values, "independent")
        with pytest.raises(Conflict):
            blind.adjudicate(app, rid, values, "independent")
    app.close()
    with TestClient(
        create_app(app.s), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "independent"}
    ) as c:
        result = c.get("/api/v1/blind-packages/" + rid).json()
        assert result["adjudicated"]["reviewer"] == "independent"
        v = c.get("/api/v1/assessments/" + rid + "/validation?reviewer=independent").json()
        assert v["gold"] == 2 and v["complete"] == 1 and v["ranked"] == 1
        assert v["metrics"]["n"] == 35 and v["metrics"]["missing"] == 1
        assert v["metrics"]["mae"] == pytest.approx(16 / 35)
        assert v["metrics"]["exact"] == 19
        assert v["rho"] is None and v["alpha"] is None
        assert v["hits"] == 2 and v["positives"] == 18
        assert len(v["groups"]) == 1


def test_mp_scales_and_degenerate_input():
    from report_app.services.validation import compare_scores, correlation, scale_metrics

    alpha, rs = scale_metrics([[0] * 18, [1] * 18, [2] * 18])
    assert alpha == pytest.approx(1)
    assert all(r == pytest.approx(1) for r in rs.values())
    assert scale_metrics([[1] * 18, [1] * 18])[0] is None
    assert correlation([1, 1], [2, 3]) is None
    a = compare_scores([([0, 1, 2, 3, None], [0, 1, 2, 3, 0])])
    assert a["kappa"] == a["precision"] == a["recall"] == a["f1"] == 1
    assert a["n"] == 4 and a["mae"] == 0


def test_mp_stale_preview_and_metadata(app):
    for i, rid in enumerate(app.rids):
        for code in IND:
            app.review(rid, decision(code=code, score=i, coverage_checked=True))
    w = weights.preview(app, app.rids)
    app.review(app.rids[0], decision(row_version=1))
    with pytest.raises(Conflict):
        weights.freeze(app, app.rids, "outdated", "CG", preview_id=w["preview_id"])
    fresh = weights.preview(app, app.rids)
    assert (
        weights.freeze(app, app.rids, "fresh", "CG", preview_id=fresh["preview_id"])["version"]
        == "fresh"
    )
    assert app.detail(app.rids[0])["version"] == "provisional"
    meta = {"A": {"company_name": "Doanh nghiệp A", "industry": "SX", "industry_source": "Trang 1"}}
    rid = app.analyze([app.s.raw], "named", metadata=meta)["ids"][0]
    assert app.detail(rid)["company_name"] == "Doanh nghiệp A"
    assert app.detail(rid)["industry_source"] == "Trang 1"
    with pytest.raises(ValueError):
        app.analyze([app.s.raw], "bad", metadata={"*": meta["A"]})


def test_mp_text_is_ephemeral(app):
    before = app.list()
    with TestClient(
        create_app(service=app), headers={"X-Client-Contract": "dti-1.5", "X-DTI-Reviewer": "r1"}
    ) as c:
        c.headers["x-dti-client"] = "local"
        url = "/api/v1/documents/preview-text"
        data = {
            "year": 2024,
            "text": "--- Trang 7 ---\nCông ty đã đưa hệ thống ERP vào vận hành tại các nhà máy.\nCông ty đã duyệt danh mục dự án số, chưa giải ngân, chưa nêu số tiền.",
        }
        v = c.post(url, json=data).json()
        assert v["mode"] == "TEXT_PREVIEW" and not v["verified"] and "id" not in v
        assert v["scores"]["IN2"]["score"] == 2
        assert v["scores"]["ST2"]["score"] == 1
        assert v["scores"]["IN2"]["evidence"][0]["page"] == 7
        assert v["machine"]["valid"] == 18
        assert c.post(url, json=dict(data, text="--- Trang 1 ---")).status_code == 400
        assert c.post(url, json=dict(data, year=1800)).status_code == 422
    assert app.list() == before


def test_run_quote_support(app, monkeypatch):
    from report_app.services import validation

    current = app.inspection_record(app.rids[0], "exam")

    def checks(a, row):
        matched = int(row["id"] == app.rids[0])
        return dict(active=1, checked=matched, matched=matched, pdf_error=None)

    monkeypatch.setattr(validation, "verify", checks)
    v = validation.run_quotes(app, current)
    assert v["checked"] == v["matched"] == v["ratio"] == 1 and v["active"] == 2
    assert len(v["reports"]) == 2
