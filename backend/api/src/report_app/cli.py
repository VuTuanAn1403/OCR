import argparse
import json
import shutil
import sys
from pathlib import Path

import uvicorn
from pydantic import TypeAdapter

from . import blind, exports
from .core import BASE, Settings, atomic, read, safe, uid
from .jobs import pipeline
from .main import create_app
from .persistence import connection, many
from .schemas import Adjudication, Metadata, Review, ReviewBatch
from .services import App, inspection, validation, weights


def main(argv=None):
    # Windows can use a legacy code page for pipes even on a Unicode console.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and stream.encoding != "utf-8":
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="report-app")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("--host", choices=["127.0.0.1", "localhost"])
    serve.add_argument("--port", type=int)
    sub.add_parser("openapi")
    register = sub.add_parser("register-pdfs")
    register.add_argument("--root", type=Path, action="append", required=True)
    for key in ("analyze", "pipeline", "ocr"):
        p = sub.add_parser(key)
        if key == "analyze":
            p.add_argument("--from", dest="paths", type=Path, action="append", required=True)
        else:
            p.add_argument("--input", type=Path, required=True)
            p.add_argument("--ocr-output", type=Path)
        p.add_argument("--run-id", default="run_" + uid()[:12])
        p.add_argument("--weights")
        p.add_argument("--metadata", type=Path)
    sub.add_parser("export").add_argument("--run-id", required=True)
    b = sub.add_parser("blind-export")
    b.add_argument("--run-id", required=True)
    b.add_argument("--rater", required=True)
    b.add_argument("--out", type=Path, required=True)
    sub.add_parser("blind-import").add_argument("--package", type=Path, required=True)
    rev = sub.add_parser("import-reviews")
    rev.add_argument("--id", required=True)
    rev.add_argument("--file", type=Path, required=True)
    sub.add_parser("documents")
    for cmd in ("assessment", "search", "review", "verify", "validate", "blind-status"):
        p = sub.add_parser(cmd)
        p.add_argument("--id", required=True)
        if cmd in ("assessment", "verify", "validate"):
            p.add_argument("--reviewer", required=True)
        elif cmd == "search":
            p.add_argument("--query", required=True)
        elif cmd == "review":
            p.add_argument("--file", type=Path, required=True)
    for cmd in ("weights-preview", "weights-freeze"):
        p = sub.add_parser(cmd)
        p.add_argument("--id", dest="ids", action="append", required=True)
        p.add_argument("--survey", action="store_true")
        if cmd == "weights-freeze":
            p.add_argument("--version", required=True)
            p.add_argument("--reviewer", required=True)
            p.add_argument("--preview-id", required=True)
    for cmd in ("ahp-ballot", "adjudicate"):
        sub.add_parser(cmd).add_argument("--file", type=Path, required=True)
    sub.add_parser("compare").add_argument("--version", required=True)
    args = parser.parse_args(argv)
    s = Settings()
    if args.command == "serve":
        s.port = args.port or s.port
        host = args.host or s.host
        if host not in ("127.0.0.1", "localhost"):
            parser.error("Chỉ chạy cục bộ")
        uvicorn.run(create_app(s), host=host, port=s.port)
        return 0
    if args.command == "openapi":
        atomic(BASE.parent / "contracts/openapi/v1.json", create_app(s).openapi())
        atomic(BASE.parent / "contracts/schemas/review.schema.json", Review.model_json_schema())
        return 0
    app = App(s)
    try:
        if args.command == "register-pdfs":
            app.register_roots(args.root)
            res = dict(count=app.register(p for folder in args.root for p in folder.rglob("*.pdf")))
        elif args.command in ("pipeline", "ocr", "analyze"):
            meta = None
            if args.metadata:
                rows = TypeAdapter(dict[str, Metadata]).validate_python(read(args.metadata))
                if not rows:
                    parser.error("Cần khai báo ít nhất một doanh nghiệp")
                meta = {key: m.model_dump(exclude_none=True) for key, m in rows.items()}

            def progress(msg):
                print(msg, file=sys.stderr, flush=True)

            if args.command == "analyze":
                s.sources.extend(x.resolve() for x in args.paths)
                res = app.analyze(
                    args.paths, args.run_id, args.weights, progress=progress, metadata=meta
                )
            else:
                app.register_roots([args.input])
                res = pipeline(
                    app,
                    args.input,
                    args.ocr_output or s.raw / safe(args.run_id),
                    args.run_id,
                    args.weights,
                    args.command == "pipeline",
                    progress,
                    metadata=meta,
                )
        elif args.command == "documents":
            res = app.list()
        elif args.command == "assessment":
            res = app.detail(args.id, args.reviewer)
        elif args.command == "search":
            res = app.search(args.id, args.query)
        elif args.command == "review":
            body = read(args.file)
            if isinstance(body, dict) and "reviews" in body:
                batch = ReviewBatch.model_validate(body)
                res = app.review_batch(args.id, [r.model_dump() for r in batch.reviews])
            else:
                res = app.review(args.id, Review.model_validate(body).model_dump())
        elif args.command == "verify":
            res = inspection.verify(app, app.inspection_record(args.id, args.reviewer))
        elif args.command == "validate":
            res = validation.run_validation(app, app.inspection_record(args.id, args.reviewer))
        elif args.command == "weights-preview":
            res = weights.preview(app, args.ids, args.survey)
        elif args.command == "weights-freeze":
            res = weights.freeze(
                app, args.ids, args.version, args.reviewer, args.survey, args.preview_id
            )
        elif args.command == "ahp-ballot":
            res = weights.ballot(s, read(args.file))
        elif args.command == "compare":
            res = weights.compare(app, args.version)
        elif args.command == "adjudicate":
            form = Adjudication.model_validate(read(args.file))
            res = blind.adjudicate(app, form.id, form.values, form.reviewer)
        elif args.command == "blind-status":
            with connection(s) as db:
                res = blind.stats(db, args.id)
        elif args.command == "export":
            res = exports.export(app, args.run_id)
        elif args.command == "import-reviews":
            res = exports.import_reviews(
                app,
                args.id,
                [
                    json.loads(line)
                    for line in args.file.read_text(encoding="utf-8-sig").splitlines()
                    if line.strip()
                ],
            )
        elif args.command == "blind-import":
            res = blind.import_form(app, read(args.package))
        else:
            with connection(s) as db:
                rows = many(db, "select id from reports where run=?", args.run_id)
            args.out.mkdir(parents=True, exist_ok=True)
            res = []
            for r in rows:
                key, file = blind.package(app, r["id"], args.rater)
                shutil.copyfile(file, args.out / (key + ".zip"))
                res.append(key)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if isinstance(res, dict) and res.get("errors") else 0
    finally:
        app.close()


if __name__ == "__main__":
    raise SystemExit(main())
