"""Persistent local synthetic workspace. Does not initialize the operator's store."""

import argparse
import os
import sqlite3
import webbrowser
from contextlib import closing
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from report_app import backup, main, services
from report_app.core import BASE, Settings
from report_app.reconciliation.trial import is_supported
from starlette.middleware.trustedhost import TrustedHostMiddleware
from ui_test_server import COMPANIES, AnalysisJobs, SyntheticBridge, seed

PORT = 8074
WEB = BASE.parent / "frontend/dist-cpu"
MARKER = "dti-cpu-demo-v1"


def settings(root):
    s = Settings(
        isolated=True,
        DATA_ROOT=root,
        API_PORT=PORT,
        OCR_REPO_ROOT=root / "disabled",
        OCR_CPU_PYTHON=root / "disabled/python",
    )
    s.web = WEB
    s.phase2 = True
    s.phase4 = True
    s.demo_companies = (*COMPANIES, "KKK", "LLL")
    s.sources.append(s.data / "fixtures")
    return s


def open_demo(root):
    root = Path(root).resolve()
    if root.is_relative_to(BASE.parent.resolve()):
        raise ValueError("Đặt kho thử bên ngoài thư mục ứng dụng")
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root.parent, prefix=".cpu-") as temp:
            stage = Path(temp) / "demo"
            cfg = settings(stage)
            seed(cfg)
            server = main.create_app(cfg, phase2=True)
            server.state.service.close()
            (stage / MARKER).write_text(MARKER, encoding="ascii")
            if root.exists():
                raise FileExistsError(root)
            stage.rename(root)
    marker = root / MARKER
    if not marker.is_file() or marker.read_text(encoding="ascii") != MARKER:
        raise ValueError("Chỉ sử dụng kho tổng hợp do chế độ CPU tạo")
    dbfile = root / "database/dti.sqlite"
    if dbfile.resolve() != dbfile or not dbfile.is_file():
        raise ValueError("Thiếu cơ sở dữ liệu thử hợp lệ")
    with closing(sqlite3.connect(dbfile.as_uri() + "?mode=ro", uri=True)) as db:
        if (
            not is_supported(db, allow_phase2=True)
            or not db.execute("SELECT 1 FROM sqlite_master WHERE name='review_requests'").fetchone()
        ):
            raise ValueError("Kho không tương thích. Hãy kiểm tra bản sao lưu.")
    with patch.object(services, "Bridge", SyntheticBridge), patch.object(main, "Jobs", AnalysisJobs):
        server = main.create_app(settings(root), phase2=True)
    return server


def readonly(snapshot):
    """Serve only the neutral list from a verified offline snapshot, without opening a writer."""
    snapshot = Path(snapshot).resolve()
    backup.verify(snapshot, phase2=True)
    dbfile = snapshot / "store/database/dti.sqlite"
    with closing(sqlite3.connect(dbfile.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [
            dict(r)
            for r in db.execute(
                "SELECT id,company,year,run FROM reports WHERE run IN (SELECT id FROM closed_runs) ORDER BY company,year DESC,id"
            )
        ]
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def no_cache(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/api/v1/documents")
    def documents():
        return rows

    @app.get("/api/v1/dashboard")
    def dashboard():
        return dict(documents=rows, runs=[], exports=[], ballots=[], weights=[])

    @app.get("/", response_class=HTMLResponse)
    def home():
        items = "".join(
            "<tr>"
            + "".join("<td>" + escape(str(row[key])) + "</td>" for key in ("company", "year", "run"))
            + "</tr>"
            for row in rows
        )
        return (
            """<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>DTI · Chỉ đọc</title><style>body{font:16px system-ui;color:#15314d;max-width:860px;margin:5vh auto;padding:16px}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:12px;border-bottom:1px solid #cbd6df;overflow-wrap:anywhere}th{background:#edf4fb}</style>
        <h1>Danh sách báo cáo · Chỉ đọc</h1><p>Bản sao đã kiểm tra. Đã khóa thao tác duyệt, xuất tệp và xem điểm.</p>
        <table><thead><tr><th>Doanh nghiệp</th><th>Năm</th><th>Lượt</th></tr></thead><tbody>"""
            + items
            + "</tbody></table></html>"
        )

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["cpu", "readonly"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if args.mode == "readonly":
        if not args.path:
            parser.error("Cần đường dẫn bản sao GĐ2 đã kiểm tra")
        api = readonly(args.path)
    else:
        if not (WEB / "index.html").is_file():
            parser.error("Cần chạy setup.cmd cpu")
        root = args.path or Path(os.environ["LOCALAPPDATA"]) / "DTI_AR" / "Synthetic-v1"
        print("Kho tổng hợp:", root)
        api = open_demo(root)

    class Server(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started and not args.no_browser:
                webbrowser.open(f"http://127.0.0.1:{PORT}/")

    Server(uvicorn.Config(api, host="127.0.0.1", port=PORT)).run()
