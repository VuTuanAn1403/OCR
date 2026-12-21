"""Offline schema 001 backup and restore. Publish only verified, self-contained trees."""

import os
import shutil
import sqlite3
import sys
import zlib
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from .blind import form_html
from .blind.archive import check_package
from .core import BASE, Settings, digest, dump, safe, sha
from .persistence import StoreConnection
from .persistence.owner import StoreOwner
from .persistence.publication import verify_run
from .reconciliation.files import canonical, checked_path, offline_root, parse_json, read_json
from .reconciliation.records import check_records, verify_evidence
from .reconciliation.trial import is_supported

_DB = "database/dti.sqlite"
_LOCKS = {".dti-owner.lock", _DB + ".owner.lock"}


@contextmanager
def _errors():
    try:
        yield
    except (
        OSError,
        sqlite3.Error,
        zlib.error,
        TypeError,
        LookupError,
        AttributeError,
        RuntimeError,
        ArithmeticError,
        EOFError,
    ) as exc:
        raise ValueError("UNSAFE_OR_UNREADABLE") from exc


def _directory(path):
    path = Path(path).absolute()
    if ".." in path.parts or path == Path(path.anchor) or path.is_relative_to(BASE / "data"):
        raise ValueError("UNSAFE_ROOT")
    checked_path(Path(path.anchor), path)
    return offline_root(path)


def _guard_parent(parent):
    """Do not stage or publish below another store, even when it is stopped."""
    for ancestor in (parent, *parent.parents):
        for marker in (".dti-owner.lock", _DB, _DB + ".owner.lock"):
            try:
                checked_path(ancestor, ancestor / marker)
            except FileNotFoundError:
                continue
            raise ValueError("UNSAFE_DESTINATION")
        if (ancestor / "manifest.json").is_file() and (ancestor / "store").is_dir():
            raise ValueError("UNSAFE_DESTINATION")


def _destination(source, path):
    path = Path(path).absolute()
    parent = _directory(path.parent)
    if not path.name or path.name in (".", "..") or path.name.rstrip(". ") != path.name:
        raise ValueError("UNSAFE_DESTINATION")
    destination = parent / path.name
    if (
        destination.is_relative_to(source)
        or source.is_relative_to(destination)
        or destination.is_relative_to(BASE / "data")
        or os.path.lexists(destination)
    ):
        raise ValueError("UNSAFE_DESTINATION")
    _guard_parent(parent)
    return destination


def _tree(root, *, source=False):
    """Build paths by walking the real tree. Never use a manifest as a copy list."""
    directories, files = [], {}

    def visit(folder):
        for path in sorted(folder.iterdir()):
            checked_path(folder, path)
            name = path.relative_to(root).as_posix()
            if path.name.casefold() == ".env":
                raise ValueError("PRIVATE_CONFIG")
            if name in _LOCKS:
                if source and path.is_file():
                    continue
                raise ValueError("SNAPSHOT_LOCK")
            if name in (_DB + "-wal", _DB + "-shm", _DB + "-journal"):
                raise ValueError("STORE_BUSY")
            if name.startswith("logs/dti/.pending/"):
                raise ValueError("PENDING_PUBLICATION")
            if path.is_dir():
                directories.append(name)
                visit(path)
            elif path.is_file():
                files[name] = sha(path)
            else:
                raise ValueError("SPECIAL_FILE")

    visit(root)
    if _DB not in files:
        raise ValueError("MISSING_DATABASE")
    return dict(directories=sorted(directories), files=files)


