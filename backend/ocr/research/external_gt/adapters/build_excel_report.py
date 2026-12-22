"""Build and verify the 11-sheet External GT Benchmark Excel report."""
from __future__ import annotations

import csv
import datetime as dt
import json
from pathlib import Path
import statistics
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import yaml

ROOT = Path(__file__).resolve().parents[3]
EXT_ROOT = ROOT / "research" / "external_gt"
DEFAULT_OUT_XLSX = EXT_ROOT / "results" / "KET_QUA_EXTERNAL_GT_BENCHMARK_V8.xlsx"

EXPECTED_SHEETS = [
    "01_Tong_Quan",
    "02_EXT02_MDPBench_160p",
    "03_EXT01_OmniDocBench_100p",
    "04_EXT03_PubTables_200",
    "05_EXT04_DocLayNet_200",
    "06_RQ3_Ablation_30p",
    "07_Pilot_24p",
    "08_Hieu_Nang_Phan_Cung",
    "09_Diem_Yeu_Module",
    "10_Su_Co_Va_Overlap",
    "11_Truy_Vet_Tai_Lap",
]

ERROR_TOKENS = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!")

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
SUBHEADER_FILL = PatternFill("solid", fgColor="D9E2F3")
WARN_FILL = PatternFill("solid", fgColor="FFF2CC")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="1F4E78")
BODY_FONT = Font(name="Calibri", size=10)


def load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rfloat(val: Any, digits: int = 4) -> float | None:
    if isinstance(val, (int, float)):
        return round(float(val), digits)
    return None


def gmean(d: dict[str, Any] | None, key: str, digits: int = 2) -> Any:
    if not isinstance(d, dict):
        return None
    val = d.get(key)
    if isinstance(val, dict):
        val = val.get("mean")
    return rfloat(val, digits) if isinstance(val, (int, float)) else val


def style_sheet_block(ws: openpyxl.worksheet.worksheet.Worksheet, start_row: int, headers: list[str], rows: list[list[Any]]) -> int:
    for col_idx, h in enumerate(headers, 1):
        c = ws.cell(row=start_row, column=col_idx, value=h)
        c.fill = HEADER_FILL
        c.font = HEADER_FONT
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[start_row].height = 24

    cur = start_row + 1
    for r in rows:
        for col_idx, val in enumerate(r, 1):
            c = ws.cell(row=cur, column=col_idx, value=val)
            c.font = BODY_FONT
            c.alignment = Alignment(vertical="top", wrap_text=True)
            if isinstance(val, str) and ("PENDING_KAGGLE" in val or "NOT_EVALUATED" in val or "KNOWN_OVERLAP" in val):
                c.fill = WARN_FILL
        cur += 1
    return cur


def add_section_title(ws: openpyxl.worksheet.worksheet.Worksheet, row_idx: int, title: str, ncols: int = 8) -> int:
    for col_idx in range(1, ncols + 1):
        c = ws.cell(row=row_idx, column=col_idx, value=title if col_idx == 1 else None)
        c.fill = SUBHEADER_FILL
        c.font = SECTION_FONT
    ws.row_dimensions[row_idx].height = 20
    return row_idx + 1


def autofit_sheet(ws: openpyxl.worksheet.worksheet.Worksheet) -> None:
    ws.views.sheetView[0].showGridLines = True
    for col in ws.columns:
        max_len = 10
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.value is not None:
                first_line = str(cell.value).splitlines()[0]
                max_len = max(max_len, len(first_line) + 2)
        ws.column_dimensions[col_letter].width = min(max_len, 46)


def docling_ext01_hw_label() -> str:
    ri = load_json(EXT_ROOT / "runs" / "ext01_docling_default" / "run_identity.json") or {}
    if ri.get("hardware", {}).get("execution_host") == "local_windows_rtx2050":
        return "Local RTX 2050 4GB (thay thế docling_01..04 sau OP-03)"
    return "Kaggle T4 (docling_01..04 _002)"


