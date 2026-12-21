"""Read-only checks of the local V8 environment, model registry and application paths."""

import json
import os
import re
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

from report_app.core import BASE, Settings, inside, sha

PROBE = """
import json, sys
from importlib.metadata import distributions
from pathlib import Path
data = {x.name.lower().replace('_','-'): x.version for x in distributions()
        if Path(x.locate_file('')).resolve().is_relative_to(Path(sys.prefix).resolve())}
print(json.dumps([sys.prefix,sys.version_info[:2],data]))
"""


def probe(s, interpreter, *args):
    return json.loads(
        subprocess.check_output(
            [str(interpreter), "-B", "-X", "utf8", *args],
            cwd=s.ocr,
            env=s.ocr_env(),
            encoding="utf-8",
            timeout=300,
        )
    )


def verify(s):
    for path in (
        s.ocr,
        s.python,
        s.data,
        s.pdf,
        s.raw,
        *s.sources,
        *s.pdf_roots,
        s.db,
        s.cache,
        s.logs,
        s.exports,
        s.weights,
        s.runs,
        s.catalog_path,
    ):
        inside(path, [BASE])
    if s.ocr != BASE / "ocr":
        raise ValueError(f"OCR root outside backend/ocr: {s.ocr}")
    verify_workers(s)
    verify_models(s)
    if not (s.web / "index.html").is_file():
        raise FileNotFoundError(s.web / "index.html")
    if not s.db.is_file():
        return
    with closing(sqlite3.connect(s.db.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("pragma integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
        for (ref,) in db.execute("select path from pdf_roots"):
            inside(s.data_path(ref), [s.data])
        files = {}
        for ref, h in db.execute("select path,sha from pdfs"):
            path = inside(s.data_path(ref), [s.data])
            if sha(path) != h:
                raise ValueError(f"PDF mismatch: {ref}")
            files[path] = h
        reports = db.execute("select payload from reports").fetchall()
        for (body,) in reports:
            p = json.loads(body)
            original = inside(s.data_path(p["original"]), [s.data])
            if files.get(original) != p["sha"]:
                raise ValueError(f"PDF not indexed: {original}")
            for key, filename, digest in (
                ("source", "COMPLETED.json", "completion"),
                ("extraction", "ocr_receipt.json", "receipt"),
                ("extraction", "result.md", "text_hash"),
            ):
                path = inside(s.data_path(p[key]) / filename, [s.data])
                if sha(path) != p[digest]:
                    raise ValueError(f"Evidence mismatch: {path}")
        print(len(files), "PDFs,", len(reports), "reports,", len(s.catalog), "catalog entries")


def verify_workers(s, roles=("cpu", "text", "docling")):
    platform = "windows" if os.name == "nt" else "linux"
    exe = "Scripts/python.exe" if os.name == "nt" else "bin/python"
    for role in roles:
        cpu = role == "cpu"
        folder = s.ocr / ".venv" if cpu else s.ocr / ".venv-v62" / role
        interpreter = s.python if cpu else folder / exe
        prefix, version, installed = probe(s, interpreter, "-c", PROBE)
        if version != [3, 11] or Path(prefix).resolve() != folder.resolve():
            raise ValueError(f"Wrong interpreter for {role}: {prefix}")
        lock = (
            s.ocr
            / "requirements"
            / (f"v63/{platform}-cpu-app.lock" if cpu else f"v62/{platform}-{role}-gpu.lock")
        )
        expected = {
            name.lower().replace("_", "-"): pin
            for name, pin in re.findall(r"^([\w.-]+)==(\S+)", lock.read_text("utf-8"), re.M)
        }
        different = sorted(k for k, v in expected.items() if installed.get(k) != v)
        if not expected or different:
            raise ValueError(f"{lock.name} mismatches: {different}")
        print(role, len(expected), "pins OK", prefix, flush=True)


def verify_models(s):
    diag = probe(s, s.python, "-m", "ocr_runtime.diagnose", "--verify-models", "--json")
    models = diag["model_registry"]
    if not models.get("files_listed") or models["missing"] or models["hash_mismatch"]:
        raise ValueError(
            f"Missing or altered OCR models: {models.get('missing')}, {models.get('hash_mismatch')}"
        )
    for path in models["selected_files"].values():
        inside(path, [s.ocr / "models"])
    print(models["files_listed"], "registry files verified")


if __name__ == "__main__":
    verify(Settings())
