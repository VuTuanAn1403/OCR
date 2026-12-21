"""Compatibility facade shared by the CLI and HTTP routers."""

import threading

from dti_engine.contracts import IND, norm
from dti_engine.source import extract as extract

from ..adapters import Bridge
from ..core import Settings, dump, now, uid, validate_region
from ..core import atomic as atomic
from ..persistence import Conflict, connection, decisions, init, many, owned_settings, report
from ..persistence.publication import VerifiedContent
from . import publication as run_publication
from .documents import Documents
from .jobs import Analysis
from .reports import Reports
from .reports import corpus as corpus
from .reports import summary as summary
from .weight_lookup import WeightLookup


class App(Documents, WeightLookup, Analysis, Reports):
    def __init__(self, settings=None):
        self.s = owned_settings(settings or Settings())
        self._closed = False
        try:
            self._start()
        except BaseException:
            self.close()
            raise

    def _start(self):
        self.s.verified_content = VerifiedContent()
        init(self.s)
        run_publication.recover(self.s)
        with connection(self.s) as db:
            self.s.pdf_roots.extend(
                self.s.data_path(row["path"])
                for row in many(db, "select path from pdf_roots")
                if self.s.data_path(row["path"]) not in self.s.pdf_roots
            )
        self.bridge = Bridge(self.s)
        self.images = Bridge(self.s)
        self.pdf_cache = {}
        self.lock = threading.RLock()

    def close(self):
        if self._closed:
            return
        self._closed = True
        try:
            if hasattr(self, "bridge"):
                self.bridge.close()
        finally:
            try:
                if hasattr(self, "images"):
                    self.images.close()
            finally:
                try:
                    if hasattr(self, "page_catalog"):
                        self.page_catalog.close()
                finally:
                    self.s.owner.close()

    def review(self, rid, data):
        with connection(self.s, True, deferred=True) as db:
            row = report(db, rid)
            return self.save(db, row, data)

    def review_batch(self, rid, items):
        if not items or len({item["code"] for item in items}) != len(items):
            raise ValueError("Mỗi chỉ báo chỉ được chọn một lần")
        if len({item["reviewer"] for item in items}) != 1:
            raise ValueError("Mỗi lần lưu cần cùng một người duyệt")
        with connection(self.s, True, deferred=True) as db:
            row = report(db, rid)
            events = [dict(code=d["code"], **self.save(db, row, d)) for d in items]
        return {"saved": len(events), "events": events}

    def save(self, db, row, d, origin=None):
        rid = row["id"]
        code = d["code"]
        score = d["score"]
        p = row["payload"]
        if (
            not d["reviewer"].strip()
            or not d["reason"].strip()
            or code not in IND
            or (score is not None and (type(score) is not int or not 0 <= score <= 3))
        ):
            raise ValueError("Cần người duyệt, chỉ báo, điểm hợp lệ và lý do")
        if db.execute(
            "select 1 from blind where report in (select id from reports where sha=?) and rater=?",
            (row["sha"], norm(d["reviewer"])),
        ).fetchone():
            raise Conflict("Mã người chấm đã được phân công chấm độc lập")
        if d["row_version"] != decisions(db, rid).get(code, {}).get("row_version", 0):
            raise Conflict("Chỉ báo đã được sửa. Hãy tải lại trước khi lưu")
        refs = d.get("evidence", [])
        manual = d.get("transcription")
        if manual:
            validate_region(manual.get("region"))
        if manual and (
            not manual["text"].strip() or not 1 <= manual["page"] <= p["pages"] or not self.find_pdf(p)
        ):
            raise ValueError("Bản chép tay cần PDF đúng hash, trang và nội dung")
        if score and not (refs or manual):
            raise ValueError("Điểm dương cần ít nhất một dẫn chứng")
        if score == 0 and p["warnings"] and not d.get("coverage_checked"):
            raise ValueError("Cần kiểm tra cảnh báo độ phủ trước khi xác nhận 0")
        for ref in refs:
            if ref not in self.rows(rid):
                raise ValueError("Dẫn chứng không thuộc tài liệu")
        event = uid()
        db.execute(
            "insert into reviews(event,report,code,score,reviewer,reason,evidence,transcription,reviewed_at,mode,row_version,origin) values(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                event,
                rid,
                code,
                score,
                d["reviewer"].strip(),
                d["reason"],
                dump(refs),
                dump(manual) if manual else None,
                now(),
                "assisted",
                d["row_version"] + 1,
                origin,
            ),
        )
        db.execute("insert or ignore into exposure values(?,?)", (row["sha"], norm(d["reviewer"])))
        db.execute("update runs set revision=revision+1 where id=?", (row["run"],))
        return {"event": event, "row_version": d["row_version"] + 1}
