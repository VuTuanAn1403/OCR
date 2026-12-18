"""Immutable reports and expert decisions bound to source IDs."""

import json
import re

from dti_engine.contracts import IND, PILLARS
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from ..core import atomic, dump, inside, now, safe, sha, uid
from ..persistence import Conflict, connection, many, one, report, reviews
from ..services import summary
from ..services.relocation import provenance


def cell(value):
    if isinstance(value, str):
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
        return ("'" if text.lstrip().startswith(("=", "+", "-", "@")) else "") + text[:32760]
    return value


def export(app, run):
    safe(run)
    with connection(app.s) as db:
        entry = one(db, "select * from runs where id=?", run)
        if (
            not db.execute("select 1 from closed_runs where id=?", (run,)).fetchone()
            and not (app.s.runs / run / "manifest.json").is_file()
        ):
            raise Conflict("Lượt phân tích chưa hoàn tất")
        rev = entry["revision"]
        old = many(db, "select * from exports where run=? and revision=?", run, rev)
        if old:
            for f in ("dti_summary.json", "dti_report.xlsx", "review_decisions.jsonl"):
                file_for(app.s, old[0]["id"], f)
            return old[0]
        rows = [
            report(db, r["id"])
            for r in many(db, "select id from reports where run=? order by created", run)
        ]
        history = {r["id"]: reviews(db, r["id"]) for r in rows}
    if not rows:
        raise ValueError("Lượt này chưa có báo cáo hợp lệ")
    weights = json.loads(entry["weights"])
    state = weights["state"]
    label = {"PROVISIONAL": "Điểm tạm", "FROZEN_PILOT": "Thử nghiệm", "FROZEN_RESEARCH": "Nghiên cứu"}[
        state
    ]
    id = uid()
    created = now()
    directory = app.s.exports / run / str(rev)
    temp = directory.parent / (".writing-" + id)
    temp.mkdir(parents=True)
    wb = Workbook()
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
        evidence = app.rows(rid)
        final = {}
        prefix = (r["company"], r["year"])
        for event in history[rid]:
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
    file = temp / "dti_report.xlsx"
    wb.save(file)
    atomic(
        temp / "dti_summary.json",
        dict(meta, documents=summaries, errors=json.loads(entry["errors"]), weights=weights),
    )
    atomic(temp / "review_decisions.jsonl", "".join(dump(x) + "\n" for x in events).encode())
    check = load_workbook(file, read_only=True, data_only=True)
    try:
        if check.sheetnames != list(sheets) or any(
            sh.max_row != sheets[sh.title].max_row for sh in check
        ):
            raise ValueError("Sai số dòng xuất")
        for row, s in zip(
            check["DTI_Summary"].iter_rows(min_row=2, values_only=True), summaries, strict=True
        ):
            for idx, key in ((5, "machine"), (6, "reviewed")):
                val = s[key]["total"]
                if (val is None) != (row[idx] is None) or abs((val or 0) - (row[idx] or 0)) > 1e-7:
                    raise ValueError("Sai điểm xuất")
    finally:
        check.close()
    atomic(
        temp / "export_manifest.json",
        dict(
            meta,
            hashes={f.name: sha(f) for f in temp.iterdir()},
            rows={k: t.max_row - 1 for k, t in sheets.items()},
        ),
    )
    with connection(app.s, True) as db:
        if directory.exists():
            raise Conflict("Đã có bản xuất này. Không ghi đè.")
        temp.rename(directory)
        db.execute("insert into exports values(?,?,?,?)", (id, run, rev, created))
    return dict(id=id, run=run, revision=rev, created=created)


def list_exports(s):
    with connection(s) as db:
        return many(
            db,
            "select e.*,e.revision<>r.revision as stale from exports e join runs r on r.id=e.run order by e.created desc",
        )


def file_for(s, id, name):
    if name not in (
        "dti_report.xlsx",
        "dti_summary.json",
        "export_manifest.json",
        "review_decisions.jsonl",
    ):
        raise KeyError("Tên tệp không hợp lệ")
    with connection(s) as db:
        e = one(db, "select * from exports where id=?", id)
    folder = s.exports / e["run"] / str(e["revision"])
    path = inside(folder / name, [s.exports])
    if name != "export_manifest.json":
        manifest = json.loads(
            inside(folder / "export_manifest.json", [s.exports]).read_text(encoding="utf8")
        )
        if manifest["hashes"][name] != sha(path):
            raise Conflict("Tệp đã thay đổi sau khi xuất")
    return path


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
            if db.execute(
                "select 1 from reviews where report=? and (origin=? or event=?)",
                (rid, e["event"], e["event"]),
            ).fetchone():
                skipped += 1
                continue
            if e.get("saw_machine_hints") is not True or not e.get("event"):
                raise Conflict("Thiếu định danh hoặc lịch sử xem đề xuất")
            if (
                any(i not in app.rows(rid) for i in e["evidence"])
                or [app.rows(rid)[i] for i in e["evidence"]] != e["locators"]
            ):
                raise Conflict("Dẫn chứng đã thay đổi")
            data = dict(
                e,
                row_version=e["row_version"] - 1,
                coverage_checked=True,
                transcription=json.loads(e["transcription"]) if e["transcription"] else None,
            )
            app.save(db, r, data, e["event"])
            count += 1
    return dict(imported=count, skipped=skipped)
