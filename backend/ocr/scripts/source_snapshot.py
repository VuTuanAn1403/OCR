"""Historical input for development checks in the standalone V8 distribution.

The archive contains original Git blobs, never copies of the working files
being tested. No checkout, index or repository is created in the product.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile

REFERENCE = Path("docs/development/v8-source.json")


def standalone(root: Path) -> bool:
    # The enclosing platform may itself be versioned. Its HEAD does not
    # describe the original OCR tree. Native V8 checkouts keep their Git path.
    return not (root / ".git").exists() and (root / REFERENCE).is_file()


class Snapshot:
    def __init__(self, root: Path):
        path = root / REFERENCE
        meta = json.loads(path.read_text(encoding="utf-8"))
        data = path.with_suffix(".zip").read_bytes()
        if hashlib.sha256(data).hexdigest() != meta["sha256_zip"]:
            raise ValueError("V8 reference archive SHA-256 mismatch")
        self.source = meta["source_commit"]
        self.archive = meta["archive_commit"]
        self.verified = meta["verified_head"]
        if not all(re.fullmatch("[0-9a-f]{40}", rev)
                   for rev in (self.source, self.archive, self.verified)):
            raise ValueError("Invalid V8 reference commit")
        self.evidence = meta["evidence_sha256"]
        self._data = data

    def blob(self, commit: str, name: str) -> bytes:
        if re.fullmatch("[0-9a-f]{7,40}", commit):
            for rev in (self.archive, self.source):
                if rev.startswith(commit):
                    with ZipFile(io.BytesIO(self._data)) as files:
                        try:
                            return files.read(f"{rev}/{name}")
                        except KeyError:
                            break
        raise ValueError(f"Missing V8 reference: {commit}:{name}")


@contextmanager
def git_worktree(root: Path):
    """Use real Git worktree rules (.gitignore and .gitattributes) on an export."""
    # Strip any enclosing checkout settings. Never write into its object store.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def run(*args, data=None, check=True):
        return subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=root,
                              env=env, input=data, capture_output=True, check=check)

    with tempfile.TemporaryDirectory(prefix="ocr-v8-") as temp:
        run("init", "--bare", "--quiet", temp)
        env.update(GIT_DIR=temp, GIT_WORK_TREE=str(root.resolve()))
        yield run


def checkout_bytes(root: Path, names: tuple[str, ...]) -> dict[str, bytes]:
    """Apply Git checkout filters to independent reference bytes on Linux settings."""
    if not standalone(root):
        result = {}
        for name in names:
            ref = "HEAD:" + name
            if name.startswith("models/v8/") and subprocess.run(
                ["git", "cat-file", "-e", ref], cwd=root, capture_output=True
            ).returncode:
                ref = ":" + name
            result[name] = subprocess.check_output(
                ["git", "-c", "core.autocrlf=false", "cat-file", "--filters", ref], cwd=root
            )
        return result

    snapshot = Snapshot(root)
    with git_worktree(root) as git:
        result = {}
        for name in names:
            raw = snapshot.blob(snapshot.source, name)
            oid = git("hash-object", "-w", "--stdin", data=raw).stdout.decode().strip()
            result[name] = git("cat-file", "--filters", "--path=" + name, oid).stdout
        return result
