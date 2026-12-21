from typing import Literal

from fastapi import Query, Request, Response
from fastapi.responses import FileResponse

from ... import access, exports
from ...core import digest, inside
from ...persistence import Conflict, connection
from ...schemas import (
    Review,
    ReviewBatch,
)
from ...schemas import responses as out
from ...services import inspection, validation


def register(api, app, jobs, phase2):
    s = app.s

    @api.get("/assessments/{id}", response_model=out.Detail)
    def detail(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        result = app.detail(id, reviewer)
        if phase2:
            from ...drafts import coverage, region_list
            from ...persistence import report

            with connection(s) as db:
                proof = coverage(report(db, id), s)
                result["coverage_token"] = digest(proof)
                result["review_regions"] = region_list(proof)
                result["warnings"] = len(set(proof["warnings"]) | set(proof["regions"]))
        return result

    @api.get("/assessments/{id}/segments", response_model=out.Segments)
    def segments(
        id: str,
        reviewer: str = Query(min_length=1, max_length=100),
        q: str = Query("", max_length=300),
        group: Literal["all", "candidate", "noise", "other", "warning"] = "all",
        entity: str = "",
        code: str = "",
        page: int | None = Query(None, ge=1),
        offset: int = Query(0, ge=0),
        limit: int = Query(20, ge=1, le=60),
    ):
        record = app.inspection_record(id, reviewer)
        return inspection.segments(app, record, q, group, entity, code, page, offset, limit)

    @api.get("/assessments/{id}/verification", response_model=out.Verification)
    def verification(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return inspection.verify(app, app.inspection_record(id, reviewer))

    @api.get("/assessments/{id}/run-verification", response_model=out.Validation)
    def verify_run(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return validation.run_quotes(app, access.authorize_run(app, reviewer, rid=id))

    @api.get("/assessments/{id}/validation", response_model=out.Validation)
    def metrics(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return validation.run_validation(app, access.authorize_run(app, reviewer, rid=id))

    @api.get("/assessments/{id}/search", response_model=list[dict])
    def search(request: Request, id: str, q: str = Query(min_length=1, max_length=300)):
        app.inspection_record(id, request.state.viewer)
        return app.search(id, q)

    if phase2:
        from ...drafts import register_routes

        register_routes(api, app)
    else:

        @api.post("/assessments/{id}/reviews", response_model=out.ReviewEvent)
        def review(request: Request, id: str, req: Review):
            access.same_viewer(request.state.viewer, req.reviewer)
            return app.review(id, req.model_dump())

        @api.post("/assessments/{id}/reviews/batch", response_model=out.Batch)
        def review_batch(request: Request, id: str, req: ReviewBatch):
            access.same_viewer(request.state.viewer, req.reviews[0].reviewer)
            return app.review_batch(id, [r.model_dump() for r in req.reviews])

    @api.post("/assessments/{id}/import", response_model=out.Imported)
    def reuse(request: Request, id: str, events: list[dict]):
        app.inspection_record(id, request.state.viewer)
        return exports.import_reviews(app, id, events)

    @api.get("/documents/{id}/pdf", response_class=Response, responses=out.binary("application/pdf"))
    def pdf(request: Request, id: str):
        record = app.inspection_record(id, request.state.viewer)
        path = app.find_pdf(record["payload"])
        if not path:
            raise FileNotFoundError("Không có PDF gốc khớp mã SHA-256")
        return FileResponse(
            path,
            filename=f"{record['company']}_{record['year']}.pdf",
            media_type="application/pdf",
            headers={"Cache-Control": "no-store"},
        )

    @api.post("/assessments/{id}/reanalyze", response_model=out.Identity)
    def reanalyze(request: Request, id: str):
        record = app.inspection_record(id, request.state.viewer)
        payload = record["payload"]
        path = inside(s.data_path(payload["source"]), s.sources)
        if not path.is_dir():
            raise FileNotFoundError("Nguồn OCR không còn ở vị trí đã đăng ký")
        data = dict(
            mode="analyze",
            name=record["source_id"],
            path=str(path),
            version=app.lookup_weight()["version"],
            metadata={
                "*": dict(
                    company=record["company"],
                    year=record["year"],
                    industry=record["industry"],
                    industry_source=payload.get("industry_source"),
                    company_name=payload.get("company_name"),
                )
            },
        )
        if path.is_relative_to(s.raw):
            data["published"] = True
            data["document"] = record["source_id"]
            if phase2:
                if not payload.get("completion"):
                    raise Conflict("Thiếu biên nhận hoàn tất của nguồn OCR")
                data["completion"] = payload["completion"]
        if phase2:
            data["owner"] = access.identity(request.state.viewer)
        return jobs.submit(data)

    @api.get("/documents/{id}/keywords", response_model=list[dict])
    def keywords(request: Request, id: str):
        return app.inspection_record(id, request.state.viewer)["payload"]["keywords"]

    @api.get("/documents/{id}/pages/{page}/text", response_model=out.PageText)
    def text(request: Request, id: str, page: int):
        app.inspection_record(id, request.state.viewer)
        return app.page(id, page)

    def png(pair):
        data, ok = pair
        return Response(
            data,
            media_type="image/png",
            headers={"X-Aligned": "1" if ok else "0", "Cache-Control": "no-store"},
        )

    @api.get(
        "/documents/{id}/pages/{page}/image", response_class=Response, responses=out.binary("image/png")
    )
    def image(request: Request, id: str, page: int):
        app.inspection_record(id, request.state.viewer)
        return png(app.image(id, page))

    @api.get("/evidence/{id}/crop", response_class=Response, responses=out.binary("image/png"))
    def crop(request: Request, id: str, eid: str, kind: Literal["context", "target"] = "context"):
        app.inspection_record(id, request.state.viewer)
        return png(app.image(id, 1, eid, kind))
