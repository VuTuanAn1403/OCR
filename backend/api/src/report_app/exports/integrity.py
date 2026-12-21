"""Validate a single export against the published run and its review history."""

import zlib
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from itertools import zip_longest
from math import isclose

from openpyxl import load_workbook

from ..core import safe, sha
from ..persistence import Conflict, many, one, published_ids
from ..reconciliation.files import checked_path, parse_json, read_json

MANIFEST = "export_manifest.json"
FILES = {MANIFEST, "dti_report.xlsx", "dti_summary.json", "review_decisions.jsonl"}


@contextmanager
def checked():
    """Map malformed inputs and missing artifacts to a single public failure."""
    try:
        yield
    except Conflict:
        raise
    except (
        OSError,
        EOFError,
        zlib.error,
        ValueError,
        TypeError,
        LookupError,
        AttributeError,
        ArithmeticError,
        RecursionError,
    ) as exc:
        raise Conflict("Bản xuất không khớp dữ liệu đã công bố") from exc


@dataclass
class Snapshot:
    run: dict
    reports: dict
    history: dict


def snapshot(db, run):
    """Keep the original rows so finalization also detects edits at the same revision."""
    with checked():
        ids = published_ids(db, safe(run))
        entry = one(db, "select * from runs where id=?", run)
        reports = {r["id"]: r for r in many(db, "select * from reports where run=?", run)}
        if not ids or len(ids) != len(reports) or set(ids) != reports.keys():
            raise Conflict("Danh sách hồ sơ không khớp")
        history = {rid: [] for rid in ids}
        for event in db.execute(
            """select v.* from reviews v join reports r on r.id=v.report
               where r.run=? order by v.revision""",
            (run,),
        ):
            history[event["report"]].append(dict(event))
        from ..drafts import attach_checks

        attach_checks(db, history)
        if type(entry["revision"]) is not int or entry["revision"] != sum(map(len, history.values())):
            raise Conflict("Phiên bản không khớp số lượt duyệt")
        return Snapshot(entry, reports, history)


def occupied(path):
    """A broken link is also an occupied destination."""
    with checked():
        try:
            path.lstat()
        except FileNotFoundError:
            return False
        return True


def destination(s, source, revision):
    with checked():
        if type(revision) is not int or not 0 <= revision <= source.run["revision"]:
            raise Conflict("Phiên bản xuất không hợp lệ")
        parent = s.exports / source.run["id"]
        checked_path(s.exports.parent, s.exports)
        if occupied(parent) and not checked_path(s.exports, parent).is_dir():
            raise Conflict("Đường dẫn xuất không hợp lệ")
        return parent / str(revision)


def fingerprint(s, folder):
    with checked():
        checked_path(s.exports.parent, folder)
        if {entry.name for entry in folder.iterdir()} != FILES:
            raise Conflict("Thư mục xuất thiếu tệp hoặc chứa tệp lạ")
        return {name: sha(checked_path(folder, folder / name)) for name in FILES}


def read_evidence(root, rid, payload):
    from ..reconciliation.records import _evidence

    with checked():
        return _evidence(root, rid, payload)


def orphan_created(s, folder):
    # A crash after rename leaves no SQLite timestamp. Both JSON files must agree.
    with checked():
        return read_json(checked_path(s.exports.parent, folder / MANIFEST))["created"]


def verify(db, s, source, record, folder):
    # The offline checker imports the Excel cell formatter from this package.
    from ..reconciliation.exports import _check_revision
    from ..reconciliation.records import _review

    with checked():
        datetime.fromisoformat(record["created"])
        locators = {}
        for rid, events in source.history.items():
            if not events:
                continue
            payload = parse_json(source.reports[rid]["payload"])
            rows = read_evidence(s.data, rid, payload)
            versions = Counter()
            for event in events:
                versions[event["code"]] += 1
                locators[event["revision"]] = _review(
                    event, rows, versions[event["code"]], payload["pages"]
                )
        issue = _check_revision(db, source.run, record, source.reports, folder, locators, s.data)
        if issue:
            raise Conflict("Bản xuất không khớp dữ liệu đã công bố")


def _same_value(actual, expected):
    if expected is None or expected == "":
        return actual is None or actual == ""
    if type(expected) in (int, float):
        # Excel serializes doubles as decimal text. Booleans are distinct from 0 and 1.
        return type(actual) in (int, float) and isclose(actual, expected, rel_tol=1e-14)
    return type(actual) is type(expected) and actual == expected


def verify_cells(path, expected):
    """Compare headers and all six sheets, including cells beyond cached dimensions."""
    with (
        checked(),
        closing(load_workbook(BytesIO(path.read_bytes()), read_only=True, keep_links=False)) as actual,
    ):
        if set(actual.sheetnames) != set(expected.sheetnames):
            raise Conflict("Danh sách trang tính không khớp")
        for sheet in actual:
            sheet.reset_dimensions()
            for row, reference in zip(sheet.values, expected[sheet.title].values, strict=True):
                # Empty cells at the end of a row may be omitted in the file.
                if not all(_same_value(a, b) for a, b in zip_longest(row, reference)):
                    raise Conflict("Giá trị ô trong bản xuất không khớp dữ liệu đã công bố")
