"""Validate the complete 001 delta and publish a detached, stopped M.4 store."""

import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from . import backup, closures
from .core import safe, sha
from .reconciliation.files import checked_path
from .reconciliation.trial import _state, is_supported


def _logical(root):
    path = checked_path(root, root / backup._DB)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        if not is_supported(db):
            raise ValueError("SCHEMA")
        return _state(db)


def _compare(before, after, original, candidate, ids):
    if before["external_references"] or sorted(ids) != before["pending_runs"]:
        raise ValueError("SOURCE_SCOPE")
    markers, history = _logical(original)
    if markers & ids or _logical(candidate) != (markers | ids, history):
        raise ValueError("LOGICAL_DELTA")
    expected = dict(
        before,
        pending_runs=[],
        counts=dict(before["counts"], closed_runs=len(markers) + len(ids)),
        files={**before["files"], backup._DB: after["files"][backup._DB]},
    )
    if after != expected:
        raise ValueError("CONTENT_DELTA")
    if sum(k.startswith("dti/blind_packages/") for k in after["files"]) != after["counts"]["blind"]:
        raise ValueError("UNREGISTERED_BLIND_FILE")


def stage_cutover(
    baseline: Path,
    baseline_sha256: str,
    snapshot: Path,
    manifest_sha256: str,
    destination: Path,
    run_ids: list[str],
) -> dict:
    """Require two independent pins. Never edit a live root or select it for the operator."""
    with backup._errors():
        if not isinstance(run_ids, list) or not run_ids:
            raise ValueError("RUN_REQUIRED")
        ids = {safe(key) for key in run_ids}
        if len(ids) != len(run_ids):
            raise ValueError("DUPLICATE_RUN")
        baseline = backup._directory(baseline)
        snapshot = backup._directory(snapshot)
        if baseline.is_relative_to(snapshot) or snapshot.is_relative_to(baseline):
            raise ValueError("OVERLAP")
        destination = backup._destination(baseline, destination)
        backup._destination(snapshot, destination)
        before = closures._approved(baseline, baseline_sha256)
        after = closures._approved(snapshot, manifest_sha256)
        _compare(before, after, baseline / "store", snapshot / "store", ids)
        with TemporaryDirectory(dir=destination.parent, prefix=".dti-stage-") as tmp:
            stage = Path(tmp) / "store"
            backup._copy(snapshot / "store", stage, after)
            backup._unchanged(stage, after)
            replay, inserted = closures._apply(stage, after, ids)
            if inserted or replay != after:
                raise ValueError("REPLAY_CHANGED")
            for root, pin, manifest in (
                (baseline, baseline_sha256, before),
                (snapshot, manifest_sha256, after),
            ):
                backup._unchanged(root / "store", manifest)
                if sha(checked_path(root, root / "manifest.json")) != pin:
                    raise ValueError("MANIFEST_CHANGED")
            backup._unchanged(stage, after, source=True)
            backup._publish(stage, destination)
        return dict(
            status="staged",
            activated=False,
            replay_inserted=inserted,
            approved=len(ids),
            baseline_sha256=baseline_sha256,
            manifest_sha256=manifest_sha256,
            database_sha256=after["files"][backup._DB],
            files=len(after["files"]),
        )
