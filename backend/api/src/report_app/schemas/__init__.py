from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Metadata(Body):
    company: str = Field(pattern=r"^[A-Za-z0-9.-]{1,15}$")
    year: int = Field(strict=True, ge=1900, le=2099)
    company_name: str | None = Field(None, min_length=1, max_length=200)
    industry: str | None = Field(default=None, min_length=1)
    industry_source: str | None = Field(default=None, min_length=1)


class Job(Body):
    mode: Literal["analyze", "ocr", "pipeline"] = "analyze"
    source: str
    version: str = "provisional"
    company: str | None = None
    year: int | None = Field(None, ge=1900, le=2099)
    company_name: str | None = Field(None, min_length=1, max_length=200)
    industry: Literal["NH", "CN", "SX", "UNKNOWN"] = "UNKNOWN"
    industry_source: str | None = Field(None, min_length=1, max_length=300)


class TextPreview(Body):
    text: str = Field(min_length=1, max_length=600000)
    year: int = Field(strict=True, ge=1900, le=2099)
    industry: Literal["NH", "CN", "SX", "UNKNOWN"] = "UNKNOWN"


class Transcription(Body):
    page: int = Field(ge=1)
    region: list[float] | None = Field(
        default=None,
        min_length=4,
        max_length=4,
        description="x1,y1,x2,y2 được chuẩn hóa theo ảnh trang, góc trên trái",
    )
    text: str = Field(min_length=1, max_length=5000)


class Review(Body):
    code: str
    score: int | None = Field(ge=0, le=3, strict=True)
    reviewer: str = Field(min_length=1, max_length=100)
    reason: str = Field(min_length=1, max_length=4000)
    evidence: list[str] = Field(default_factory=list, max_length=20)
    transcription: Transcription | None = None
    coverage_checked: bool = False
    row_version: int = Field(ge=0)


class ReviewBatch(Body):
    reviews: list[Review] = Field(min_length=1, max_length=18)


class Run(Body):
    run: str


class VersionedRun(Run):
    revision: int = Field(strict=True, ge=0)


class Selection(Body):
    ids: list[str]
    survey: bool = False


class Freeze(Selection):
    preview_id: str | None = None
    version: str
    reviewer: str


class Blind(Body):
    id: str
    rater: str


class Adjudication(Body):
    id: str
    reviewer: str = Field(min_length=1)
    values: dict


class Register(Body):
    root: str
