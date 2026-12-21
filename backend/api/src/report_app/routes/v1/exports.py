from pathlib import Path

from fastapi import Request, Response
from fastapi.responses import FileResponse

from ... import access, exports
from ...schemas import (
    Run,
    VersionedRun,
)
from ...schemas import responses as out


def register(api, app, jobs, phase2):
    s = app.s
    if phase2:

        @api.post("/exports", response_model=out.Export)
        def export_revision(request: Request, req: VersionedRun):
            access.authorize_run(app, request.state.viewer, run=req.run)
            return exports.export(app, req.run, req.revision)
    else:

        @api.post("/exports", response_model=out.Export)
        def export(request: Request, req: Run):
            access.authorize_run(app, request.state.viewer, run=req.run)
            # Existing clients can omit the precondition. New clients pin the visible revision.
            tag = request.headers.get("if-match")
            if tag is None:
                return exports.export(app, req.run)
            if (
                len(request.headers.getlist("if-match")) != 1
                or len(tag) > 22
                or not (
                    tag.startswith('"')
                    and tag.endswith('"')
                    and tag[1:-1].isascii()
                    and tag[1:-1].isdigit()
                )
            ):
                raise ValueError("Phiên bản xuất không hợp lệ")
            return exports.export(app, req.run, int(tag[1:-1]))

    @api.get("/exports/{id}", response_class=Response, responses=out.binary(*out.EXPORT_MEDIA.values()))
    def download(request: Request, id: str, name: str = "dti_report.xlsx"):
        access.authorize_run(app, request.state.viewer, export_id=id)
        return FileResponse(
            exports.file_for(s, id, name), filename=name, media_type=out.EXPORT_MEDIA[Path(name).suffix]
        )
