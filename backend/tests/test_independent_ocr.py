import json
import os
import shutil
import subprocess
from contextlib import closing
from pathlib import Path

import pytest
from report_app.core import BASE, Settings, inside, sha
from report_app.persistence import connection
from report_app.routes.v1 import choices
from report_app.services import App


def test_local_settings_ignore_stale_worker_environment(tmp_path, monkeypatch):
    for key in (
        "PYTHONPATH",
        "VIRTUAL_ENV",
        "OCR_PROJECT_ROOT",
        "OCR_MODELS_DIR",
        "OCR_DOCLING_PYTHON",
        "OCR_CONFIG_PATH",
        "VIETOCR_MODEL_DIR",
        "OCR_CACHE_DIR",
        "OCR_GPU_LEASE_DIR",
    ):
        monkeypatch.setenv(key, str(tmp_path / "unavailable"))
    s = Settings(isolated=True, DATA_ROOT=tmp_path / "data")
    env = s.ocr_env()
    assert Path(env["OCR_PROJECT_ROOT"]) == s.ocr == BASE / "ocr"
    assert Path(env["OCR_MODELS_DIR"]) == s.ocr / "models"
    assert all(Path(p).is_relative_to(s.ocr) for p in env["PYTHONPATH"].split(os.pathsep))
    assert Path(env["OCR_CACHE_DIR"]) == s.cache / "ocr"
    assert Path(env["OCR_GPU_LEASE_DIR"]).is_relative_to(s.ocr)
    assert not any(k in env for k in ("OCR_CONFIG_PATH", "OCR_DOCLING_PYTHON", "VIRTUAL_ENV"))
    if s.python.is_file():
        code = "from ocr_runtime.paths import PROJECT_ROOT;import ocr_pipeline;print(PROJECT_ROOT)"
        result = subprocess.check_output(
            [s.python, "-B", "-X", "utf8", "-c", code], cwd=tmp_path, env=env, encoding="utf-8"
        )
        assert Path(result.strip()) == s.ocr


def test_archive_paths_move_with_database(tmp_path):
    s = Settings(isolated=True, DATA_ROOT=tmp_path / "data")
    local = s.pdf / "A.pdf"
    local.write_bytes(b"PDF content")
    folder = s.raw / "r"
    folder.mkdir()
    (folder / "result.md").write_text("text")
    with closing(App(s)) as a:
        a.register_roots([s.pdf])
        a.register([local])
        with connection(s) as db:
            assert db.execute("select path from pdfs").fetchone()[0] == "inputs/A.pdf"
    moved = tmp_path / "Dữ liệu mới"
    shutil.copytree(s.data, moved)
    s2 = Settings(isolated=True, DATA_ROOT=moved)
    with closing(App(s2)) as a:
        params = {"original": str(tmp_path / "unavailable" / "A.pdf"), "sha": sha(local)}
        assert a.find_pdf(params) == moved / "inputs/A.pdf"
        assert all(Path(r["path"]).is_relative_to(moved) for r in choices(s2).values())
        assert s2.data_path(s.stored_path(folder)) == moved / "ocr/runs/r"
        assert a.find_pdf(dict(params, sha="0" * 64)) is None
        with pytest.raises(ValueError):
            inside(s2.data_path("../other"), s2.sources)


def test_archive_lookup_by_digest_without_old_pdf(tmp_path):
    s = Settings(isolated=True, DATA_ROOT=tmp_path / "current")
    local = s.pdf / "B.pdf"
    local.write_bytes(b"B")
    with closing(App(s)) as app:
        params = {"original": str(tmp_path / "deleted" / "B.pdf"), "sha": sha(local)}
        assert app.find_pdf(params) == local
        local.write_bytes(b"unrelated PDF")
        assert app.find_pdf(params) is None


def test_runtime_lock_probes_and_sources_are_internal():
    s = Settings()
    if not s.python.is_file():
        pytest.skip("No installed V8 environment")
    assert s.ocr == BASE / "ocr"
    assert s.python.is_relative_to(s.ocr)
    for path in [s.pdf, s.raw, s.catalog_path, *s.sources, *s.pdf_roots]:
        assert path.is_relative_to(BASE)
    registry = json.loads((s.ocr / "models/v62/runtime-models.json").read_text("utf-8"))
    assert registry["files"]
    for name in registry["files"]:
        assert inside(s.ocr / name, [s.ocr / "models"]).is_file()
