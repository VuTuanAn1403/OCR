"""Reconcile immutable schema 001 exports against their original run revision."""

import sqlite3
import struct
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from ..core import safe, sha
from ..exports import build_workbook
from ..exports.integrity import Snapshot, verify_cells
from ..services import summary
from ..services.relocation import provenance
from .files import canonical, checked_path, parse_json, read_json

_FILES = {"dti_report.xlsx", "dti_summary.json", "review_decisions.jsonl"}
_LABELS = {"PROVISIONAL": "Điểm tạm", "FROZEN_PILOT": "Thử nghiệm", "FROZEN_RESEARCH": "Nghiên cứu"}


# Historical scoring builds in the sealed 001 inventory. Their initial summaries
# predate the two optional company fields. Never relax the current output format.
_LEGACY_BUILDS = frozenset(
    {
        "8c3fcc7eb5b1dd94b96f51a671723b7811d0d9334c5a163f0289710a5a23aebb",
        "43b33d43f7e5ba2f689b84dad72d4386826016f685a71294beb7c9911ef4200e",
    }
)


def _legacy_layout(documents, revision, code_hash):
    return (
        revision == 0
        and code_hash in _LEGACY_BUILDS
        and all({"company_name", "industry_source", "provenance"}.isdisjoint(doc) for doc in documents)
    )


def _summary_matches(doc, expected, payload, legacy, code_hash):
    if legacy:
        if (
            payload["code_hash"] != code_hash
            or expected["company_name"] is not None
            or expected["industry_source"] is not None
        ):
            return False
        doc = dict(doc, company_name=None, industry_source=None)
    return _matches(doc, expected, payload)


def _matches(actual, expected, payload):
    # Early exports did not include provenance. If present it must match exactly.
    if "provenance" in actual:
        expected["provenance"] = provenance(payload)
    return canonical(actual) == canonical(expected)


def _history(db, run_id, revision, reports):
    # Review revisions are global. A run's revision counts only its own events.
    rows = db.execute(
        """SELECT v.* FROM reviews v JOIN reports r ON r.id=v.report
           WHERE r.run=? ORDER BY v.revision LIMIT ?""",
        (run_id, revision),
    )
    history = {rid: [] for rid in reports}
    for row in rows:
        history[row["report"]].append(dict(row))
    from ..drafts import attach_checks

    attach_checks(db, history)
    return history


def _event_matches(record, event, row, payload, locators):
    expected = dict(
        event,
        locators=locators[event["revision"]],
        pdf_sha256=row["sha"],
        ocr_receipt_sha256=row["receipt"],
        company_code=row["company"],
        report_year=row["year"],
        rubric_version=payload["rubric"],
        saw_machine_hints=True,
        run_id=row["run"],
        source_id=row["source_id"],
        machine_score=payload["scores"][event["code"]]["score"],
    )
    return _matches(record, expected, payload)


def _check_snapshot(db, run, export, reports, manifest, folder, locators, root):
    data = read_json(folder / "dti_summary.json")
    documents = data.pop("documents")
    if not reports or len(documents) != len(reports) or {d["id"] for d in documents} != reports.keys():
        return "EXPORT_IDS"
    rev = export["revision"]
    weights = parse_json(run["weights"])
    payload = parse_json(reports[documents[0]["id"]]["payload"])
    meta = dict(
        run_id=run["id"],
        db_revision=rev,
        weights_version=weights["version"],
        weights_state=weights["state"],
        label=_LABELS[weights["state"]],
        rubric_version=weights["rubric"],
        config_sha256=payload["config_hash"],
        code_hash=payload["code_hash"],
        created=export["created"],
    )
    if canonical(data) != canonical(dict(meta, weights=weights, errors=parse_json(run["errors"]))):
        return "EXPORT_METADATA"

    legacy = _legacy_layout(documents, rev, meta["code_hash"])
    history = _history(db, run["id"], rev, reports)
    if sum(map(len, history.values())) != rev:
        return "EXPORT_REVISION"
    counts = dict(
        DTI_Summary=len(reports),
        Indicators_18=18 * len(reports),
        Pillars_6=6 * len(reports),
        Weights=18,
        Review_History=rev,
        Evidence=0,
    )
    with (folder / "review_decisions.jsonl").open("rb") as lines:
        for doc in documents:
            rid = doc["id"]
            row = reports[rid]
            p = parse_json(row["payload"])
            final = {}
            for raw in history[rid]:
                event = dict(raw, evidence=parse_json(raw["evidence"]))
                final[event["code"]] = event
                if not _event_matches(parse_json(next(lines, b"{}")), event, row, p, locators):
                    return "EXPORT_HISTORY"
            expected = dict(
                summary(dict(row) | {"payload": p, "weights": weights}, final),
                sha=row["sha"],
                receipt=row["receipt"],
                scores=p["scores"],
                decisions=final,
            )
            if not _summary_matches(doc, expected, p, legacy, meta["code_hash"]):
                return "EXPORT_SUMMARY"
            counts["Evidence"] += sum(len(s["evidence"]) for s in p["scores"].values())
            counts["Evidence"] += sum(
                len(e["evidence"]) + bool(e["transcription"]) for e in final.values()
            )
        if next(lines, None) is not None:
            return "EXPORT_HISTORY"
    if canonical(manifest) != canonical(dict(meta, rows=counts)):
        return "EXPORT_METADATA"
    # Keep the verified summary order but reconstruct every value at this exact revision.
    ordered = {doc["id"]: history[doc["id"]] for doc in documents}
    snapshot = Snapshot(dict(run, revision=rev), reports, ordered)
    try:
        expected_book = build_workbook(root, snapshot, export["created"])[0]
        verify_cells(folder / "dti_report.xlsx", expected_book)
    except Exception:
        # Workbook XML parsers can raise format-specific errors. Reject unreadable input.
        return "EXPORT_XLSX"
    return None


