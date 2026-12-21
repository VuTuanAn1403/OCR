import json
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from ..adapters import published
from ..adapters.process import run_process
from ..core import Cancelled, dump, inside, now, safe, uid
from ..persistence import connection, one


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
    dti_progress=None,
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
        return app.analyze([output], run, version, allowed, dti_progress or progress, metadata)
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
        self.phase2 = getattr(app.s, "phase2", False)

    def recover(self):
        if self.phase2:
            with connection(self.app.s) as db:
                rows = db.execute(
                    "select id,request from jobs where state in ('QUEUED','RUNNING')"
                ).fetchall()
            for row in rows:
                self.finish(
                    row["id"], json.loads(row["request"]), "FAILED", "Ứng dụng đã dừng giữa chừng"
                )
            return
        with connection(self.app.s, True) as db:
            db.execute(
                "update jobs set state='FAILED',detail='Ứng dụng đã dừng giữa chừng' where state in ('QUEUED','RUNNING')"
            )

    def close(self):
        for stop in list(self.events.values()):
            stop.set()
        self.pool.shutdown(wait=True)

    def finish(self, id, req, state, detail, result=None):
        from .outcomes import outcome

        try:
            state, detail, result = outcome(self.app.s, id, req, state, detail, result)
        except Exception as exc:
            state, detail, result = "FAILED", str(exc)[:500], None
        with connection(self.app.s, True) as db:
            db.execute(
                "update jobs set state=?,detail=?,updated=?,result=? where id=?",
                (state, detail, now(), dump(result), id),
            )

    def submit(self, request):
        if (
            getattr(self.app.s, "phase4", False)
            and not getattr(self.app.s, "gpu", False)
            and request["mode"] != "analyze"
        ):
            raise ValueError(
                "Chưa bật nhận dạng mới. Hãy kiểm tra GPU và model hoặc dùng nguồn đã công bố."
            )
        if self.phase2:
            from .outcomes import snapshot

            inputs = snapshot(self.app.s, request)
            if len({row["id"] for row in inputs}) != len(inputs):
                raise ValueError("Trùng mã nguồn trong lô. Hãy chọn từng lô.")
            request = dict(request, inputs=inputs)
        id = uid()
        stop = self.events[id] = threading.Event()
        stored = dict(request, path=self.app.s.stored_path(request["path"]))
        with connection(self.app.s, True) as db:
            db.execute(
                "insert into jobs values(?,?,?,?,?,?,?)",
                (id, dump(stored), "QUEUED", "Chờ xử lý", now(), now(), None),
            )
        self.pool.submit(self.dispatch, id, request, stop)
        return {"id": id}

    def dispatch(self, id, req, stop):
        if self.phase2:
            with self.app.bridge.cancellation(stop):
                return self.work(id, req, stop)
        return self.work(id, req, stop)

    def work(self, id, req, stop):
        s = self.app.s
        run = "web_" + id[:12]

        def update(state, detail, result=None):
            if self.phase2 and state != "RUNNING":
                return self.finish(id, req, state, detail, result)
            with connection(s, True) as db:
                db.execute(
                    "update jobs set state=?,detail=?,updated=?,result=? where id=?",
                    (state, detail, now(), dump(result), id),
                )

        def progress(text, stage="checking"):
            if stop.is_set():
                raise Cancelled()
            update("RUNNING", text, {"stage": stage} if self.phase2 else None)

        try:
            progress("Kiểm tra nguồn")
            if self.phase2:
                from .outcomes import snapshot

                if snapshot(s, req) != req["inputs"]:
                    raise ValueError("Đầu vào đã thay đổi sau khi xếp hàng")
            if req["mode"] == "analyze":
                allowed = None
                if req.get("published"):
                    path = inside(req["path"], [s.raw])
                    if req.get("document"):
                        items = published(inside(path.parent, [s.raw]))
                        item = items[req["document"]]
                        if self.phase2 and item.get("completion_sha256") != req.get("completion"):
                            raise ValueError("Biên nhận OCR đã đổi sau khi xếp hàng")
                        allowed = {req["document"]: item}
                    else:
                        allowed = published(path)
                res = self.app.analyze(
                    [req["path"]],
                    run,
                    req.get("version"),
                    allowed=allowed,
                    progress=lambda msg: progress(msg, "dti"),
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
                    lambda msg: progress(msg, "ocr"),
                    stop,
                    req.get("metadata"),
                    dti_progress=lambda msg: progress(msg, "dti"),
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

    def retry(self, id, source=None):
        with connection(self.app.s) as db:
            job = one(db, "select * from jobs where id=?", id)
        if self.phase2:
            from .outcomes import retry_request

            if job["state"] in ("QUEUED", "RUNNING"):
                raise ValueError("Tác vụ chưa kết thúc")
            return self.submit(retry_request(self.app.s, job, source))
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
