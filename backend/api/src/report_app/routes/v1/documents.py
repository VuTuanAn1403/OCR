import json
import os
import re
from pathlib import Path
from typing import Literal

from dti_engine.contracts import CODE_HASH, CONFIG_HASH, IND, PILLARS, RUBRIC
from dti_engine.weighting import make
from fastapi import Request, UploadFile

from ... import access, exports
from ...core import digest, inside, uid
from ...persistence import Conflict, connection, many
from ...schemas import (
    Register,
    TextPreview,
)
from ...schemas import responses as out
from ...services import inspection


def choices(s):
    # The browser can choose registered objects, never a server path.
    sources = {}

    def add(p, kind, root):
        file = inside(p, [root])
        key = digest([kind, str(file)])[:24]
        sources[key] = {"id": key, "name": file.name, "kind": kind, "path": str(file)}

    for folder in s.sources:
        if not folder.is_dir():
            continue
        if (folder / "batch_input_manifest.json").exists() or (folder / "result.md").exists():
            add(folder, "analysis", folder)
            continue
        for p in sorted(folder.iterdir()):
            if not p.is_dir() or p.is_symlink():
                continue
            if (p / "batch_input_manifest.json").is_file() or (p / "result.md").is_file():
                add(p, "analysis", folder)
            elif p.is_relative_to(s.raw):
                # Publication is verified per batch, never against its container.
                for child in sorted(p.iterdir()):
                    if not child.is_symlink() and (child / "batch_input_manifest.json").is_file():
                        add(child, "analysis", folder)
            elif next(p.glob("*/batch_input_manifest.json"), None):
                add(p, "analysis", folder)
    for folder in s.pdf_roots:
        if folder.is_file() and folder.suffix.lower() == ".pdf":
            add(folder, "pdf", folder)
        elif folder.is_dir():
            if getattr(s, "phase2", False) and any(folder.glob("*.pdf")):
                add(folder, "pdf", folder)
            for p in sorted(folder.glob("*.pdf")):
                if not p.is_symlink():
                    add(p, "pdf", folder)
    return sources


def register(api, app, jobs, phase2):
    s = app.s

    if phase2 and getattr(s, "phase4", False):
        from ...services.catalog import Catalog

        catalog = app.page_catalog = Catalog()

        @api.get("/catalog", response_model=out.Catalog)
        def page(
            request: Request,
            scope: Literal["default", "all"] = "default",
            run: str | None = None,
            focus: str | None = None,
            cursor: str | None = None,
            include_exports: bool = False,
        ):
            bulk = scope == "all"
            with catalog.transaction(s, bulk) as db:
                runs, documents, hidden, nav = catalog.page(
                    db, request.state.viewer, bulk, run, focus, cursor
                )
                weights_list = [
                    access.public_weights(json.loads(v["body"]))
                    for v in many(db, "select body from weights order by rowid")
                ]
                ballots = many(db, "select rater,checksum from ballots")
                downloads = (
                    [e for e in exports.published_exports(db, s) if e["run"] not in hidden]
                    if include_exports
                    else []
                )
            return dict(
                documents=documents,
                runs=runs,
                page=nav,
                runtime=dict(workspace=getattr(s, "workspace", "demo"), gpu=getattr(s, "gpu", False)),
                indicators=IND,
                pillars=PILLARS,
                weights=[make(), *weights_list],
                rubric=RUBRIC,
                config=CONFIG_HASH,
                code=CODE_HASH,
                ballots=ballots,
                exports=downloads,
            )

    @api.get("/dashboard", response_model=out.Dashboard)
    def dashboard(request: Request, scope: Literal["default", "all"] = "default"):
        viewer = request.state.viewer
        bulk = bool(viewer and scope == "all")
        neutral = phase2 and getattr(s, "phase4", False) and not viewer
        with catalog.transaction(s, False) if neutral else connection(s, bulk, deferred=True) as db:
            if neutral:
                runs, index = catalog.refresh(db)
                ids = index[runs[0]["id"]].ids[:10] if runs else ()
                documents = many(
                    db,
                    "SELECT id,company,year,run FROM reports WHERE id IN (SELECT value FROM json_each(?)) ORDER BY company,year DESC,id",
                    json.dumps(ids),
                )
            else:
                runs, documents = app.catalog(db)
            documents, hidden = access.dashboard_documents(db, documents, viewer, bulk)
            if viewer:
                revisions = dict(db.execute("SELECT id,revision FROM runs"))
                for run in runs:
                    if run["id"] not in hidden:
                        run["revision"] = revisions[run["id"]]
                weights_list = [
                    access.public_weights(json.loads(v["body"]))
                    for v in many(db, "select body from weights order by rowid")
                ]
                downloads = [e for e in exports.published_exports(db, s) if e["run"] not in hidden]
                ballots = many(db, "select rater,checksum from ballots")
            else:
                runs, weights_list, downloads, ballots = [], [], [], []
        return dict(
            documents=documents,
            runs=runs,
            indicators=IND,
            pillars=PILLARS,
            weights=[make(), *weights_list] if viewer else [],
            rubric=RUBRIC,
            config=CONFIG_HASH,
            code=CODE_HASH,
            ballots=ballots,
            exports=downloads,
        )

    @api.get("/documents", response_model=list[out.Neutral])
    def documents():
        return [access.neutral(d) for d in app.list()]

    @api.get("/sources", response_model=list[out.Source])
    def sources():
        return [{k: v for k, v in x.items() if k != "path"} for x in choices(s).values()]

    @api.post("/documents/register", response_model=dict[str, int])
    def register(req: Register):
        root = inside(req.root, s.pdf_roots)
        return {"registered": app.register(root.rglob("*.pdf"))}

    @api.post("/documents/preview-text", response_model=out.Preview)
    def preview_text(req: TextPreview):
        return inspection.preview_text(req)

    @api.post("/documents/upload", response_model=out.Identity)
    def upload(file: UploadFile):
        name = Path(file.filename or "").name
        if not re.fullmatch(r"[\w .()-]{1,155}\.pdf", name, re.I):
            raise ValueError("Tên tệp PDF không hợp lệ")
        temp = s.pdf / (uid() + ".upload")
        path = inside(s.pdf / name, [s.pdf])
        if path.exists():
            raise Conflict("Đã có PDF cùng tên. Hãy chọn trong danh sách hoặc dùng tên khác.")
        try:
            with temp.open("xb") as f:
                if file.file.read(5) != b"%PDF-":
                    raise ValueError("Cần tệp PDF")
                file.file.seek(0)
                while chunk := file.file.read(1024 * 1024):
                    if f.tell() + len(chunk) > 500 * 1024**2:
                        raise ValueError("PDF vượt 500 MB")
                    f.write(chunk)
            os.link(temp, path)
        finally:
            temp.unlink(missing_ok=True)
        app.register([path])
        return {"id": digest(["pdf", str(path)])[:24]}
