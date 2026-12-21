"""Immutable reports and expert decisions bound to source IDs."""

import json
import re
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from dti_engine.contracts import IND, PILLARS
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from ..core import atomic, dump, now, safe, sha, uid
from ..persistence import Conflict, connection, many, one, report
from ..persistence.publication import StaleVersion
from ..services import summary
from ..services.relocation import provenance
from .integrity import (
    FILES,
    checked,
    destination,
    fingerprint,
    occupied,
    orphan_created,
    read_evidence,
    snapshot,
    verify,
)


def cell(value):
    if isinstance(value, str):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
        return ("'" if text.lstrip().startswith(("=", "+", "-", "@")) else "") + text[:32760]
    return value


def export(app, run, expected_revision=None):
    safe(run)
    s = app.s
    with ExitStack() as cleanup:
        # Render and inspect the workbook without holding SQLite's writer lock.
        with connection(s) as db:
            source = snapshot(db, run)
            rev = source.run["revision"]
            if expected_revision is not None and rev != expected_revision:
                raise StaleVersion("Đã có quyết định mới. Hãy tải lại trước khi xuất.")
            directory = destination(s, source, rev)
            old = many(db, "select * from exports where run=? and revision=?", run, rev)
            if old:
                verify(db, s, source, old[0], directory)
                return old[0]
            if occupied(directory):
                candidate = directory
                created = orphan_created(s, directory)
            else:
                candidate = Path(
                    cleanup.enter_context(TemporaryDirectory(dir=s.exports, prefix=".writing-"))
                )
                created = now()
                _render(s, source, candidate, created)
            record = dict(id=uid(), run=run, revision=rev, created=created)
            hashes = fingerprint(s, candidate)
            verify(db, s, source, record, candidate)

        with connection(s, True) as db:
            if source != snapshot(db, run):
                raise StaleVersion("Dữ liệu đã thay đổi trong khi xuất")
            if db.execute("select 1 from exports where run=? and revision=?", (run, rev)).fetchone():
                raise Conflict("Phiên bản đã được xuất đồng thời. Hãy tải lại.")
            if fingerprint(s, candidate) != hashes:
                raise Conflict("Tệp đã thay đổi trong khi xuất")
            if candidate != directory:
                directory = destination(s, source, rev)
                directory.parent.mkdir(exist_ok=True)
                if occupied(directory):
                    raise Conflict("Đã có bản xuất này. Không ghi đè.")
                candidate.rename(directory)
            db.execute(
                "insert into exports(id,run,revision,created) values(:id,:run,:revision,:created)",
                record,
            )
        return record


def _render(settings, source, temp, created):
    with checked():
        wb, meta, summary_data, events = build_workbook(settings.data, source, created)
    wb.save(temp / "dti_report.xlsx")
    atomic(temp / "dti_summary.json", summary_data)
    atomic(temp / "review_decisions.jsonl", "".join(dump(x) + "\n" for x in events).encode())
    atomic(
        temp / "export_manifest.json",
        dict(
            meta,
            hashes={f.name: sha(f) for f in temp.iterdir()},
            rows={tab.title: tab.max_row - 1 for tab in wb},
        ),
    )


