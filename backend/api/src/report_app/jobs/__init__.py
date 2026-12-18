import json
import os
import signal
import sqlite3
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from ..adapters import published
from ..core import Cancelled, dump, inside, now, safe, uid
from ..persistence import connection, one


def run_process(command, cwd, env, log, stop, progress):
    """Use a Windows kill-on-close job, or own process group on POSIX."""
    flags = 0
    if os.name == "nt":
        import win32con

        # Assign the launcher to the job before it can spawn its own interpreter.
        flags = subprocess.CREATE_NO_WINDOW | win32con.CREATE_SUSPENDED
    child = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=os.name != "nt",
        creationflags=flags,
    )
    job = None
    try:
        if os.name == "nt":
            import psutil
            import win32api
            import win32job

            job = win32job.CreateJobObject(None, "")
            kind = win32job.JobObjectExtendedLimitInformation
            limits = win32job.QueryInformationJobObject(job, kind)
            limits["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(job, kind, limits)
            process = win32api.OpenProcess(
                win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, child.pid
            )
            try:
                win32job.AssignProcessToJobObject(job, process)
            finally:
                process.Close()
            psutil.Process(child.pid).resume()
        while child.poll() is None:
            if stop.wait(0.5):
                raise Cancelled()
            progress()
        return child.returncode
    finally:
        if job:
            try:
                win32job.TerminateJobObject(job, 1)
                deadline = time.monotonic() + 15
                while win32job.QueryInformationJobObject(
                    job, win32job.JobObjectBasicAccountingInformation
                )["ActiveProcesses"]:
                    if time.monotonic() > deadline:
                        raise RuntimeError("Chưa xác nhận cây tiến trình đã thoát")
                    time.sleep(0.1)
            finally:
                job.Close()
        elif os.name != "nt":
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if child.poll() is None:
            child.kill()
        child.wait(timeout=15)


def pipeline(
    app,
    source,
    output,
    run,
    version=None,
    analyze=True,
    progress=lambda s: None,
    stop=None,
    metadata=None,
):
    s = app.s
    if analyze:
        version = app.lookup_weight(version)["version"]
    stop = stop or threading.Event()
    source = inside(source, s.pdf_roots)
    output = inside(output, [s.raw])
    if output.exists() or output == s.raw:
        raise ValueError("Cần thư mục OCR mới")
    if not source.exists() or not (source.is_dir() or source.suffix.lower() == ".pdf"):
        raise ValueError("Cần PDF hoặc thư mục PDF")
    if source.is_dir():
        for file in source.rglob("*"):
            inside(file, [source])
    cmd = [str(s.python), "-B", "-X", "utf8"]
    cmd += ["run_batch.py", "--input"] if source.is_dir() else ["run_ocr.py"]
    cmd += [str(source), "--output", str(output)]
    env = s.ocr_env()
    safe(run)
    progress("Khởi động OCR GPU")
    last = 0

    def poll():
        nonlocal last
        if time.monotonic() - last < 3:
            return
        last = time.monotonic()
        try:
            with closing(
                sqlite3.connect(
                    (output / "batch_state.sqlite").as_uri() + "?mode=ro", uri=True, timeout=0.1
                )
            ) as db:
                rows = [json.loads(v) for (v,) in db.execute("select payload from documents")]
                progress(f"OCR · {sum(bool(x.get('outcome')) for x in rows)}/{len(rows)} tài liệu")
        except sqlite3.Error:
            pass

    logfile = s.logs / "api" / f"{run}-ocr.log"
    with logfile.open("ab") as log:
        exit_code = run_process(cmd, s.ocr, env, log, stop, poll)
    if stop.is_set():
        raise Cancelled()
    if not (output / "batch_report.json").is_file() or exit_code not in (0, 1):
        raise ValueError(f"OCR dừng với mã {exit_code}. Xem {logfile.name}")
    allowed = published(output)
    if analyze:
        return app.analyze([output], run, version, allowed, progress, metadata)
    return dict(
        run=run,
        ocr=output.name,
        ids=[x for x, v in allowed.items() if v["outcome"] == "SUCCEEDED"],
        errors=[
            dict(source=x, error=v.get("error", "OCR lỗi"))
            for x, v in allowed.items()
            if v["outcome"] != "SUCCEEDED"
        ],
    )


class Jobs:
    def __init__(self, app):
        self.app = app
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.events = {}

    def recover(self):
        with connection(self.app.s, True) as db:
            db.execute(
                "update jobs set state='FAILED',detail='Ứng dụng đã dừng giữa chừng' where state in ('QUEUED','RUNNING')"
            )

    def close(self):
        for stop in list(self.events.values()):
            stop.set()
        self.pool.shutdown(wait=True)

    def submit(self, request):
        id = uid()
        stop = self.events[id] = threading.Event()
        stored = dict(request, path=self.app.s.stored_path(request["path"]))
        with connection(self.app.s, True) as db:
            db.execute(
                "insert into jobs values(?,?,?,?,?,?,?)",
                (id, dump(stored), "QUEUED", "Chờ xử lý", now(), now(), None),
            )
        self.pool.submit(self.work, id, request, stop)
        return {"id": id}

    def work(self, id, req, stop):
        s = self.app.s
        run = "web_" + id[:12]

        def update(state, detail, result=None):
            with connection(s, True) as db:
                db.execute(
                    "update jobs set state=?,detail=?,updated=?,result=? where id=?",
                    (state, detail, now(), dump(result), id),
                )

        def progress(text):
            if stop.is_set():
                raise Cancelled()
            update("RUNNING", text)

        try:
            progress("Kiểm tra nguồn")
            if req["mode"] == "analyze":
                allowed = None
                if req.get("published"):
                    path = inside(req["path"], [s.raw])
                    if req.get("document"):
                        items = published(inside(path.parent, [s.raw]))
                        allowed = {req["document"]: items[req["document"]]}
                    else:
                        allowed = published(path)
                res = self.app.analyze(
                    [req["path"]],
                    run,
                    req.get("version"),
                    allowed=allowed,
                    progress=progress,
                    metadata=req.get("metadata"),
                )
            else:
                res = pipeline(
                    self.app,
                    req["path"],
                    s.raw / run,
                    run,
                    req.get("version"),
                    req["mode"] == "pipeline",
                    progress,
                    stop,
                    req.get("metadata"),
                )
            errors = res["errors"]
            state = "SUCCEEDED" if not errors else ("PARTIAL" if res["ids"] else "FAILED")
            update(state, f"{len(res['ids'])} thành công · {len(errors)} lỗi", res)
        except Cancelled:
            update("CANCELLED", "Đã hủy")
        except Exception as e:
            update("FAILED", str(e)[:500])
        finally:
            self.events.pop(id, None)

    def cancel(self, id):
        stop = self.events.get(id)
        if stop is None:
            raise ValueError("Tác vụ đã kết thúc")
        stop.set()
        return {"id": id}

    def retry(self, id):
        with connection(self.app.s) as db:
            job = one(db, "select * from jobs where id=?", id)
        if job["state"] not in ("FAILED", "CANCELLED", "PARTIAL"):
            raise ValueError("Tác vụ không cần chạy lại")
        req = json.loads(job["request"])
        req["path"] = str(self.app.s.data_path(req["path"]))
        out = self.app.s.raw / ("web_" + id[:12])
        if req["mode"] == "pipeline" and (out / "batch_report.json").exists():
            publication = published(out)
            if any(v["outcome"] == "SUCCEEDED" for v in publication.values()):
                req["path"] = str(out)
                req["mode"] = "analyze"
                req["published"] = True
        return self.submit(req)
