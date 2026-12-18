import sys

import pymupdf
from report_app.core import BASE, Settings
from report_app.jobs import pipeline
from report_app.services import App

local = Settings()
a = App(
    Settings(
        isolated=True,
        OCR_REPO_ROOT=local.ocr,
        OCR_CPU_PYTHON=local.python,
        DATA_ROOT=BASE.parent / ".tmp/gpu-smoke",
    )
)
p = a.s.pdf / "TEST_Baocaothuongnien_2024.pdf"
if not p.exists():
    with pymupdf.open() as d:
        pg = d.new_page()
        f = a.s.ocr / "assets/fonts/NotoSans-Regular.ttf"
        pg.insert_font(fontname="fixture", fontfile=str(f))
        for i, t in enumerate(
            [
                "BÁO CÁO THỬ NGHIỆM 2024",
                "Công ty đã đưa hệ thống ERP vào vận hành tại các nhà máy.",
                "Công ty đã phê duyệt danh mục dự án chuyển đổi số năm 2024.",
                "Đến cuối kỳ chưa giải ngân.",
                "Dữ liệu giả lập để kiểm thử luồng xử lý trên máy cục bộ.",
            ]
        ):
            pg.insert_text((50, 60 + 52 * i), t, fontname="fixture", fontsize=13)
        d.save(p)
run = sys.argv[1]
try:
    partial = "--partial" in sys.argv
    source = p
    if partial:
        source = a.s.pdf / "partial"
        source.mkdir(exist_ok=True)
        for i in ("A", "B"):
            dst = source / f"TEST{i}_Baocaothuongnien_2024.pdf"
            if not dst.exists():
                with pymupdf.open(p) as d:
                    d[0].insert_text((50, 400), "Fixture " + i)
                    d.save(dst)
        bad = source / "TESTC_Baocaothuongnien_2024.pdf"
        if not bad.exists():
            bad.write_bytes(b"Invalid PDF for the partial batch test")
    result = pipeline(a, source, a.s.raw / run, run, progress=lambda t: print(t, flush=True))
    print(result)
    assert len(result["ids"]) == (2 if partial else 1)
    assert len(result["errors"]) == int(partial)
    for rid in result["ids"]:
        doc = a.detail(rid)
        print(
            doc["company"],
            doc["ocr_status"],
            doc["scores"]["ST2"]["score"],
            doc["scores"]["IN2"]["score"],
        )
finally:
    a.close()
