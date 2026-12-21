import json
import re

from fastapi import Query, Request

from ... import access
from ...core import inside, safe
from ...persistence import connection, many, one
from ...schemas import (
    Job,
)
from ...schemas import responses as out
from .documents import choices


def register(api, app, jobs, phase2):
    s = app.s

    @api.post("/documents/import-ocr", response_model=out.Identity)
    @api.post("/jobs", response_model=out.Identity)
    def submit(request: Request, req: Job):
        sel = choices(s)[req.source]
        if (req.mode == "analyze") != (sel["kind"] == "analysis"):
            raise ValueError("Sai loại nguồn")
        data = dict(mode=req.mode, path=sel["path"], name=sel["name"], version=req.version)
        safe(req.version)
        app.lookup_weight(req.version)
        if bool(req.company) != bool(req.year):
            raise ValueError("Cần nhập cả mã và năm báo cáo")
        if sel["kind"] == "analysis" and inside(sel["path"], s.sources).is_relative_to(s.raw):
            data["published"] = True
        if req.industry != "UNKNOWN" and not req.industry_source:
            raise ValueError("Cần ghi nguồn phân ngành")
        if req.company and not re.fullmatch(r"[a-zA-Z0-9.-]{1,15}", req.company):
            raise ValueError("Mã doanh nghiệp không hợp lệ")
        if req.company or req.company_name or req.industry != "UNKNOWN":
            data["metadata"] = {
                "*": req.model_dump(
                    include={"company", "year", "company_name", "industry", "industry_source"},
                    exclude_none=True,
                )
            }
        if phase2:
            data["owner"] = access.identity(request.state.viewer)
        return jobs.submit(data)

    def job_view(row):
        request = json.loads(row.pop("request"))
        result = json.loads(row["result"] or "null")
        state = row["state"]
        active = state in ("RUNNING", "QUEUED")
        stage = (
            ("queued" if state == "QUEUED" else (result or {}).get("stage", "checking"))
            if active
            else "finished"
        )
        items = []
        for item in (result or {}).get("items", []):
            complete = bool(item["report_id"]) or (request["mode"] == "ocr" and item["published"])
            status = "SUCCEEDED" if complete else "CANCELLED" if state == "CANCELLED" else "FAILED"
            items.append(
                dict(
                    item,
                    source_id=item["source"],
                    run=result.get("run") if item["report_id"] else None,
                    state=status,
                )
            )
        if not items:
            for source in request.get("inputs", []):
                items.append(
                    dict(
                        source=source["id"],
                        input_id=source["id"],
                        source_id=None,
                        report_id=None,
                        run=None,
                        state="WAITING" if active else state,
                        retry=None,
                        error=None if active else row["detail"],
                    )
                )
        return dict(
            row,
            mode=request["mode"],
            source=request["name"],
            stage=stage,
            items=items,
            result=None if active else result,
        )

    @api.get("/jobs", response_model=list[out.JobView])
    def list_jobs(request: Request):
        with connection(s) as db:
            if phase2:
                rows = many(
                    db,
                    "select * from jobs where json_extract(request,'$.owner')=? order by created desc limit 80",
                    access.identity(request.state.viewer),
                )
            else:
                rows = many(db, "select * from jobs order by created desc limit 80")
        return [job_view(row) for row in rows]

    def owned_job(request, id):
        with connection(s) as db:
            row = one(db, "select * from jobs where id=?", id)
            if phase2 and json.loads(row["request"]).get("owner") != access.identity(
                request.state.viewer
            ):
                raise KeyError("Không tìm thấy tác vụ")
            return row

    @api.get("/jobs/{id}", response_model=out.JobView)
    def job(request: Request, id: str):
        return job_view(owned_job(request, id))

    @api.post("/jobs/{id}/cancel", response_model=out.Identity)
    def cancel(request: Request, id: str):
        if phase2:
            owned_job(request, id)
        return jobs.cancel(id)

    if phase2:

        @api.post("/jobs/{id}/retry", response_model=out.Identity)
        def retry_source(request: Request, id: str, source: str = Query(min_length=1)):
            owned_job(request, id)
            return jobs.retry(id, source)
    else:

        @api.post("/jobs/{id}/retry", response_model=out.Identity)
        def retry(id: str):
            return jobs.retry(id)
