"""Serve a fresh browser fixture with real DTI scoring and no OCR processes."""

import os
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from unittest.mock import patch

import pymupdf
import uvicorn
from dti_engine.contracts import MAPPING, norm
from fastapi.responses import JSONResponse
from report_app import main, services
from report_app.core import BASE, Settings, digest, inside, sha
from report_app.jobs import Jobs
from report_app.persistence import connection

RUN = "gd0_synthetic"
COMPANIES = ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF", "GGG", "HHH", "III", "JJJ")
SAMPLE = "synthetic01"
BOX = [32, 90, 560, 165]
ERP = "Công ty đã đưa hệ thống ERP vào vận hành."
PDF_LOCK = Lock()


def lines(company):
    """One paragraph per page, including enough pages for pagination and noise filters."""
    if company == "TEST":
        return [ERP]
    if company not in ("AAA", "BBB"):
        return [f"Báo cáo mô phỏng của đơn vị {company}."]
    pages = [f"Thông tin mô phỏng tại trang {n}." for n in range(1, 49)]
    pages[0] = "Công ty đã đưa vào vận hành hệ thống tự động hóa."
    pages[1] = "Công ty đã đưa vào vận hành kho dữ liệu."
    pages[2] = "Công ty đã đưa vào vận hành kênh bán hàng trực tuyến."
    if company == "AAA":
        pages[23] = (
            "Công ty đã phê duyệt danh mục dự án số và đang giải ngân cho hệ thống ERP, "
            "công ty đã đưa hệ thống ERP vào vận hành!"
        )
    else:
        pages[23] = ERP
        for n in range(3, 9):
            pages[n] = f"Tự động hóa tại khu vực {n}."
        pages[47] = "Hợp đồng thuê tài chính số SYNTH123, khấu hao."
    return pages


def native(text):
    # A deliberate punctuation discrepancy exercises the two-source diff.
    return text.replace("!", ".")


def fixture_pdf(path, company):
    with pymupdf.open() as pdf:
        for n, text in enumerate(lines(company), 1):
            page = pdf.new_page(width=600, height=800)
            page.insert_text((32, 50), f"SYNTHETIC / {company} / {n}", fontsize=16)
            page.insert_htmlbox(BOX, native(text))
        pdf.save(path, garbage=4, deflate=True, no_new_id=True)


def keywords(texts):
    for term in MAPPING:
        citations = [
            dict(page_number=n, citation_keyword=term)
            for n, text in enumerate(texts, 1)
            if term.casefold() in text.casefold()
        ]
        yield dict(name=term, count=len(citations), citations=citations)


class SyntheticBridge:
    """Only expose the generated batch and the one-document job source."""

    def __init__(self, settings):
        self.s = settings
        self.root = settings.data / "fixtures"

    def cancellation(self, stop):
        return nullcontext()

    def close(self):
        pass

    def discover(self, path):
        for company in (*getattr(self.s, "demo_companies", COMPANIES), "TEST"):
            folder = self.root / (SAMPLE if company == "TEST" else company)
            if path == folder or (path == self.root and company != "TEST"):
                yield dict(id=company, name=f"{company}_Synthetic_2020.pdf", folder=folder)

    def verify(self, row, roots):
        texts = lines(row["id"])
        path = inside(self.s.pdf / row["name"], [self.s.pdf])
        info = dict(
            original=str(path),
            source=str(inside(row["folder"], roots)),
            sha=sha(path),
            receipt=digest([RUN, row["id"], texts]),
            keywords=list(keywords(texts)),
            approved=[],
            pages=len(texts),
            ocr_status="NEEDS_REVIEW",
        )
        pages, chunks = [], []
        for n, text in enumerate(texts, 1):
            key = f"p{n}"
            item = dict(id=key, source_id=key, bbox=BOX, text_raw=text, text_corrected=text)
            pages.append(
                dict(
                    page=n,
                    width=600,
                    height=800,
                    coordinate_space="pdf_points_top_left",
                    transforms=[],
                    items=[item],
                )
            )
            chunks.append(
                dict(
                    chunk_id=key,
                    section_id=key,
                    spans=[dict(block_ids=[key], page=n, bbox=BOX)],
                    type="paragraph",
                    text_raw=text,
                    text_corrected=text,
                    needs_review=False,
                )
            )
        return info, dict(chunks=chunks, tables=[]), dict(pages=pages), {}

    def ask(self, op, **args):
        if op != "page_texts":
            raise ValueError("Unsupported synthetic operation")
        path = inside(args["pdf"], [self.s.pdf])
        texts = lines(path.name.split("_")[0])
        return {key: (native(texts[g["page"] - 1]), True) for key, g, _ in args["regions"]}

    def render(self, info, path, geometry, bbox=None, crop="context", dpi=144):
        # Render only the fixture produced above. PyMuPDF calls must be serialized.
        with PDF_LOCK, pymupdf.open(inside(path, [self.s.pdf])) as pdf:
            page = pdf[geometry["page"] - 1]
            return page.get_pixmap(clip=bbox, dpi=dpi).tobytes("png"), True


