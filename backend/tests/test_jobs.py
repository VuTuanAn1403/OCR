import json
import os
import shutil
import sys
import threading
import time

import psutil
import pytest
from report_app import jobs
from report_app.adapters import published
from report_app.core import BASE, Settings
from report_app.persistence import connection, one
from report_app.services import App


def test_cancel_only_our_process_tree(tmp_path):
    stop = threading.Event()
    marker = tmp_path / "test-pid"
    program = """import subprocess,time,sys,pathlib
time.sleep(.4)
child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(15)'])
pathlib.Path('test-pid').write_text(str(child.pid))
time.sleep(15)
"""
    start = time.monotonic()

    def poll():
        if marker.exists() or time.monotonic() - start > 6:
            stop.set()

    with (tmp_path / "log").open("wb") as f, pytest.raises(jobs.Cancelled):
        jobs.run_process(
            [sys.executable, "-B", "-c", program], tmp_path, os.environ.copy(), f, stop, poll
        )
    assert marker.exists()
    pid = int(marker.read_text())
    for _ in range(50):
        try:
            if psutil.Process(pid).status() == psutil.STATUS_ZOMBIE:
                break
        except psutil.NoSuchProcess:
            break
        time.sleep(0.05)
    else:
        pytest.fail("Child process still running")


def test_ocr_only_and_retry_without_repeating_gpu(tmp_path, monkeypatch):
    a = App(Settings(isolated=True, DATA_ROOT=tmp_path / "run"))
    queue = jobs.Jobs(a)
    pdf = a.s.pdf / "ABC_2024.pdf"
    pdf.write_bytes(b"%PDF-test")
    calls = []

    def run(cmd, *args):
        from pathlib import Path

        out = Path(cmd[-1])
        out.mkdir()
        (out / "batch_report.json").write_text("{}")
        calls.append(out)
        return 1

    ok = {"a": {"outcome": "SUCCEEDED"}, "b": {"outcome": "FAILED", "error": "ocr"}}
    monkeypatch.setattr(jobs, "run_process", run)
    monkeypatch.setattr(jobs, "published", lambda out: ok)

    def analyze(*args, **kw):
        if "allowed" not in kw:
            raise ValueError("Artificial DTI failure")
        assert kw["allowed"] == ok
        return dict(ids=["a"], errors=[dict(source="b", error="ocr")])

    monkeypatch.setattr(a, "analyze", analyze)

    def wait(id):
        for _ in range(200):
            with connection(a.s) as db:
                j = one(db, "select * from jobs where id=?", id)
                if j["state"] not in ("QUEUED", "RUNNING"):
                    return j
            time.sleep(0.02)
        pytest.fail("Queue did not drain")

    try:
        result = jobs.pipeline(a, pdf, a.s.raw / "p", "p", analyze=False)
        assert len(calls) == 1 and result["ids"] == ["a"] and len(result["errors"]) == 1
        j = queue.submit(dict(mode="pipeline", path=str(pdf), name=pdf.name))["id"]
        # Simulate a failure in the DTI service after a valid publication.
        assert wait(j)["state"] == "FAILED" and len(calls) == 2
        next_id = queue.retry(j)["id"]
        after = wait(next_id)
        retry = json.loads(after["request"])
        assert retry["mode"] == "analyze"
        assert retry["path"] == calls[-1].relative_to(a.s.data).as_posix()
        assert after["state"] == "PARTIAL" and len(calls) == 2
    finally:
        queue.close()
        a.close()


def test_real_smoke_if_available(tmp_path):
    root = BASE.parent / ".tmp/gpu-smoke"
    batch = root / "ocr/runs/standalone01"
    if not (batch / "batch_report.json").is_file():
        batch = root / "ocr/runs/smoke01"
    if not (batch / "batch_report.json").is_file():
        pytest.skip("Requires a completed local GPU smoke")
    local = Settings()
    a = App(
        Settings(
            isolated=True,
            DATA_ROOT=tmp_path / "store",
            OCR_REPO_ROOT=local.ocr,
            OCR_CPU_PYTHON=local.python,
            OCR_SEARCH_ROOTS=str(batch),
            PDF_SEARCH_ROOTS=str(root / "inputs"),
        )
    )
    try:
        allowed = published(batch)
        moved = shutil.copytree(batch, a.s.raw / "relocated")
        copy = next(moved.glob("*.xlsx"))
        assert published(moved) == allowed
        assert len(a.analyze([moved], "checked")["ids"]) == 1
        copy.write_bytes(b"invalid")
        with pytest.raises(ValueError, match="Ma trận"):
            published(moved)
        for i, selected in enumerate([moved, moved / next(iter(allowed))]):
            rejected = a.analyze([selected], f"unpublished{i}")
            assert not rejected["ids"] and "Ma trận" in rejected["errors"][0]["error"]
        res = a.analyze([batch], "integrity", allowed=allowed)
        assert len(res["ids"]) == 1 and not res["errors"]
        rid = res["ids"][0]
        d = a.detail(rid)
        assert d["scores"]["IN2"]["score"] == 2 and d["scores"]["ST2"]["score"] == 1
        assert d["has_pdf"] and len(d["keywords"]) == 86
        for image, aligned in (
            a.image(rid, 1),
            a.image(rid, 1, d["scores"]["IN2"]["evidence"][0]["id"]),
        ):
            assert image[:4] == b"\x89PNG" and aligned
        altered = {key: dict(row, completion_sha256="0" * 64) for key, row in allowed.items()}
        bad = a.analyze([batch], "changed", allowed=altered)
        assert len(bad["errors"]) == 1 and not bad["ids"]
    finally:
        a.close()
