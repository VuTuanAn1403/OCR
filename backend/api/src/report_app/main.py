import sqlite3
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .jobs import Jobs
from .persistence import Conflict
from .routes.v1 import router
from .services import App


def create_app(settings=None):
    service = App(settings)
    jobs = Jobs(service)

    @asynccontextmanager
    async def lifespan(app):
        jobs.recover()
        try:
            yield
        finally:
            jobs.close()
            service.close()

    app = FastAPI(title="DTI_AR · OCR V8", version="3.1.0", lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            allowed = {
                f"http://{h}:{p}" for h in ("127.0.0.1", "localhost") for p in (service.s.port, 5173)
            }
            if (origin and origin not in allowed) or (
                not origin and request.headers.get("x-dti-client") != "local"
            ):
                return JSONResponse({"detail": "Nguồn yêu cầu không hợp lệ"}, 403)
        response = await call_next(request)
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
        return JSONResponse({"detail": str(e)}, status)

    for exc in (ValueError, KeyError, OSError, RuntimeError, sqlite3.IntegrityError, TypeError):
        app.add_exception_handler(exc, problem)
    app.include_router(router(service, jobs))
    if service.s.web.is_dir():
        app.mount("/", StaticFiles(directory=service.s.web, html=True), name="web")
    return app