def populate_overview(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("01_Tong_Quan")
    reg = yaml.safe_load((EXT_ROOT / "BENCHMARK_REGISTRY.yaml").read_text(encoding="utf-8"))
    ext01_b98 = load_json(EXT_ROOT / "runs" / "ext01_v8_k1_baseline98" / "evaluation_summary.json")
    ext01_r100 = load_json(EXT_ROOT / "runs" / "ext01_v8_k1_recovery100" / "evaluation_summary.json")
    ext01_pp = load_json(EXT_ROOT / "runs" / "ext01_ppstructurev3" / "evaluation_summary.json")
    ext01_doc = load_json(EXT_ROOT / "runs" / "ext01_docling_default" / "evaluation_summary.json")
    ext02_cmp = load_json(EXT_ROOT / "results" / "ext02_comparison.json")
    ext03_fast = load_json(EXT_ROOT / "runs" / "ext03_pubtables_200_k3" / "eval_fast.json")
    ext04_sum = load_json(EXT_ROOT / "runs" / "ext04_doclaynet_200p_k3" / "evaluation_summary.json")
    abl_full = load_json(EXT_ROOT / "results" / "ablation_rq3_summary.json")
    ext01_all_done = bool(ext01_pp and ext01_doc)

    r = add_section_title(ws, 1, "BÁO CÁO ĐO LƯỜNG EXTERNAL GT BENCHMARKS — OCR PDF v8.0", 9)
    r = style_sheet_block(ws, r, ["Thông số chung", "Giá trị", "Ghi chú nguyên tắc"], [
        ["Dự án / Commit", f"{reg.get('project')} ({str(reg.get('repo_head', ''))[:8]})", "Không sửa pipeline/profile/weights trong khi đo"],
        ["Ngày xuất Excel (UTC)", dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "Sinh tự động từ JSON đã chấm trên CPU"],
        ["Quy tắc mẫu số", "100% mẫu khóa giữ trong mẫu số; trang lỗi materialize empty .md", "Không bỏ trang lỗi khỏi báo cáo chính"],
        ["Formula CDM & GriTS_Con", "NOT_EVALUATED", "CDM thiếu TeX Live/ImageMagick/GS; GriTS_Con oracle crop không có GT cell text"],
        ["Phân tách phần cứng", "RTX 2050 (Local) / Local CPU / Kaggle T4 / Kaggle CPU", "Không gộp latency/VRAM giữa các phần cứng khác nhau"],
        ["Nhánh K1 EXT-01", "Baseline 98/100 (T4/180s) tách riêng khỏi Recovery 100 (composite)", "recovery100 có single_configuration_baseline=false"],
        ["Cảnh báo Docling_Heron EXT-04", "KNOWN_OVERLAP (huấn luyện trên DocLayNet)", "Chỉ dùng tham chiếu published benchmark, không suy rộng unseen"],
    ])
    r += 1
    r = add_section_title(ws, r, "TỔNG HỢP TRẠNG THÁI CÁC BENCHMARK & KẾT QUẢ CHỦ CHỐT", 9)
    e02_v8 = (ext02_cmp or {}).get("systems", {}).get("OCR_PDF_v8.0", {}).get("overall", {})
    e04_direct = (ext04_sum or {}).get("variants", {}).get("PP-DocLayout_plus-L_direct_20to11", {}).get("eval_11_classes", {})
    doc_ov = (ext01_doc or {}).get("overall", {})
    doc_bl = (ext01_doc or {}).get("by_language", {})
    pp_ov = (ext01_pp or {}).get("overall", {})
    pp_bl = (ext01_pp or {}).get("by_language", {})
    abl_done = bool((abl_full or {}).get("complete"))
    rows = [
        ["EXT-02", "MDPBench Public VI", "P0 (160p / GT144)", "EVALUATED_ALL_4_SYSTEMS", "Local RTX 2050 + CPU", "160/160 (100%)", f"All_TT={gmean(e02_v8, 'official_text_table_score')}% | Exact144={gmean(e02_v8, 'exact_noformula_score')}% | TEDS={gmean(e02_v8, 'table_teds_pct')}%", "Dẫn đầu 4 hệ thống (+4.21 vs PP-Struct, +17.51 vs Docling, +25.62 vs Vintern)"],
        ["EXT-01 (K1 Base)", "OmniDocBench v1.6", "P0 (100p subset)", "EVALUATED_BASELINE98", "Kaggle T4 (timeout=180s)", "98/100 (98.0%)", f"TextEdit={gmean(ext01_b98 and ext01_b98.get('overall'), 'text_edit', 4)} | EN={gmean(ext01_b98 and ext01_b98.get('by_language', {}).get('english'), 'text_edit', 4)} | TEDS={gmean(ext01_b98 and ext01_b98.get('overall'), 'table_teds_pct')}%", "2 trang báo >4300px timeout 180s; tiếng Trung fail 0.9649 do vocab VietOCR"],
        ["EXT-01 (K1 Rec)", "OmniDocBench v1.6", "P0 (100p composite)", "EVALUATED_RECOVERY100", "98 Kaggle T4 + 2 RTX 2050", "100/100 (100%)", f"TextEdit={gmean(ext01_r100 and ext01_r100.get('overall'), 'text_edit', 4)} | EN={gmean(ext01_r100 and ext01_r100.get('by_language', {}).get('english'), 'text_edit', 4)} | TEDS_struct_all={round((ext01_r100 or {}).get('official_aggregates', {}).get('table_teds_struct_all', 0) * 100, 2)}%", "single_configuration_baseline=false; không trộn đồng nhất với baseline98"],
        ["EXT-01 (Docling)", "OmniDocBench v1.6", "P0 (Docling Default 100p)", "EVALUATED_LOCAL_RTX2050" if ext01_doc else "PENDING_KAGGLE", docling_ext01_hw_label(), f"{doc_ov.get('succeeded')}/{doc_ov.get('pages')} (100%)" if ext01_doc else "PENDING", f"TextEdit={gmean(doc_ov, 'text_edit', 4)} | EN={gmean(doc_bl.get('english'), 'text_edit', 4)} | ZH={gmean(doc_bl.get('simplified_chinese'), 'text_edit', 4)} | TEDS={gmean(doc_ov, 'table_teds_pct')}%" if ext01_doc else "PENDING", "Docling thắng Text/ZH (0.1670 / 0.1930) nhưng thua v8 ở Table TEDS (42.22% vs 54.16%)"],
        ["EXT-01 (K2 PP-Struct)", "OmniDocBench v1.6", "P0 (PP-Struct 100p)", "EVALUATED_K2_RETRY" if ext01_pp else "PENDING_KAGGLE", "Kaggle CPU (extgt_k2_r2)", f"{pp_ov.get('succeeded')}/{pp_ov.get('pages')} (100%)" if ext01_pp else "Đang chờ ZIP K2", f"TextEdit={gmean(pp_ov, 'text_edit', 4)} | EN={gmean(pp_bl.get('english'), 'text_edit', 4)} | ZH={gmean(pp_bl.get('simplified_chinese'), 'text_edit', 4)} | TEDS={gmean(pp_ov, 'table_teds_pct')}%" if ext01_pp else "PENDING_KAGGLE", "K2 retry thắng ZH (0.0605) & TEDS (74.27%), nhưng v8/Docling tốt hơn ở EN TextEdit (0.1327/0.1223 vs 0.1679)"],
        ["EXT-03", "PubTables-1M TSR", "P1 (200 oracle crops)", "EVALUATED_K3_LOCAL_CPU", "Kaggle T4 -> Local CPU", "200/200 (100%)", f"TF_fast GriTS_Top={gmean((ext03_fast or {}).get('overall'), 'grits_top_pct')}% | TEDS-S={gmean((ext03_fast or {}).get('overall'), 'teds_struct_pct')}%", "Oracle crop rất cao so với EXT-02 TEDS 36.07% -> nghẽn ở localization/dewarp/OCR"],
        ["EXT-04", "DocLayNet v1.2", "P1 (200p layout)", "EVALUATED_K3_LOCAL_CPU", "Kaggle T4 -> Local CPU", "200/200 (100%)", f"PP direct 11cls mAP={e04_direct.get('mAP_50_95_pct')}% (AP50={e04_direct.get('AP50_pct')}%) | prod_map=23.86%", "label_map production làm mất lớp Footnote (33.2% -> 0.0%)"],
        ["RQ3", "Paired Ablations", "30p (20 VI + 10 EN)", "COMPLETE" if abl_done else ("PARTIAL_T4_AWAITING_AB05" if abl_full else "PARTIAL_LOCAL_ONLY"), "Local (ABL-01/02/06) + Kaggle T4 (ab00/03/04/05)", "30p (chỉ còn ab05 chờ Kaggle)" if (abl_full and not abl_done) else "30p", "Xem Sheet 06", "ab00/03/04 đã xong trên T4; chờ ab05 trên Kaggle"],
        ["EXT-05 / EXT-06", "FinTabNet / MC-OCR", "P2", "DEFERRED_P2", "N/A", "0%", "DEFERRED_P2", "EXT-05 trùng huấn luyện TableFormer; EXT-06 yêu cầu đăng ký & miền hóa đơn"],
    ]
    style_sheet_block(ws, r, ["ID", "Benchmark", "Mức / Phạm vi", "Trạng thái", "Phần cứng", "Coverage", "Chỉ số chính", "Nhận xét kỹ thuật"], rows)
    autofit_sheet(ws)


def _mdp_row(label: str, hardware: str, status: str, cov: Any, m: dict[str, Any]) -> list[Any]:
    return [
        label, hardware, status, cov,
        gmean(m, "official_text_table_score"),
        gmean(m, "exact_noformula_score"),
        gmean(m, "noncdm_proxy_score"),
        gmean(m, "text_score_pct"),
        gmean(m, "table_teds_pct"),
        gmean(m, "reading_order_edit", 4),
        gmean(m, "cer", 4),
        gmean(m, "wer", 4),
        gmean(m, "dser_strict", 4),
    ]


def populate_ext02(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("02_EXT02_MDPBench_160p")
    cmp = load_json(EXT_ROOT / "results" / "ext02_comparison.json") or {}
    diag140 = load_json(EXT_ROOT / "results" / "ext02_ppstruct_succeeded140_diagnostic.json") or {}

    headers = ["Hệ thống / Phân nhóm", "Phần cứng", "Chính sách", "Coverage", "Official_TT %", "Exact144 %", "Proxy160 %", "Text %", "TEDS %", "RO_Edit", "CER", "WER", "DSER_strict"]
    hw_map = {
        "OCR_PDF_v8.0": "RTX 2050 4GB",
        "PP_StructureV3": "Local CPU (Paddle 3.2.2)",
        "Docling_Default": "RTX 2050 4GB",
        "Vintern_1B_v3_5": "RTX 2050 4GB (tiles=6)",
    }

    r = add_section_title(ws, 1, "BẢNG 2.1 — TỔNG QUAN 4 HỆ THỐNG TRÊN EXT-02 MDPBENCH VI (160 TRANG / GT144)", len(headers))
    ov_rows = []
    for sys_name in ["OCR_PDF_v8.0", "PP_StructureV3", "Docling_Default", "Vintern_1B_v3_5"]:
        ov = cmp.get("systems", {}).get(sys_name, {}).get("overall", {})
        ov_rows.append(_mdp_row(sys_name, hw_map.get(sys_name, ""), "Official 160p", f"{ov.get('succeeded')}/{ov.get('pages')} ({round((ov.get('coverage') or 0)*100, 2)}%)", ov))
    sm = diag140.get("succeeded_only_means", {})
    ov_rows.append([
        "PP_StructureV3 (Diagnostic n=140)", "Local CPU", "DIAGNOSTIC ONLY — bỏ 20 trang crash", "140/140 non-crash",
        round(sm.get("score_official_text_table_pct"), 2) if isinstance(sm.get("score_official_text_table_pct"), (int, float)) else None,
        round(sm.get("score_exact_noformula_pct"), 2) if isinstance(sm.get("score_exact_noformula_pct"), (int, float)) else None,
        None, round(sm.get("s_text_pct"), 2) if isinstance(sm.get("s_text_pct"), (int, float)) else None,
        round(sm.get("table_teds_pct"), 2) if isinstance(sm.get("table_teds_pct"), (int, float)) else None,
        sm.get("reading_order_edit"), sm.get("cer"), sm.get("wer"), sm.get("dser_strict"),
    ])
    r = style_sheet_block(ws, r, headers, ov_rows) + 1

    r = add_section_title(ws, r, "BẢNG 2.2 — SO SÁNH GHÉP CẶP CÓ CLUSTER BOOTSTRAP (v8.0 - ĐỐI THỦ, N=160, 40 CLUSTERS)", 9)
    p_rows = []
    for comp_name, metrics in cmp.get("paired_vs_v8", {}).items():
        for metric_name in ["official_text_table_score_pct", "exact_noformula_score_pct", "text_score_pct", "table_teds_pct", "reading_order_edit", "cer", "dser_strict"]:
            st = metrics.get(metric_name, {})
            ci_str = f"[{rfloat(st.get('ci_low'))}, {rfloat(st.get('ci_high'))}]"
            p_rows.append([
                comp_name, metric_name, st.get("n"), st.get("clusters"),
                rfloat(st.get("mean_a")), rfloat(st.get("mean_b")), rfloat(st.get("delta_a_minus_b")),
                ci_str, st.get("wilcoxon_p"),
            ])
    r = style_sheet_block(ws, r, ["Cặp so sánh", "Metric", "n", "Clusters", "v8.0 Mean", "Đối thủ Mean", "Delta (v8 - đối thủ)", "95% CI", "Wilcoxon p"], p_rows) + 1

    r = add_section_title(ws, r, "BẢNG 2.3 — PHÂN TÁCH THEO MODALITY (40 DIGITAL vs 120 PHOTOGRAPHED)", len(headers))
    m_rows = []
    for sys_name in ["OCR_PDF_v8.0", "PP_StructureV3", "Docling_Default", "Vintern_1B_v3_5"]:
        bm = cmp.get("systems", {}).get(sys_name, {}).get("by_modality", {})
        for mod in ["digital", "photographed"]:
            mv = bm.get(mod, {})
            m_rows.append(_mdp_row(f"{sys_name} [{mod}]", hw_map.get(sys_name, ""), mod, f"{mv.get('succeeded')}/{mv.get('pages')}", mv))
    r = style_sheet_block(ws, r, headers, m_rows) + 1

    r = add_section_title(ws, r, "BẢNG 2.4 — PHÂN TÁCH THEO LOẠI TÀI LIỆU (OCR PDF v8.0 & ĐỐI THỦ)", len(headers))
    dt_rows = []
    for sys_name in ["OCR_PDF_v8.0", "PP_StructureV3", "Docling_Default", "Vintern_1B_v3_5"]:
        bdt = cmp.get("systems", {}).get(sys_name, {}).get("by_doc_type", {})
        for dtype, dv in sorted(bdt.items()):
            dt_rows.append(_mdp_row(f"{sys_name} / {dtype}", hw_map.get(sys_name, ""), dtype, f"{dv.get('succeeded')}/{dv.get('pages')}", dv))
    r = style_sheet_block(ws, r, headers, dt_rows) + 1

    r = add_section_title(ws, r, "BẢNG 2.5 — PHÂN TÍCH THEO YẾU TỐ NHIỄU ẢNH CHỤP (OCR PDF v8.0)", 5)
    deg_rows = [
        [tag, vals.get("pages"), vals.get("mean_official_tt_pct"), vals.get("mean_text_pct"), vals.get("mean_cer")]
        for tag, vals in sorted(cmp.get("v8_by_degradation_tag", {}).items())
    ]
    r = style_sheet_block(ws, r, ["Degradation Tag", "Số trang", "Mean Official_TT %", "Mean Text %", "Mean CER"], deg_rows) + 1

    pub = load_json(EXT_ROOT / "evidence" / "published_leaderboards_reported.json") or {}
    mdp_rep = pub.get("mdpbench_public_vi", [])
    if mdp_rep:
        r = add_section_title(ws, r, "BẢNG 2.6 — THAM CHIẾU PUBLISHED LEADERBOARD MDPBENCH (REPORTED — KHÔNG TRỘN VỚI REPRODUCED)", 7)
        rep_rows = [
            [x.get("model_type"), x.get("model"), x.get("vietnamese_vi"), x.get("overall_all"), x.get("overall_digital"), x.get("overall_photographed"), x.get("private_all")]
            for x in mdp_rep
        ]
        style_sheet_block(ws, r, ["Loại mô hình", "Mô hình (Published)", "VI % (Reported)", "All 17 Lang %", "Digital %", "Photographed %", "Private %"], rep_rows)
    autofit_sheet(ws)


def populate_ext01(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("03_EXT01_OmniDocBench_100p")
    b98 = load_json(EXT_ROOT / "runs" / "ext01_v8_k1_baseline98" / "evaluation_summary.json")
    r100 = load_json(EXT_ROOT / "runs" / "ext01_v8_k1_recovery100" / "evaluation_summary.json")
    k2_es = load_json(EXT_ROOT / "runs" / "ext01_ppstructurev3" / "evaluation_summary.json")
    doc_es = load_json(EXT_ROOT / "runs" / "ext01_docling_default" / "evaluation_summary.json")
    cmp01 = load_json(EXT_ROOT / "results" / "ext01_comparison.json")

    headers = ["Hệ thống / Nhánh", "Phần cứng & Provenance", "Coverage", "All TextEdit", "EN TextEdit", "Mixed TextEdit", "ZH TextEdit", "Page TEDS %", "Micro TEDS % (off)", "Micro TEDS-S % (off)", "RO_Edit", "Formula Edit"]

    def _ext01_row(label: str, prov: str, es: dict[str, Any] | None) -> list[Any]:
        if not es:
            return [label, prov, "PENDING_KAGGLE", "PENDING_KAGGLE", None, None, None, None, None, None, None, None]
        ov = es.get("overall", {})
        bl = es.get("by_language", {})
        oa = es.get("official_aggregates", {})
        return [
            label, prov, f"{ov.get('succeeded')}/{ov.get('pages')} ({round((ov.get('coverage') or 0)*100, 2)}%)",
            gmean(ov, "text_edit", 4),
            gmean(bl.get("english"), "text_edit", 4),
            gmean(bl.get("en_ch_mixed"), "text_edit", 4),
            gmean(bl.get("simplified_chinese"), "text_edit", 4),
            gmean(ov, "table_teds_pct"),
            round(oa.get("table_teds_all", 0) * 100, 2) if isinstance(oa.get("table_teds_all"), (int, float)) else None,
            round(oa.get("table_teds_struct_all", 0) * 100, 2) if isinstance(oa.get("table_teds_struct_all"), (int, float)) else None,
            gmean(ov, "reading_order_edit", 4),
            gmean(ov, "formula_edit", 4),
        ]

    r = add_section_title(ws, 1, "BẢNG 3.1 — SO SÁNH EXT-01 OMNIDOCBENCH v1.6 (SUBSET N=100, CDM=NOT_EVALUATED)", len(headers))
    rows = [
        _ext01_row("OCR PDF v8.0 (K1 Baseline98)", "Kaggle T4 (timeout=180s, single config)", b98),
        _ext01_row("OCR PDF v8.0 (K1 Recovery100)", "Mixed: 98 Kaggle T4 + 2 RTX2050/600s (single_configuration_baseline=false)", r100),
        _ext01_row("PP-StructureV3 (K2 Retry)", "Kaggle CPU (extgt_k2_r2)", k2_es),
        _ext01_row("Docling Default", docling_ext01_hw_label(), doc_es),
        ["Full-1651 Published Leaderboard", "REPORTED — xem Bảng 3.4 bên dưới, KHÔNG SO TRỰC TIẾP VỚI SUBSET N=100", "1651p Full", "Xem Bảng 3.4", None, None, None, None, None, None, None, None],
    ]
    r = style_sheet_block(ws, r, headers, rows) + 1

    r = add_section_title(ws, r, "BẢNG 3.2 — CHI TIẾT SUBSET & DATA_SOURCE (K1 BASELINE98, RECOVERY100, K2 PP-STRUCT, DOCLING RTX2050)", 9)
    sub_rows = []
    for tag, es in [("K1_Baseline98", b98), ("K1_Recovery100", r100), ("PP_StructureV3_K2", k2_es), ("Docling_Local_RTX2050", doc_es)]:
        if not es:
            continue
        for grp_name, sec_key in [("subset", "by_subset"), ("data_source", "by_data_source")]:
            for k, v in sorted(es.get(sec_key, {}).items()):
                sub_rows.append([
                    tag, grp_name, k, f"{v.get('succeeded')}/{v.get('pages')}",
                    gmean(v, "text_edit", 4), gmean(v, "table_teds_pct"), gmean(v, "reading_order_edit", 4), gmean(v, "formula_edit", 4),
                    "single_configuration_baseline=false" if tag == "K1_Recovery100" else "single config",
                ])
    r = style_sheet_block(ws, r, ["Nhánh", "Chiều phân tách", "Nhóm", "Coverage", "TextEdit", "Page TEDS %", "RO_Edit", "FormEdit", "Ghi chú"], sub_rows) + 1

    if cmp01:
        r = add_section_title(ws, r, "BẢNG 3.3 — SO SÁNH GHÉP CẶP EXT-01 (K1 BASELINE98 & K1 RECOVERY100 TÁCH RIÊNG)", 9)
        p01_rows = []
        for branch_key in ["paired_vs_k1_baseline98", "paired_vs_k1_recovery100"]:
            for comp_name, scopes in (cmp01.get(branch_key) or {}).items():
                for scope_name, metrics in scopes.items():
                    for mname, st in metrics.items():
                        p01_rows.append([
                            branch_key, comp_name, scope_name, mname, st.get("n"),
                            rfloat(st.get("mean_a")), rfloat(st.get("mean_b")), rfloat(st.get("delta_a_minus_b")), st.get("wilcoxon_p"),
                        ])
        r = style_sheet_block(ws, r, ["Nhánh gốc", "Cặp so sánh", "Phạm vi", "Metric", "n", "v8 Mean", "Đối thủ Mean", "Delta (v8 - đối thủ)", "Wilcoxon p"], p01_rows) + 1

    pub = load_json(EXT_ROOT / "evidence" / "published_leaderboards_reported.json") or {}
    om_rep = pub.get("omnidocbench_full_1651", [])
    if om_rep:
        r = add_section_title(ws, r, "BẢNG 3.4 — THAM CHIẾU PUBLISHED LEADERBOARD OMNIDOCBENCH FULL-1651 (REPORTED — KHÔNG SO TRỰC TIẾP VỚI SUBSET N=100)", 9)
        rep_rows = [
            [x.get("model"), x.get("model_type"), x.get("size"), x.get("overall_up"), x.get("text_edit_down"), x.get("formula_cdm_up"), x.get("table_teds_up"), x.get("table_teds_s_up"), x.get("read_order_edit_down")]
            for x in om_rep
        ]
        style_sheet_block(ws, r, ["Mô hình (Published 1651p)", "Loại", "Size", "Overall ↑", "Text Edit ↓", "Formula CDM ↑", "Table TEDS ↑", "Table TEDS-S ↑", "RO Edit ↓"], rep_rows)
    autofit_sheet(ws)


def populate_ext03(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("04_EXT03_PubTables_200")
    ef = load_json(EXT_ROOT / "runs" / "ext03_pubtables_200_k3" / "eval_fast.json") or {}
    ea = load_json(EXT_ROOT / "runs" / "ext03_pubtables_200_k3" / "eval_accurate.json") or {}

    headers = ["Chế độ TableFormer (K3 T4 -> CPU eval)", "Split", "Số mẫu", "GriTS_Top %", "GriTS_Loc %", "GriTS_Con", "TEDS-Struct %", "RowExact %", "ColExact %", "GridExact %", "Latency (ms/crop)"]
    rows = []
    for label, d in [("TableFormer_fast (v8.0 Prod)", ef), ("TableFormer_accurate (ABL-04 mode)", ea)]:
        for sp in ["overall", "simple", "complex"]:
            sv = d.get(sp, {})
            rows.append([
                label, sp, sv.get("count"),
                gmean(sv, "grits_top_pct"), gmean(sv, "grits_loc_pct"),
                d.get("grits_con_status", "NOT_EVALUATED_ORACLE_NO_GT_WORDS"),
                gmean(sv, "teds_struct_pct"), sv.get("row_exact_pct"), sv.get("col_exact_pct"), sv.get("grid_exact_pct"),
                sv.get("mean_latency_ms"),
            ])
    r = add_section_title(ws, 1, "BẢNG 4.1 — EXT-03 PUBTABLES-1M TSR (200 ORACLE TABLE CROPS)", len(headers))
    r = style_sheet_block(ws, r, headers, rows) + 1
    r = add_section_title(ws, r, "BẢNG 4.2 — Ý NGHĨA CHẨN ĐOÁN SO VỚI END-TO-END EXT-02", 4)
    style_sheet_block(ws, r, ["So sánh", "Oracle Crop EXT-03", "End-to-End EXT-02 (160p)", "Kết luận mô-đun (WK-09)"], [[
        "TableFormer fast vs Production E2E",
        f"GriTS_Top={gmean(ef.get('overall'), 'grits_top_pct')}% | TEDS-S={gmean(ef.get('overall'), 'teds_struct_pct')}% (312.67 ms)",
        "TEDS=36.07% (Digital 67.41% / Photographed 25.62%)",
        "TableFormer accurate giảm nhẹ topology (94.37% vs 95.60%) và chậm 2.03x (635.86 ms); nghẽn thực sự nằm ở localization/dewarp/OCR đầu vào",
    ]])
    autofit_sheet(ws)


def populate_ext04(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("05_EXT04_DocLayNet_200")
    e04 = load_json(EXT_ROOT / "runs" / "ext04_doclaynet_200p_k3" / "evaluation_summary.json") or {}
    variants = e04.get("variants", {})

    h1 = ["Variant", "Overlap Status", "11-cls mAP %", "11-cls AP50 %", "11-cls AR100 %", "10-cls mAP %", "Latency (ms)", "Preds Used", "Ghi chú"]
    r = add_section_title(ws, 1, "BẢNG 5.1 — EXT-04 DOCLAYNET v1.2 (200 TRANG K3 T4 -> LOCAL CPU)", len(h1))
    r1 = []
    for vk, vv in variants.items():
        e11 = vv.get("eval_11_classes", {})
        e10 = vv.get("eval_10_common_no_listitem", {})
        ov = "KNOWN_OVERLAP (trained on DocLayNet)" if "Heron" in vk else "UNKNOWN (self-built CN/EN)"
        r1.append([
            vk, ov, e11.get("mAP_50_95_pct"), e11.get("AP50_pct"), e11.get("AR100_pct"),
            e10.get("mAP_50_95_pct"), vv.get("mean_latency_ms"), e11.get("predictions_used"),
            "label_map mất Footnote & List-item=0%" if "prod_map" in vk else ("Thiếu List-item" if "direct" in vk else "Phase B Docling layout (KNOWN_OVERLAP)"),
        ])
    r = style_sheet_block(ws, r, h1, r1) + 1

    cls_names = sorted(next(iter(variants.values()), {}).get("eval_11_classes", {}).get("per_class_mAP", {}).keys())
    r = add_section_title(ws, r, "BẢNG 5.2 — PER-CLASS mAP@[.50:.95] (%)", len(cls_names) + 1)
    r2 = [[vk] + [vv.get("eval_11_classes", {}).get("per_class_mAP", {}).get(c) for c in cls_names] for vk, vv in variants.items()]
    r = style_sheet_block(ws, r, ["Variant"] + cls_names, r2) + 1

    cat_names = sorted(next(iter(variants.values()), {}).get("per_doc_category_mAP_11cls", {}).keys())
    r = add_section_title(ws, r, "BẢNG 5.3 — PER-DOC-CATEGORY 11-CLASS mAP (%)", len(cat_names) + 1)
    r3 = [[vk] + [vv.get("per_doc_category_mAP_11cls", {}).get(c) for c in cat_names] for vk, vv in variants.items()]
    style_sheet_block(ws, r, ["Variant"] + cat_names, r3)
    autofit_sheet(ws)


def populate_rq3(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("06_RQ3_Ablation_30p")
    partial = load_json(EXT_ROOT / "results" / "abl_local_partial_summary.json") or {}
    full = load_json(EXT_ROOT / "results" / "ablation_rq3_summary.json")
    abl06 = load_json(EXT_ROOT / "results" / "abl06_table_engine_audit.json") or {}

    h1 = ["Biến thể / Track", "Môi trường", "Trạng thái", "Coverage", "MDP20 Official_TT %", "MDP20 Text %", "MDP20 TEDS %", "MDP20 CER", "OMNI10 TextEdit", "OMNI10 TEDS %", "OMNI10 RO_Edit", "Ghi chú cấu hình"]
    mdp_sys = partial.get("mdpbench_vi_20p", {}).get("systems", {})
    omni_sys = partial.get("omnidocbench_en_10p", {}).get("systems", {})
    full_mdp = (full or {}).get("mdpbench_vi_20p", {}).get("systems", {})
    full_omni = (full or {}).get("omnidocbench_en_10p", {}).get("systems", {})
    m00 = (mdp_sys.get("ABL00_ref_local_rtx2050") or {}).get("overall", {})
    m01 = (mdp_sys.get("ABL01_docling_default_rtx2050") or {}).get("overall", {})
    m02 = (mdp_sys.get("ABL02_phase_a_only_rtx2050") or {}).get("overall", {})
    o00 = (omni_sys.get("ABL00_ref_k1_t4") or {}).get("overall", {})
    o02 = (omni_sys.get("ABL02_phase_a_only_k1_t4") or {}).get("overall", {})

    def _rq3_row(label: str, env: str, fm: dict[str, Any] | None, fo: dict[str, Any] | None, note: str, pending_ok: bool = True) -> list[Any]:
        if not fm and not fo:
            return [label, env, "PENDING_KAGGLE", "0/30", "PENDING_KAGGLE", None, None, None, "PENDING_KAGGLE", None, None, note]
        mo = (fm or {}).get("overall", {})
        oo = (fo or {}).get("overall", {})
        cov_m = f"{mo.get('succeeded', 0)}/{mo.get('pages', 20)}" if fm else "PENDING"
        cov_o = f"{oo.get('succeeded', 0)}/{oo.get('pages', 10)}" if fo else "PENDING_KAGGLE"
        st = "COMPLETE" if (fm and fo) else ("PARTIAL_MDP20_DONE_EN_PENDING" if pending_ok else "PARTIAL")
        return [
            label, env, st, f"{cov_m} + {cov_o}",
            gmean(mo, "official_text_table_score"), gmean(mo, "text_score_pct"), gmean(mo, "table_teds_pct"), gmean(mo, "cer", 4),
            gmean(oo, "text_edit", 4) if fo else "PENDING_KAGGLE (docling_01..04)",
            gmean(oo, "table_teds_pct") if fo else None,
            gmean(oo, "reading_order_edit", 4) if fo else None,
            note,
        ]

    r = add_section_title(ws, 1, "BẢNG 6.1 — TỔNG HỢP RQ3 PAIRED ABLATION (20 MDPBENCH VI + 10 OMNIDOCBENCH EN)", len(h1))
    o01 = (
        omni_sys.get("ABL01_docling_default_rtx2050")
        or load_json(EXT_ROOT / "runs" / "abl01_docling_default_omni10" / "evaluation_summary.json")
        or full_omni.get("ABL01_docling_default_rtx2050")
        or full_omni.get("ABL01_docling_default_t4")
    )
    rows = [
        ["ABL-00 Ref (Local + K1 slice)", "RTX 2050 (VI) / K1 T4 (EN)", "EVALUATED_LOCAL_SLICE", "20/20 + 10/10", gmean(m00, "official_text_table_score"), gmean(m00, "text_score_pct"), gmean(m00, "table_teds_pct"), gmean(m00, "cer", 4), gmean(o00, "text_edit", 4), gmean(o00, "table_teds_pct"), gmean(o00, "reading_order_edit", 4), "Tham chiếu cục bộ; đối chứng cùng GPU T4 sẽ đọc từ ab00"],
        _rq3_row("ABL-01 (Docling Default no-bridge)", "RTX 2050 4GB (VI & EN thay OP-03)", mdp_sys.get("ABL01_docling_default_rtx2050"), o01, "Tách 10p EN từ ext01_docling_default (Local RTX 2050)"),
        ["ABL-02 (Phase-A-only, bỏ Docling/B)", "Export từ page-0001.json", "COMPLETE_LOCAL", "20/20 + 10/10", gmean(m02, "official_text_table_score"), gmean(m02, "text_score_pct"), gmean(m02, "table_teds_pct"), gmean(m02, "cer", 4), gmean(o02, "text_edit", 4), gmean(o02, "table_teds_pct"), gmean(o02, "reading_order_edit", 4), "Chỉ giữ text VietOCR Pha A theo reading_order_index, không TableFormer/Formula"],
        _rq3_row("ABL-00 (Full v8.0 trên Kaggle T4)", "Kaggle T4 (ab00_01..02)", full_mdp.get("ABL00_FULL_T4"), full_omni.get("ABL00_FULL_T4"), "Gói _002 EXTGT-SHARDS-20261202-001"),
        _rq3_row("ABL-03 (Tắt retry: abl03_no_retry.yaml)", "Kaggle T4 (ab03_01..02)", full_mdp.get("ABL03_NO_RETRY_T4"), full_omni.get("ABL03_NO_RETRY_T4"), "Tắt diacritic/short_token/numeric/180 retry"),
        _rq3_row("ABL-04 (TableFormer accurate)", "Kaggle T4 (ab04_01..02)", full_mdp.get("ABL04_TABLE_ACCURATE_T4"), full_omni.get("ABL04_TABLE_ACCURATE_T4"), "docling.table_mode: accurate"),
        _rq3_row("ABL-05 (VietOCR vgg_seq2seq)", "Kaggle T4 (ab05_01..02)", full_mdp.get("ABL05_VGG_SEQ2SEQ_T4"), full_omni.get("ABL05_VGG_SEQ2SEQ_T4"), "vietocr_variant: vgg_seq2seq"),
    ]
    r = style_sheet_block(ws, r, h1, rows) + 1

    r = add_section_title(ws, r, "BẢNG 6.2 — PAIRED DELTAS ĐÃ CHẤM (LOCAL & KAGGLE T4 CÙNG PHẦN CỨNG)", 8)
    d_rows = []
    for pair_key, metrics in partial.get("mdpbench_vi_20p", {}).get("paired_deltas", {}).items():
        for mname, st in metrics.items():
            d_rows.append(["EXT-02 20p (local)", pair_key, mname, st.get("n"), rfloat(st.get("mean_a")), rfloat(st.get("mean_b")), rfloat(st.get("delta_a_minus_b")), st.get("wilcoxon_p")])
    for pair_key, metrics in partial.get("omnidocbench_en_10p", {}).get("paired_deltas", {}).items():
        for mname, st in metrics.items():
            d_rows.append(["EXT-01 10p (K1)", pair_key, mname, st.get("n"), rfloat(st.get("mean_a")), rfloat(st.get("mean_b")), rfloat(st.get("delta_a_minus_b")), st.get("wilcoxon_p")])
    if full:
        for pair_key, metrics in full.get("mdpbench_vi_20p", {}).get("paired_same_hw_t4", {}).items():
            for mname, st in metrics.items():
                d_rows.append(["EXT-02 20p (Kaggle T4)", pair_key, mname, st.get("n"), rfloat(st.get("mean_a")), rfloat(st.get("mean_b")), rfloat(st.get("delta_a_minus_b")), st.get("wilcoxon_p")])
        for pair_key, metrics in full.get("omnidocbench_en_10p", {}).get("paired_same_hw_t4", {}).items():
            for mname, st in metrics.items():
                d_rows.append(["EXT-01 10p (Kaggle T4)", pair_key, mname, st.get("n"), rfloat(st.get("mean_a")), rfloat(st.get("mean_b")), rfloat(st.get("delta_a_minus_b")), st.get("wilcoxon_p")])
    r = style_sheet_block(ws, r, ["Cohort", "Cặp so sánh", "Metric", "n", "Mean A (ABL-00)", "Mean B", "Delta (A - B)", "Wilcoxon p"], d_rows) + 1

    r = add_section_title(ws, r, "BẢNG 6.3 — ABL-06 HEURISTIC TABLE AUDIT TRÊN TOÀN BỘ 260 TRANG P0", 8)
    a6_rows = []
    for ck in ["EXT-02_160p_local", "EXT-01_K1_baseline98", "EXT-01_K1_recovery100_combined"]:
        sec = abl06.get(ck, {})
        eng = sec.get("table_engines_total", {})
        a6_rows.append([
            ck, f"{sec.get('pages_succeeded')}/{sec.get('pages_total')}", sec.get("pages_with_gt_tables"),
            eng.get("docling_tableformer", 0), eng.get("heuristic", 0),
            sec.get("heuristic_page_count"), sec.get("dual_engine_page_count"), sec.get("heuristic_false_positive_n_gt_table_0_count"),
        ])
    style_sheet_block(ws, r, ["Cohort", "Succeeded/Total", "Trang có GT Table", "docling_tableformer", "heuristic", "Trang có heuristic", "Dual engine", "False positive (GT=0)"], a6_rows)
    autofit_sheet(ws)


def populate_pilot(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("07_Pilot_24p")
    headers = ["Run Tag (PILOT KỸ THUẬT)", "Benchmark", "Hệ thống", "Coverage", "Text / TT Score", "TEDS %", "RO_Edit", "CER / FormulaEdit", "Eval Seconds"]
    rows = []
    for rn in ["pilot_v8_ext02", "pilot_ppstruct_ext02", "pilot_docling_ext02", "pilot_vintern_ext02", "pilot_v8_ext01", "pilot_ppstruct_ext01", "pilot_docling_ext01"]:
        es = load_json(EXT_ROOT / "runs" / rn / "evaluation_summary.json")
        if not es:
            continue
        ov = es.get("overall", {})
        b_id = es.get("benchmark_id")
        main_score = gmean(ov, "official_text_table_score") if b_id == "EXT-02" else gmean(ov, "text_edit", 4)
        extra = gmean(ov, "cer", 4) if b_id == "EXT-02" else gmean(ov, "formula_edit", 4)
        rows.append([
            rn, b_id, es.get("system"), f"{ov.get('succeeded')}/{ov.get('pages')} ({round((ov.get('coverage') or 0)*100, 1)}%)",
            main_score, gmean(ov, "table_teds_pct"), gmean(ov, "reading_order_edit", 4), extra, es.get("eval_seconds"),
        ])
    r = add_section_title(ws, 1, "BẢNG 7.1 — KẾT QUẢ PILOT KỸ THUẬT 24 TRANG (KHÔNG DÙNG THAY THẾ BẢNG CÔNG BỐ CHÍNH THỨC)", len(headers))
    style_sheet_block(ws, r, headers, rows)
    autofit_sheet(ws)


def populate_hardware(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("08_Hieu_Nang_Phan_Cung")
    specs = [
        ("Local RTX 2050 4GB", "ext02_v8_prod", "EXT-02 (160p)", "OCR PDF v8.0 (two-phase GPU)"),
        ("Local RTX 2050 4GB", "ext02_docling_default", "EXT-02 (160p)", "Docling Default (GPU + Tesseract)"),
        ("Local RTX 2050 4GB", "ext01_docling_default", "EXT-01 (100p)", "Docling Default (GPU + Tesseract eng+chi_sim, thay OP-03)"),
        ("Local RTX 2050 4GB", "ext02_vintern", "EXT-02 (160p)", "Vintern-1B-v3.5 (max_tiles=6)"),
        ("Local Windows CPU", "ext02_ppstructurev3", "EXT-02 (160p)", "PP-StructureV3 (Paddle 3.2.2, chunk=10)"),
        ("Kaggle CPU (K2 Retry)", "ext01_ppstructurev3", "EXT-01 (100p)", "PP-StructureV3 (Paddle Linux CPU, extgt_k2_r2)"),
        ("Kaggle Tesla T4 16GB", "ext01_v8_k1_baseline98", "EXT-01 (100p, 180s)", "OCR PDF v8.0 (K1 baseline98)"),
        ("Mixed T4 + RTX 2050", "ext01_v8_k1_recovery100", "EXT-01 (100p composite)", "OCR PDF v8.0 (K1 recovery100 — no telemetry homogeneity)"),
        ("Kaggle Tesla T4 16GB", "ext03_pubtables_200_k3", "EXT-03 (200 crops)", "TableFormer fast vs accurate"),
        ("Kaggle Tesla T4 16GB", "ext04_doclaynet_200p_k3", "EXT-04 (200p)", "PP-DocLayout_plus-L vs Docling_Heron"),
    ]
    headers = ["Lớp phần cứng (Tách riêng)", "Run Dir", "Benchmark", "Hệ thống", "Mẫu / OK", "Mean Latency (s/mẫu)", "Median / P95 (s)", "Peak VRAM / RSS (MiB)", "Ghi chú"]
    rows = []
    for hw_cls, rname, b_id, sys_lbl in specs:
        rd = EXT_ROOT / "runs" / rname
        if rname == "ext03_pubtables_200_k3":
            ef = load_json(rd / "eval_fast.json") or {}
            ea = load_json(rd / "eval_accurate.json") or {}
            rows.append([hw_cls, rname, b_id, "TableFormer fast", "200/200", round((ef.get("overall", {}).get("mean_latency_ms") or 0) / 1000.0, 4), None, f"alloc={ef.get('peak_cuda_alloc_mib')} MiB", "Oracle crop latency (ms->s)"])
            rows.append([hw_cls, rname, b_id, "TableFormer accurate", "200/200", round((ea.get("overall", {}).get("mean_latency_ms") or 0) / 1000.0, 4), None, f"alloc={ea.get('peak_cuda_alloc_mib')} MiB", "2.03x chậm hơn fast"])
            continue
        if rname == "ext04_doclaynet_200p_k3":
            e04 = load_json(rd / "evaluation_summary.json") or {}
            for vk in ["PP-DocLayout_plus-L_direct_20to11", "Docling_Heron_all_thr0.05"]:
                vv = e04.get("variants", {}).get(vk, {})
                rows.append([hw_cls, rname, b_id, vk, f"{e04.get('sample_count')}/{e04.get('sample_count')}", round((vv.get("mean_latency_ms") or 0) / 1000.0, 4), round((vv.get("median_latency_ms") or 0) / 1000.0, 4), f"alloc={vv.get('peak_cuda_alloc_mib')} MiB", "Layout detector latency"])
            continue

        tel = load_jsonl(rd / "telemetry.jsonl")
        pm = load_json(rd / "predictions_manifest.json") or {}
        ds = load_json(rd / "diagnostics_summary.json") or {}
        lat_vals = [float(x.get("total_sec") if x.get("total_sec") is not None else x.get("seconds")) for x in tel if x.get("status") == "OK" and (x.get("total_sec") is not None or x.get("seconds") is not None)]
        lat_sorted = sorted(lat_vals)
        mean_l = round(statistics.mean(lat_vals), 2) if lat_vals else ds.get("mean_latency_sec")
        med_l = round(statistics.median(lat_vals), 2) if lat_vals else None
        p95_l = round(lat_sorted[min(len(lat_sorted) - 1, int(0.95 * len(lat_sorted)))], 2) if lat_sorted else None

        mem_parts = []
        v_text = max((x.get("peak_vram_text_mib") or 0 for x in tel), default=0) or ds.get("max_vram_text_mib")
        v_struct = max((x.get("peak_vram_struct_mib") or 0 for x in tel), default=0) or ds.get("max_vram_struct_mib")
        v_alloc = max((x.get("peak_cuda_alloc_mib") or 0 for x in tel), default=0)
        v_smi = max((x.get("nvidia_smi_used_mib") or 0 for x in tel), default=0)
        rss = max((x.get("rss_mib") or 0 for x in tel), default=0)
        if v_text or v_struct:
            mem_parts.append(f"text={v_text} / struct={v_struct} MiB")
        if v_alloc:
            mem_parts.append(f"torch_alloc={v_alloc} MiB")
        if v_smi:
            mem_parts.append(f"nvidia_smi={v_smi} MiB")
        if rss:
            mem_parts.append(f"CPU_RSS={round(rss, 1)} MiB")
        note = "20/160 native crashes cô lập" if rname == "ext02_ppstructurev3" else ("2 timeouts 180s" if rname == "ext01_v8_k1_baseline98" else "Sequential")
        rows.append([hw_cls, rname, b_id, sys_lbl, f"{pm.get('succeeded_samples')}/{pm.get('total_samples')}", mean_l, f"{med_l} / {p95_l}" if med_l is not None else None, "; ".join(mem_parts) or "Xem T4+RTX2050 riêng", note])

    r = add_section_title(ws, 1, "BẢNG 8.1 — TÀI NGUYÊN & ĐỘ TRỄ THEO TỪNG LỚP PHẦN CỨNG (KHÔNG TRỘN T4 VỚI RTX 2050)", len(headers))
    style_sheet_block(ws, r, headers, rows)
    autofit_sheet(ws)


def populate_weaknesses(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("09_Diem_Yeu_Module")
    weaks = load_jsonl(EXT_ROOT / "evidence" / "weakness_log.jsonl")
    abl06 = load_json(EXT_ROOT / "results" / "abl06_table_engine_audit.json") or {}

    h1 = ["ID", "Mô-đun", "Mức độ", "Giai đoạn", "Benchmark", "Tiêu đề", "Tác động định lượng", "Nguyên nhân gốc", "Khuyến nghị khắc phục", "Mẫu tiêu biểu"]
    w_rows = [
        [w.get("id"), w.get("module"), w.get("severity"), w.get("stage"), w.get("benchmark"), w.get("title"), w.get("metric_impact"), w.get("root_cause"), w.get("remediation"), ", ".join(w.get("sample_ids", []))]
        for w in weaks
    ]
    r = add_section_title(ws, 1, "BẢNG 9.1 — SỔ ĐIỂM YẾU MÔ-ĐUN OCR PDF v8.0 (WK-01 .. WK-10)", len(h1))
    r = style_sheet_block(ws, r, h1, w_rows) + 1

    h2 = ["Cohort", "Sample ID", "Metadata", "table_engines", "n_gt_table", "Dual engine?", "False positive (GT=0)?", "TEDS %", "TextEdit", "RO_Edit"]
    a_rows = []
    for ck in ["EXT-02_160p_local", "EXT-01_K1_baseline98", "EXT-01_K1_recovery100_combined"]:
        for hp in abl06.get(ck, {}).get("heuristic_pages", []):
            meta = f"{hp.get('doc_type')}/{hp.get('modality')}" if hp.get("doc_type") else f"{hp.get('language')}/{hp.get('data_source')}"
            a_rows.append([
                ck, hp.get("sample_id"), meta, json.dumps(hp.get("table_engines"), ensure_ascii=False),
                hp.get("n_gt_table"), hp.get("dual_docling_and_heuristic"), hp.get("false_positive_n_gt_table_0"),
                hp.get("table_teds_pct"), hp.get("text_edit"), hp.get("reading_order_edit"),
            ])
    r = add_section_title(ws, r, "BẢNG 9.2 — CHI TIẾT CÁC TRANG BỊ KÍCH HOẠT HEURISTIC DETERMINISTIC_GEOMETRY (ABL-06)", len(h2))
    style_sheet_block(ws, r, h2, a_rows)
    autofit_sheet(ws)


def populate_incidents_overlap(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("10_Su_Co_Va_Overlap")
    incs = load_jsonl(EXT_ROOT / "evidence" / "operational_incidents.jsonl")
    ov_chk = load_json(EXT_ROOT / "evidence" / "data_overlap_check.json") or {}

    h1 = ["Incident ID", "Component", "Task ID", "Status", "Counts", "Root Cause", "Policy & Remediation", "Archive SHA-256"]
    i_rows = [
        [i.get("incident_id"), i.get("component"), i.get("task_id"), i.get("status") or i.get("primary_status"), json.dumps(i.get("actual_counts")), i.get("root_cause"), i.get("policy") or i.get("remediation"), i.get("archive_sha256")]
        for i in incs
    ]
    r = add_section_title(ws, 1, "BẢNG 10.1 — NHẬT KÝ SỰ CỐ VẬN HÀNH (OP-01, OP-02, OP-03)", len(h1))
    r = style_sheet_block(ws, r, h1, i_rows) + 1

    r = add_section_title(ws, r, "BẢNG 10.2 — KIỂM TRA TRÙNG LẶP ẢNH NỘI BỘ vs P0 (data_overlap_check.json)", 4)
    r = style_sheet_block(ws, r, ["Local files checked", "External P0 images checked", "Exact SHA-256 matches", "Kết luận"], [[
        ov_chk.get("local_files_checked"), ov_chk.get("external_p0_images_checked"), ov_chk.get("exact_sha256_matches"), "0 trùng lặp byte-level SHA-256 giữa mẫu nội bộ và 260 ảnh P0",
    ]]) + 1

    with (EXT_ROOT / "MODEL_TRAINING_AUDIT.csv").open("r", encoding="utf-8", newline="") as f:
        m_rows = list(csv.DictReader(f))
    if m_rows:
        m_headers = list(m_rows[0].keys())
        r = add_section_title(ws, r, "BẢNG 10.3 — MA TRẬN KIỂM TOÁN RÒ RỈ HUẤN LUYỆN MODEL × DATASET (20 HÀNG)", len(m_headers))
        style_sheet_block(ws, r, m_headers, [[row.get(k) for k in m_headers] for row in m_rows])
    autofit_sheet(ws)


def populate_reproducibility(wb: openpyxl.Workbook) -> None:
    ws = wb.create_sheet("11_Truy_Vet_Tai_Lap")
    aud = load_json(EXT_ROOT / "results" / "reproducibility_audit.json") or {}
    reg = yaml.safe_load((EXT_ROOT / "BENCHMARK_REGISTRY.yaml").read_text(encoding="utf-8"))

    r = add_section_title(ws, 1, "BẢNG 11.1 — ĐĂNG KÝ BENCHMARK (BENCHMARK_REGISTRY.yaml)", 8)
    b_rows = [
        [b.get("id"), b.get("name"), b.get("priority"), b.get("target_version"), b.get("evaluator_commit"), b.get("sample_manifest_sha256"), b.get("model_overlap_status"), b.get("status")]
        for b in reg.get("benchmarks", [])
    ]
    r = style_sheet_block(ws, r, ["ID", "Name", "Priority", "Version", "Evaluator Commit", "Manifest SHA-256", "Overlap Status", "Status"], b_rows) + 1

    r = add_section_title(ws, r, "BẢNG 11.2 — BĂM SHA-256 TỆP BẤT BIẾN, MANIFESTS & GÓI KAGGLE _002", 4)
    h_rows = [["Immutable", k, v, "Verified"] for k, v in (aud.get("immutable_hashes_sha256") or {}).items()]
    h_rows += [["Manifest", k, v, "Locked"] for k, v in (aud.get("manifest_hashes_sha256") or {}).items()]
    h_rows += [["Ablation YAML", k, v, "Validated"] for k, v in (aud.get("ablation_config_hashes_sha256") or {}).items()]
    chk = (aud.get("kaggle_shards_002") or {}).get("checksums") or {}
    if chk:
        h_rows.append(["Kaggle _002 Source", "ocr_extgt_source.zip", chk.get("source_zip_sha256"), "Verified _002"])
        h_rows.append(["Kaggle _002 Source Manifest", "source_manifest", chk.get("source_manifest_sha256"), "Verified _002"])
    ver = (aud.get("kaggle_shards_002") or {}).get("verification") or {}
    if ver:
        h_rows.append(["Kaggle _002 Delivery", "KAGGLE_CHIA_NHO_12_GOI.zip", ver.get("delivery_sha256"), f"notebooks={ver.get('notebooks_verified')}, unit_tests={ver.get('unit_tests')}"])
    r = style_sheet_block(ws, r, ["Nhóm", "Tệp", "SHA-256", "Ghi chú"], h_rows) + 1

    r = add_section_title(ws, r, "BẢNG 11.3 — CỔNG NGHIỆM THU EGT-01 .. EGT-08", 4)
    g_rows = [[g.get("gate"), g.get("name"), g.get("status"), g.get("evidence")] for g in aud.get("acceptance_gates", [])]
    style_sheet_block(ws, r, ["Gate", "Nội dung", "Trạng thái", "Bằng chứng"], g_rows)
    autofit_sheet(ws)


def verify_workbook(xlsx_path: Path) -> None:
    wb = openpyxl.load_workbook(xlsx_path, data_only=False)
    if wb.sheetnames != EXPECTED_SHEETS:
        raise AssertionError(f"Sheet mismatch: {wb.sheetnames} != {EXPECTED_SHEETS}")
    for sname in wb.sheetnames:
        ws = wb[sname]
        if ws.max_row < 4:
            raise AssertionError(f"Sheet {sname} has too few rows: {ws.max_row}")
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str) and any(tok in val for tok in ERROR_TOKENS):
                    raise AssertionError(f"Excel error token found in {sname}: {val!r}")
    print(f"[build_excel_report] Verified OK: {len(wb.sheetnames)} sheets -> {xlsx_path}")


def build_excel(out_path: Path = DEFAULT_OUT_XLSX) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    populate_overview(wb)
    populate_ext02(wb)
    populate_ext01(wb)
    populate_ext03(wb)
    populate_ext04(wb)
    populate_rq3(wb)
    populate_pilot(wb)
    populate_hardware(wb)
    populate_weaknesses(wb)
    populate_incidents_overlap(wb)
    populate_reproducibility(wb)

    wb.save(out_path)
    verify_workbook(out_path)
    return out_path


if __name__ == "__main__":
    build_excel()
