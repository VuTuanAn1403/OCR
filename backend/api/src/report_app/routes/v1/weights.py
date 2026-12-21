from dti_engine.contracts import AHP, IND
from fastapi import Request

from ... import access
from ...schemas import (
    Freeze,
    Selection,
)
from ...services import weights


def register(api, app, jobs, phase2):
    s = app.s

    @api.get("/weights/template", response_model=dict)
    def template():
        return dict(AHP, order=list(IND), rater="", date="")

    @api.post("/weights/ahp-ballots", response_model=dict | list)
    def ballot(b: dict):
        return weights.ballot(s, b)

    @api.post("/weights/preview", response_model=dict)
    def preview(request: Request, req: Selection):
        access.authorize_ids(app, req.ids, request.state.viewer)
        return weights.preview(app, req.ids, req.survey)

    @api.post("/weights/freeze", response_model=dict)
    def freeze(request: Request, req: Freeze):
        access.same_viewer(request.state.viewer, req.reviewer)
        access.authorize_ids(app, req.ids, req.reviewer)
        return weights.freeze(app, req.ids, req.version, req.reviewer, req.survey, req.preview_id)

    @api.get("/comparisons", response_model=list[dict])
    def compare(request: Request, version: str = "provisional"):
        return access.compare(app, version, request.state.viewer)
