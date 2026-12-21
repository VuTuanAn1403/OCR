from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from report_app import blind, main
from test_flow import app as app


def client(app):
    return TestClient(
        main.create_app(app.s, phase2=True),
        headers={"X-Client-Contract": "dti-2", "X-DTI-Reviewer": "r1", "X-DTI-Client": "local"},
        base_url=f"http://testserver/api/v1/assessments/{app.rids[0]}/",
    )


def draft(code="IN2", version=0, **changes):
    content = dict(
        score=2,
        reason="checked",
        evidence=["p"],
        transcription=None,
        coverage_checked=False,
        coverage_token=None,
    )
    content.update(changes)
    return dict(
        draft_id="draft-" + code,
        operation_id=f"save-{code}-{version}",
        draft_version=version,
        base_row_version=0,
        content=content,
    )


def save(c, code, body):
    res = c.put("drafts/" + code, json=body)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "open"
    assert data["content"] == body["content"]
    assert data["draft_version"] == body["draft_version"] + 1
    return data


def intent(*items):
    return dict(
        request_id="confirm1",
        kind="single" if len(items) == 1 else "batch",
        refs=[
            {k: item[k] for k in ("code", "draft_id", "draft_version", "base_row_version")}
            for item in items
        ],
    )


@pytest.mark.parametrize("batch", [False, True])
def test_recover_pending_and_committed_request(app, batch):
    app.close()
    path = "reviews/batch" if batch else "reviews"
    lookup = "review-requests/confirm1"
    with client(app) as c:
        a = draft()
        first = save(c, "IN2", a)
        b = draft(version=1, reason="revised")
        second = save(c, "IN2", b)
        assert save(c, "IN2", a) == first
        assert save(c, "IN2", b) == second
        assert c.get("drafts").json() == [second]
        items = [second]
        if batch:
            items.append(
                save(
                    c,
                    "ST1",
                    draft(
                        "ST1",
                        score=0,
                        evidence=[],
                        coverage_checked=True,
                        coverage_token=c.get(
                            f"http://testserver/api/v1/assessments/{app.rids[0]}?reviewer=r1"
                        ).json()["coverage_token"],
                    ),
                )
            )
        body = intent(*items)
        assert c.get(lookup).status_code == 404
        assert c.post("review-requests", json=body).json()["status"] == "pending"
    with client(app) as c:
        assert c.get(lookup).json()["status"] == "pending"
        if not batch:
            assert c.post("review-requests", json=dict(body, kind="batch")).status_code == 409

        def confirm(_):
            return c.post(path, json=body).json()

        with ThreadPoolExecutor(2) as pool:
            result, other = pool.map(confirm, range(2))
        assert result == other
        assert result["status"] == "confirmed"
        assert len(result["events"]) == result["run_revision"] == len(items)
    with client(app) as c:
        assert c.get(lookup).json() == result
        assert c.post(path, json=body).json() == result
        assert save(c, "IN2", b) == second
        assert c.get("drafts").json() == []
        detail = c.get(f"http://testserver/api/v1/assessments/{app.rids[0]}?reviewer=r1").json()
        assert len(detail["history"]) == len(items)
        assert detail["decisions"]["IN2"]["reason"] == "revised"
        assert c.get(lookup, headers={"X-DTI-Reviewer": "r2"}).status_code == 404


def test_resolve_checks_both_versions_and_operation_identity(app):
    app.close()
    with client(app) as c:
        initial = draft(score=None, evidence=[])
        save(c, "IN2", initial)
        assert c.put("drafts/IN2", json=draft()).status_code == 409
        merge = dict(draft(version=1), action="merge")

        def resolve(**overrides):
            return c.post("drafts/IN2/resolve", json=dict(merge, **overrides))

        assert resolve(operation_id=initial["operation_id"]).status_code == 409
        assert resolve(operation_id="bad1", base_row_version=1).status_code == 409
        assert resolve(operation_id="bad2", draft_version=0).status_code == 409
        assert resolve().json()["draft_version"] == 2
        merge.pop("content")
        assert resolve(action="discard", operation_id="drop", draft_version=2).status_code == 200
        assert c.get("drafts").json() == []


@pytest.mark.parametrize("token", [None, "0" * 64])
def test_batch_invalid_coverage_keeps_both_drafts(app, token):
    app.close()
    with client(app) as c:
        body = intent(
            save(c, "IN2", draft()),
            save(
                c,
                "ST1",
                draft(
                    "ST1", score=0, evidence=[], coverage_checked=token is not None, coverage_token=token
                ),
            ),
        )
        before = c.get("drafts").json()
        assert c.post("review-requests", json=body).json()["status"] == "pending"
        assert c.post("reviews/batch", json=body).status_code == 400
        assert c.get("drafts").json() == before
        assert (
            c.get(f"http://testserver/api/v1/assessments/{app.rids[0]}?reviewer=r1").json()["history"]
            == []
        )


def test_blind_reviewer_cannot_access_drafts(app):
    blind.package(app, app.rids[0], "expert")
    app.close()
    with client(app) as c:
        save(c, "IN2", draft())
        c.headers["X-DTI-Reviewer"] = "expert"
        assert c.get("drafts").status_code == 409
        assert c.put("drafts/IN2", json=draft()).status_code == 409


@pytest.mark.parametrize("contract", ["dti-1.5", None])
def test_upgrade_required_before_exposure_or_write(app, contract):
    app.close()
    with client(app) as c:
        if contract:
            c.headers["X-Client-Contract"] = contract
        else:
            del c.headers["X-Client-Contract"]
        assert c.get("http://testserver/api/v1/dashboard").status_code == 200
        for response in (
            c.get(f"http://testserver/api/v1/assessments/{app.rids[0]}?reviewer=r1"),
            c.put("drafts/IN2", json=draft()),
        ):
            assert response.status_code == 409
            assert response.json()["code"] == "CLIENT_UPGRADE_REQUIRED"
        c.headers["X-Client-Contract"] = "dti-2"
        assert c.get("drafts").json() == []
        save(c, "IN2", draft())
