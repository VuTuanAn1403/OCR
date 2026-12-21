"""HTTP output types shared by all supported local clients."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Object(BaseModel):
    model_config = ConfigDict(extra="allow")


class Problem(BaseModel):
    detail: str
    code: str


ERRORS = {n: {"model": Problem} for n in (400, 403, 404, 409)}


def binary(*media):
    return {200: {"content": {m: {"schema": {"type": "string", "format": "binary"}} for m in media}}}


EXPORT_MEDIA = {
    ".json": "application/json",
    ".jsonl": "application/x-ndjson",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


class Identity(BaseModel):
    id: str


class Neutral(Identity):
    company: str
    year: int
    run: str


class Listed(Neutral):
    model_config = ConfigDict(extra="allow")


class Dashboard(Object):
    documents: list[Listed]
    runs: list[dict]
    indicators: dict
    pillars: dict
    weights: list[dict]
    ballots: list[dict]
    exports: list[dict]
    rubric: str


class Page(Object):
    total: int
    number: int
    run: str | None = None
    previous: str | None = None
    next: str | None = None


class Runtime(BaseModel):
    workspace: Literal["lab", "demo"]
    gpu: bool


class Catalog(Dashboard):
    runtime: Runtime
    page: Page


class Detail(Listed):
    sha: str
    receipt: str
    run_revision: int
    scores: dict
    decisions: dict
    expert_sources: dict[str, list[dict]]
    history: list[dict]
    weights: dict
    has_pdf: bool


class Source(Identity):
    kind: Literal["analysis", "pdf"]
    name: str


class JobItem(Object):
    source: str
    input_id: str | None
    source_id: str | None
    report_id: str | None
    run: str | None
    state: str
    retry: Literal["ocr", "analyze"] | None
    error: str | None


class JobView(Object):
    id: str
    source: str
    mode: Literal["pipeline", "ocr", "analyze"]
    state: Literal["QUEUED", "RUNNING", "FAILED", "PARTIAL", "SUCCEEDED", "CANCELLED"]
    detail: str
    stage: str
    result: dict | None
    items: list[JobItem]


class Export(Identity):
    run: str
    revision: int
    created: str


class ReviewEvent(Object):
    event: str
    row_version: int


class Batch(BaseModel):
    events: list[ReviewEvent]
    saved: int


class Imported(BaseModel):
    imported: int
    skipped: int


class Segments(Object):
    id: str
    total: int
    items: list[dict]
    offset: int


class Verification(Object):
    id: str
    fields: dict


class Validation(Object):
    run: str


class Preview(Object):
    mode: str
    verified: bool
    scores: dict


class PageText(Object):
    geometry: dict
    rows: list[dict]
