"""Prepare a detached schema 001 candidate. No live-store or in-place mode."""

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from .backup import (
    _DB,
    _copy,
    _destination,
    _directory,
    _errors,
    _inventory,
    _publish,
    _snapshot,
    _unchanged,
)
from .core import Settings, safe
from .persistence.owner import StoreOwner
from .reconciliation.files import canonical, checked_path, parse_json
from .reconciliation.trial import _state, is_supported


def _approved(snapshot, fingerprint):
    data = checked_path(snapshot, snapshot / "manifest.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != fingerprint:
        raise ValueError("MANIFEST_CHANGED")
    approved = parse_json(data.decode("utf-8-sig"))
    inventory = _snapshot(snapshot)
    if canonical(approved) != canonical(inventory):
        raise ValueError("SNAPSHOT_CHANGED")
    return inventory


def _apply(root, inventory, ids):
    settings = Settings(isolated=True, prepare=False, DATA_ROOT=root)
    pending = set(inventory["pending_runs"])
    expected = pending.intersection(ids)
    with closing(StoreOwner(settings)):
        _unchanged(root, inventory, source=True)
        uri = checked_path(root, root / _DB).as_uri() + "?mode=rw"
        with closing(sqlite3.connect(uri, uri=True, timeout=0)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            with db:
                db.execute("BEGIN IMMEDIATE")
                if not is_supported(db):
                    raise ValueError("SCHEMA")
                markers, history = _state(db)
                if not ids <= (pending | markers):
                    raise ValueError("RUN_UNKNOWN")
                if not markers.isdisjoint(pending):
                    raise ValueError("MARKERS_CHANGED")
                db.executemany(
                    "INSERT INTO closed_runs(id) VALUES (?)", [(key,) for key in sorted(expected)]
                )
                if _state(db) != (markers | expected, history):
                    raise ValueError("HISTORY_CHANGED")

        # Reopen after commit. Never publish a WAL-dependent database.
        actual = _inventory(root, source=True)
        with closing(sqlite3.connect(uri.replace("?mode=rw", "?mode=ro&immutable=1"), uri=True)) as db:
            if _state(db) != (markers | expected, history):
                raise ValueError("COMMIT_MISMATCH")
        wanted = dict(
            inventory,
            counts=dict(inventory["counts"], closed_runs=len(markers) + len(expected)),
            files={**inventory["files"], _DB: actual["files"][_DB]},
            pending_runs=sorted(pending - expected),
        )
        if actual != wanted:
            raise ValueError("CANDIDATE_MISMATCH")
        return actual, len(expected)


def prepare(snapshot: Path, destination: Path, manifest_sha256: str, run_ids: list[str]) -> dict:
    """Copy only an independently pinned backup. Never switch the application root."""
    with _errors():
        if not isinstance(run_ids, list) or not run_ids:
            raise ValueError("RUN_REQUIRED")
        ids = {safe(key) for key in run_ids}
        if len(ids) != len(run_ids):
            raise ValueError("DUPLICATE_RUN")
        snapshot = _directory(snapshot)
        destination = _destination(snapshot, destination)
        inventory = _approved(snapshot, manifest_sha256)
        # Inventory already checks every assigned ZIP. Reject the reverse mismatch too.
        packages = [name for name in inventory["files"] if name.startswith("dti/blind_packages/")]
        if len(packages) != inventory["counts"]["blind"]:
            raise ValueError("UNREGISTERED_BLIND_FILE")
        with TemporaryDirectory(dir=destination.parent, prefix=".dti-closures-") as scratch:
            stage = Path(scratch) / "candidate"
            _copy(snapshot / "store", stage, inventory)
            _unchanged(stage, inventory)
            candidate, inserted = _apply(stage, inventory, ids)
            if _approved(snapshot, manifest_sha256) != inventory:
                raise ValueError("SNAPSHOT_CHANGED")
            _unchanged(stage, candidate, source=True)
            _publish(stage, destination)
        return dict(
            status="ok",
            run_ids=sorted(ids),
            inserted=inserted,
            pending_runs=candidate["pending_runs"],
            external_references=candidate["external_references"],
            manifest_sha256=manifest_sha256,
            database_sha256=candidate["files"][_DB],
        )
