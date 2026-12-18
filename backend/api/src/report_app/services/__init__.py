"""Shared application operations for CLI and HTTP."""

import gzip
import json
import re
import threading
from functools import lru_cache
from pathlib import Path

from dti_engine.contracts import CODE_HASH, CONFIG_HASH, IND, RUBRIC, fold, norm
from dti_engine.retrieval import assess
from dti_engine.source import extract
from dti_engine.weighting import make, totals

from ..adapters import Bridge, published
from ..core import (
    Cancelled,
    Settings,
    atomic,
    digest,
    dump,
    inside,
    now,
    read,
    safe,
    sha,
    uid,
    validate_region,
)
from ..persistence import Conflict, connection, decisions, init, many, one, report, reviews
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


@lru_cache(maxsize=4)
def corpus(file):
    with gzip.open(file, "rt", encoding="utf-8") as f:
        return {r["id"]: r for r in json.load(f)}


class App:
    def __init__(self, settings=None):
        self.s = settings or Settings()
        init(self.s)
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
        self.bridge.close()
        self.images.close()

    def register_roots(self, roots):
        # Only a local CLI invocation can extend the list of permitted roots.
        roots = [p.resolve(strict=True) for p in roots]
        if any(not p.is_dir() and p.suffix.lower() != ".pdf" for p in roots):
            raise ValueError("Chọn thư mục hoặc PDF")
        with connection(self.s, True) as db:
            db.executemany(
                "insert or ignore into pdf_roots values(?)", [(self.s.stored_path(p),) for p in roots]
            )
        self.s.pdf_roots.extend(p for p in roots if p not in self.s.pdf_roots)

    def register(self, paths):
        items = []
        for file in paths:
            p = inside(file, self.s.pdf_roots)
            if not p.is_file() or p.suffix.lower() != ".pdf":
                continue
            stat = p.stat()
            items.append((self.s.stored_path(p), sha(p), stat.st_size, stat.st_mtime_ns))
        with connection(self.s, True) as db:
            db.executemany("insert or replace into pdfs values(?,?,?,?)", items)
        return len(items)

    def find_pdf(self, p):
        h = p["sha"]
        with connection(self.s) as db:
            candidates = [v["path"] for v in many(db, "select path from pdfs where sha=?", h)]
        # A receipt can retain a historical PDF location. Only read registered roots.
        original = self.s.data_path(p["original"])
        paths = [self.s.data_path(item) for item in candidates]
        paths.extend(root / original.name for root in self.s.pdf_roots)
        if any(original.is_relative_to(root) for root in self.s.pdf_roots):
            paths.append(original)
        for path in dict.fromkeys(paths):
            try:
                file = inside(path, self.s.pdf_roots)
                st = file.stat()
                key = (str(file), st.st_size, st.st_mtime_ns, st.st_ctime_ns)
                if key not in self.pdf_cache:
                    self.pdf_cache[key] = sha(file)
                if self.pdf_cache[key] == h:
                    return file
            except (ValueError, OSError):
                continue
        return None

    def lookup_weight(self, version=None):
        if version is None:
            with connection(self.s) as db:
                latest = db.execute("select version from weights order by rowid desc limit 1").fetchone()
                version = latest["version"] if latest else "provisional"
        if version == "provisional":
            return make()
        if str(version).endswith(".json"):
            obj = read(inside(version, [self.s.weights]))
            version = obj["version"]
        else:
            obj = None
        with connection(self.s) as db:
            item = one(db, "select * from weights where version=?", version)
        w = json.loads(item["body"])
        if digest(w) != item["checksum"] or (obj and w != obj) or w["rubric"] != RUBRIC:
            raise ValueError("Trọng số đã thay đổi hoặc khác phiên bản thang")
        return w

    def analyze(self, paths, run, version=None, allowed=None, progress=lambda x: None, metadata=None):
        safe(run)
        w = self.lookup_weight(version)
        paths = [inside(path, self.s.sources) for path in paths]
        inputs = [r for path in paths for r in self.bridge.discover(path)]
        if (metadata or {}).get("*") and len(inputs) > 1:
            raise ValueError("Thông tin một doanh nghiệp chỉ dùng với nguồn có đúng một báo cáo")
        with connection(self.s, True) as db:
            db.execute("insert into runs(id,created,weights) values(?,?,?)", (run, now(), dump(w)))
        ids = []
        errors = []
        publications = {}
        stopped = False
        for n, r in enumerate(inputs, 1):
            try:
                progress(f"{n}/{len(inputs)} · {r['id']}")
            except Cancelled:
                stopped = True
                errors.extend(dict(source=row["id"], error="Đã hủy") for row in inputs[n - 1 :])
                break
            try:
                # CLI imports can mix historical sources with several new batches.
                # A completed document alone is insufficient for a new V8 run.
                publication = allowed
                if publication is None and r.get("source_dir"):
                    source = Path(r["source_dir"]).resolve()
                    if source.is_relative_to(self.s.raw):
                        folder = inside(source.parent, [self.s.raw])
                        if folder not in publications:
                            publications[folder] = published(folder)
                        publication = publications[folder]
                if publication is not None:
                    item = publication.get(r["id"], {})
                    if item.get("outcome") != "SUCCEEDED":
                        raise ValueError(item.get("error", "OCR chưa công bố thành công"))
                    if item.get("completion_sha256") != sha(Path(r["source_dir"]) / "COMPLETED.json"):
                        raise ValueError("Biên nhận thay đổi sau công bố")
                meta = (metadata or {}).get(
                    r["id"], (metadata or {}).get("*", {}) if len(inputs) == 1 else {}
                )
                ids.append(self.import_one(r, run, w, meta))
            except Exception as exc:
                errors.append(dict(source=r["id"], error=str(exc)))
        if allowed is not None:
            discovered = {item["id"] for item in inputs}
            for source, item in allowed.items():
                if source not in discovered:
                    errors.append(dict(source=source, error=item.get("error") or "Thiếu đầu ra OCR"))
        if not inputs:
            errors.append(dict(source=run, error="Không tìm thấy dữ liệu"))
        result = dict(run=run, ids=ids, errors=errors)
        if stopped:
            result["cancelled"] = True
        with connection(self.s, True) as db:
            db.execute("update runs set errors=? where id=?", (dump(errors), run))
        atomic(
            self.s.runs / run / "manifest.json",
            dict(result, weights=w["version"], config=CONFIG_HASH, code=CODE_HASH, rubric=RUBRIC),
        )
        atomic(self.s.logs / "dti" / f"{run}.json", dict(result, finished=now()))
        with connection(self.s, True) as db:
            db.execute("insert into closed_runs values(?)", (run,))
        if stopped:
            raise Cancelled()
        return result

    def import_one(self, r, run, weights, meta):
        info, doc, ex, v = self.bridge.verify(r, self.s.sources)
        name = Path(r["name"]).stem.strip()
        catalog = self.s.catalog.get(name.casefold())
        match = re.search(r"^([A-Za-z0-9][A-Za-z0-9.-]{0,14})[_ -].*?((?:19|20)\d{2})\s*$", name)
        company = meta.get("company") or (catalog and catalog["company_code"]) or (match and match[1])
        year = meta.get("year") or (catalog and catalog["report_year"]) or (match and match[2])
        if (
            not company
            or not year
            or not re.fullmatch(r"[A-Za-z0-9.-]{1,15}", company)
            or not 1900 <= int(year) <= 2099
        ):
            raise ValueError("Thiếu mã và năm. Hãy khai báo hoặc dùng tên MA_Baocaothuongnien_2024.pdf")
        company = company.upper()
        year = int(year)
        if catalog and (
            company != catalog["company_code"].strip().upper() or year != int(catalog["report_year"])
        ):
            raise ValueError("Mã hoặc năm khác danh mục, cần đối chiếu")
        industry = meta.get("industry", "UNKNOWN")
        if industry != "UNKNOWN" and not meta.get("industry_source"):
            raise ValueError("Thiếu nguồn phân ngành")
        rows, geometry, warnings = extract(doc, ex, v, info["pages"])
        scores = assess(rows, year, info, industry)
        if len({row["page"] for row in rows}) / info["pages"] < 0.5:
            for entry in scores.values():
                entry.update(score=None, reason="Dưới 50% trang có nội dung đọc được, cần duyệt")
        rid = uid()
        p = dict(
            info,
            geometry=geometry,
            warnings=warnings,
            scores=scores,
            rubric=RUBRIC,
            config_hash=CONFIG_HASH,
            code_hash=CODE_HASH,
            company_name=meta.get("company_name"),
            industry_source=meta.get("industry_source"),
            metadata_source="catalog" if catalog else ("manual" if meta else "filename"),
            n_rows=len(rows),
            warning_count=len(v.get("warnings", [])),
        )
        path = self.find_pdf(p)
        if path:
            self.register([path])
            p["original"] = self.s.stored_path(path)
        for key in ("source", "extraction"):
            if p.get(key):
                p[key] = self.s.stored_path(p[key])
        atomic(self.s.evidence / (rid + ".json.gz"), gzip.compress(dump(rows).encode(), compresslevel=3))
        with connection(self.s, True) as db:
            db.execute(
                "insert into reports values(?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rid,
                    run,
                    r["id"],
                    company,
                    year,
                    industry,
                    p["sha"],
                    p["receipt"],
                    dump(p),
                    dump(weights),
                    now(),
                ),
            )
        atomic(
            self.s.runs / run / (rid + ".json"),
            dict(id=rid, company=company, year=year, sha=p["sha"], receipt=p["receipt"], scores=scores),
        )
        return rid

    def list(self):
        with connection(self.s) as db:
            return [
                summary(report(db, a["id"]), decisions(db, a["id"]))
                for a in many(db, "select id from reports order by created desc")
            ]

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
            raise Conflict("Người chấm độc lập cần dùng gói riêng")
        db.execute("insert or ignore into exposure values(?,?)", (row["sha"], who))

    def inspection_record(self, rid, rater):
        with connection(self.s, True) as db:
            row = report(db, rid)
            self.viewed(db, row, rater)
        return row

    def detail(self, rid, rater=None):
        with connection(self.s, bool(rater)) as db:
            row = report(db, rid)
            if rater:
                self.viewed(db, row, rater)
            history = reviews(db, rid)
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
                    old = list(
                        previous_events(
                            vals.values(),
                            report(db, prev["id"]),
                            row,
                            self.rows(prev["id"]),
                            self.rows(rid),
                        )
                    )
                    break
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
            weights=row["weights"],
            scores=scores,
            history=history,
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

    def review(self, rid, data):
        with connection(self.s, True) as db:
            row = report(db, rid)
            return self.save(db, row, data)

    def review_batch(self, rid, items):
        if not items or len({item["code"] for item in items}) != len(items):
            raise ValueError("Mỗi chỉ báo chỉ được chọn một lần")
        if len({item["reviewer"] for item in items}) != 1:
            raise ValueError("Mỗi lần lưu cần cùng một người duyệt")
        with connection(self.s, True) as db:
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
