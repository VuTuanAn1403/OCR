"""Exercise the V8 integration against a new local test store only."""

import argparse
import os
import sqlite3
import webbrowser
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from check_runtime import probe, verify_models, verify_workers
from report_app.core import BASE, Settings
from report_app.main import create_app
from report_app.reconciliation.trial import is_supported

PORT = 8075
MARKER = "dti-v8-lab-1"


def configure(root):
    cfg = Settings(isolated=True, DATA_ROOT=root, API_PORT=PORT, prepare=False)
    cfg.web = BASE.parent / "frontend/dist-cpu"
    cfg.phase2 = cfg.phase4 = True
    cfg.workspace = "lab"
    cfg.gpu = False
    return cfg


def setup_store(root):
    if root.is_relative_to(BASE.parent.resolve()):
        raise ValueError("Kho thử phải nằm ngoài thư mục mã")
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root.parent, prefix=".lab-") as tmp:
            stage = Path(tmp) / "store"
            s = configure(stage)
            s.prepare()
            api = create_app(s, phase2=True)
            api.state.service.close()
            (stage / MARKER).write_text(MARKER, encoding="ascii")
            if root.exists():
                raise FileExistsError(root)
            stage.rename(root)
    marker = root / MARKER
    if not marker.is_file() or marker.is_symlink() or marker.read_text(encoding="ascii") != MARKER:
        raise ValueError("Chỉ mở kho thử do lệnh lab tạo. Không nâng cấp kho cũ.")
    dbfile = root / "database/dti.sqlite"
    if dbfile.resolve() != dbfile or not dbfile.is_file():
        raise ValueError("Thiếu cơ sở dữ liệu thử")
    with closing(sqlite3.connect(dbfile.as_uri() + "?mode=ro", uri=True)) as db:
        if (
            not is_supported(db, allow_phase2=True)
            or not db.execute("SELECT 1 FROM sqlite_master WHERE name='review_requests'").fetchone()
        ):
            raise ValueError("Schema kho thử không tương thích")
        if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Kho thử cần phục hồi")
        for (ref,) in db.execute("SELECT path FROM pdf_roots"):
            if not (root / ref).resolve().is_relative_to(root):
                raise ValueError("Nguồn PDF ngoài kho thử")


def open_lab(root, gpu=False):
    root = Path(root).resolve()
    s = configure(root)
    if not (s.web / "index.html").is_file():
        raise ValueError("Cần chạy setup.cmd lab")
    verify_workers(s, ("cpu",))
    setup_store(root)
    if gpu:
        try:
            verify_workers(s, ("text", "docling"))
            verify_models(s)
            for role in ("text", "docling"):
                interpreter = (
                    s.ocr
                    / ".venv-v62"
                    / role
                    / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
                )
                if (
                    probe(
                        s,
                        interpreter,
                        "-c",
                        "import torch,json; print(json.dumps(torch.cuda.is_available()))",
                    )
                    is not True
                ):
                    raise ValueError("CUDA chưa sẵn sàng")
            s.gpu = True
        except Exception as exc:
            print("Giữ chế độ CPU. Kiểm tra GPU chưa đạt:", exc, flush=True)
    print("PDF thử:", s.pdf, "| Lô V8 đã công bố:", s.raw, flush=True)
    return create_app(s, phase2=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["lab", "lab-gpu"])
    parser.add_argument("path", nargs="?", type=Path)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    api = open_lab(
        args.path or Path(os.environ["LOCALAPPDATA"]) / "DTI_AR" / "V8-Lab-v1", args.mode == "lab-gpu"
    )

    class Server(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started and not args.no_browser:
                webbrowser.open(f"http://127.0.0.1:{PORT}/")

    Server(uvicorn.Config(api, host="127.0.0.1", port=PORT)).run()
