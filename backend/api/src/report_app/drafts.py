"""Transactional assisted-review operations for the isolated phase-two server."""

import json
import re
from contextlib import contextmanager
from typing import Annotated, Literal

from dti_engine.contracts import IND
from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from . import access
from .core import digest, dump, inside, now, read, sha
from .persistence import Conflict, connection, decisions, one, report
from .persistence.publication import OperationMismatch, StaleVersion
from .schemas import Review

Key = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,100}$")]
Version = Annotated[int, Field(ge=0, strict=True)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Note(Model):
    page: Annotated[int, Field(ge=1)] | None = None
    region: list[float] | None = Field(None, max_length=4)
    text: str = Field("", max_length=5000)


class Content(Model):
    score: int | None = Field(None, ge=0, le=3)
    reason: str = Field("", max_length=4000)
    evidence: list[Key] = Field(default_factory=list, max_length=20)
    transcription: Note | None = None
    coverage_checked: bool = False
    coverage_token: str | None = None
    checked_regions: list[Key] | None = Field(
        None, max_length=5000, exclude_if=lambda value: value is None
    )


class Versions(Model):
    draft_id: Key
    draft_version: Version
    base_row_version: Version


class Ref(Versions):
    code: Key


class Save(Versions):
    operation_id: Key
    content: Content


class Resolve(Versions):
    operation_id: Key
    action: Literal["merge", "discard"]
    content: Content | None = None


class Draft(Ref):
    content: Content
    operation_id: Key
    status: Literal["open", "discarded", "confirmed"]
    saved_at: str


class Intent(Model):
    request_id: Key
    kind: Literal["single", "batch"]
    refs: list[Ref] = Field(min_length=1, max_length=18)


class Event(Model):
    event: str
    code: str
    row_version: int


class Receipt(Intent):
    status: Literal["pending", "confirmed", "rejected"]
    events: list[Event] = Field(default_factory=list)
    run_revision: int | None = None


def initialize(s):
    with connection(s, True) as db:
        create_schema(db)


def create_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS review_drafts(
        report TEXT REFERENCES reports(id), owner TEXT NOT NULL, code TEXT NOT NULL,
        id TEXT PRIMARY KEY, status TEXT NOT NULL, body TEXT NOT NULL)""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS one_open_draft
        ON review_drafts(report,owner,code) WHERE status='open'""")
    db.execute("""CREATE TABLE IF NOT EXISTS review_requests(
        report TEXT REFERENCES reports(id), owner TEXT NOT NULL, key TEXT NOT NULL,
        kind TEXT NOT NULL, fingerprint TEXT NOT NULL, result TEXT NOT NULL,
        PRIMARY KEY(report,owner,key))""")
    db.execute("""CREATE TABLE IF NOT EXISTS review_checks(
        event TEXT PRIMARY KEY REFERENCES reviews(event), evidence TEXT NOT NULL)""")


def region_warnings(validation):
    regions = {}
    for warning in validation.get("warnings", []):
        match = re.match(
            r"^Page (\d+): (Docling (?:unavailable|failed|returned a partial).*|region .+ needs review: .*)$",
            str(warning),
            re.I,
        )
        if match:
            regions.setdefault(str(int(match[1])), []).append(match[2])
    return regions


def coverage(row, s):
    p = row["payload"]
    regions = p.get("region_warnings")
    if regions is None and p.get("extraction") and p.get("warning_count"):
        # Older payloads filtered Docling warnings. Only trust the receipt-bound file.
        folder = inside(s.data_path(p["extraction"]), s.sources)
        receipt = inside(folder / "ocr_receipt.json", [folder])
        validation = inside(folder / "validation.json", [folder])
        if (
            sha(receipt) != row["receipt"]
            or sha(validation) != read(receipt)["files"]["validation.json"]
        ):
            raise Conflict("Không xác minh được cảnh báo của nguồn cũ")
        regions = region_warnings(read(validation))
    return dict(
        sha=row["sha"],
        receipt=row["receipt"],
        warnings=p["warnings"],
        rubric=p["rubric"],
        regions=regions or {},
    )


def region_list(proof):
    return [
        dict(page=int(page), message=msg, id=digest([proof["sha"], proof["receipt"], page, msg]))
        for page, values in proof["regions"].items()
        for msg in dict.fromkeys(values)
    ]


def proof_for(row, s, code):
    proof = coverage(row, s)
    if proof["warnings"] or proof["regions"]:
        return dict(proof, code=code, checked_regions=sorted(i["id"] for i in region_list(proof)))
    return None


def attach_checks(db, history):
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='review_checks'"
    ).fetchone():
        return
    events = {e["event"]: e for rows in history.values() for e in rows}
    keys = list(events)
    for start in range(0, len(keys), 500):
        chunk = keys[start : start + 500]
        placeholders = ",".join("?" for _ in chunk)
        for key, evidence in db.execute(
            f"SELECT event,evidence FROM review_checks WHERE event IN ({placeholders})", chunk
        ):
            events[key]["coverage_proof"] = json.loads(evidence)


@contextmanager
def session(app, request, rid):
    who = access.identity(request.state.viewer)
    with connection(app.s, True) as db:
        row = report(db, rid)
        access._expose(db, {row["sha"]}, who)
        yield db, row, (rid, who)


def ledger(db, owner, key):
    return db.execute(
        "SELECT * FROM review_requests WHERE report=? AND owner=? AND key=?", (*owner, key)
    ).fetchone()


def replay(db, owner, key, kind, data):
    old = ledger(db, owner, key)
    if not old:
        return None
    if old["kind"] != kind or old["fingerprint"] != digest(data):
        raise OperationMismatch("Mã thao tác đã dùng cho yêu cầu khác")
    return json.loads(old["result"])


def record(db, owner, key, kind, data, result):
    db.execute(
        "INSERT INTO review_requests VALUES (?,?,?,?,?,?)",
        (*owner, key, kind, digest(data), dump(result)),
    )


def change(db, owner, key, result):
    db.execute(
        "UPDATE review_requests SET result=? WHERE report=? AND owner=? AND key=?",
        (dump(result), *owner, key),
    )


def intents(db, owner):
    return [
        json.loads(r[0])
        for r in db.execute(
            """SELECT result FROM review_requests
        WHERE report=? AND owner=? AND kind IN ('single','batch') ORDER BY rowid DESC""",
            owner,
        )
    ]


def invalidate(db, rid, codes, who=None):
    for row in db.execute(
        """SELECT owner,key,result FROM review_requests
        WHERE report=? AND kind IN ('single','batch') AND json_extract(result,'$.status')='pending'""",
        (rid,),
    ).fetchall():
        if who is not None and row["owner"] != who:
            continue
        result = json.loads(row["result"])
        if any(ref["code"] in codes for ref in result["refs"]):
            change(db, (rid, row["owner"]), row["key"], dict(result, status="rejected"))


def current(db, owner, ref, code, *, resolve=False):
    if code not in IND:
        raise ValueError("Chỉ báo không hợp lệ")
    item = db.execute(
        """SELECT body FROM review_drafts
        WHERE report=? AND owner=? AND code=? AND status='open'""",
        (*owner, code),
    ).fetchone()
    draft = json.loads(item[0]) if item else None
    if draft is None:
        if (
            resolve
            or ref.draft_version
            or db.execute("SELECT 1 FROM review_drafts WHERE id=?", (ref.draft_id,)).fetchone()
        ):
            raise StaleVersion("Nháp đã đổi hoặc đã đóng")
    elif (
        draft["draft_id"] != ref.draft_id
        or draft["draft_version"] != ref.draft_version
        or (not resolve and draft["base_row_version"] != ref.base_row_version)
    ):
        raise StaleVersion("Nháp đã thay đổi ở phiên khác")
    if decisions(db, owner[0]).get(code, {}).get("row_version", 0) != ref.base_row_version:
        raise StaleVersion("Quyết định đã thay đổi, hãy đối chiếu lại")
    return draft


def write_draft(app, request, rid, code, req):
    resolving = isinstance(req, Resolve)
    kind = req.action if resolving else "save"
    if (kind == "discard") != (req.content is None):
        raise ValueError("Nội dung xử lý nháp không hợp lệ")
    body = [code, req.model_dump()]
    with session(app, request, rid) as (db, row, owner):
        old = replay(db, owner, req.operation_id, kind, body)
        if old:
            return old
        draft = current(db, owner, req, code, resolve=resolving)
        result = dict(
            code=code,
            draft_id=req.draft_id,
            draft_version=req.draft_version + 1,
            operation_id=req.operation_id,
            base_row_version=req.base_row_version,
            saved_at=now(),
            content=req.content.model_dump() if req.content else draft["content"],
            status="discarded" if kind == "discard" else "open",
        )
        if draft:
            db.execute(
                "UPDATE review_drafts SET status=?,body=? WHERE id=?",
                (result["status"], dump(result), req.draft_id),
            )
        else:
            db.execute(
                "INSERT INTO review_drafts VALUES(?,?,?,?,?,?)",
                (*owner, code, req.draft_id, "open", dump(result)),
            )
        invalidate(db, rid, {code}, owner[1])
        record(db, owner, req.operation_id, kind, body, result)
        return result


def submit(app, request, rid, req, execute=None):
    codes = {r.code for r in req.refs}
    if len(codes) != len(req.refs) or (req.kind == "single" and len(codes) != 1):
        raise ValueError("Tập chỉ báo không hợp lệ")
    if execute and execute != req.kind:
        raise OperationMismatch("Sai loại thao tác")
    refs = sorted(req.refs, key=lambda r: r.code)
    data = [r.model_dump() for r in refs]
    key = req.request_id
    with session(app, request, rid) as (db, row, owner):
        old = replay(db, owner, key, req.kind, data)
        if old and old["status"] == "rejected":
            raise Conflict("Yêu cầu đã hết hiệu lực")
        if old and (not execute or old["status"] == "confirmed"):
            return old
        if execute and not old:
            raise Conflict("Cần đăng ký yêu cầu trước")
        drafts = [current(db, owner, r, r.code) for r in refs]
        if not all(drafts):
            raise Conflict("Cần lưu nháp trước")
        if not execute:
            for pending in intents(db, owner):
                if (
                    pending["status"] == "pending"
                    and pending["kind"] == req.kind
                    and pending["refs"] == data
                ):
                    return pending
            result = dict(
                request_id=key, kind=req.kind, refs=data, status="pending", events=[], run_revision=None
            )
            record(db, owner, key, req.kind, data, result)
            return result
        events = []
        for r, d in zip(refs, drafts, strict=True):
            content = d["content"].copy()
            token = content.pop("coverage_token", None)
            checked = content.pop("checked_regions", None) or []
            proof = proof_for(row, app.s, r.code) if content["score"] == 0 else None
            check = proof is not None
            if check and (
                not content["coverage_checked"]
                or token != digest(coverage(row, app.s))
                or sorted(checked) != proof["checked_regions"]
            ):
                raise ValueError("Cần kiểm vùng đúng nguồn trước khi xác nhận điểm 0")
            try:
                decision = Review(
                    **content, reviewer=request.state.viewer, code=r.code, row_version=r.base_row_version
                )
            except ValidationError as exc:
                raise ValueError("Nháp chưa đủ thông tin để xác nhận") from exc
            event = app.save(db, row, decision.model_dump())
            if check:
                db.execute("INSERT INTO review_checks VALUES(?,?)", (event["event"], dump(proof)))
            events.append(dict(code=r.code, **event))
            db.execute(
                "UPDATE review_drafts SET status='confirmed',body=? WHERE id=?",
                (dump(dict(d, status="confirmed")), r.draft_id),
            )
        revision = one(db, "SELECT revision FROM runs WHERE id=?", row["run"])["revision"]
        result = dict(old, status="confirmed", events=events, run_revision=revision)
        change(db, owner, key, result)
        invalidate(db, rid, codes)
        return result


def register_routes(api, app):
    root = "/assessments/{id}"

    @api.get(root + "/drafts")
    def drafts(request: Request, id: str, code: str | None = None) -> list[Draft]:
        with session(app, request, id) as (db, _, owner):
            return [
                json.loads(r[0])
                for r in db.execute(
                    """SELECT body FROM review_drafts
                WHERE report=? AND owner=? AND status='open' AND (? IS NULL OR code=?) ORDER BY code""",
                    (*owner, code, code),
                )
            ]

    @api.put(root + "/drafts/{code}")
    def save(request: Request, id: str, code: str, req: Save) -> Draft:
        return write_draft(app, request, id, code, req)

    @api.post(root + "/drafts/{code}/resolve")
    def resolve(request: Request, id: str, code: str, req: Resolve) -> Draft:
        return write_draft(app, request, id, code, req)

    @api.get(root + "/review-requests")
    def requests(request: Request, id: str, draft_id: str | None = None) -> list[Receipt]:
        with session(app, request, id) as (db, _, owner):
            return [
                v
                for v in intents(db, owner)
                if draft_id is None or any(r["draft_id"] == draft_id for r in v["refs"])
            ]

    @api.get(root + "/review-requests/{key}")
    def lookup(request: Request, id: str, key: str) -> Receipt | Draft:
        with session(app, request, id) as (db, _, owner):
            item = ledger(db, owner, key)
            if not item:
                raise KeyError("Không tìm thấy thao tác")
            return json.loads(item["result"])

    @api.post(root + "/review-requests")
    def register(request: Request, id: str, req: Intent) -> Receipt:
        return submit(app, request, id, req)

    @api.post(root + "/reviews")
    def confirm(request: Request, id: str, req: Intent) -> Receipt:
        return submit(app, request, id, req, "single")

    @api.post(root + "/reviews/batch")
    def batch(request: Request, id: str, req: Intent) -> Receipt:
        return submit(app, request, id, req, "batch")
