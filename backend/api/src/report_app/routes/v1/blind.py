from fastapi import Request, Response
from fastapi.responses import FileResponse

from ... import access, blind
from ...schemas import (
    Adjudication,
    Blind,
)
from ...schemas import responses as out


def register(api, app, jobs, phase2):

    @api.post("/blind-packages/export", response_class=Response, responses=out.binary("application/zip"))
    def package(req: Blind):
        key, path = blind.package(app, req.id, req.rater)
        return FileResponse(path, filename=key + ".zip", media_type="application/zip")

    @api.post("/blind-packages/import", response_model=dict[str, bool])
    def form(form: dict, report_id: str | None = None):
        blind.import_form(app, form, report_id)
        return {"submitted": True}

    @api.get("/blind-packages/{id}", response_model=dict)
    def status(request: Request, id: str):
        return access.blind_status(app, id, request.state.viewer)

    @api.post("/blind-adjudications", response_model=dict)
    def adjudicate(request: Request, req: Adjudication):
        access.same_viewer(request.state.viewer, req.reviewer)
        return blind.adjudicate(app, req.id, req.values, req.reviewer)
