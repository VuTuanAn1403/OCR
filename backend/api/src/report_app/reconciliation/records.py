"""Compare schema 001 publication records without loading PDFs or invoking OCR."""

import gzip
import re
import zlib
from collections import Counter
from datetime import datetime

from dti_engine.contracts import IND

from ..core import safe, sha, validate_region
from ..services import summary
from .exports import check_exports
from .files import canonical, checked_path, parse_json, publication_names, read_json

_INVALID = (OSError, ValueError, TypeError, AttributeError, LookupError, RecursionError, OverflowError)


def _digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def _publication(root, folder, run, reports, issues, *, closed):
    key = run["id"]
    errors = parse_json(run["errors"])
    # A backup can preserve an explicitly closed partial run. A legacy
    # candidate must still be complete before it can acquire a marker.
    if not isinstance(errors, list) or (not reports and not errors) or (not closed and errors):
        issues.add("RUN_INCOMPLETE")
    expected_errors = errors if closed else []
    weights = parse_json(run["weights"])
    try:
        names = publication_names(checked_path(root, folder))
        if names != {"manifest.json", *(rid + ".json" for rid in reports)}:
            issues.add("REPORT_FILES")
    except _INVALID:
        issues.add("REPORT_FILES")
    try:
        manifest = read_json(checked_path(root, folder / "manifest.json"))
        ids = manifest["ids"]
        if (
            manifest["run"] != key
            or not isinstance(ids, list)
            or len(ids) != len(reports)
            or set(ids) != reports.keys()
            or canonical(manifest["errors"]) != canonical(expected_errors)
            or type(manifest.get("cancelled", False)) is not bool
            or (manifest.get("cancelled", False) and not (closed and errors))
            or not _digest(manifest["config"])
            or not _digest(manifest["code"])
            or not manifest["weights"]
            or manifest["weights"] != weights["version"]
            or not manifest["rubric"]
            or manifest["rubric"] != weights["rubric"]
        ):
            issues.add("MANIFEST")
    except _INVALID:
        issues.add("MANIFEST")
        manifest = {}
    try:
        log = read_json(checked_path(root, root / "logs/dti" / f"{key}.json"))
        datetime.fromisoformat(log["finished"])
        if (
            log["run"] != key
            or log["ids"] != manifest["ids"]
            or canonical(log["errors"]) != canonical(expected_errors)
            or (not closed and log.get("cancelled", False) is not False)
            or log.get("cancelled", False) is not manifest.get("cancelled", False)
        ):
            issues.add("RUN_LOG")
    except _INVALID:
        issues.add("RUN_LOG")
    return manifest, weights


def _evidence(root, rid, payload):
    path = checked_path(root, root / "dti/evidence" / f"{rid}.json.gz")
    return verify_evidence(path.read_bytes(), payload)


def verify_evidence(archive, payload):
    rows = parse_json(gzip.decompress(archive))
    if (
        not isinstance(rows, list)
        or type(payload["n_rows"]) is not int
        or len(rows) != payload["n_rows"]
    ):
        raise ValueError("ROW_COUNT")
    evidence = {row["id"]: row for row in rows}
    if len(evidence) != len(rows) or any(not isinstance(i, str) or not i for i in evidence):
        raise ValueError("ROW_IDS")
    for row in rows:
        if (
            type(row["page"]) is not int
            or not 1 <= row["page"] <= payload["pages"]
            or not isinstance(row["raw"], str)
            or not {"bbox", "sources", "review"} <= row.keys()
        ):
            raise ValueError("ROW_CONTENT")
    for spec in payload["scores"].values():
        if not isinstance(spec["evidence"], list):
            raise ValueError("REFERENCES")
        for ref in spec["evidence"]:
            context = ref["context"]
            if (
                evidence[ref["id"]]["page"] != ref["page"]
                or not isinstance(context, list)
                or ref["id"] not in context
                or not set(context).issubset(evidence)
            ):
                raise ValueError("REFERENCE")
    return evidence


