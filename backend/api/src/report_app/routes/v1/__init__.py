import json
import os
import re
from pathlib import Path
from typing import Literal

from dti_engine.contracts import AHP, CODE_HASH, CONFIG_HASH, IND, PILLARS, RUBRIC
from dti_engine.weighting import make
from fastapi import APIRouter, Query, Response, UploadFile
from fastapi.responses import FileResponse

from ... import blind, exports
from ...core import digest, inside, safe, uid
from ...persistence import Conflict, connection, many, one, report
from ...schemas import (
    Adjudication,
    Blind,
    Freeze,
    Job,
    Register,
    Review,
    ReviewBatch,
    Run,
    Selection,
    TextPreview,
)
from ...services import inspection, validation, weights


def choices(s):
    # The browser can choose registered objects, never a server path.
    sources = {}

    def add(p, kind, root):
        file = inside(p, [root])
        key = digest([kind, str(file)])[:24]
        sources[key] = {"id": key, "name": file.name, "kind": kind, "path": str(file)}

    for folder in s.sources:
        if not folder.is_dir():
            continue
        if (folder / "batch_input_manifest.json").exists() or (folder / "result.md").exists():
            add(folder, "analysis", folder)
            continue
        for p in sorted(folder.iterdir()):
            if not p.is_dir() or p.is_symlink():
                continue
            if (
                (p / "batch_input_manifest.json").exists()
                or (p / "result.md").exists()
                or next(p.glob("*/batch_input_manifest.json"), None)
            ):
                add(p, "analysis", folder)
    for folder in s.pdf_roots:
        if folder.is_file() and folder.suffix.lower() == ".pdf":
            add(folder, "pdf", folder)
        elif folder.is_dir():
            for p in sorted(folder.glob("*.pdf")):
                if not p.is_symlink():
                    add(p, "pdf", folder)
    return sources


