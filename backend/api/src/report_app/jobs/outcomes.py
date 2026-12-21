"""Reconstruct isolated job results from committed artifacts, including after restart."""

import json
import sqlite3
from pathlib import Path

from ..adapters import published
from ..core import digest, inside, read, safe, sha
from ..persistence import connection, published_ids


def snapshot(s, req):
    path = inside(req["path"], s.sources if req["mode"] == "analyze" else s.pdf_roots)
    if req["mode"] == "analyze":
        manifest = path / "batch_input_manifest.json"
        if manifest.is_file():
            return [
                dict(
                    id=x["id"],
                    path=s.stored_path(inside(path / x["id"], [path])),
                    sha=x.get("pdf_sha256"),
                )
                for x in read(manifest)["documents"]
            ]
        if not req.get("document"):
            batches = [
                p
                for p in sorted(path.iterdir())
                if p.is_dir() and (p / "batch_input_manifest.json").is_file()
            ]
            if batches:
                return [
                    row for directory in batches for row in snapshot(s, dict(req, path=str(directory)))
                ]
        return [dict(id=req.get("document", path.name), path=s.stored_path(path))]
    files = [path] if path.is_file() else sorted(path.rglob("*.pdf"))
    if not files:
        raise ValueError("Không có PDF")
    return [
        dict(id=digest(s.stored_path(pdf))[:24], path=s.stored_path(inside(pdf, [path])), sha=sha(pdf))
        for pdf in files
    ]


def batch(s, req, run):
    if req["mode"] != "analyze":
        return inside(s.raw / run, [s.raw])
    if req.get("published"):
        path = s.data_path(req["path"])
        return inside(path.parent if req.get("document") else path, [s.raw])
    return None


def committed(s, run):
    with connection(s) as db:
        if not db.execute("select 1 from closed_runs where id=?", (run,)).fetchone():
            return {}, None
        published_ids(db, run)
        reports = {
            r["source_id"]: r["id"]
            for r in db.execute("select id,source_id from reports where run=?", (run,))
        }
        return reports, read(s.runs / run / "manifest.json")


