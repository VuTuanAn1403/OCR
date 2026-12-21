"""Run OCR code in its own Python process. Never import OCR here."""

import base64
import json
import os
import re
import sqlite3
import subprocess
import threading
import time
from contextlib import closing, contextmanager
from pathlib import Path

from ..core import BASE, Cancelled, atomic, digest, dump, inside, read, sha


class Bridge:
    def __init__(self, s):
        self.s = s
        self.proc = None
        self.lock = threading.RLock()

        self.local = threading.local()
        self.timeout = getattr(s, "bridge_timeout", 120.0)
        self.shutdown_timeout = getattr(s, "bridge_shutdown", 3.0)

    @contextmanager
    def cancellation(self, stop):
        self.local.stop = stop
        try:
            yield
        finally:
            self.local.stop = None

    def close(self, force=False):
        with self.lock:
            child, self.proc = self.proc, None
            if not child:
                return
            if force:
                child.kill()
            try:
                child.stdin.close()
            except OSError:
                pass
            try:
                child.wait(timeout=self.shutdown_timeout)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=self.shutdown_timeout)
            finally:
                child.stdout.close()

    def ask(self, op, **args):
        stop = getattr(self.local, "stop", None)
        deadline = time.monotonic() + self.timeout

        def check():
            if stop and stop.is_set():
                raise Cancelled()
            if time.monotonic() >= deadline:
                raise RuntimeError("Quá hạn chờ cầu nối OCR")

        while not self.lock.acquire(timeout=0.05):
            check()
        try:
            check()
            if not self.proc or self.proc.poll() is not None:
                with (self.s.logs / "api/bridge.log").open("a", encoding="utf-8") as logs:
                    self.proc = subprocess.Popen(
                        [str(self.s.python), "-B", "-X", "utf8", str(BASE / "bridge/ocr_cpu_worker.py")],
                        cwd=self.s.ocr,
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=logs,
                        text=True,
                        encoding="utf-8",
                        env=self.s.ocr_env(),
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
            child = self.proc
            done = threading.Event()
            reply = []

            def exchange():
                try:
                    child.stdin.write(dump({"op": op, **args}) + "\n")
                    child.stdin.flush()
                    reply.append(json.loads(child.stdout.readline()))
                except Exception as exc:
                    reply.append(exc)
                finally:
                    done.set()

            reader = threading.Thread(target=exchange, daemon=True)
            reader.start()
            try:
                while not done.wait(0.05):
                    check()
                check()
                if not isinstance(reply[0], dict):
                    raise RuntimeError("Cầu nối OCR đã dừng, xem bridge.log")
            except BaseException:
                self.close(force=True)
                reader.join(self.shutdown_timeout)
                raise
            if "error" in reply[0]:
                raise ValueError(reply[0]["error"])
            return reply[0]["data"]
        finally:
            self.lock.release()

    def discover(self, path):
        path = Path(path).resolve()
        if not path.is_dir():
            raise ValueError("Không tìm thấy nguồn OCR")
        single = any(
            (path / name).is_file()
            for name in ("batch_input_manifest.json", "result.md", "ocr_receipt.json", "source.json")
        )
        batches = (
            []
            if single
            else sorted(
                d
                for d in path.iterdir()
                if d.is_dir()
                and ((d / "batch_input_manifest.json").is_file() or d.name.startswith("run_"))
            )
        )
        for folder in batches or [path]:
            try:
                inside(folder, [path])
                mf = folder / "batch_input_manifest.json"
                if batches and not mf.is_file():
                    raise ValueError("Thiếu batch_input_manifest.json")
                if mf.exists():
                    for item in read(mf)["documents"]:
                        if Path(item["id"]).name != item["id"] or item["id"] in ("", ".", ".."):
                            raise ValueError("Mã tài liệu không hợp lệ")
                        inside(folder / item["id"], [folder])
                for r in self.ask("discover", path=str(folder)):
                    inside(r["source_dir"], [folder])
                    yield r
            except (OSError, ValueError, KeyError, TypeError) as e:
                yield {"id": folder.name, "source_error": str(e)}

    def verify(self, row, roots):
        if row.get("source_error"):
            raise ValueError(row["source_error"])
        path = inside(row["source_dir"], roots)
        v = self.ask("verify", path=str(path), roots=list(map(str, roots)))
        source = inside(v["source_dir"], roots)

        def checked(name, counted=False):
            f = inside((path if counted else source) / name, [path if counted else source])
            hashes = v["counted_files" if counted else "files"]
            if sha(f) != hashes.get(name):
                raise ValueError("Tệp thay đổi sau kiểm tra: " + name)
            return read(f)

        m = read(source / "manifest.json")
        view = m["gpu_runtime"].get("pdf_render_view", {})
        k = checked("keyword_counts.json", True)
        aliases = (
            checked("keyword_two_tier.json", True)
            if "keyword_two_tier.json" in v["counted_files"]
            else {}
        )
        hashes = {
            h
            for h in [
                view.get("source_pdf_sha256"),
                k["pdf_sha256"],
                row["pdf_sha256"],
                aliases.get("pdf_sha256"),
            ]
            if h
        }
        if not view.get("source_pdf_sha256") or len(hashes) != 1:
            raise ValueError("Mã băm PDF không thống nhất")
        h = hashes.pop()
        if not re.fullmatch("[0-9a-f]{64}", h) or m["file_hash"] not in (h, h[:16]):
            raise ValueError("Thiếu hoặc sai SHA-256 PDF")
        if k["identity"]["counting_policy"] != "literal_v1":
            raise ValueError("Sai chính sách đếm từ khóa")
        keywords = [
            dict(
                name=term,
                count=k["canonical_counts"][key],
                citations=[c for c in k["citations"] if c["keyword_id"] == key],
            )
            for key, term in v["dictionary"].items()
        ]
        approved = [e for e in aliases.get("resolutions", []) if e.get("review_status") == "APPROVED"]
        info = dict(
            sha=h,
            receipt=v["ocr_receipt_sha256"],
            completion=v["completion_sha256"],
            text_hash=v["result_md_sha256"],
            dictionary=k["identity"]["dictionary_sha256"],
            keyword_hash=v["counted_files"]["keyword_counts.json"],
            alias_hash=v["counted_files"].get("keyword_two_tier.json"),
            ocr_status=v["validation"],
            pages=v["total_pages"],
            policy=m["configuration"].get("pdf_render_policy", "original_v1"),
            view=view.get("view_pdf_sha256"),
            original=m["file_path"],
            source=str(path),
            extraction=str(source),
            keywords=keywords,
            approved=approved,
        )
        return info, checked("document.json"), checked("extraction.json"), checked("validation.json")

    def render(self, info, path, geometry, bbox=None, crop="context", dpi=144):
        if not path:
            raise ValueError("Thiếu PDF gốc đã xác minh")
        params = dict(
            sha=info["sha"],
            policy=info["policy"],
            view=info["view"],
            geometry=geometry,
            bbox=bbox,
            crop=crop,
            dpi=dpi,
        )
        folder = self.s.cache / ("crops" if bbox is not None else "pages")
        key = digest(
            [
                params,
                sha(
                    self.s.ocr
                    / "requirements/v63"
                    / ("windows-cpu-app.lock" if os.name == "nt" else "linux-cpu-app.lock")
                ),
            ]
        )
        cache = folder / (key + ".png")
        with self.lock:
            if cache.exists():
                cache.touch()
                return cache.read_bytes(), True
            reply = self.ask("render", pdf=str(path), **params)
            data = base64.b64decode(reply["png"])
            if reply["aligned"]:
                atomic(cache, data)
                entries = sorted(folder.glob("*.png"), key=lambda p: p.stat().st_mtime_ns, reverse=True)
                size = 0
                for p in entries:
                    size += p.stat().st_size
                    if size > 256 * 1024**2:
                        p.unlink(missing_ok=True)
            return data, reply["aligned"]


def published(folder):
    """Only consume a completed matrix revision from a newly launched job."""
    report = read(inside(folder / "batch_report.json", [folder]))
    # V8 records the absolute path at publication. After a restore, verify only
    # the sibling workbook, never a file at the historical location.
    name = Path(report["matrix"].replace("\\", "/")).name
    if not name.lower().endswith(".xlsx"):
        raise ValueError("Tên tệp ma trận OCR không hợp lệ")
    matrix = inside(folder / name, [folder])
    db = inside(folder / "batch_state.sqlite", [folder]).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(db, uri=True)) as con:
        meta = {k: json.loads(v) for k, v in con.execute("select key,value from meta")}
        rev = meta["published_revision"]
        if (
            rev != meta["prepared_revision"]
            or rev != report["published_revision"]
            or meta["identity"]["batch_id"] != report["batch_id"]
        ):
            raise ValueError("Batch chưa hoàn tất công bố")
        projection, expected = con.execute(
            "select projection,workbook_sha256 from revisions where revision=?", (rev,)
        ).fetchone()
        if not expected or sha(matrix) != expected or json.loads(projection) != report["documents"]:
            raise ValueError("Ma trận OCR chưa khớp phiên công bố")
    return {d["id"]: d for d in report["documents"]}