def _check_revision(db, run, export, reports, folder, locators, root):
    try:
        checked_path(folder.parent, folder)
        expected = _FILES | {"export_manifest.json"}
        if {child.name for child in folder.iterdir()} - expected:
            return "EXPORT_ORPHAN"
        for name in sorted(expected):
            checked_path(folder, folder / name)
    except ValueError:
        return "EXPORT_PATH"
    manifest = read_json(folder / "export_manifest.json")
    if manifest.pop("hashes") != {name: sha(folder / name) for name in _FILES}:
        return "EXPORT_HASH"
    try:
        with ZipFile(folder / "dti_report.xlsx") as book:
            required = {"[Content_Types].xml", "xl/workbook.xml"}
            required.update(f"xl/worksheets/sheet{i}.xml" for i in range(1, 7))
            names = set(book.namelist())
            if not required <= names or len(names) != len(book.infolist()):
                return "EXPORT_XLSX"
            if any(item.compress_type not in (ZIP_STORED, ZIP_DEFLATED) for item in book.infolist()):
                return "EXPORT_XLSX"
            if book.testzip() is not None:
                return "EXPORT_XLSX"
    except (BadZipFile, EOFError, RuntimeError, zlib.error, struct.error):
        return "EXPORT_XLSX"
    return _check_snapshot(db, run, export, reports, manifest, folder, locators, root)


def check_exports(
    db: sqlite3.Connection, root: Path, run: sqlite3.Row, reports: dict[str, sqlite3.Row], locators: dict
) -> list[str]:
    """Return only issue codes. Never follow a path supplied by an export manifest."""
    try:
        run_id = safe(run["id"])
    except (ValueError, TypeError):
        return ["EXPORT_PATH"]
    if type(run["revision"]) is not int or run["revision"] < 0:
        return ["EXPORT_REVISION"]
    exports = db.execute("SELECT * FROM exports WHERE run=?", (run_id,)).fetchall()
    parent = root / "exports" / run_id
    try:
        checked_path(root, parent)
        names = {child.name for child in parent.iterdir()}
    except FileNotFoundError:
        return ["EXPORT_MISSING"] if exports else []
    except (ValueError, OSError):
        return ["EXPORT_PATH"]

    issues = set()
    for export in exports:
        rev = export["revision"]
        if type(rev) is not int or not 0 <= rev <= run["revision"]:
            issues.add("EXPORT_REVISION")
            continue
        names.discard(str(rev))
        try:
            issue = _check_revision(db, run, export, reports, parent / str(rev), locators, root)
            if issue:
                issues.add(issue)
        except FileNotFoundError:
            issues.add("EXPORT_MISSING")
        except OSError:
            issues.add("EXPORT_PATH")
        except (ValueError, LookupError, TypeError, AttributeError, ArithmeticError, RecursionError):
            issues.add("EXPORT_INVALID")
    if names:
        issues.add("EXPORT_ORPHAN")
    return sorted(issues)