def outcome(s, jid, req, state, detail, result):
    run = "web_" + safe(jid)[:12]
    folder = batch(s, req, run)
    reports, manifest = committed(s, run) if req["mode"] != "ocr" else ({}, None)
    if manifest:
        result = {k: manifest[k] for k in ("ids", "errors", "run")}
        if manifest.get("cancelled"):
            state = "CANCELLED"
            result["cancelled"] = True
        elif not manifest["errors"]:
            state = "SUCCEEDED"
        elif state != "CANCELLED":
            state = "PARTIAL" if reports else "FAILED"
    publication = {}
    originals = {}
    if folder:
        try:
            if (folder / "batch_input_manifest.json").is_file():
                originals = {x["id"]: x for x in read(folder / "batch_input_manifest.json")["documents"]}
            publication = published(folder)
            if req.get("document"):
                publication = {req["document"]: publication[req["document"]]}
        except (ValueError, OSError, LookupError, TypeError, sqlite3.Error):
            publication = {}
    if not manifest:
        if req["mode"] != "ocr" and state in ("SUCCEEDED", "PARTIAL"):
            state, detail = "FAILED", "Chưa xác minh được lượt phân tích đã đóng"
        if req["mode"] == "ocr" and not publication and state in ("SUCCEEDED", "PARTIAL"):
            state, detail = "FAILED", "Chưa xác minh được công bố OCR"
        result = dict(run=run, ids=[], errors=[])
    errors = {item["source"]: item["error"] for item in result["errors"]}
    inputs = req["inputs"]
    sources = list(dict.fromkeys([*reports, *errors, *publication]))
    if not sources:
        sources = [x["id"] for x in inputs]
    elif req["mode"] == "analyze":
        # A partial projection can omit documents that never reached the worker.
        # Directory imports without a manifest expand to IDs only during discovery.
        if req.get("published") or any("sha" in x for x in inputs):
            known = set(sources)
            sources.extend(x["id"] for x in inputs if x["id"] not in known)
    else:
        claimed = {originals.get(key, {}).get("pdf_sha256") for key in sources}
        if len(inputs) > 1:
            sources.extend(x["id"] for x in inputs if x["id"] not in sources and x["sha"] not in claimed)
    items = []
    for source in sources:
        record = publication.get(source, {})
        original = originals.get(source, {})
        entry = next((x for x in inputs if x["id"] == source), None)
        if req["mode"] != "analyze":
            # Never associate the only input with a different PDF by position.
            pdf_hash = original.get("pdf_sha256")
            if pdf_hash:
                matches = [x for x in inputs if x.get("sha") == pdf_hash]
                entry = matches[0] if len(matches) == 1 else None
            elif not entry and len(inputs) == 1 and not publication:
                entry = inputs[0]
        done = record.get("outcome") == "SUCCEEDED" and entry is not None
        if done:
            try:
                if Path(source).name != source or source in (".", ".."):
                    raise ValueError()
                receipt = inside(folder / source / "COMPLETED.json", [folder])
                done = sha(receipt) == record.get("completion_sha256")
            except (ValueError, OSError):
                done = False
        rid = reports.get(source)
        ok = bool(rid) or (req["mode"] == "ocr" and done)
        action = None
        if not rid:
            if done or (folder is None and entry and req["mode"] == "analyze"):
                action = "analyze"
            elif entry and req["mode"] != "analyze" and record.get("outcome") != "SUCCEEDED":
                action = "ocr"
        error = None if ok else errors.get(source) or record.get("error") or detail
        items.append(
            dict(
                source=source,
                input_id=entry["id"] if entry else None,
                report_id=rid,
                published=done,
                completion=record.get("completion_sha256") if done else None,
                retry=action,
                error=error,
            )
        )
        if not manifest:
            if ok:
                result["ids"].append(source)
            else:
                result["errors"].append(dict(source=source, error=error))
    if manifest and state == "SUCCEEDED" and any(not x["report_id"] for x in items):
        state = "PARTIAL" if reports else "FAILED"
        detail = "Còn nguồn chưa có hồ sơ đã công bố"
    if req["mode"] == "ocr" and publication:
        result["ocr"] = run
        if not result["errors"]:
            state = "SUCCEEDED"
        elif state != "CANCELLED":
            state = "PARTIAL" if result["ids"] else "FAILED"
    result["items"] = items
    if state in ("SUCCEEDED", "PARTIAL"):
        failed = sum(
            not item["report_id"] and not (req["mode"] == "ocr" and item["published"]) for item in items
        )
        detail = f"{len(result['ids'])} thành công · {failed} lỗi"
    return state, detail, result


def retry_request(s, job, source):
    req = json.loads(job["request"])
    result = json.loads(job["result"] or "{}")
    item = next((x for x in (result or {}).get("items", []) if x["source"] == source), None)
    if not item or not item["retry"]:
        raise ValueError("Nguồn không thể thử lại")
    entry = next((x for x in req["inputs"] if x["id"] == item["input_id"]), None)
    if not entry:
        raise ValueError("Không xác định được đầu vào của nguồn cần thử lại")
    folder = batch(s, req, "web_" + safe(job["id"])[:12])
    if item["retry"] == "ocr":
        path = inside(s.data_path(entry["path"]), s.pdf_roots)
        if sha(path) != entry["sha"]:
            raise ValueError("PDF đã thay đổi")
    else:
        if folder:
            record = published(folder).get(source)
            if not record:
                raise ValueError("Nguồn đã rời khỏi lô công bố")
            path = inside(folder / source, [folder])
            if (
                path.parent != folder
                or record["outcome"] != "SUCCEEDED"
                or record.get("completion_sha256") != item.get("completion")
                or sha(inside(path / "COMPLETED.json", [path])) != record["completion_sha256"]
            ):
                raise ValueError("Biên nhận OCR đã đổi")
            req.update(published=True, document=source, completion=item["completion"])
        else:
            path = inside(s.data_path(entry["path"]), s.sources)
        req["mode"] = "analyze"
    return dict(req, path=str(path), name=path.name)