def validate_detail(row, payload, weights):
    """Fields consumed by summary and detail must exist before recording exposure."""
    if (
        type(payload["pages"]) is not int
        or payload["pages"] < 1
        or any(type(payload[k]) is not int or payload[k] < 0 for k in ("n_rows", "warning_count"))
        or any(
            not isinstance(payload[k], str) or not payload[k]
            for k in ("original", "ocr_status", "metadata_source")
        )
        or not isinstance(payload["approved"], list)
        or not isinstance(payload["keywords"], list)
        or not isinstance(payload["warnings"], dict)
        or not row["source_id"]
        or not row["company"]
        or type(row["year"]) is not int
        or not 1900 <= row["year"] <= 2099
        or any(not _digest(row[k]) or payload[k] != row[k] for k in ("sha", "receipt"))
        or payload["scores"].keys() != IND.keys()
    ):
        raise ValueError("REPORT_CONTENT")
    for spec in payload["scores"].values():
        score = spec["score"]
        if not spec["reason"] or (score is not None and (type(score) is not int or not 0 <= score <= 3)):
            raise ValueError("REPORT_CONTENT")
    summary(dict(row, payload=payload, weights=weights), {})


def _report(root, folder, row, manifest, weights, issues):
    try:
        rid = safe(row["id"])
        payload = parse_json(row["payload"])
        doc = read_json(checked_path(root, folder / f"{rid}.json"))
        expected = {k: row[k] for k in ("id", "company", "year", "sha", "receipt")}
        scores = payload["scores"]
        validate_detail(row, payload, weights)
        if (
            canonical(doc) != canonical(dict(expected, scores=scores))
            or canonical(parse_json(row["weights"])) != canonical(weights)
            or payload["config_hash"] != manifest["config"]
            or payload["code_hash"] != manifest["code"]
            or payload["rubric"] != manifest["rubric"]
        ):
            issues.add("REPORT_CONTENT")
    except (*_INVALID, ArithmeticError):
        issues.add("REPORT_CONTENT")
        return {}, 0
    try:
        evidence = _evidence(root, rid, payload)
        if (
            "evidence_sha256" in payload
            and sha(root / "dti/evidence" / f"{rid}.json.gz") != payload["evidence_sha256"]
        ):
            issues.add("EVIDENCE")
        return evidence, payload["pages"]
    except (*_INVALID, EOFError, zlib.error):
        issues.add("EVIDENCE")
        return {}, payload["pages"]


def _review(event, evidence, version, pages):
    refs = parse_json(event["evidence"])
    score = event["score"]
    datetime.fromisoformat(event["reviewed_at"])
    if (
        event["code"] not in IND
        or event["row_version"] != version
        or event["mode"] != "assisted"
        or any(not event[k].strip() for k in ("reviewer", "reason", "event"))
        or (score is not None and (type(score) is not int or not 0 <= score <= 3))
        or not isinstance(refs, list)
        or not set(refs).issubset(evidence)
        or (score and not (refs or event["transcription"]))
    ):
        raise ValueError("REVIEW")
    if event["transcription"] is not None:
        manual = parse_json(event["transcription"])
        validate_region(manual.get("region"))
        if (
            not manual["text"].strip()
            or type(manual["page"]) is not int
            or not 1 <= manual["page"] <= pages
        ):
            raise ValueError("TRANSCRIPTION")
    return [evidence[ref] for ref in refs]


def check_records(db, root, run, reports, *, closed=False):
    issues = set()
    folder = root / "dti/runs" / run["id"]
    manifest, weights = _publication(root, folder, run, reports, issues, closed=closed)
    count = 0
    locators = {}
    for rid, row in reports.items():
        evidence, pages = _report(root, folder, row, manifest, weights, issues)
        versions = Counter()
        for event in db.execute("SELECT * FROM reviews WHERE report=? ORDER BY revision", (rid,)):
            count += 1
            code = event["code"]
            versions[code] += 1
            try:
                locators[event["revision"]] = _review(event, evidence, versions[code], pages)
            except _INVALID:
                issues.add("REVIEW_HISTORY")
    if run["revision"] != count:
        issues.add("REVIEW_HISTORY")
    issues.update(check_exports(db, root, run, reports, locators))
    return sorted(issues)
