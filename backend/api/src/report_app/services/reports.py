import gzip
import json
from functools import lru_cache

from dti_engine.contracts import fold, norm
from dti_engine.weighting import totals

from ..access import public_weights, record_exposures
from ..core import (
    safe,
)
from ..persistence import (
    Conflict,
    catalog_rows,
    connection,
    decisions,
    many,
    report,
    reviews,
)
from ..persistence.publication import AccessDenied, StoreBusy, visible_runs
from .relocation import previous_events, provenance


def summary(row, final):
    p = row["payload"]
    w = row["weights"]
    machine = totals({k: v["score"] for k, v in p["scores"].items()}, w)
    reviewed = totals({k: e["score"] for k, e in final.items()}, w)
    return {
        k: row[k] for k in ("id", "company", "year", "industry", "run", "source_id", "created")
    } | dict(
        machine=machine,
        reviewed=reviewed,
        count=len(final),
        version=w["version"],
        state=w["state"],
        pages=p["pages"],
        hits=sum(k["count"] for k in p["keywords"]),
        ocr_status=p["ocr_status"],
        warnings=len(p["warnings"]),
        positive=sum((v["score"] or 0) > 0 for v in p["scores"].values()),
        rubric=p["rubric"],
        company_name=p.get("company_name"),
        industry_source=p.get("industry_source"),
    )


def corpus(file):
    return _decode_corpus(file.read_bytes())


@lru_cache(maxsize=4)
def _decode_corpus(archive):
    return {r["id"]: r for r in json.loads(gzip.decompress(archive))}


class Reports:
    def list(self):
        with connection(self.s) as db:
            return self.catalog(db)[1]

    @staticmethod
    def catalog(db):
        runs = list(visible_runs(db))
        visible = {row["id"] for row in runs}
        documents = [summary(row, final) for row, final in catalog_rows(db, visible)]
        return runs, documents

    def rows(self, rid):
        return corpus(self.s.evidence / (safe(rid) + ".json.gz"))

    @staticmethod
    def viewed(db, row, rater):
        who = norm(rater)
        if not who:
            raise ValueError("Cần mã người xem")
        if db.execute(
            "select 1 from blind where report in (select id from reports where sha=?) and rater=?",
            (row["sha"], who),
        ).fetchone():
            raise AccessDenied("Người chấm độc lập cần dùng gói riêng")
        record_exposures(db, {row["sha"]}, who)

    def inspection_record(self, rid, rater):
        with connection(self.s, True, deferred=True) as db:
            row = report(db, rid)
            self.viewed(db, row, rater)
        return row

    def detail(self, rid, rater=None):
        try:
            return self._detail(rid, rater)
        except StoreBusy:
            # A competing viewer may have committed an exposure during our deferred read.
            # Start a fresh snapshot and recheck permissions once after rollback.
            return self._detail(rid, rater)

    def _detail(self, rid, rater):
        # In WAL mode a stale snapshot cannot upgrade to a writer. Keep the
        # blind check and exposure together, after the expensive reads.
        with connection(self.s, bool(rater), deferred=True) as db:
            row = report(db, rid)
            revision = db.execute("SELECT revision FROM runs WHERE id=?", (row["run"],)).fetchone()[0]
            history = reviews(db, rid)
            if getattr(self.s, "phase2", False):
                from ..drafts import attach_checks

                attach_checks(db, {rid: history})
            final = {v["code"]: v for v in history}
            previous = many(
                db,
                "select id,run,receipt from reports where sha=? and company=? and year=? and id<>? and created<? order by created desc",
                row["sha"],
                row["company"],
                row["year"],
                rid,
                row["created"],
            )
            old = []
            for prev in previous:
                vals = decisions(db, prev["id"])
                if vals:
                    try:
                        older = report(db, prev["id"])
                    except Conflict:
                        continue
                    old = list(
                        previous_events(
                            vals.values(),
                            older,
                            row,
                            self.rows(prev["id"]),
                            self.rows(rid),
                        )
                    )
                    break
            if rater:
                self.viewed(db, row, rater)
        p = row["payload"]
        entries = self.rows(rid)
        scores = p["scores"]
        for spec in scores.values():
            for ev in spec["evidence"]:
                ev["row"] = entries[ev["id"]]
                ev["excerpt"] = "\n".join(entries[c]["raw"] for c in ev["context"])
        return dict(
            summary(row, final),
            sha=row["sha"],
            weights=public_weights(row["weights"]),
            scores=scores,
            history=history,
            run_revision=revision,
            expert_sources={
                code: [dict(entries[key], id=key) for key in event["evidence"]]
                for code, event in final.items()
            },
            decisions=final,
            keywords=p["keywords"],
            approved=p["approved"],
            coverage=p["warnings"],
            has_pdf=bool(self.find_pdf(p)),
            previous=old,
            metadata_source=p["metadata_source"],
            n_rows=p["n_rows"],
            warning_count=p["warning_count"],
            receipt=p["receipt"],
            provenance=provenance(p),
        )

    def page(self, rid, page):
        with connection(self.s) as db:
            p = report(db, rid)["payload"]
        if not 1 <= page <= p["pages"]:
            raise ValueError("Số trang không hợp lệ")
        return dict(
            geometry=p["geometry"][page - 1],
            rows=[r for r in self.rows(rid).values() if r["page"] == page],
        )

    def image(self, rid, page, eid=None, crop="context"):
        with connection(self.s) as db:
            p = report(db, rid)["payload"]
        box = None
        if eid:
            ref = self.rows(rid)[eid]
            box = ref["bbox"]
            page = ref["page"]
            if not box:
                raise ValueError("Thiếu tọa độ")
        if not 1 <= page <= p["pages"]:
            raise ValueError("Số trang không hợp lệ")
        return self.images.render(
            p, self.find_pdf(p), p["geometry"][page - 1], box, crop, 200 if eid else 135
        )

    def search(self, rid, q):
        with connection(self.s) as db:
            report(db, rid)
        query = fold(norm(q))
        if not query:
            return []
        matches = []
        for r in self.rows(rid).values():
            if query in fold(norm(r["raw"])):
                matches.append(r)
                if len(matches) == 80:
                    break
        return matches
