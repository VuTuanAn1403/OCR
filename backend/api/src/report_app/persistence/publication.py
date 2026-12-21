"""Publication boundary for schema 001. A DB row alone never authorizes a read."""

import zlib
from collections import OrderedDict
from datetime import datetime
from hashlib import sha256
from threading import Lock

from ..core import digest, safe
from ..reconciliation.files import canonical, checked_path, parse_json, publication_names, read_json


class Conflict(ValueError):
    code = "CONFLICT"


class StoreBusy(Conflict):
    code = "STORE_BUSY"


class StaleVersion(Conflict):
    code = "STALE_VERSION"


class OperationMismatch(Conflict):
    code = "OPERATION_MISMATCH"


class AccessDenied(Conflict):
    code = "ACCESS_DENIED"


class VerifiedContent:
    """Bounded per-owner cache of successful checks. Never cache visibility or file metadata."""

    def __init__(self):
        self._lock = Lock()
        self._keys = OrderedDict()

    def contains(self, key):
        with self._lock:
            if key not in self._keys:
                return False
            self._keys.move_to_end(key)
            return True

    def remember(self, key):
        with self._lock:
            self._keys[key] = None
            if len(self._keys) > 4096:
                self._keys.popitem(last=False)


def report_document(rid, company, year, payload):
    return dict(
        id=rid,
        company=company,
        year=year,
        sha=payload["sha"],
        receipt=payload["receipt"],
        scores=payload["scores"],
    )


def _verify_report(settings, folder, row, manifest, weights, binding):
    from ..reconciliation.records import validate_detail, verify_evidence

    rid = safe(row["id"])
    document_bytes = checked_path(folder, folder / f"{rid}.json").read_bytes()
    archive = checked_path(settings.evidence, settings.evidence / f"{rid}.json.gz").read_bytes()
    archive_hash = sha256(archive).hexdigest()
    key = (binding, digest(dict(row)), sha256(document_bytes).digest(), archive_hash)
    cache = getattr(settings, "verified_content", None)
    if cache is not None and cache.contains(key):
        return key[2:]
    payload = parse_json(row["payload"])
    validate_detail(row, payload, weights)
    document = parse_json(document_bytes.decode("utf-8-sig"))
    expected = report_document(rid, row["company"], row["year"], payload)
    if (
        canonical(document) != canonical(expected)
        or payload["rubric"] != manifest["rubric"]
        or payload["config_hash"] != manifest["config"]
        or payload["code_hash"] != manifest["code"]
        or canonical(parse_json(row["weights"])) != canonical(weights)
    ):
        raise Conflict("JSON không khớp với hồ sơ SQLite")
    verify_evidence(archive, payload)
    if "evidence_sha256" in payload and archive_hash != payload["evidence_sha256"]:
        raise Conflict("Dẫn chứng không khớp với hồ sơ")
    if cache is not None:
        cache.remember(key)
    return key[2:]


def verify_run(db, run, *, capture=None, verified=None, watch=None):
    """Check the same invariant before closing, reading and exporting a run."""
    try:
        s = db.settings
        entry = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
        folder = checked_path(s.runs, s.runs / safe(run))
        manifest_path = checked_path(folder, folder / "manifest.json")
        log_path = checked_path(s.logs, s.logs / "dti" / f"{run}.json")
        if watch is not None:
            watch.protect(manifest_path)
            watch.protect(log_path)
        manifest = read_json(manifest_path)
        log = read_json(log_path)
        datetime.fromisoformat(log["finished"])
        weights = parse_json(entry["weights"])
        ids = manifest["ids"]
        errors = parse_json(entry["errors"])
        if (
            not isinstance(ids, list)
            or any(not isinstance(rid, str) for rid in ids)
            or len(set(ids)) != len(ids)
            or not isinstance(errors, list)
            or manifest["run"] != run
            or log["run"] != run
            or log["ids"] != ids
            or canonical(log["errors"]) != canonical(errors)
            or canonical(manifest["errors"]) != canonical(errors)
            or manifest.get("cancelled", False) is not log.get("cancelled", False)
            or manifest["weights"] != weights["version"]
            or manifest["rubric"] != weights["rubric"]
        ):
            raise Conflict("Manifest, nhật ký và lượt phân tích không khớp")
        actual = publication_names(folder)
        if actual != {"manifest.json", *(rid + ".json" for rid in ids)}:
            raise Conflict("Tập tệp báo cáo khác manifest")
        seen = set()
        checked_path(s.data, s.evidence)
        if watch is not None:
            for rid in ids:
                watch.protect(checked_path(folder, folder / f"{safe(rid)}.json"))
                watch.protect(checked_path(s.evidence, s.evidence / f"{rid}.json.gz"))
        binding = digest([entry["weights"], manifest["rubric"], manifest["config"], manifest["code"]])
        # Only the catalog supplies a verified snapshot, for the same SQLite
        # data version. Always re-read file bytes, even on a cache hit.
        header = digest([manifest, log])
        if verified is not None:
            previous, files = verified
            if previous != header or set(files) != set(ids):
                raise Conflict("Thông tin công bố đã đổi")
            for rid, (document, archive) in files.items():
                doc = checked_path(folder, folder / f"{rid}.json")
                evidence = checked_path(s.evidence, s.evidence / f"{rid}.json.gz")
                if (
                    sha256(doc.read_bytes()).digest() != document
                    or sha256(evidence.read_bytes()).hexdigest() != archive
                ):
                    # A byte mismatch invalidates the shortcut. Apply the same
                    # full validation as a cold read before deciding visibility.
                    break
            else:
                return tuple(ids)
        files = {}
        for row in db.execute("SELECT * FROM reports WHERE run=?", (run,)):
            signatures = _verify_report(s, folder, row, manifest, weights, binding)
            if capture is not None:
                files[row["id"]] = signatures
            seen.add(row["id"])
        if seen != set(ids):
            raise Conflict("Tập hồ sơ SQLite khác manifest")
        if capture is not None:
            capture.append((header, files))
        return tuple(ids)
    except (
        OSError,
        EOFError,
        zlib.error,
        LookupError,
        TypeError,
        AttributeError,
        ValueError,
        RecursionError,
        ArithmeticError,
    ) as exc:
        raise Conflict("Không thể xác minh dữ liệu công bố của lượt") from exc


def published_ids(db, run: str) -> tuple[str, ...]:
    if run not in db.publications:
        if not db.execute("SELECT 1 FROM closed_runs WHERE id=?", (run,)).fetchone():
            raise Conflict("Lượt phân tích chưa đóng")
        db.publications[run] = verify_run(db, run)
    return db.publications[run]


def visible_runs(db):
    for row in db.execute(
        "SELECT id,created,errors FROM runs JOIN closed_runs USING(id) ORDER BY created DESC"
    ):
        try:
            published_ids(db, row["id"])
        except Conflict:
            continue
        yield dict(row)
