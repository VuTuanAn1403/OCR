import argparse
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from pydantic import TypeAdapter

from . import access, blind, exports
from .core import BASE, Settings, atomic, read, safe, uid
from .jobs import pipeline
from .main import create_app
from .persistence import Conflict, connection, published_ids
from .schemas import Adjudication, Metadata, Review, ReviewBatch
from .services import App, inspection, validation, weights


def main(argv=None):
    # Windows can use a legacy code page for pipes even on a Unicode console.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and stream.encoding != "utf-8":
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="report-app", allow_abbrev=False)
    parser.add_argument("--client-contract", action="append")
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare-closures", allow_abbrev=False, help="Tạo kho ứng viên ngoại tuyến")
    prepare.add_argument("--snapshot", type=Path, required=True)
    prepare.add_argument("--destination", type=Path, required=True)
    prepare.add_argument("--manifest-sha256", required=True)
    prepare.add_argument("--run-id", action="append", required=True)
    cutover = sub.add_parser(
        "stage-cutover",
        allow_abbrev=False,
        help="Kiểm hai snapshot và tạo đích M.4 mới, chưa mở dịch vụ",
    )
    cutover.add_argument("--baseline", type=Path, required=True)
    cutover.add_argument("--baseline-sha256", required=True)
    cutover.add_argument("--snapshot", type=Path, required=True)
    cutover.add_argument("--manifest-sha256", required=True)
    cutover.add_argument("--destination", type=Path, required=True)
    cutover.add_argument("--run-id", action="append", required=True)
    for operation in ("backup", "restore", "verify-backup"):
        command = sub.add_parser(operation, allow_abbrev=False)
        command.add_argument(
            "--data-root" if operation == "backup" else "--snapshot", type=Path, required=True
        )
        command.add_argument("--phase2", action="store_true")
        if operation != "verify-backup":
            command.add_argument("--destination", type=Path, required=True)
    serve = sub.add_parser("serve")
    serve.add_argument("--host", choices=["127.0.0.1", "localhost"])
    serve.add_argument("--port", type=int)
    spec_mode = sub.add_parser("openapi").add_mutually_exclusive_group()
    spec_mode.add_argument("--phase2", action="store_true")
    spec_mode.add_argument("--cpu", action="store_true")
    audit = sub.add_parser("reconcile", allow_abbrev=False, help="Đối soát kho thử ngoại tuyến")
    audit.add_argument("--data-root", type=Path, required=True)
    audit.add_argument("--run-id", required=True)
    mode = audit.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Chỉ đối soát")
    mode.add_argument("--trial", action="store_true", help="Thử bổ sung dấu đóng trong RAM")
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
    output = sub.add_parser("export")
    output.add_argument("--run-id", required=True)
    output.add_argument("--reviewer", required=True)
    b = sub.add_parser("blind-export")
    b.add_argument("--run-id", required=True)
    b.add_argument("--rater", required=True)
    b.add_argument("--out", type=Path, required=True)
    sub.add_parser("blind-import").add_argument("--package", type=Path, required=True)
    rev = sub.add_parser("import-reviews")
    rev.add_argument("--id", required=True)
    rev.add_argument("--reviewer", required=True)
    rev.add_argument("--file", type=Path, required=True)
    rev.add_argument("--phase2-root", type=Path)
    sub.add_parser("documents")
    for cmd in ("assessment", "search", "review", "verify", "validate", "blind-status"):
        p = sub.add_parser(cmd)
        p.add_argument("--id", required=True)
        if cmd in ("assessment", "verify", "validate", "blind-status", "search"):
            p.add_argument("--reviewer", required=True)
        if cmd == "search":
            p.add_argument("--query", required=True)
        elif cmd == "review":
            p.add_argument("--file", type=Path, required=True)
    for cmd in ("weights-preview", "weights-freeze"):
        p = sub.add_parser(cmd)
        p.add_argument("--id", dest="ids", action="append", required=True)
        p.add_argument("--survey", action="store_true")
        p.add_argument("--reviewer", required=True)
        if cmd == "weights-freeze":
            p.add_argument("--version", required=True)
            p.add_argument("--preview-id", required=True)
    for cmd in ("ahp-ballot", "adjudicate"):
        sub.add_parser(cmd).add_argument("--file", type=Path, required=True)
    comparison = sub.add_parser("compare")
    comparison.add_argument("--version", required=True)
    comparison.add_argument("--reviewer", required=True)
    args = parser.parse_args(argv)
    scratch_root = getattr(args, "phase2_root", None)
    expected = "dti-2" if scratch_root or getattr(args, "phase2", False) else access.CONTRACT
    if args.command not in ("reconcile", "openapi") and args.client_contract != [expected]:
        print(json.dumps(access.UPGRADE, ensure_ascii=False), file=sys.stderr)
        return 2
    if args.command == "stage-cutover":
        from .cutover import stage_cutover

        try:
            result = stage_cutover(
                args.baseline,
                args.baseline_sha256,
                args.snapshot,
                args.manifest_sha256,
                args.destination,
                args.run_id,
            )
        except ValueError:
            print(json.dumps(dict(status="blocked", detail="CUTOVER_REJECTED")), file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == "prepare-closures":
        from .closures import prepare as prepare_candidate

        try:
            result = prepare_candidate(
                args.snapshot, args.destination, args.manifest_sha256, args.run_id
            )
        except ValueError:
            print(json.dumps(dict(status="blocked", detail="CANDIDATE_REJECTED")), file=sys.stderr)
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command in ("backup", "verify-backup", "restore"):
        from . import backup

        try:
            if args.command == "backup":
                result = backup.backup(args.data_root, args.destination, phase2=args.phase2)
            elif args.command == "restore":
                result = backup.restore(args.snapshot, args.destination, phase2=args.phase2)
            else:
                result = backup.verify(args.snapshot, phase2=args.phase2)
        except ValueError as exc:
            print(
                json.dumps(dict(status="blocked", detail=str(exc)), ensure_ascii=False), file=sys.stderr
            )
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if hasattr(args, "reviewer"):
        try:
            access.identity(args.reviewer)
        except ValueError as exc:
            parser.error(str(exc))
    if args.command == "reconcile":
        from .reconciliation import reconcile

        try:
            result = reconcile(args.data_root, args.run_id, trial=args.trial)
        except ValueError:
            print(json.dumps(dict(status="blocked", issues=["UNSAFE_OR_UNREADABLE"])))
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return int(result["status"] == "blocked")
    if args.command == "openapi":
        # Construct the routes without initializing the operator's data directory.
        with TemporaryDirectory(prefix="dti-openapi-") as scratch:
            cfg = Settings(isolated=True, DATA_ROOT=scratch)
            cfg.phase4 = args.cpu
            server = create_app(cfg, phase2=args.phase2 or args.cpu)
            try:
                spec = server.openapi()
            finally:
                server.state.service.close()
        if args.cpu:
            atomic(BASE.parent / "contracts/openapi/cpu.json", spec)
            return 0
        if args.phase2:
            atomic(BASE.parent / "contracts/openapi/phase2.json", spec)
            return 0
        atomic(BASE.parent / "contracts/openapi/v1.json", spec)
        atomic(BASE.parent / "contracts/schemas/review.schema.json", Review.model_json_schema())
        return 0
    if scratch_root:
        import sqlite3
        from contextlib import closing

        from .reconciliation.trial import is_supported

        root = scratch_root.resolve()
        dbfile = root / "database/dti.sqlite"
        if (
            root.is_relative_to((BASE / "data").resolve())
            or not dbfile.is_file()
            or dbfile.resolve() != dbfile
        ):
            parser.error("Chỉ dùng kho thử GĐ2 đã tạo")
        with closing(sqlite3.connect(dbfile.as_uri() + "?mode=ro", uri=True)) as db:
            if (
                not is_supported(db, allow_phase2=True)
                or not db.execute("SELECT 1 FROM sqlite_master WHERE name='review_checks'").fetchone()
            ):
                parser.error("Không đúng cấu trúc kho thử GĐ2")
        s = Settings(isolated=True, DATA_ROOT=root)
        s.phase2 = True
    else:
        s = Settings()
    if args.command == "serve":
        s.port = args.port or s.port
        host = args.host or s.host
        if host not in ("127.0.0.1", "localhost"):
            parser.error("Chỉ chạy cục bộ")
        try:
            server = create_app(s)
        except Conflict as exc:
            parser.error(str(exc))
        try:
            uvicorn.run(server, host=host, port=s.port)
        finally:
            server.state.service.close()
        return 0
    try:
        app = App(s)
    except Conflict as exc:
        parser.error(str(exc))
    s = app.s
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
            res = [access.neutral(d) for d in app.list()]
        elif args.command == "assessment":
            res = app.detail(args.id, args.reviewer)
        elif args.command == "search":
            app.inspection_record(args.id, args.reviewer)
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
            res = validation.run_validation(app, access.authorize_run(app, args.reviewer, rid=args.id))
        elif args.command == "weights-preview":
            access.authorize_ids(app, args.ids, args.reviewer)
            res = weights.preview(app, args.ids, args.survey)
        elif args.command == "weights-freeze":
            access.authorize_ids(app, args.ids, args.reviewer)
            res = weights.freeze(
                app, args.ids, args.version, args.reviewer, args.survey, args.preview_id
            )
        elif args.command == "ahp-ballot":
            res = weights.ballot(s, read(args.file))
        elif args.command == "compare":
            res = access.compare(app, args.version, args.reviewer)
        elif args.command == "adjudicate":
            form = Adjudication.model_validate(read(args.file))
            res = blind.adjudicate(app, form.id, form.values, form.reviewer)
        elif args.command == "blind-status":
            res = access.blind_status(app, args.id, args.reviewer)
        elif args.command == "export":
            access.authorize_run(app, args.reviewer, run=args.run_id)
            res = exports.export(app, args.run_id)
        elif args.command == "import-reviews":
            app.inspection_record(args.id, args.reviewer)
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
            blind.import_form(app, read(args.package))
            res = {"submitted": True}
        else:
            with connection(s) as db:
                ids = published_ids(db, args.run_id)
            args.out.mkdir(parents=True, exist_ok=True)
            res = []
            for rid in ids:
                key, file = blind.package(app, rid, args.rater)
                shutil.copyfile(file, args.out / (key + ".zip"))
                res.append(key)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 1 if isinstance(res, dict) and res.get("errors") else 0
    except Conflict as exc:
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        app.close()


if __name__ == "__main__":
    raise SystemExit(main())
