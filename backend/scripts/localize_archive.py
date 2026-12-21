"""Bind a V3.1 database to an already copied V8 archive, without trusting old paths."""

import argparse
import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

from report_app.access import CONTRACT, UPGRADE
from report_app.adapters import Bridge
from report_app.core import BASE, Settings, dump, inside, sha, uid
from report_app.persistence import connection, owned_settings


def plan(s, archive, rows, pdfs):
    # Index by content. Two different OCR publications for one PDF must stay distinct.
    files = {}
    for path in sorted(s.pdf.rglob("*.pdf")):
        path = inside(path, [s.pdf])
        files[sha(path)] = path
    index = {}
    for path in archive.rglob("COMPLETED.json"):
        path = inside(path, [archive])
        index[sha(path)] = path.parent
    for item in pdfs:
        if item["sha"] not in files:
            raise ValueError(f"Missing PDF {item['sha']}")
    verified = {}
    updates = []
    with closing(Bridge(s)) as bridge:
        for row in rows:
            p = json.loads(row["payload"])
            folder = index.get(p["completion"])
            if not folder or p["sha"] not in files:
                raise ValueError(f"Missing archive or PDF for {row['id']}")
            if folder not in verified:
                print("Verify", folder.name, flush=True)
                (source,) = bridge.discover(folder)
                info, *_ = bridge.verify(source, [archive])
                verified[folder] = info
            info = verified[folder]
            for key in (
                "completion",
                "receipt",
                "text_hash",
                "sha",
                "pages",
                "keyword_hash",
                "dictionary",
                "alias_hash",
                "view",
                "policy",
            ):
                if info[key] != p[key]:
                    raise ValueError(f"Source mismatch: {row['id']} / {key}")
            if info["sha"] != row["sha"] or info["receipt"] != row["receipt"]:
                raise ValueError(f"Incorrect report binding {row['id']}")
            p.update(
                original=s.stored_path(files[info["sha"]]),
                source=s.stored_path(info["source"]),
                extraction=s.stored_path(info["extraction"]),
            )
            updates.append((dump(p), row["id"]))
    entries = []
    for h, file in files.items():
        stat = file.stat()
        entries.append((s.stored_path(file), h, stat.st_size, stat.st_mtime_ns))
    return updates, entries


def snapshot(db):
    if db.execute("select count(*) from jobs where state in ('QUEUED','RUNNING')").fetchone()[0]:
        raise RuntimeError("Stop active work before rebinding")
    if db.execute("select count(*) from pdf_roots").fetchone()[0]:
        raise RuntimeError("Review separately registered PDF roots before rebinding")
    return (
        [dict(r) for r in db.execute("select id,sha,receipt,payload from reports order by id")],
        [dict(r) for r in db.execute("select * from pdfs order by path")],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Back up and commit after verification")
    parser.add_argument("--data", type=Path, default=BASE / "data")
    parser.add_argument("--client-contract", action="append")
    args = parser.parse_args()
    if args.apply and args.client_contract != [CONTRACT]:
        parser.error(UPGRADE["code"])
    data = args.data.resolve()
    if not (data / "database/dti.sqlite").is_file():
        parser.error("Existing data/database/dti.sqlite required")
    s = Settings(isolated=True, prepare=False, DATA_ROOT=data)
    if args.apply:
        s = owned_settings(s)
        with closing(s.owner):
            s.prepare()
            inspect_archive(s, apply=True)
    else:
        inspect_archive(s, apply=False)


def inspect_archive(s, *, apply):
    archive = inside(s.data / "ocr/imports/r2b", [s.data])
    with connection(s) as db:
        before = snapshot(db)
    updates, entries = plan(s, archive, *before)
    print(f"Ready: {len(updates)} reports and {len(entries)} PDFs")
    if apply:
        apply_updates(s, before, updates, entries)


def apply_updates(s, before, updates, entries):
    data = s.data
    backup = data / "backups" / ("before-v8-" + uid())
    backup.mkdir(parents=True)
    with connection(s, True) as db:
        if snapshot(db) != before:
            raise RuntimeError("Database changed during verification")
        with (
            closing(sqlite3.connect(s.db.as_uri() + "?mode=ro", uri=True)) as src,
            closing(sqlite3.connect(backup / "dti.sqlite")) as dst,
        ):
            src.backup(dst)
            if dst.execute("pragma integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Backup verification failed")
        if (BASE / ".env").is_file():
            shutil.copyfile(BASE / ".env", backup / ".env")
        db.executemany("update reports set payload=? where id=?", updates)
        db.execute("delete from pdfs")
        db.executemany("insert into pdfs values(?,?,?,?)", entries)
        if db.execute("pragma integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Database verification failed")
    print("Committed. Backup:", backup)


if __name__ == "__main__":
    main()
