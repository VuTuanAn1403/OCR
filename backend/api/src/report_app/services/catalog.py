"""Fixed-size views over verified publications in isolated CPU stores."""

import json
import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from threading import RLock

from dti_engine.contracts import IND

from .. import access
from ..persistence import Conflict, StoreConnection, _lease, _transaction, decode_report, many
from ..persistence.publication import verify_run
from .reports import summary

PAGE_SIZE = 10
# Two bound lookups per indicator, including explicit NULL decisions.
LATEST = """
SELECT v.report,v.code,v.score
FROM json_each(?) AS docs CROSS JOIN json_each(?) AS codes
CROSS JOIN reviews v
WHERE v.revision = (
    SELECT revision FROM reviews
    WHERE report=docs.value AND code=codes.value ORDER BY row_version DESC LIMIT 1
)
"""


@dataclass(frozen=True)
class Publication:
    ids: tuple
    positions: dict
    hashes: frozenset
    verified: tuple
    manifest_ids: tuple


def watch_publications():
    if os.name == "nt":
        from ..persistence.ntfs_watch import Watch

        return Watch()
    return None


class Catalog:
    """Bind each page and its access checks to one verified read transaction."""

    def __init__(self):
        self.lock = RLock()
        self.monitor = None
        self.version = None
        self.watch = None
        self.index = {}

    def close(self):
        with self.lock:
            self._retire()
            if self.monitor is not None:
                self.monitor.close()
                self.monitor = None
            self.index.clear()

    def _retire(self):
        if self.watch is not None:
            self.watch.close()
            self.watch = None

    @contextmanager
    def transaction(self, settings, bulk):
        # Only catalog exposure inserts use this connection. Other commits
        # change data_version, including edits to reports by a different writer.
        with self.lock, _lease(settings):
            path = settings.db
            info = path.stat()
            identity = (info.st_dev, info.st_ino)
            if self.monitor is None or self.identity != identity:
                self.close()
                self.monitor = sqlite3.connect(
                    path.as_uri() + "?mode=rw",
                    uri=True,
                    check_same_thread=False,
                    factory=StoreConnection,
                    timeout=15,
                )
                self.identity = identity
            with _transaction(settings, bulk, True, reuse=self.monitor) as db:
                yield db

    def refresh(self, db):
        # SELECT pins the snapshot. Both the data version and file guards
        # must still match before reusing the publication check.
        closed = many(
            db,
            "SELECT id,created,errors,revision,weights FROM runs JOIN closed_runs USING(id) ORDER BY created DESC,id DESC",
        )
        version = db.execute("PRAGMA data_version").fetchone()[0]
        cached = self.index if self.version == version else {}
        if cached and len(closed) == len(cached) and self.watch and self.watch.intact():
            for row in closed:
                row.pop("weights")
                db.publications[row["id"]] = cached[row["id"]].manifest_ids
            return closed, cached

        self._retire()
        watch = watch_publications()
        try:
            runs, index = self._verified(db, closed, cached, watch)
            if watch and watch.active and watch.files:
                if not watch.intact():
                    raise Conflict("Tệp thay đổi khi kiểm tra công bố. Hãy thử lại.")
                if len(closed) == len(index):
                    self.watch, watch = watch, None
            self.index, self.version = index, version
            return runs, index
        finally:
            if watch:
                watch.close()

    def _verified(self, db, closed, cached, watch):
        runs = []
        index = {}
        for run in closed:
            name = run["id"]
            previous = cached.get(name)
            capture = []
            try:
                db.publications[name] = verify_run(
                    db,
                    name,
                    capture=capture,
                    watch=watch,
                    verified=previous.verified if previous else None,
                )
            except Conflict:
                continue
            weights = run.pop("weights")
            if previous and not capture:
                index[name] = previous
                runs.append(run)
                continue
            rows = many(db, "SELECT id,sha FROM reports WHERE run=? ORDER BY company,year DESC,id", name)
            ids = tuple(r["id"] for r in rows)
            refs = json.loads(weights).get("refs", [])
            index[name] = Publication(
                ids,
                {rid: i for i, rid in enumerate(ids)},
                frozenset(r["sha"] for r in rows).union(ref["sha"] for ref in refs),
                capture[0],
                db.publications[name],
            )
            runs.append(run)
        return runs, index

    def page(self, db, viewer, bulk, run, focus, cursor):
        who = access.identity(viewer)
        runs, index = self.refresh(db)
        blocked = access._blocked(db, who)
        hidden = {r["id"] for r in runs if not index[r["id"]].hashes.isdisjoint(blocked)}
        for r in runs:
            if r["id"] in hidden:
                r.pop("revision")
        if focus and cursor:
            raise ValueError("Chỉ chọn hồ sơ hoặc trang")
        target = focus or cursor
        if target:
            run = next(
                (
                    r["id"]
                    for r in runs
                    if target in index[r["id"]].positions and (not run or run == r["id"])
                ),
                None,
            )
            if not run:
                raise KeyError("Không tìm thấy hồ sơ trong lượt đã đóng")
        if not runs and not run:
            return [], [], hidden, dict(total=0, number=0)
        run = run or runs[0]["id"]
        if not any(r["id"] == run for r in runs):
            raise KeyError("Không tìm thấy lượt đã đóng")
        pub = index[run]
        start = (pub.positions[target] // PAGE_SIZE) * PAGE_SIZE if target else 0
        ids = pub.ids[start : start + PAGE_SIZE]
        nav = dict(
            run=run,
            total=len(pub.ids),
            number=start // PAGE_SIZE + 1,
            previous=pub.ids[start - PAGE_SIZE] if start else None,
            next=pub.ids[start + PAGE_SIZE] if start + PAGE_SIZE < len(pub.ids) else None,
        )
        records = {
            r["id"]: r
            for r in many(
                db, "SELECT * FROM reports WHERE id IN (SELECT value FROM json_each(?))", json.dumps(ids)
            )
        }
        if set(records) != set(ids):
            raise Conflict("Hồ sơ đã đổi từ lúc kiểm tra kho. Hãy mở lại kho thử.")
        viewed = {
            r[0]
            for r in db.execute(
                "SELECT sha FROM exposure WHERE rater=? AND sha IN (SELECT value FROM json_each(?))",
                (who, json.dumps([r["sha"] for r in records.values()])),
            )
        }
        allowed = [
            rid
            for rid in ids
            if records[rid]["sha"] not in blocked and (bulk or records[rid]["sha"] in viewed)
        ]
        final = {rid: {} for rid in allowed}
        if allowed:
            for event in db.execute(LATEST, (json.dumps(allowed), json.dumps(list(IND)))):
                final[event["report"]][event["code"]] = event
        docs = []
        for rid in ids:
            row = records[rid]
            if rid in final:
                docs.append(summary(decode_report(row), final[rid]))
            else:
                docs.append(dict(access.neutral(row), source_id=row["source_id"], restricted=True))
        if bulk:
            access.record_exposures(db, {records[rid]["sha"] for rid in allowed}, who)
        return runs, docs, hidden, nav
