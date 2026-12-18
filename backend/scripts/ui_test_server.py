"""Start with an isolated database for the browser tests."""

import json
import os
import shutil
import sqlite3
from contextlib import closing

import uvicorn
from report_app.core import BASE, Settings, uid
from report_app.main import create_app

s = Settings()
test = Settings(
    isolated=True,
    OCR_REPO_ROOT=s.ocr,
    OCR_CPU_PYTHON=s.python,
    PDF_SEARCH_ROOTS=os.pathsep.join(map(str, [*s.pdf_roots, BASE.parent / ".tmp/gpu-smoke/inputs"])),
    OCR_SEARCH_ROOTS=os.pathsep.join(map(str, [*s.sources, BASE.parent / ".tmp/gpu-smoke/ocr/runs"])),
    DATA_ROOT=BASE.parent / ".tmp/browser" / uid(),
    API_PORT="8071",
)
with (
    closing(sqlite3.connect(s.db.as_uri() + "?mode=ro", uri=True)) as src,
    closing(sqlite3.connect(test.db)) as dest,
):
    src.backup(dest)
    # The copy owns a different DATA_ROOT. Bind it to the original read-only sources.
    with dest:
        for rid, body in dest.execute("select id,payload from reports").fetchall():
            data = json.loads(body)
            for key in ("original", "source", "extraction"):
                if data.get(key):
                    data[key] = str(s.data_path(data[key]))
            dest.execute("update reports set payload=? where id=?", (json.dumps(data), rid))
        for table in ("pdfs", "pdf_roots"):
            for (path,) in dest.execute(f"select path from {table}").fetchall():
                dest.execute(f"update {table} set path=? where path=?", (str(s.data_path(path)), path))
for p in s.evidence.glob("*.json.gz"):
    shutil.copyfile(p, test.evidence / p.name)
if os.environ.get("MP_PREVIEW"):
    test.web = BASE.parent / ".tmp/mp-preview"
uvicorn.run(create_app(test), host="127.0.0.1", port=test.port)