def router(app, jobs):
    s = app.s
    api = APIRouter(prefix="/api/v1")

    @api.get("/dashboard")
    def dashboard():
        with connection(s) as db:
            weights_list = [
                json.loads(v["body"]) for v in many(db, "select body from weights order by rowid")
            ]
            runs = many(db, "select id,created,errors from runs order by created desc")
            ballots = many(db, "select rater,checksum from ballots")
        return dict(
            documents=app.list(),
            runs=runs,
            indicators=IND,
            pillars=PILLARS,
            weights=[make(), *weights_list],
            rubric=RUBRIC,
            config=CONFIG_HASH,
            code=CODE_HASH,
            ballots=ballots,
            exports=exports.list_exports(s),
        )

    @api.get("/documents")
    def documents():
        return app.list()

    @api.get("/sources")
    def sources():
        return [{k: v for k, v in x.items() if k != "path"} for x in choices(s).values()]

    @api.post("/documents/register")
    def register(req: Register):
        root = inside(req.root, s.pdf_roots)
        return {"registered": app.register(root.rglob("*.pdf"))}

    @api.post("/documents/preview-text")
    def preview_text(req: TextPreview):
        return inspection.preview_text(req)

    @api.post("/documents/upload")
    def upload(file: UploadFile):
        name = Path(file.filename or "").name
        if not re.fullmatch(r"[\w .()-]{1,155}\.pdf", name, re.I):
            raise ValueError("Tên tệp PDF không hợp lệ")
        temp = s.pdf / (uid() + ".upload")
        path = inside(s.pdf / name, [s.pdf])
        if path.exists():
            raise Conflict("Đã có PDF cùng tên. Hãy chọn trong danh sách hoặc dùng tên khác.")
        try:
            with temp.open("xb") as f:
                if file.file.read(5) != b"%PDF-":
                    raise ValueError("Cần tệp PDF")
                file.file.seek(0)
                while chunk := file.file.read(1024 * 1024):
                    if f.tell() + len(chunk) > 500 * 1024**2:
                        raise ValueError("PDF vượt 500 MB")
                    f.write(chunk)
            os.link(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        app.register([path])
        return {"id": digest(["pdf", str(path)])[:24]}

    @api.post("/documents/import-ocr")
    @api.post("/jobs")
    def submit(req: Job):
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
        return jobs.submit(data)

    def job_view(row):
        request = json.loads(row.pop("request"))
        return dict(
            row, mode=request["mode"], source=request["name"], result=json.loads(row["result"] or "null")
        )

    @api.get("/jobs")
    def list_jobs():
        with connection(s) as db:
            rows = many(db, "select * from jobs order by created desc limit 80")
        return [job_view(row) for row in rows]

    @api.get("/jobs/{id}")
    def job(id: str):
        with connection(s) as db:
            return job_view(one(db, "select * from jobs where id=?", id))

    @api.post("/jobs/{id}/cancel")
    def cancel(id: str):
        return jobs.cancel(id)

    @api.post("/jobs/{id}/retry")
    def retry(id: str):
        return jobs.retry(id)

    @api.get("/assessments/{id}")
    def detail(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return app.detail(id, reviewer)

    @api.get("/assessments/{id}/segments")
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

    @api.get("/assessments/{id}/verification")
    def verification(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return inspection.verify(app, app.inspection_record(id, reviewer))

    @api.get("/assessments/{id}/run-verification")
    def verify_run(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return validation.run_quotes(app, app.inspection_record(id, reviewer))

    @api.get("/assessments/{id}/validation")
    def metrics(id: str, reviewer: str = Query(min_length=1, max_length=100)):
        return validation.run_validation(app, app.inspection_record(id, reviewer))

    @api.get("/assessments/{id}/search")
    def search(id: str, q: str = Query(min_length=1, max_length=300)):
        return app.search(id, q)

    @api.post("/assessments/{id}/reviews")
    def review(id: str, req: Review):
        return app.review(id, req.model_dump())

    @api.post("/assessments/{id}/reviews/batch")
    def review_batch(id: str, req: ReviewBatch):
        return app.review_batch(id, [r.model_dump() for r in req.reviews])

    @api.post("/assessments/{id}/import")
    def reuse(id: str, events: list[dict]):
        return exports.import_reviews(app, id, events)

    @api.get("/documents/{id}/pdf")
    def pdf(id: str):
        with connection(s) as db:
            record = report(db, id)
        path = app.find_pdf(record["payload"])
        if not path:
            raise FileNotFoundError("Không có PDF gốc khớp mã SHA-256")
        return FileResponse(
            path,
            filename=f"{record['company']}_{record['year']}.pdf",
            media_type="application/pdf",
            headers={"Cache-Control": "no-store"},
        )

    @api.post("/assessments/{id}/reanalyze")
    def reanalyze(id: str):
        with connection(s) as db:
            record = report(db, id)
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
        return jobs.submit(data)

    @api.get("/documents/{id}/keywords")
    def keywords(id: str):
        with connection(s) as db:
            return report(db, id)["payload"]["keywords"]

    @api.get("/documents/{id}/pages/{page}/text")
    def text(id: str, page: int):
        return app.page(id, page)

    def png(pair):
        data, ok = pair
        return Response(
            data,
            media_type="image/png",
            headers={"X-Aligned": "1" if ok else "0", "Cache-Control": "no-store"},
        )

    @api.get("/documents/{id}/pages/{page}/image")
    def image(id: str, page: int):
        return png(app.image(id, page))

    @api.get("/evidence/{id}/crop")
    def crop(id: str, eid: str, kind: Literal["context", "target"] = "context"):
        return png(app.image(id, 1, eid, kind))

    @api.get("/weights/template")
    def template():
        return dict(AHP, order=list(IND), rater="", date="")

    @api.post("/weights/ahp-ballots")
    def ballot(b: dict):
        return weights.ballot(s, b)

    @api.post("/weights/preview")
    def preview(req: Selection):
        return weights.preview(app, req.ids, req.survey)

    @api.post("/weights/freeze")
    def freeze(req: Freeze):
        return weights.freeze(app, req.ids, req.version, req.reviewer, req.survey, req.preview_id)

    @api.get("/comparisons")
    def compare(version: str = "provisional"):
        return weights.compare(app, version)

    @api.post("/exports")
    def export(req: Run):
        return exports.export(app, req.run)

    @api.get("/exports/{id}")
    def download(id: str, name: str = "dti_report.xlsx"):
        return FileResponse(exports.file_for(s, id, name), filename=name)

    @api.post("/blind-packages/export")
    def package(req: Blind):
        key, path = blind.package(app, req.id, req.rater)
        return FileResponse(path, filename=key + ".zip")

    @api.post("/blind-packages/import")
    def form(form: dict, report_id: str | None = None):
        return blind.import_form(app, form, report_id)

    @api.get("/blind-packages/{id}")
    def status(id: str):
        with connection(s) as db:
            return blind.stats(db, id)

    @api.post("/blind-adjudications")
    def adjudicate(req: Adjudication):
        return blind.adjudicate(app, req.id, req.values, req.reviewer)

    return api
