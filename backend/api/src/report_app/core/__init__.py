import csv
import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values

BASE = Path(__file__).resolve().parents[4]


class Cancelled(Exception):
    """Cooperative stop requested by a local job."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def uid():
    return uuid.uuid4().hex


def dump(x):
    return json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest(x):
    return hashlib.sha256(dump(x).encode()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name("." + uid() + ".tmp")
    try:
        temp.write_bytes(content if isinstance(content, bytes) else dump(content).encode())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def safe(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", value or ""):
        raise ValueError("Mã chỉ gồm chữ, số, dấu gạch ngang và gạch dưới")
    return value


def inside(path, roots):
    p = Path(path).resolve()
    if not any(p.is_relative_to(Path(root).resolve()) for root in roots):
        raise ValueError("Đường dẫn nằm ngoài thư mục đã đăng ký")
    return p


def validate_region(box):
    if box is None:
        return
    if (
        not isinstance(box, list)
        or len(box) != 4
        or any(type(x) not in (int, float) or not 0 <= x <= 1 for x in box)
        or box[0] >= box[2]
        or box[1] >= box[3]
    ):
        raise ValueError("Vùng trích dẫn phải nằm trên ảnh và có diện tích dương")


class Settings:
    def __init__(self, *, isolated=False, prepare=True, **overrides):
        self.isolated = isolated
        cfg = overrides if isolated else {**dotenv_values(BASE / ".env"), **os.environ, **overrides}

        def folder(name, default):
            return (BASE / (cfg.get(name) or default)).resolve()

        def roots(key):
            return [
                (BASE / t.strip()).resolve() for t in cfg.get(key, "").split(os.pathsep) if t.strip()
            ]

        self.bridge_timeout = float(cfg.get("BRIDGE_TIMEOUT_SECONDS", 120))
        self.bridge_shutdown = float(cfg.get("BRIDGE_SHUTDOWN_SECONDS", 3))
        if not (0 < self.bridge_timeout <= 86400 and 0 < self.bridge_shutdown <= 60):
            raise ValueError("Thời hạn cầu nối không hợp lệ")
        self.ocr = folder("OCR_REPO_ROOT", "ocr")
        self.python = folder(
            "OCR_CPU_PYTHON",
            self.ocr / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python"),
        )
        self.data = folder("DATA_ROOT", "data")
        self.pdf = folder("PDF_STORAGE", self.data / "inputs")
        self.raw = folder("OCR_OUTPUT", self.data / "ocr/runs")
        self.runs = folder("DTI_OUTPUT", self.data / "dti/runs")
        self.evidence = self.data / "dti/evidence"
        self.blind = self.data / "dti/blind_packages"
        self.weights = folder("WEIGHTS_PATH", self.data / "dti/weights")
        self.db = folder("DATABASE_PATH", self.data / "database/dti.sqlite")
        self.cache = folder("CACHE_PATH", self.data / "cache")
        self.logs = folder("LOG_PATH", self.data / "logs")
        self.exports = folder("EXPORT_PATH", self.data / "exports")
        self.sources = [self.raw, *roots("OCR_SEARCH_ROOTS")]
        self.pdf_roots = [self.pdf, *roots("PDF_SEARCH_ROOTS")]
        # A restored data directory also works without a machine-specific .env.
        if not isolated:
            for paths, child in (
                (self.sources, self.data / "ocr/imports/r2b"),
                (self.pdf_roots, self.pdf / "r2b"),
                (self.pdf_roots, self.pdf / "ocr_v8"),
            ):
                if child.is_dir() and child not in paths:
                    paths.append(child)
        self.port = int(cfg.get("API_PORT", 8000))
        self.host = cfg.get("API_HOST", "127.0.0.1")
        self.web = BASE.parent / "frontend/dist"
        self.catalog = {}
        self.catalog_path = folder("CATALOG_PATH", self.data / "reference/catalog.csv")
        if cfg.get("CATALOG_PATH") or not isolated:
            if self.catalog_path.is_file():
                with self.catalog_path.open(encoding="utf-8-sig", newline="") as f:
                    for r in csv.DictReader(f):
                        self.catalog[r["identifier_raw"].strip().casefold()] = r
        # Fixtures can prepare synthetic inputs before startup. Production
        # settings stay read-only until the store owner holds both locks.
        if isolated and prepare:
            self.prepare()

    def prepare(self):
        for p in (
            self.pdf,
            self.raw,
            self.runs,
            self.evidence,
            self.blind,
            self.weights,
            self.db.parent,
            self.cache / "pages",
            self.cache / "crops",
            self.logs / "api",
            self.logs / "dti",
            self.exports,
        ):
            p.mkdir(exist_ok=True, parents=True)

    def stored_path(self, path):
        """Local SQLite references travel with DATA_ROOT. External CLI imports stay absolute."""
        p = Path(path)
        return p.relative_to(self.data).as_posix() if p.is_relative_to(self.data) else str(p)

    def data_path(self, reference):
        return self.data / reference

    def ocr_env(self):
        """Pin both the bridge and extraction workers to the same V8 installation."""
        env = os.environ.copy()
        for key in ("PYTHONHOME", "OCR_CONFIG_PATH", "OCR_DOCLING_PYTHON", "VIRTUAL_ENV"):
            env.pop(key, None)
        env.update(
            OCR_PROJECT_ROOT=str(self.ocr),
            OCR_MODELS_DIR=str(self.ocr / "models"),
            VIETOCR_MODEL_DIR=str(self.ocr / "models/vietocr"),
            OCR_DATA_DIR=str(self.pdf),
            OCR_OUTPUT_DIR=str(self.raw),
            OCR_CACHE_DIR=str(self.cache / "ocr"),
            OCR_GPU_LEASE_DIR=str(self.ocr / ".cache/gpu-leases"),
            PYTHONPATH=os.pathsep.join(map(str, (self.ocr / "src", self.ocr))),
            PYTHONNOUSERSITE="1",
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONIOENCODING="utf-8",
            HF_HUB_OFFLINE="1",
        )
        return env
