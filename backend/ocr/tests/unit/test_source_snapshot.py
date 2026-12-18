"""Standalone V8 checks must fail closed when reference inputs drift."""

import shutil
from pathlib import Path

import pytest

from scripts import check_knowledge_map as km
from scripts.source_snapshot import REFERENCE, Snapshot, checkout_bytes, standalone

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def export(tmp_path):
    folder = tmp_path / "OCR độc lập"
    (folder / REFERENCE).parent.mkdir(parents=True)
    for path in (REFERENCE, REFERENCE.with_suffix(".zip"), Path(".gitattributes")):
        shutil.copyfile(ROOT / path, folder / path)
    return folder


def test_reject_corrupt_archive_and_unknown_revision(export):
    snapshot = Snapshot(export)
    with pytest.raises(ValueError, match="Missing V8 reference"):
        snapshot.blob("0" * 40, "models/vietocr/base.yml")
    archive = export / REFERENCE.with_suffix(".zip")
    archive.write_bytes(archive.read_bytes()[:-1])
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        Snapshot(export)


def test_checkout_uses_git_filters_and_independent_bytes(export):
    name = "models/vietocr/base.yml"
    raw = (ROOT / name).read_bytes()
    (export / name).parent.mkdir(parents=True)
    (export / name).write_bytes(b"changed locally")
    assert checkout_bytes(export, (name,))[name] == raw
    (export / ".gitattributes").write_bytes(b"models/vietocr/*.yml text eol=lf\n")
    assert checkout_bytes(export, (name,))[name] == raw.replace(b"\r\n", b"\n") != raw
    assert standalone(export) and not (export / ".git").exists()


def test_evidence_changes_do_not_pass_strict_mode(export):
    source = Snapshot(export)
    rel = next(iter(source.evidence))
    path = export / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("changed", encoding="utf-8")
    registry = {"verified_head": source.verified, "layers": [{"evidence": [{"path": rel}]}]}
    report = km.Report()
    km.check_freshness(export, registry, report)
    assert report.freshness == "STALE" and report.exit_code(require_fresh=True) == 1
    registry["verified_head"] = "0" * 40
    with pytest.raises(ValueError, match="verified_head"):
        km.check_freshness(export, registry, km.Report())