def _registered_files(db, root, tree):
    files = tree["files"]
    for path, checksum in db.execute("SELECT path,sha FROM pdfs"):
        if path not in files or files[path] != checksum:
            raise ValueError("PDF_MISSING_OR_CHANGED")
    for (path,) in db.execute("SELECT path FROM pdf_roots"):
        if path not in files and path not in tree["directories"]:
            raise ValueError("EXTERNAL_PDF_ROOT")
    for version, body, checksum in db.execute("SELECT version,body,checksum FROM weights"):
        expected = parse_json(body)
        name = f"dti/weights/{safe(version)}/weights.json"
        if (
            name not in files
            or expected["version"] != version
            or digest(expected) != checksum
            or canonical(read_json(root / name)) != canonical(expected)
        ):
            raise ValueError("WEIGHTS")
    for ballot, checksum in db.execute("SELECT ballot,checksum FROM ballots"):
        if digest(parse_json(ballot)) != checksum:
            raise ValueError("BALLOT")
    for row in db.execute(
        "SELECT b.id, b.rater, b.report, r.sha, r.payload FROM blind b LEFT JOIN reports r ON r.id=b.report"
    ):
        # Schema 001 permits a NULL foreign key. Never drop an unlinked assignment.
        if not row["report"] or not row["sha"] or not row["payload"]:
            raise ValueError("BLIND_ASSIGNMENT")
        name = f"dti/blind_packages/{safe(row['id'])}/package.zip"
        if name not in files:
            raise ValueError("BLIND_PACKAGE")
        payload = parse_json(row["payload"])
        evidence = checked_path(root, root / "dti/evidence" / (safe(row["report"]) + ".json.gz"))
        rows = verify_evidence(evidence.read_bytes(), payload)
        html = form_html(row["id"], row["rater"], row["sha"], payload, rows)
        check_package(root / name, html.encode("utf-8"), payload["pages"])


def _run_state(db, root, tree):
    closed = {row[0] for row in db.execute("SELECT id FROM closed_runs")}
    pending, runs = [], set()
    external = 0
    for run in db.execute("SELECT * FROM runs ORDER BY id"):
        key = safe(run["id"])
        runs.add(key)
        verify_run(db, key)
        reports = {r["id"]: r for r in db.execute("SELECT * FROM reports WHERE run=?", (key,))}
        issues = check_records(db, root, run, reports, closed=key in closed)
        if issues:
            raise ValueError("RUN_INCONSISTENT")
        if key not in closed:
            pending.append(key)
        for row in reports.values():
            payload = parse_json(row["payload"])
            for field in ("original", "source", "extraction"):
                ref = payload.get(field)
                if not ref:
                    continue
                if Path(ref).anchor or ".." in Path(ref).parts:
                    # Preserve historical path strings without following them.
                    external += 1
                elif field == "original":
                    if tree["files"].get(ref) != row["sha"]:
                        raise ValueError("REPORT_PDF")
                elif ref not in tree["directories"]:
                    raise ValueError("OCR_REFERENCE")
    for folder in ("dti/runs", "exports"):
        parent = root / folder
        if parent.exists():
            for child in parent.iterdir():
                if child.name not in runs and not (
                    folder == "dti/runs" and child.name == ".unpublished"
                ):
                    raise ValueError("UNREGISTERED_RUN")
    return pending, external


