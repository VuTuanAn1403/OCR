import re
from urllib.parse import unquote

from fastapi import APIRouter, Depends, Header, Request

from ... import access
from ...persistence import Conflict
from ...schemas.responses import ERRORS
from . import blind as blind_routes
from . import documents as documents_routes
from . import exports as exports_routes
from . import jobs as jobs_routes
from . import reports as reports_routes
from . import weights as weights_routes
from .documents import choices as choices


def client_context(
    request: Request,
    x_client_contract: str | None = Header(
        None, description="Use the contract served by this instance (dti-1.5 or dti-2)"
    ),
    x_dti_reviewer: str | None = Header(None, description="Percent-encoded UTF-8 reviewer ID"),
):
    public = request.method == "GET" and request.url.path in {"/api/v1/dashboard", "/api/v1/documents"}
    current = request.headers.getlist("x-client-contract") == [request.app.state.client_contract]
    if not current and not public:
        raise Conflict(access.UPGRADE["detail"])
    viewer = ""
    if current and x_dti_reviewer:
        if len(request.headers.getlist("x-dti-reviewer")) != 1 or re.search(
            r"%(?![0-9a-fA-F]{2})", x_dti_reviewer
        ):
            raise ValueError("Mã người xem không hợp lệ")
        viewer = unquote(x_dti_reviewer, errors="strict")
        access.identity(viewer)
    if not public:
        if not viewer:
            raise ValueError("Cần chọn người xem")
        if "reviewer" in request.query_params:
            access.same_viewer(viewer, request.query_params["reviewer"])
    request.state.viewer = viewer


def router(app, jobs, phase2=False):
    api = APIRouter(prefix="/api/v1", dependencies=[Depends(client_context)], responses=ERRORS)

    documents_routes.register(api, app, jobs, phase2)
    jobs_routes.register(api, app, jobs, phase2)
    reports_routes.register(api, app, jobs, phase2)
    weights_routes.register(api, app, jobs, phase2)
    exports_routes.register(api, app, jobs, phase2)
    blind_routes.register(api, app, jobs, phase2)
    return api