def build_workbook(root, source, created):
    entry = source.run
    run, rev = entry["id"], entry["revision"]
    weights = json.loads(entry["weights"])
    rows = [
        dict(source.reports[rid], payload=json.loads(source.reports[rid]["payload"]), weights=weights)
        for rid in source.history
    ]
    state = weights["state"]
    label = {"PROVISIONAL": "Điểm tạm", "FROZEN_PILOT": "Thử nghiệm", "FROZEN_RESEARCH": "Nghiên cứu"}[
        state
    ]
    wb = Workbook()
    wb.properties.title = f"DTI · {run} · phiên bản {rev}"
    wb.properties.subject = f"Trọng số {weights['version']} · toàn lượt"
    wb.remove(wb.active)
    sheets = {}

    def sheet(name, *columns):
        table = wb.create_sheet(name)
        table.append(["Phân loại", "Phiên bản trọng số", *columns])
        sheets[name] = table

    def add(name, *values):
        sheets[name].append([cell(val) for val in [label, weights["version"], *values]])

    sheet(
        "DTI_Summary",
        "Mã",
        "Năm",
        "Lượt",
        "Điểm máy",
        "Điểm duyệt",
        "Số đã chấm",
        "PDF SHA256",
        "Mã tài liệu",
        "Chất lượng OCR",
        "Trạng thái",
    )
    sheet(
        "Indicators_18",
        "Mã",
        "Năm",
        "Chỉ báo",
        "Tên",
        "Máy",
        "Duyệt",
        "Lý do máy",
        "Lý do duyệt",
        "Đóng góp duyệt",
        "Nguồn",
    )
    sheet("Pillars_6", "Mã", "Năm", "Trụ", "Tên", "Máy", "Duyệt")
    sheet(
        "Evidence",
        "Mã",
        "Năm",
        "Chỉ báo",
        "Loại",
        "Trang",
        "ID đoạn",
        "Khung",
        "Nội dung gốc",
        "Nguồn OCR",
        "Cần duyệt",
    )
    sheet("Weights", "Chỉ báo", "AHP", "Entropy / đều", "Trọng số", "Nguồn AHP", "Phương pháp")
    sheet(
        "Review_History",
        "Mã",
        "Năm",
        "Chỉ báo",
        "Phiên bản",
        "Người duyệt",
        "Thời điểm",
        "Điểm cũ",
        "Điểm mới",
        "Lý do",
        "Mã sự kiện",
    )
    for k in IND:
        add(
            "Weights",
            k,
            weights["a"][k],
            weights["e"][k],
            weights["w"][k],
            weights["source"],
            weights["method"],
        )
    meta = dict(
        run_id=run,
        db_revision=rev,
        weights_version=weights["version"],
        weights_state=state,
        label=label,
        rubric_version=weights["rubric"],
        config_sha256=rows[0]["payload"]["config_hash"],
        code_hash=rows[0]["payload"]["code_hash"],
        created=created,
    )
    summaries = []
    events = []
    for r in rows:
        rid = r["id"]
        p = r["payload"]
        evidence = read_evidence(root, rid, p)
        final = {}
        prefix = (r["company"], r["year"])
        for raw in source.history[rid]:
            event = dict(raw, evidence=json.loads(raw["evidence"]))
            k = event["code"]
            add(
                "Review_History",
                *prefix,
                k,
                event["row_version"],
                event["reviewer"],
                event["reviewed_at"],
                final.get(k, {}).get("score"),
                event["score"],
                event["reason"],
                event["event"],
            )
            final[k] = event
            events.append(
                dict(
                    event,
                    pdf_sha256=p["sha"],
                    ocr_receipt_sha256=p["receipt"],
                    company_code=r["company"],
                    report_year=r["year"],
                    rubric_version=p["rubric"],
                    saw_machine_hints=True,
                    run_id=run,
                    source_id=r["source_id"],
                    machine_score=p["scores"][k]["score"],
                    provenance=provenance(p),
                    locators=[evidence[i] for i in event["evidence"]],
                )
            )
        s = summary(r, final)
        summaries.append(
            dict(
                s,
                sha=r["sha"],
                receipt=r["receipt"],
                scores=p["scores"],
                decisions=final,
                provenance=provenance(p),
            )
        )
        add(
            "DTI_Summary",
            *prefix,
            run,
            s["machine"]["total"],
            s["reviewed"]["total"],
            s["reviewed"]["valid"],
            r["sha"],
            rid,
            p["ocr_status"],
            state,
        )
        for k, spec in IND.items():
            result = p["scores"][k]
            dec = final.get(k, {})
            add(
                "Indicators_18",
                *prefix,
                k,
                spec["name"],
                result["score"],
                dec.get("score"),
                result["reason"],
                dec.get("reason"),
                s["reviewed"]["contributions"].get(k),
                ", ".join(dec.get("evidence", [])),
            )
            for mode, ids in [
                ("Máy", [e["id"] for e in result["evidence"]]),
                ("Chuyên gia", dec.get("evidence", [])),
            ]:
                for i in ids:
                    q = evidence[i]
                    add(
                        "Evidence",
                        *prefix,
                        k,
                        mode,
                        q["page"],
                        i,
                        dump(q["bbox"]),
                        q["raw"],
                        dump(q["sources"]),
                        q["review"],
                    )
            if dec.get("transcription"):
                manual = json.loads(dec["transcription"])
                add(
                    "Evidence",
                    *prefix,
                    k,
                    "Chép tay",
                    manual["page"],
                    None,
                    dump({"normalized": manual["region"]}) if manual.get("region") else None,
                    manual["text"],
                    p["sha"],
                    False,
                )
        for k, title in PILLARS.items():
            add("Pillars_6", *prefix, k, title, s["machine"]["pillars"][k], s["reviewed"]["pillars"][k])
    for tab in wb:
        tab.freeze_panes = "C2"
        tab.auto_filter.ref = tab.dimensions
        for col in tab.columns:
            letter = get_column_letter(col[0].column)
            tab.column_dimensions[letter].width = min(
                56, max(13, max(len(str(c.value or "")) for c in col) + 3)
            )
            col[0].fill = PatternFill("solid", fgColor="144F51")
            col[0].font = Font(name="Calibri", bold=True, color="FFFFFF")
        tab.row_dimensions[1].height = 26
    data = dict(meta, documents=summaries, errors=json.loads(entry["errors"]), weights=weights)
    return wb, meta, data, events


