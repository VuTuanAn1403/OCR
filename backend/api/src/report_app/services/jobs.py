import gzip
import hashlib
import re
from pathlib import Path

from dti_engine.contracts import CODE_HASH, CONFIG_HASH, RUBRIC
from dti_engine.retrieval import assess

from ..adapters import published
from ..core import (
    Cancelled,
    dump,
    inside,
    now,
    safe,
    sha,
    uid,
)
from ..persistence import (
    connection,
)
from ..persistence.publication import report_document
from . import publication as run_publication


class Analysis:
    def analyze(self, paths, run, version=None, allowed=None, progress=lambda x: None, metadata=None):
        from . import atomic

        safe(run)
        w = self.lookup_weight(version)
        paths = [inside(path, self.s.sources) for path in paths]
        inputs = [r for path in paths for r in self.bridge.discover(path)]
        if (metadata or {}).get("*") and len(inputs) > 1:
            raise ValueError("Thông tin một doanh nghiệp chỉ dùng với nguồn có đúng một báo cáo")
        planned = [item["id"] for item in inputs]
        missing = set(allowed or {}) - set(planned)
        planned.extend(sorted(missing))
        if not inputs:
            planned.append(run)
        created = now()
        identity = dict(run=run, weights=w["version"], config=CONFIG_HASH, code=CODE_HASH, rubric=RUBRIC)
        with connection(self.s, True) as db:
            db.execute("insert into runs(id,created,weights) values(?,?,?)", (run, created, dump(w)))
            run_publication.reserve(self.s, identity, created, planned)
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
            except Cancelled:
                stopped = True
                errors.extend(dict(source=row["id"], error="Đã hủy") for row in inputs[n - 1 :])
                break
            except Exception as exc:
                errors.append(dict(source=r["id"], error=str(exc)))
        if allowed is not None:
            for source, item in allowed.items():
                if source in missing:
                    errors.append(dict(source=source, error=item.get("error") or "Thiếu đầu ra OCR"))
        if not inputs:
            errors.append(dict(source=run, error="Không tìm thấy dữ liệu"))
        result = dict(run=run, ids=ids, errors=errors)
        if stopped:
            result["cancelled"] = True
        run_publication.finish(self.s, run, atomic, result)
        if stopped:
            raise Cancelled()
        return result

    def import_one(self, r, run, weights, meta):
        from . import atomic, extract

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
        if getattr(self.s, "phase2", False):
            from ..drafts import region_warnings

            p["region_warnings"] = region_warnings(v)
        path = self.find_pdf(p)
        if path:
            self.register([path])
            p["original"] = self.s.stored_path(path)
        for key in ("source", "extraction"):
            if p.get(key):
                p[key] = self.s.stored_path(p[key])
        archive = gzip.compress(dump(rows).encode(), compresslevel=3)
        p["evidence_sha256"] = hashlib.sha256(archive).hexdigest()
        body = report_document(rid, company, year, p)
        record = (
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
        )
        with run_publication.staged_files(self.s, run, rid, archive, body) as (evidence, document):
            atomic(evidence, archive)
            # Do not commit a report until its JSON is in place. No OCR or scoring under the lock.
            with connection(self.s, True) as db:
                db.execute("insert into reports values(?,?,?,?,?,?,?,?,?,?,?)", record)
                atomic(document, body)
        return rid