def _inventory(root, *, source=False):
    tree = _tree(root, source=source)
    uri = (root / _DB).as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, factory=StoreConnection)) as db:
        db.settings = Settings(isolated=True, prepare=False, DATA_ROOT=root)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA temp_store=MEMORY")
        if (
            not is_supported(db, allow_phase2=True)
            or [r[0] for r in db.execute("PRAGMA integrity_check")] != ["ok"]
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("DATABASE_INTEGRITY")
        if db.execute("SELECT 1 FROM jobs WHERE state IN ('RUNNING','QUEUED')").fetchone():
            raise ValueError("ACTIVE_JOB")
        counts = {
            table: db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for (table,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        }
        _registered_files(db, root, tree)
        pending, external = _run_state(db, root, tree)
    return dict(
        format="dti-backup-1", **tree, counts=counts, pending_runs=pending, external_references=external
    )


def _unchanged(root, manifest, *, source=False):
    if _tree(root, source=source) != {k: manifest[k] for k in ("files", "directories")}:
        raise ValueError("STORE_CHANGED")


def _snapshot(snapshot):
    if {p.name for p in snapshot.iterdir()} != {"manifest.json", "store"}:
        raise ValueError("SNAPSHOT_LAYOUT")
    manifest = checked_path(snapshot, snapshot / "manifest.json")
    store = checked_path(snapshot, snapshot / "store")
    expected = read_json(manifest)
    actual = _inventory(store)
    if canonical(actual) != canonical(expected):
        raise ValueError("SNAPSHOT_MISMATCH")
    _unchanged(store, actual)
    return actual


def _copy(root, target, manifest):
    target.mkdir()
    for name in manifest["directories"]:
        (target / name).mkdir()
    for name in manifest["files"]:
        path = checked_path(root, root / name)
        shutil.copy2(path, target / name, follow_symlinks=False)


def _publish(stage, destination):
    # POSIX rename can replace an empty directory made by a competing
    # publisher. Require a no-replace primitive on supported platforms.
    _guard_parent(destination.parent)
    if os.name == "nt":
        stage.rename(destination)
    elif sys.platform.startswith("linux"):
        import ctypes

        libc = ctypes.CDLL(None, use_errno=True)
        if libc.renameat2(-100, os.fsencode(stage), -100, os.fsencode(destination), 1):
            raise OSError(ctypes.get_errno(), "renameat2")
    else:
        raise ValueError("NO_EXCLUSIVE_RENAME")


def _result(manifest):
    return dict(
        status="ok",
        files=len(manifest["files"]),
        counts=manifest["counts"],
        pending_runs=manifest["pending_runs"],
        external_references=manifest["external_references"],
    )


def _check_contract(manifest, phase2):
    if ("review_requests" in manifest["counts"]) != phase2:
        raise ValueError("CLIENT_UPGRADE_REQUIRED")


def backup(root: Path, destination: Path, *, phase2=False) -> dict:
    """Acquire both owner locks before inspecting a stopped local store."""
    with _errors():
        root = _directory(root)
        destination = _destination(root, destination)
        if not checked_path(root, root / _DB).is_file():
            raise ValueError("MISSING_DATABASE")
        settings = Settings(isolated=True, prepare=False, DATA_ROOT=root)
        with closing(StoreOwner(settings)):
            manifest = _inventory(root, source=True)
            _check_contract(manifest, phase2)
            with TemporaryDirectory(dir=destination.parent, prefix=".dti-backup-") as temp:
                stage = Path(temp) / "snapshot"
                stage.mkdir()
                _copy(root, stage / "store", manifest)
                (stage / "manifest.json").write_text(dump(manifest), encoding="utf-8")
                _snapshot(stage)
                _unchanged(root, manifest, source=True)
                _publish(stage, destination)
            return _result(manifest)


def verify(snapshot: Path, *, phase2=False) -> dict:
    """Validate all bytes and semantic relationships without opening the original."""
    with _errors():
        manifest = _snapshot(_directory(snapshot))
        _check_contract(manifest, phase2)
        return _result(manifest)


def restore(snapshot: Path, destination: Path, *, phase2=False) -> dict:
    """Validate a second time on the new volume, then publish to a fresh path."""
    with _errors():
        snapshot = _directory(snapshot)
        destination = _destination(snapshot, destination)
        manifest = _snapshot(snapshot)
        _check_contract(manifest, phase2)
        with TemporaryDirectory(dir=destination.parent, prefix=".dti-restore-") as temp:
            stage = Path(temp) / "store"
            _copy(snapshot / "store", stage, manifest)
            if canonical(_inventory(stage)) != canonical(manifest):
                raise ValueError("RESTORE_MISMATCH")
            _unchanged(snapshot / "store", manifest)
            if canonical(read_json(checked_path(snapshot, snapshot / "manifest.json"))) != canonical(
                manifest
            ):
                raise ValueError("SNAPSHOT_CHANGED")
            _publish(stage, destination)
        return _result(manifest)