def _registered_folder(db, s, record):
    source = snapshot(db, record["run"])
    folder = destination(s, source, record["revision"])
    verify(db, s, source, record, folder)
    return folder


def list_exports(s):
    with connection(s) as db:
        return published_exports(db, s)


def published_exports(db, s):
    records = many(
        db,
        "select e.*,e.revision<>r.revision as stale from exports e join runs r on r.id=e.run order by e.created desc",
    )
    valid = []
    for record in records:
        try:
            _registered_folder(db, s, record)
        except Conflict:
            continue
        valid.append(record)
    return valid


def file_for(s, id, name):
    if name not in FILES:
        raise KeyError("Tên tệp không hợp lệ")
    with connection(s) as db:
        e = one(db, "select * from exports where id=?", id)
        return _registered_folder(db, s, e) / name


def import_reviews(app, rid, events):
    count = 0
    skipped = 0
    with connection(app.s, True) as db:
        r = report(db, rid)
        for e in events:
            if (e["pdf_sha256"], e["company_code"], e["report_year"]) != (
                r["sha"],
                r["company"],
                r["year"],
            ):
                continue
            if (
                e["mode"] != "assisted"
                or e["ocr_receipt_sha256"] != r["receipt"]
                or e["rubric_version"] != r["payload"]["rubric"]
                or e.get("provenance") != provenance(r["payload"])
                or e.get("machine_score") != r["payload"]["scores"][e["code"]]["score"]
            ):
                raise Conflict("Nguồn, phương thức hoặc thang chấm đã thay đổi. Cần duyệt lại.")
            if e.get("saw_machine_hints") is not True or not e.get("event"):
                raise Conflict("Thiếu định danh hoặc lịch sử xem đề xuất")
            if (
                any(i not in app.rows(rid) for i in e["evidence"])
                or [app.rows(rid)[i] for i in e["evidence"]] != e["locators"]
            ):
                raise Conflict("Dẫn chứng đã thay đổi")
            # An exported import still refers to the original event. A changed
            # decision with the same origin is a conflict, never a successful replay.
            origin = e.get("origin") or e["event"]
            if not isinstance(origin, str) or not origin.strip():
                raise Conflict("Thiếu định danh sự kiện gốc")
            previous = db.execute(
                """SELECT * FROM reviews WHERE report=?
                   AND (origin IN (?,?) OR event IN (?,?))""",
                (rid, origin, e["event"], origin, e["event"]),
            ).fetchall()
            if previous:
                saved = previous[0]
                if (
                    len(previous) != 1
                    or (saved["origin"] or saved["event"]) != origin
                    or any(
                        dump(saved[key]) != dump(e.get(key))
                        for key in (
                            "code",
                            "score",
                            "reason",
                            "reviewer",
                            "row_version",
                            "transcription",
                        )
                    )
                    or json.loads(saved["evidence"]) != e["evidence"]
                ):
                    raise Conflict("Mã sự kiện đã có nhưng nội dung quyết định khác")
                skipped += 1
                continue
            proof = None
            if e.get("score") == 0:
                from ..drafts import proof_for

                proof = proof_for(r, app.s, e["code"])
                if proof and (not getattr(app.s, "phase2", False) or e.get("coverage_proof") != proof):
                    raise Conflict("Thiếu bằng chứng kiểm vùng đúng nguồn. Cần duyệt lại.")
            data = dict(
                e,
                row_version=e["row_version"] - 1,
                coverage_checked=bool(proof),
                transcription=json.loads(e["transcription"]) if e["transcription"] else None,
            )
            event = app.save(db, r, data, origin)
            if getattr(app.s, "phase2", False):
                from ..drafts import invalidate

                invalidate(db, rid, {e["code"]})
                if proof:
                    db.execute("INSERT INTO review_checks VALUES(?,?)", (event["event"], dump(proof)))
            count += 1
    return dict(imported=count, skipped=skipped)