class AnalysisJobs(Jobs):
    def submit(self, request):
        if request["mode"] != "analyze":
            raise ValueError("Chế độ CPU chỉ phân tích nguồn có sẵn. OCR mới cần GPU và model.")
        return super().submit(request)


def make_settings(root: Path):
    settings = Settings(
        isolated=True,
        DATA_ROOT=root / "data",
        OCR_REPO_ROOT=root / "disabled",
        OCR_CPU_PYTHON=root / "disabled/python",
        API_PORT="8071",
    )
    settings.sources.append(settings.data / "fixtures")
    if dist := os.getenv("GD0_WEB_DIST"):
        if not Path(dist).is_absolute():
            raise ValueError("GD0_WEB_DIST must be absolute")
        settings.web = Path(dist).resolve(strict=True)
    return settings


def seed(settings):
    root = settings.data / "fixtures"
    root.mkdir()
    for company in (*getattr(settings, "demo_companies", COMPANIES), "TEST"):
        (root / (SAMPLE if company == "TEST" else company)).mkdir()
        fixture_pdf(settings.pdf / f"{company}_Synthetic_2020.pdf", company)
    (root / SAMPLE / "result.md").write_text(ERP, encoding="utf-8")
    with patch.object(services, "Bridge", SyntheticBridge):
        app = services.App(settings)
    try:
        result = app.analyze([root], RUN)
        if result["errors"] or len(result["ids"]) != len(getattr(settings, "demo_companies", COMPANIES)):
            raise RuntimeError(result)
        return result
    finally:
        app.close()


def build_app(settings):
    with patch.object(services, "Bridge", SyntheticBridge), patch.object(main, "Jobs", AnalysisJobs):
        app = main.create_app(settings, phase2=os.getenv("DTI_PHASE2") == "1")

    @app.middleware("http")
    async def fixture_only(request, call_next):
        if request.url.path == "/__gd0__":
            return JSONResponse({"fixture": "synthetic-v1"})
        if request.method == "GET" and request.url.path == "/__gd0__/exposure":
            # Observe the synthetic store without invoking a detail endpoint that records a view.
            reviewer = norm(request.query_params.get("reviewer", ""))
            with connection(settings) as db:
                rows = db.execute(
                    """SELECT DISTINCT r.company FROM reports r JOIN exposure e ON e.sha = r.sha
                       WHERE e.rater = ? ORDER BY r.company""",
                    (reviewer,),
                )
                return JSONResponse({"companies": [row[0] for row in rows]})
        if request.url.path.rstrip("/") in {"/api/v1/documents/upload", "/api/v1/documents/register"}:
            return JSONResponse({"detail": "Synthetic inputs only"}, status_code=403)
        return await call_next(request)

    return app


if __name__ == "__main__":
    scratch = BASE.parent / ".tmp"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=scratch, prefix="browser-") as folder:
        settings = make_settings(Path(folder))
        if not (settings.web / "index.html").is_file():
            raise FileNotFoundError("Build the frontend before running browser tests")
        seed(settings)
        uvicorn.run(build_app(settings), host=settings.host, port=settings.port)
