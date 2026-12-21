from pathlib import Path

import pymupdf
import pytest
from report_app.core import BASE, Settings, sha, validate_region
from report_app.services import App


def test_isolated_data_layout(tmp_path):
    root = tmp_path / "Có dấu và khoảng trắng"
    s = Settings(isolated=True, DATA_ROOT=root)
    App(s).close()
    assert s.db.is_file()
    assert s.sources == [s.raw] and s.pdf_roots == [s.pdf]
    for p in (s.pdf, s.raw, s.runs, s.db, s.logs, s.cache, s.weights, s.evidence, s.blind, s.exports):
        assert p.exists() and p.resolve().is_relative_to(root.resolve())


def test_mark_region():
    validate_region(None)
    validate_region([0, 0.2, 0.3, 1])
    for bad in (
        [0, 0, 0, 1],
        [0, 0, 1, 1.2],
        [1, 0, 0, 1],
        [0, 1, 2],
        [False, 0, 1, 1],
        [float("nan"), 0, 1, 1],
    ):
        with pytest.raises(ValueError):
            validate_region(bad)


def test_original_mp_assets():
    # SHA-256 of the two imported MP assets. No sibling checkout is required.
    expected = {
        "index.html": "f07de38dba530bc97c6911701480e44a9850c128d8c98d15ecfd361852ac0c28",
        "styles.css": "484c25ace63e7ae4cfe56f7c0e977df5beff60889f964b4ec9e69a00d6c81252",
    }
    for filename, checksum in expected.items():
        assert sha(BASE.parent / "frontend/src/mp/original" / filename) == checksum


def test_cropped_page_rotation_and_view_identity(tmp_path):
    local = Settings()
    if not local.python.exists() or not (local.ocr / "requirements/v63").is_dir():
        pytest.skip("Cần worker OCR CPU cục bộ")
    s = Settings(isolated=True, DATA_ROOT=tmp_path, OCR_REPO_ROOT=local.ocr, OCR_CPU_PYTHON=local.python)
    path = Path(s.pdf) / "Mẫu kiểm tra.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page(width=300, height=400)
        page.set_cropbox(pymupdf.Rect(20, 30, 220, 330))
        page.insert_text((30, 50), "MP")
        doc.save(path)
    info = dict(sha=sha(path), policy="original_v1", view=sha(path))
    geometry = dict(
        page=1,
        width=300,
        height=200,
        coordinate_space="pdf_points_top_left_rotated",
        transforms=[dict(op="rotate", degrees=90)],
    )
    app = App(s)
    try:
        png, aligned = app.images.render(info, path, geometry, dpi=72)
        assert aligned
        assert int.from_bytes(png[16:20], "big") == 300
        assert int.from_bytes(png[20:24], "big") == 200
        with pytest.raises(ValueError, match="Bản dựng PDF"):
            app.images.render(dict(info, view="f" * 64), path, geometry, dpi=72)
        with pytest.raises(ValueError, match="Không khớp tọa độ"):
            app.images.render(info, path, dict(geometry, width=100), bbox=[0, 0, 40, 40])
    finally:
        app.close()
