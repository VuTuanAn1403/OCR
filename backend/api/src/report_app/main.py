import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .access import CONTRACT, SERVER_REVISION, UPGRADE
from .core import BASE
from .jobs import Jobs
from .persistence import Conflict
from .persistence.publication import AccessDenied
from .routes.v1 import router
from .services import App


def create_app(settings=None, *, service=None, phase2=False):
    if phase2:
        cfg = service.s if service is not None else settings
        if (
            not cfg
            or not cfg.isolated
            or cfg.data.resolve().is_relative_to((BASE / "data").resolve())
            or cfg.db.resolve() != cfg.data.resolve() / "database/dti.sqlite"
        ):
            raise ValueError("GĐ2 chỉ dùng kho thử cách ly")
    owned = service is None
    if not owned and settings is not None:
        raise ValueError("Chỉ chọn một nguồn cấu hình")
    if phase2 and owned:
        from copy import copy

        settings = copy(settings)
        settings.phase2 = True
    service = App(settings) if owned else service
    try:
        return _build(service, owned, phase2)
    except BaseException:
        if owned:
            service.close()
        raise


def _build(service, owned, phase2):
    service.s.owner.require(service.s)
    if phase2:
        from .drafts import initialize

        initialize(service.s)
    contract = "dti-2" if phase2 else CONTRACT
    jobs = Jobs(service)

    @asynccontextmanager
    async def lifespan(app):
        try:
            if owned:
                jobs.recover()
            yield
        finally:
            try:
                jobs.close()
            finally:
                if owned:
                    service.close()

    app = FastAPI(title="DTI_AR · OCR V8", version="3.1.0", lifespan=lifespan)
    app.state.service = service
    app.state.client_contract = contract
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/"):
            current = request.headers.getlist("x-client-contract") == [contract]
            if not current and not (
                request.method == "GET" and path in {"/api/v1/dashboard", "/api/v1/documents"}
            ):
                return JSONResponse(UPGRADE, 409, headers={"Cache-Control": "no-store"})
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            allowed = {
                f"http://{h}:{p}" for h in ("127.0.0.1", "localhost") for p in (service.s.port, 5173)
            }
            if (origin and origin not in allowed) or (
                not origin and request.headers.get("x-dti-client") != "local"
            ):
                return JSONResponse(
                    {"detail": "Nguồn yêu cầu không hợp lệ", "code": "INVALID_ORIGIN"}, 403
                )
        response = await call_next(request)
        response.headers["X-Server-Contract"] = contract
        if path == app.openapi_url:
            response.headers["X-Server-Revision"] = SERVER_REVISION
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        return response

    def problem(request, e):
        status = (
            409
            if isinstance(e, (Conflict, sqlite3.IntegrityError))
            else (404 if isinstance(e, (KeyError, FileNotFoundError)) else 400)
        )
        if isinstance(e, AccessDenied) and getattr(service.s, "phase4", False):
            status = 403
        code = getattr(
            e,
            "code",
            {400: "INVALID_REQUEST", 404: "NOT_FOUND", 409: "CONFLICT"}.get(status, "ACCESS_DENIED"),
        )
        detail = str(e)
        if isinstance(e, OSError) and e.filename:
            detail = "Không thể truy cập tệp cần thiết."
        return JSONResponse({"detail": detail, "code": code}, status)

    for exc in (ValueError, KeyError, OSError, RuntimeError, sqlite3.IntegrityError, TypeError):
        app.add_exception_handler(exc, problem)
    app.include_router(router(service, jobs, phase2))
    if service.s.web.is_dir():
        app.mount("/", StaticFiles(directory=service.s.web, html=True), name="web")
    return app
