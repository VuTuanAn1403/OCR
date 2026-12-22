"""Build the comprehensive Vietnamese report BAO_CAO_KET_QUA_EXTERNAL_GT_BENCHMARK_V8.md."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path
import shutil
from typing import Any
import yaml

ROOT = Path(__file__).resolve().parents[3]
EXT_ROOT = ROOT / "research" / "external_gt"
DEFAULT_OUT_MD = EXT_ROOT / "BAO_CAO_KET_QUA_EXTERNAL_GT_BENCHMARK_V8.md"
BAIBAO_DIR = Path(r"c:\kk_2\BaiBao")


def load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def gmean(d: dict[str, Any] | None, key: str, digits: int = 2) -> str:
    if not isinstance(d, dict):
        return "—"
    v = d.get(key)
    if isinstance(v, dict):
        v = v.get("mean")
    if isinstance(v, (int, float)):
        return f"{float(v):.{digits}f}"
    return "—" if v is None else str(v)


def build_report(out_path: Path = DEFAULT_OUT_MD, copy_to_baibao: bool = False) -> Path:
    reg = yaml.safe_load((EXT_ROOT / "BENCHMARK_REGISTRY.yaml").read_text(encoding="utf-8"))
    ext02_cmp = load_json(EXT_ROOT / "results" / "ext02_comparison.json") or {}
    diag140 = load_json(EXT_ROOT / "results" / "ext02_ppstruct_succeeded140_diagnostic.json") or {}
    ext01_b98 = load_json(EXT_ROOT / "runs" / "ext01_v8_k1_baseline98" / "evaluation_summary.json")
    ext01_r100 = load_json(EXT_ROOT / "runs" / "ext01_v8_k1_recovery100" / "evaluation_summary.json")
    ext01_pp = load_json(EXT_ROOT / "runs" / "ext01_ppstructurev3" / "evaluation_summary.json")
    ext01_doc = load_json(EXT_ROOT / "runs" / "ext01_docling_default" / "evaluation_summary.json")
    ext01_cmp = load_json(EXT_ROOT / "results" / "ext01_comparison.json")
    ext03_f = load_json(EXT_ROOT / "runs" / "ext03_pubtables_200_k3" / "eval_fast.json") or {}
    ext03_a = load_json(EXT_ROOT / "runs" / "ext03_pubtables_200_k3" / "eval_accurate.json") or {}
    ext04 = load_json(EXT_ROOT / "runs" / "ext04_doclaynet_200p_k3" / "evaluation_summary.json") or {}
    abl_part = load_json(EXT_ROOT / "results" / "abl_local_partial_summary.json") or {}
    abl_full = load_json(EXT_ROOT / "results" / "ablation_rq3_summary.json")
    abl06 = load_json(EXT_ROOT / "results" / "abl06_table_engine_audit.json") or {}
    pub = load_json(EXT_ROOT / "evidence" / "published_leaderboards_reported.json") or {}
    ov_chk = load_json(EXT_ROOT / "evidence" / "data_overlap_check.json") or {}
    weaks = load_jsonl(EXT_ROOT / "evidence" / "weakness_log.jsonl")
    incs = load_jsonl(EXT_ROOT / "evidence" / "operational_incidents.jsonl")
    aud = load_json(EXT_ROOT / "results" / "reproducibility_audit.json") or {}

    with (EXT_ROOT / "MODEL_TRAINING_AUDIT.csv").open("r", encoding="utf-8", newline="") as f:
        m_audit = list(csv.DictReader(f))

    abl_done = bool((abl_full or {}).get("complete"))
    all_done = bool(ext01_pp and ext01_doc and abl_done)
    status_label = "HOÀN TẤT ĐẦY ĐỦ" if all_done else ("BÁO CÁO TRUNG GIAN — EXT-01/02/03/04 ĐỦ HỆ THỐNG, CHỜ RQ3 T4 (AB05)" if (ext01_pp and ext01_doc and abl_full) else "BÁO CÁO TRUNG GIAN — ĐANG CHỜ KAGGLE RQ3")
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    lines = [
        f"# Báo Cáo Đánh Giá Bằng Chứng GT Quốc Tế — {reg.get('project')} (`{str(reg.get('repo_head', ''))[:8]}`)",
        "",
        f"- **Trạng thái tổng thể:** `{status_label}`",
        f"- **Ngày sinh báo cáo (UTC):** `{now_utc}`",
        f"- **Commit mã nguồn mục tiêu:** `{reg.get('repo_head')}` (`config/profiles.yaml` bất biến `sha256: {(aud.get('immutable_hashes_sha256') or {}).get('config/profiles.yaml', 'N/A')}`)",
        "- **Các quy ước minh bạch bắt buộc:**",
        "  - `Formula CDM` (`EXT-01`, `EXT-02`): `NOT_EVALUATED` trên Windows (thiếu TeX Live / ImageMagick / Ghostscript). Sử dụng cohort GT cố định `144` trang không có công thức hiển thị (`n_gt_formula == 0`) làm thước đo bất biến chính xác trên `EXT-02`.",
        "  - `GriTS_Con` (`EXT-03`): `NOT_EVALUATED_ORACLE_NO_GT_WORDS` do đầu vào cắt bảng oracle không chứa từ GT từng ô.",
        "  - **Tách phần cứng & provenance:** `RTX 2050 4GB` (local), `CPU` (local), `Kaggle Tesla T4 16GB`, và nhánh composite `ext01_v8_k1_recovery100` (`single_configuration_baseline: false` = `98` T4/`180s` + `2` RTX 2050/`600s`) luôn tách bảng riêng.",
        "  - **`KNOWN_OVERLAP`:** `Docling_Heron` trên `EXT-04` DocLayNet được huấn luyện trực tiếp trên DocLayNet; chỉ dùng làm tham chiếu published benchmark.",
        "",
        "## 1. Mục tiêu, Câu hỏi Nghiên cứu & Tóm tắt Điều hành",
        "",
        "Đợt đánh giá tuân thủ [EXTERNAL_GT_BENCHMARK_PLAN.md](file:///c:/kk_2/BaiBao/EXTERNAL_GT_BENCHMARK_PLAN.md) và giao thức đã khóa [PROTOCOL.md](PROTOCOL.md) nhằm trả lời 3 câu hỏi:",
        "- **RQ1:** Độ chính xác đọc chữ, cấu trúc bảng, công thức và thứ tự đọc của OCR PDF v8.0 trên benchmark công khai (`EXT-01` OmniDocBench v1.6, `EXT-02` MDPBench Public `vi`) so với các hệ thống mở tự tái lập (`Docling default`, `PP-StructureV3`, `Vintern-1B-v3.5`) và bảng điểm `reported` công bố quốc tế.",
        "- **RQ2:** Giá trị thực tế của cầu nối hai pha tiếng Việt (`PP-OCRv6_medium_det` + `VietOCR vgg_transformer` -> `raster-plus-gpu-text-v1` -> `Docling`) trên tài liệu số và ảnh chụp tiếng Việt (`EXT-02`), kèm định lượng điểm yếu mô-đun.",
        "- **RQ3:** Ảnh hưởng nhân quả của từng lựa chọn mô-đun (`Phase-A-only`, `no_retry`, `TableFormer accurate`, `vgg_seq2seq`, `heuristic table routing`) trên tập ghép cặp 30 trang.",
        "",
        "| Benchmark / Nhóm | Mức ưu tiên | Phần cứng | Coverage | Kết quả chính OCR PDF v8.0 / Gợi ý nổi bật | Trạng thái |",
        "|---|---|---|---|---|---|",
    ]

    e02_v8 = (ext02_cmp.get("systems") or {}).get("OCR_PDF_v8.0", {}).get("overall", {})
    e02_by_mod = (ext02_cmp.get("systems") or {}).get("OCR_PDF_v8.0", {}).get("by_modality", {})
    lines.append(
        f"| **EXT-02** MDPBench Public `vi` (`160p` / `GT144`) | P0 | Local RTX 2050 + CPU | `160/160` (100%) | `All_TT={gmean(e02_v8, 'official_text_table_score')}%`, `Exact144={gmean(e02_v8, 'exact_noformula_score')}%`, `Text={gmean(e02_v8, 'text_score_pct')}%`, `TEDS={gmean(e02_v8, 'table_teds_pct')}%`, `CER={gmean(e02_v8, 'cer', 4)}` (dẫn đầu cả 4 hệ thống) | ĐÃ CHẤM ĐỦ |"
    )
    if ext01_b98:
        ovb = ext01_b98["overall"]
        blb = ext01_b98["by_language"]
        lines.append(
            f"| **EXT-01** K1 Baseline (`100p`) | P0 | Kaggle T4 (`180s`) | `{ovb['succeeded']}/{ovb['pages']}` (98.0%) | `All_TextEdit={gmean(ovb, 'text_edit', 4)}`, `EN={gmean(blb.get('english'), 'text_edit', 4)}`, `ZH={gmean(blb.get('simplified_chinese'), 'text_edit', 4)}`, `Page_TEDS={gmean(ovb, 'table_teds_pct')}%`, `RO={gmean(ovb, 'reading_order_edit', 4)}` | ĐÃ CHẤM K1 BASE |"
        )
    if ext01_r100:
        ovr = ext01_r100["overall"]
        blr = ext01_r100["by_language"]
        lines.append(
            f"| **EXT-01** K1 Recovery (`composite`) | P0 | 98 T4 + 2 RTX2050 (`600s`) | `{ovr['succeeded']}/{ovr['pages']}` (100%) | `All_TextEdit={gmean(ovr, 'text_edit', 4)}`, `EN={gmean(blr.get('english'), 'text_edit', 4)}`, `Page_TEDS={gmean(ovr, 'table_teds_pct')}%`, `Micro_TEDS_S={float(ext01_r100['official_aggregates']['table_teds_struct_all'])*100:.2f}%` (`single_configuration_baseline=false`) | ĐÃ CHẤM K1 REC |"
        )
    if ext01_doc:
        ovd = ext01_doc["overall"]
        bld = ext01_doc["by_language"]
        oad = ext01_doc.get("official_aggregates", {})
        ri_d = load_json(EXT_ROOT / "runs" / "ext01_docling_default" / "run_identity.json") or {}
        doc_hw = "Local RTX 2050 4GB (OP-03)" if ri_d.get("hardware", {}).get("execution_host") == "local_windows_rtx2050" else "Kaggle T4"
        lines.append(
            f"| **EXT-01** Docling Default (`100p`) | P0 | {doc_hw} | `{ovd['succeeded']}/{ovd['pages']}` (100%) | `All_TextEdit={gmean(ovd, 'text_edit', 4)}`, `EN={gmean(bld.get('english'), 'text_edit', 4)}`, `Mixed={gmean(bld.get('en_ch_mixed'), 'text_edit', 4)}`, `ZH={gmean(bld.get('simplified_chinese'), 'text_edit', 4)}`, `Page_TEDS={gmean(ovd, 'table_teds_pct')}%`, `Micro_TEDS={float(oad.get('table_teds_all') or 0)*100:.2f}%` | ĐÃ CHẤM LOCAL RTX 2050 |"
        )
    else:
        lines.append("| **EXT-01** Docling Default (`100p`) | P0 | Pending | — | `PENDING_KAGGLE` | PENDING_KAGGLE |")
    if ext01_pp:
        ovp = ext01_pp["overall"]
        blp = ext01_pp["by_language"]
        oap = ext01_pp.get("official_aggregates", {})
        lines.append(
            f"| **EXT-01** Đối chứng K2 (`PP-StructureV3`) | P0 | Kaggle CPU (`extgt_k2_r2`) | `{ovp['succeeded']}/{ovp['pages']}` (100%) | `All_TextEdit={gmean(ovp, 'text_edit', 4)}`, `EN={gmean(blp.get('english'), 'text_edit', 4)}`, `Mixed={gmean(blp.get('en_ch_mixed'), 'text_edit', 4)}`, `ZH={gmean(blp.get('simplified_chinese'), 'text_edit', 4)}`, `Page_TEDS={gmean(ovp, 'table_teds_pct')}%`, `Micro_TEDS={float(oap.get('table_teds_all') or 0)*100:.2f}%` | ĐÃ CHẤM K2 |"
        )
    else:
        lines.append("| **EXT-01** Đối chứng K2 (`PP-StructureV3`) | P0 | Kaggle CPU (`extgt_k2_r2`) | Chờ ZIP K2 | `PENDING_KAGGLE` (`extgt_k2_r2`) | PENDING_KAGGLE |")
    lines.append(
        f"| **EXT-03** PubTables-1M TSR (`200` oracle crops) | P1 | Kaggle K3 -> Local CPU | `200/200` (100%) | `TableFormer_fast`: `GriTS_Top={gmean(ext03_f.get('overall'), 'grits_top_pct')}%`, `TEDS-S={gmean(ext03_f.get('overall'), 'teds_struct_pct')}%` (`312.67 ms`) vs `accurate` `94.37%` (`635.86 ms`) | ĐÃ CHẤM K3 |"
    )
    v_dir = (ext04.get("variants") or {}).get("PP-DocLayout_plus-L_direct_20to11", {}).get("eval_11_classes", {})
    v_prd = (ext04.get("variants") or {}).get("PP-DocLayout_plus-L_prod_map_thr0.5", {}).get("eval_11_classes", {})
    lines.append(
        f"| **EXT-04** DocLayNet v1.2 (`200p` layout) | P1 | Kaggle K3 -> Local CPU | `200/200` (100%) | `PP-DocLayout_plus-L direct`: `mAP={v_dir.get('mAP_50_95_pct')}%` (`AP50={v_dir.get('AP50_pct')}%`) -> `prod_map`: `mAP={v_prd.get('mAP_50_95_pct')}%` (`Footnote 33.2%->0.0%`); `Heron KNOWN_OVERLAP`: `67.61%` | ĐÃ CHẤM K3 |"
    )
    rq3_miss = (abl_full or {}).get("missing_t4_variants") or []
    rq3_status = "ĐÃ CHẤM ĐỦ" if abl_done else ("PARTIAL_T4_AWAITING_AB05" if abl_full else "PARTIAL_LOCAL_ONLY")
    rq3_cov = "30/30 đủ" if abl_done else ("AB00/03/04 T4 + ABL-01/02/06 xong; chờ AB05" if abl_full else "Local ABL-01 (VI+EN)/02/06 xong; Kaggle chờ")
    lines.append(
        f"| **RQ3** Paired Ablations (`30p`) | RQ3 | Local RTX2050 (`ABL-01/02/06`) + Kaggle T4 (`ab00/03/04/05`) | {rq3_cov} | `ABL-02` sụt `TEDS` `54.49%->0%` (VI) & `73.43%->0%` (EN); `ABL-01` EN `0.0117`; `ABL-06` FP `1/5` (VI) & `3/5` (K1) | {rq3_status} |"
    )

    lines.extend([
        "",
        "## 2. Giao thức, Khóa nguồn & Kiểm toán Rò rỉ Dữ liệu",
        "",
        f"- **Kiểm tra trùng lặp ảnh byte-level ([data_overlap_check.json](evidence/data_overlap_check.json)):** Đã đối chiếu `{ov_chk.get('local_files_checked')}` tệp nội bộ với `{ov_chk.get('external_p0_images_checked')}` ảnh P0 (`100` OmniDocBench + `160` MDPBench) -> **`{ov_chk.get('exact_sha256_matches')}` mẫu trùng lặp SHA-256**.",
        f"- **Kiểm toán ma trận Model × Dataset ([MODEL_TRAINING_AUDIT.csv](MODEL_TRAINING_AUDIT.csv)):** Ghi nhận `{len(m_audit)}` cặp model × dataset:",
    ])
    for ov_k, ov_cnt in sorted((aud.get("model_training_overlap_counts") or {}).items()):
        lines.append(f"  - `{ov_k}`: `{ov_cnt}` cặp")
    lines.extend([
        "- **Các khóa quan trọng:** `VietOCR` và `Docling Heron`/`CodeFormulaV2` có bằng chứng phân tách thời gian (`VERIFIED_NON_OVERLAP`) trên `EXT-02` MDPBench `2026`; ngược lại `Docling Heron` có **`KNOWN_OVERLAP`** trên `EXT-04` DocLayNet v1.2 (bài báo `arXiv:2509.11720` huấn luyện trên DocLayNet), và `EXT-05 FinTabNet` đã bị loại sang P2 (`DEFERRED_P2`) do trùng tập huấn luyện `TableFormer`.",
        "",
        "## 3. Kết quả P0 `EXT-02` — MDPBench Public Vietnamese (`160` trang / cohort `GT144`)",
        "",
        "### 3.1. So sánh 4 hệ thống tự tái lập (`N = 160`, bootstrap phân cụm `40` tài liệu gốc)",
        "",
        "| Hệ thống (Reproduced) | Phần cứng | Coverage | `Official_TT %` | `Exact144 %` | `NonCDM_Proxy %` | `Text %` | `TEDS %` | `RO_Edit ↓` | `CER ↓` | `WER ↓` | `DSER_strict ↓` |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    hw_ext02 = {
        "OCR_PDF_v8.0": "RTX 2050 4GB",
        "PP_StructureV3": "Local CPU (Paddle 3.2.2)",
        "Docling_Default": "RTX 2050 4GB",
        "Vintern_1B_v3_5": "RTX 2050 4GB (`tiles=6`)",
    }
    for sname in ["OCR_PDF_v8.0", "PP_StructureV3", "Docling_Default", "Vintern_1B_v3_5"]:
        ov = (ext02_cmp.get("systems") or {}).get(sname, {}).get("overall", {})
        cov = f"{ov.get('succeeded')}/{ov.get('pages')} ({float(ov.get('coverage') or 0)*100:.2f}%)"
        lines.append(
            f"| **{sname}** | {hw_ext02[sname]} | {cov} | {gmean(ov, 'official_text_table_score')} | {gmean(ov, 'exact_noformula_score')} | {gmean(ov, 'noncdm_proxy_score')} | {gmean(ov, 'text_score_pct')} | {gmean(ov, 'table_teds_pct')} | {gmean(ov, 'reading_order_edit', 4)} | {gmean(ov, 'cer', 4)} | {gmean(ov, 'wer', 4)} | {gmean(ov, 'dser_strict', 4)} |"
        )
    sm140 = diag140.get("succeeded_only_means", {})
    if sm140:
        lines.append(
            f"| *PP-StructureV3 (`n=140` Diagnostic ONLY)* | Local CPU | 140/140 non-crash | {sm140.get('score_official_text_table_pct'):.2f} | {sm140.get('score_exact_noformula_pct'):.2f} | — | {sm140.get('s_text_pct'):.2f} | {sm140.get('table_teds_pct'):.2f} | {sm140.get('reading_order_edit'):.4f} | {sm140.get('cer'):.4f} | {sm140.get('wer'):.4f} | {sm140.get('dser_strict'):.4f} |"
        )

    lines.extend([
        "",
        "### 3.2. So sánh ghép cặp có kiểm định thống kê & phân tách Digital vs Photographed (`RQ2`)",
        "",
        "| Cặp so sánh (`v8.0 - đối thủ`, `N=160`) | `Delta Official_TT` (95% CI) | Wilcoxon `p` | `Delta Exact144` | `Delta Text %` | `Delta TEDS %` | `Delta RO_Edit` |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for cname, mdict in (ext02_cmp.get("paired_vs_v8") or {}).items():
        ott = mdict.get("official_text_table_score_pct", {})
        ex = mdict.get("exact_noformula_score_pct", {})
        tx = mdict.get("text_score_pct", {})
        td = mdict.get("table_teds_pct", {})
        ro = mdict.get("reading_order_edit", {})
        lines.append(
            f"| `{cname}` | **{ott.get('delta_a_minus_b', 0):+.2f}** `[{ott.get('ci_low', 0):+.2f}, {ott.get('ci_high', 0):+.2f}]` | `{ott.get('wilcoxon_p'):.3e}` | `{ex.get('delta_a_minus_b', 0):+.2f}` | `{tx.get('delta_a_minus_b', 0):+.2f}` | `{td.get('delta_a_minus_b', 0):+.2f}` | `{ro.get('delta_a_minus_b', 0):+.4f}` |"
        )

    dig_v8 = e02_by_mod.get("digital", {})
    pho_v8 = e02_by_mod.get("photographed", {})
    lines.extend([
        "",
        f"- **Phân tách Digital (`40p`) vs Photographed (`120p`) của OCR PDF v8.0 (`WK-05`):**",
        f"  - `Digital (40p)`: `All_TT = {gmean(dig_v8, 'official_text_table_score')}%`, `Exact40 = {gmean(dig_v8, 'exact_noformula_score')}%`, `Text = {gmean(dig_v8, 'text_score_pct')}%`, `TEDS = {gmean(dig_v8, 'table_teds_pct')}%`, `RO = {gmean(dig_v8, 'reading_order_edit', 4)}`, `CER = {gmean(dig_v8, 'cer', 4)}`, `DSER_strict = {gmean(dig_v8, 'dser_strict', 4)}`.",
        f"  - `Photographed (120p)`: `All_TT = {gmean(pho_v8, 'official_text_table_score')}%`, `Exact144-subset = {gmean(pho_v8, 'exact_noformula_score')}%`, `Text = {gmean(pho_v8, 'text_score_pct')}%`, `TEDS = {gmean(pho_v8, 'table_teds_pct')}%`, `RO = {gmean(pho_v8, 'reading_order_edit', 4)}`, `CER = {gmean(pho_v8, 'cer', 4)}`, `DSER_strict = {gmean(pho_v8, 'dser_strict', 4)}`.",
        f"  - Độ sụt do ảnh chụp không unwarping: **`-35.17 điểm %` `All_TT`** (`82.34% -> 47.16%`) và **`-41.79 điểm %` `TEDS`** (`67.41% -> 25.62%`).",
        "- **Tham chiếu Bảng công bố `reported` MDPBench VI (`2,720` trang — KHÔNG trộn trực tiếp với reproduced trên 160 trang `vi`):**",
        "  - Theo [MDPBench README](evaluator_locks/MDPBench_dataset_README.md): nhóm VLM thương mại dẫn đầu như `Gemini-3-pro-preview` đạt `VI = 85.9` (`Digit 90.4 / Photo 85.1`), `kimi-K2.5` `VI = 86.2` (`All 77.5`); các pipeline/chuyên dụng hàng đầu gồm `MonkeyOCRv2-S-Parsing` (`VI = 81.7`), `PaddleOCR-VL-1.5` (`VI = 74.9`), `MinerU-2.5-Pro-1.2B` (`VI = 67.0`), trong khi `MinerU-2.5-pipeline` đạt `VI = 18.7`. Toàn bộ 31 dòng nằm trong [published_leaderboards_reported.json](evidence/published_leaderboards_reported.json) và Sheet `02_EXT02_MDPBench_160p`.",
        "",
        "## 4. Kết quả P0 `EXT-01` — OmniDocBench v1.6 (`N = 100` stratified subset, `CDM = NOT_EVALUATED`)",
        "",
        "| Hệ thống / Nhánh | Provenance & Phần cứng | Coverage | `All TextEdit ↓` | `EN TextEdit ↓` | `Mixed ↓` | `ZH ↓` | `Page TEDS % ↑` | `Micro TEDS % (off)` | `Micro TEDS-S %` | `RO_Edit ↓` | `FormEdit ↓` |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    ri_doc = load_json(EXT_ROOT / "runs" / "ext01_docling_default" / "run_identity.json") or {}
    doc_prov = "Local RTX 2050 4GB (thay thế `docling_01..04` sau `OP-03`)" if ri_doc.get("hardware", {}).get("execution_host") == "local_windows_rtx2050" else "Kaggle T4 (`docling_01..04 _002`)"
    for lbl, prov, es in [
        ("OCR PDF v8.0 (K1 Baseline98)", "Kaggle T4 (`180s`, single config)", ext01_b98),
        ("OCR PDF v8.0 (K1 Recovery100)", "98 T4 + 2 RTX2050/`600s` (`single_configuration_baseline=false`)", ext01_r100),
        ("PP-StructureV3 (K2 Retry)", "Kaggle CPU (`extgt_k2_r2`)", ext01_pp),
        ("Docling Default", doc_prov, ext01_doc),
    ]:
        if not es:
            lines.append(f"| **{lbl}** | {prov} | `PENDING_KAGGLE` | `PENDING_KAGGLE` | — | — | — | — | — | — | — | — |")
        else:
            ov = es["overall"]
            bl = es["by_language"]
            oa = es.get("official_aggregates", {})
            cov = f"{ov['succeeded']}/{ov['pages']} ({float(ov['coverage'])*100:.1f}%)"
            lines.append(
                f"| **{lbl}** | {prov} | {cov} | {gmean(ov, 'text_edit', 4)} | {gmean(bl.get('english'), 'text_edit', 4)} | {gmean(bl.get('en_ch_mixed'), 'text_edit', 4)} | {gmean(bl.get('simplified_chinese'), 'text_edit', 4)} | {gmean(ov, 'table_teds_pct')} | {float(oa.get('table_teds_all') or 0)*100:.2f} | {float(oa.get('table_teds_struct_all') or 0)*100:.2f} | {gmean(ov, 'reading_order_edit', 4)} | {gmean(ov, 'formula_edit', 4)} |"
            )

    if ext01_cmp:
        lines.extend([
            "",
            "### 4.1. So sánh ghép cặp `EXT-01` (`results/ext01_comparison.json`)",
            "",
            "| Nhánh v8.0 vs Đối thủ | Phạm vi | `Delta TextEdit ↓` (v8 - đối thủ) | `p` | `Delta Table TEDS % ↑` | `p` | `Delta RO_Edit ↓` | `Delta FormEdit ↓` |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ])
        for br in ["paired_vs_k1_baseline98", "paired_vs_k1_recovery100"]:
            for cname, scopes in (ext01_cmp.get(br) or {}).items():
                for sk, metrics in scopes.items():
                    te = metrics.get("text_edit", {})
                    td = metrics.get("table_teds_pct", {})
                    ro = metrics.get("reading_order_edit", {})
                    fm = metrics.get("formula_edit", {})
                    lines.append(
                        f"| `{cname}` | `{sk}` | `{te.get('delta_a_minus_b', 0):+.4f}` | `{te.get('wilcoxon_p'):.3e}` | `{td.get('delta_a_minus_b', 0):+.2f}` | `{td.get('wilcoxon_p'):.3e}` | `{ro.get('delta_a_minus_b', 0):+.4f}` | `{fm.get('delta_a_minus_b', 0):+.4f}` |"
                    )

    lines.extend([
        "",
        f"- **Phát hiện đa ngữ & bảng trên `EXT-01` (`WK-04` Critical vs `WK-03`):** Trong `ext01_v8_k1_recovery100`, nhánh `english` (`70/70`) đạt `TextEdit = 0.1327` (`Baseline98`: `0.1561`, vượt `PP-StructureV3 = 0.1679` và gần `Docling Default = 0.1223`), nhưng `en_ch_mixed` tăng lỗi lên `0.6563` và `simplified_chinese` thất bại ở `0.9649` do bộ ký tự VietOCR không hỗ trợ chữ Hán — trong khi `PP-StructureV3` K2 (`100/100`) đạt `ZH = 0.0605`, `Mixed = 0.0889`, `All = 0.1383`, `Page_TEDS = 74.27%`, và `Docling Default` (`Tesseract eng+chi_sim`, Local RTX 2050) đạt `ZH = 0.1930`, `All = 0.1670` (v8.0 vẫn vượt Docling ở `Page TEDS` `54.16%` vs `42.22%`, `p=0.0052`).",
        "- **Tham chiếu Published Leaderboard Full-1651 (`reported` — KHÔNG so trực tiếp với `N=100` và thiếu `CDM`):**",
    ])
    for x in pub.get("omnidocbench_full_1651", [])[:10]:
        if x.get("model") in ("PaddleOCR-VL-1.6", "MinerU2.5-Pro", "PaddleOCR-VL-1.5", "MinerU-2.5", "MonkeyOCR V2", "MinerU-Pipeline", "Qwen3-VL-235B"):
            lines.append(
                f"  - `{x['model']}` ({x['model_type']}, `{x['size']}`): `Overall={x['overall_up']}`, `TextEdit={x['text_edit_down']}`, `Formula_CDM={x['formula_cdm_up']}`, `Table_TEDS={x['table_teds_up']}`, `RO_Edit={x['read_order_edit_down']}`."
            )

    lines.extend([
        "",
        "## 5. Kết quả P1 `EXT-03` (PubTables-1M TSR `200` crops) & `EXT-04` (DocLayNet v1.2 `200` trang)",
        "",
        "### 5.1. `EXT-03` PubTables-1M TSR (Oracle table crop, `GriTS_Con = NOT_EVALUATED_ORACLE_NO_GT_WORDS`)",
        "",
        "| Mô hình TableFormer (`K3 T4 -> CPU eval`) | `Overall GriTS_Top %` | `GriTS_Loc %` | `TEDS-Struct %` | `GridExact %` | `Simple GriTS_Top %` | `Complex GriTS_Top %` | `Mean Latency (ms/crop)` |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for lbl, d in [("TableFormer `fast` (v8.0 Prod)", ext03_f), ("TableFormer `accurate` (ABL-04 mode)", ext03_a)]:
        lines.append(
            f"| **{lbl}** | {gmean(d.get('overall'), 'grits_top_pct')} | {gmean(d.get('overall'), 'grits_loc_pct')} | {gmean(d.get('overall'), 'teds_struct_pct')} | {d.get('overall', {}).get('grid_exact_pct')} | {gmean(d.get('simple'), 'grits_top_pct')} | {gmean(d.get('complex'), 'grits_top_pct')} | {d.get('overall', {}).get('mean_latency_ms')} |"
        )
    lines.extend([
        "",
        "- **Kết luận chẩn đoán (`WK-09`):** Khi nhận crop bảng sạch (`EXT-03`), `TableFormer fast` đạt `95.60%` `GriTS_Top` / `95.09%` `TEDS-Struct` (cao hơn `accurate` `94.37%` và nhanh gấp `2.03x`). Điều này chứng minh nút cổ chai khiến `TEDS` end-to-end trên `EXT-02` chỉ đạt `36.07%` (`25.62%` ảnh chụp) nằm ở khâu định vị vùng bảng, thiếu dewarping và ghép chữ vào ô.",
        "",
        "### 5.2. `EXT-04` DocLayNet v1.2 (`200` trang layout, phân tách Phase A vs Phase B)",
        "",
        "| Variant (`K3 T4 -> CPU eval`) | Overlap Status | `11-cls mAP %` | `AP50 %` | `AR100 %` | `10-cls mAP %` | `Latency (ms)` | Điểm đáng chú ý |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ])
    for vk, vv in (ext04.get("variants") or {}).items():
        e11 = vv["eval_11_classes"]
        e10 = vv["eval_10_common_no_listitem"]
        ov_lbl = "**`KNOWN_OVERLAP`**" if "Heron" in vk else "`UNKNOWN`"
        note = "Mất Footnote `33.20%->0.0%` do `label_map`" if "prod_map" in vk else ("Thiếu `List-item`" if "direct" in vk else "Tham chiếu không độc lập")
        lines.append(
            f"| `{vk}` | {ov_lbl} | {e11.get('mAP_50_95_pct')} | {e11.get('AP50_pct')} | {e11.get('AR100_pct')} | {e10.get('mAP_50_95_pct')} | {vv.get('mean_latency_ms')} | {note} |"
        )

    lines.extend([
        "",
        "## 6. Kết quả Ablation `RQ3` (`30` trang ghép cặp) & Kiểm toán `ABL-06`",
        "",
    ])
    m20 = (abl_part.get("mdpbench_vi_20p") or {}).get("systems", {})
    o10 = (abl_part.get("omnidocbench_en_10p") or {}).get("systems", {})
    d20 = (abl_part.get("mdpbench_vi_20p") or {}).get("paired_deltas", {})
    do10 = (abl_part.get("omnidocbench_en_10p") or {}).get("paired_deltas", {})
    o01 = (
        o10.get("ABL01_docling_default_rtx2050")
        or load_json(EXT_ROOT / "runs" / "abl01_docling_default_omni10" / "evaluation_summary.json")
        or ((abl_full or {}).get("omnidocbench_en_10p") or {}).get("systems", {}).get("ABL01_docling_default_rtx2050")
        or ((abl_full or {}).get("omnidocbench_en_10p") or {}).get("systems", {}).get("ABL01_docling_default_t4")
    )
    o01_ov = (o01 or {}).get("overall")
    lines.extend([
        "| Biến thể `RQ3` | Phần cứng | `MDP20 Official_TT %` | `MDP20 Text %` | `MDP20 TEDS %` | `MDP20 RO_Edit` | `OMNI10 TextEdit` | `OMNI10 TEDS %` | `OMNI10 RO_Edit` |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        f"| `ABL-00 Ref` (Lát cắt Local/K1) | RTX2050 / T4 | {gmean((m20.get('ABL00_ref_local_rtx2050') or {}).get('overall'), 'official_text_table_score')} | {gmean((m20.get('ABL00_ref_local_rtx2050') or {}).get('overall'), 'text_score_pct')} | {gmean((m20.get('ABL00_ref_local_rtx2050') or {}).get('overall'), 'table_teds_pct')} | {gmean((m20.get('ABL00_ref_local_rtx2050') or {}).get('overall'), 'reading_order_edit', 4)} | {gmean((o10.get('ABL00_ref_k1_t4') or {}).get('overall'), 'text_edit', 4)} | {gmean((o10.get('ABL00_ref_k1_t4') or {}).get('overall'), 'table_teds_pct')} | {gmean((o10.get('ABL00_ref_k1_t4') or {}).get('overall'), 'reading_order_edit', 4)} |",
        f"| `ABL-02` (`Phase-A-only`) | Export cục bộ | {gmean((m20.get('ABL02_phase_a_only_rtx2050') or {}).get('overall'), 'official_text_table_score')} | {gmean((m20.get('ABL02_phase_a_only_rtx2050') or {}).get('overall'), 'text_score_pct')} | {gmean((m20.get('ABL02_phase_a_only_rtx2050') or {}).get('overall'), 'table_teds_pct')} | {gmean((m20.get('ABL02_phase_a_only_rtx2050') or {}).get('overall'), 'reading_order_edit', 4)} | {gmean((o10.get('ABL02_phase_a_only_k1_t4') or {}).get('overall'), 'text_edit', 4)} | {gmean((o10.get('ABL02_phase_a_only_k1_t4') or {}).get('overall'), 'table_teds_pct')} | {gmean((o10.get('ABL02_phase_a_only_k1_t4') or {}).get('overall'), 'reading_order_edit', 4)} |",
        f"| `ABL-01` (`Docling Default`) | RTX 2050 4GB (VI & EN thay OP-03) | {gmean((m20.get('ABL01_docling_default_rtx2050') or {}).get('overall'), 'official_text_table_score')} | {gmean((m20.get('ABL01_docling_default_rtx2050') or {}).get('overall'), 'text_score_pct')} | {gmean((m20.get('ABL01_docling_default_rtx2050') or {}).get('overall'), 'table_teds_pct')} | {gmean((m20.get('ABL01_docling_default_rtx2050') or {}).get('overall'), 'reading_order_edit', 4)} | {gmean(o01_ov, 'text_edit', 4) if o01_ov else 'PENDING_KAGGLE'} | {gmean(o01_ov, 'table_teds_pct') if o01_ov else '—'} | {gmean(o01_ov, 'reading_order_edit', 4) if o01_ov else '—'} |",
    ])
    for ab_id, lbl in [("ABL00_FULL_T4", "ABL-00 Full (T4)"), ("ABL03_NO_RETRY_T4", "ABL-03 No-Retry (T4)"), ("ABL04_TABLE_ACCURATE_T4", "ABL-04 Table Accurate (T4)"), ("ABL05_VGG_SEQ2SEQ_T4", "ABL-05 vgg_seq2seq (T4)")]:
        fm = ((abl_full or {}).get("mdpbench_vi_20p") or {}).get("systems", {}).get(ab_id, {}).get("overall")
        fo = ((abl_full or {}).get("omnidocbench_en_10p") or {}).get("systems", {}).get(ab_id, {}).get("overall")
        if fm or fo:
            lines.append(
                f"| `{lbl}` | Kaggle T4 | {gmean(fm, 'official_text_table_score')} | {gmean(fm, 'text_score_pct')} | {gmean(fm, 'table_teds_pct')} | {gmean(fm, 'reading_order_edit', 4)} | {gmean(fo, 'text_edit', 4)} | {gmean(fo, 'table_teds_pct')} | {gmean(fo, 'reading_order_edit', 4)} |"
            )
        else:
            lines.append(f"| `{lbl}` | Kaggle T4 | `PENDING_KAGGLE` | — | — | — | `PENDING_KAGGLE` | — | — |")

    p_ab02_m = (d20.get("ABL00_vs_ABL02_phase_a_only") or {}).get("score_official_text_table_pct", {})
    p_ab02_o = (do10.get("ABL00_vs_ABL02_phase_a_only") or {}).get("table_teds_pct", {})
    p_ab01_o_te = (do10.get("ABL00_ref_k1_t4_vs_ABL01_docling_default_rtx2050") or {}).get("text_edit", {})
    p_ab01_o_td = (do10.get("ABL00_ref_k1_t4_vs_ABL01_docling_default_rtx2050") or {}).get("table_teds_pct", {})
    t4_mdp_deltas = (abl_full or {}).get("mdpbench_vi_20p", {}).get("paired_same_hw_t4", {})
    t4_omni_deltas = (abl_full or {}).get("omnidocbench_en_10p", {}).get("paired_same_hw_t4", {})
    t4_notes = []
    for k, label in [("ABL00_vs_ABL03_NO_RETRY_T4", "ABL-03 No-Retry"), ("ABL00_vs_ABL04_TABLE_ACCURATE_T4", "ABL-04 Table Accurate"), ("ABL00_vs_ABL05_VGG_SEQ2SEQ_T4", "ABL-05 vgg_seq2seq")]:
        dm = t4_mdp_deltas.get(k)
        do = t4_omni_deltas.get(k)
        if dm and do:
            ott = dm.get("score_official_text_table_pct", {})
            mt = dm.get("table_teds_pct", {})
            ot = do.get("table_teds_pct", {})
            oe = do.get("text_edit", {})
            t4_notes.append(
                f"- **Đối chứng cùng GPU Tesla T4 (`ABL-00 Full` vs `{label}`):** `MDP20 All_TT delta = {ott.get('delta_a_minus_b', 0):+.2f} pts` (`{ott.get('mean_a', 0):.2f}%` vs `{ott.get('mean_b', 0):.2f}%`, `p={ott.get('wilcoxon_p')}`), `MDP20 TEDS delta = {mt.get('delta_a_minus_b', 0):+.2f} pts`; `OMNI10 TextEdit delta = {oe.get('delta_a_minus_b', 0):+.4f}`, `OMNI10 TEDS delta = {ot.get('delta_a_minus_b', 0):+.2f} pts`."
            )
    lines.extend([
        "",
        f"- **Phát hiện từ `ABL-02` (`Phase-A-only` vs Full hai pha):** Loại bỏ Phase B (`Docling`) làm `All_TT` trên `MDPBench 20p` giảm **`{p_ab02_m.get('delta_a_minus_b', 0):+.2f}` điểm %** (`p={p_ab02_m.get('wilcoxon_p')}`) do mất toàn bộ cấu trúc bảng HTML (`TEDS 54.49% -> 0.00%`), và trên `OmniDocBench 10p` làm mất **`{p_ab02_o.get('delta_a_minus_b', 0):+.2f}` điểm % `TEDS`** (`p={p_ab02_o.get('wilcoxon_p')}`), đổi lại `TextEdit` thuần văn bản giảm nhẹ (`0.3632 -> 0.3512` trên VI; `0.0426 -> 0.0252` trên EN).",
        *t4_notes,
        *(
            [
                f"- **Phát hiện từ `ABL-01` trên `OmniDocBench 10p EN` (`ABL-00 Ref K1 T4` vs `ABL-01 Docling Local RTX 2050` — ghép cặp cùng 10 trang, không gộp độ trễ khác GPU):** `Docling` đạt `TextEdit = {p_ab01_o_te.get('mean_b'):.4f}` vs v8.0 `{p_ab01_o_te.get('mean_a'):.4f}` (`delta v8 - Docling = {p_ab01_o_te.get('delta_a_minus_b'):+.4f}`, `p={p_ab01_o_te.get('wilcoxon_p')}`), trong khi v8.0 đạt `Table TEDS` cao hơn `{p_ab01_o_td.get('mean_a'):.2f}%` vs `{p_ab01_o_td.get('mean_b'):.2f}%` (`delta = {p_ab01_o_td.get('delta_a_minus_b'):+.2f} pts`, `p={p_ab01_o_td.get('wilcoxon_p')}`)."
            ]
            if p_ab01_o_te else []
        ),
        f"- **Kiểm toán `ABL-06` (`table_engines` trên toàn bộ `260` trang P0, xem [abl06_table_engine_audit.json](results/abl06_table_engine_audit.json)):** `EXT-02` ghi nhận `45 docling_tableformer` vs `5 heuristic` (`1/5` false positive trên `n_gt_table=0`, `4/5` phát lặp dual-engine); `EXT-01 K1 baseline98` ghi nhận `61 docling_tableformer` vs `5 heuristic` (trong đó **`3/5` là false positive trên trang `n_gt_table=0`**); `EXT-01 K1 recovery100` tổng cộng `89 docling_tableformer` vs `6 heuristic`.",
        "",
        "## 7. Tài nguyên, Hiệu năng Phần cứng & Độ ổn định Vận hành",
        "",
        "Chi tiết độ trễ mean/median/p95 và VRAM/RAM RSS tách riêng theo 4 lớp phần cứng (`Local RTX 2050 4GB`, `Local CPU`, `Kaggle T4 16GB`, `Mixed Composite`) được xuất đầy đủ tại Sheet `08_Hieu_Nang_Phan_Cung` trong [KET_QUA_EXTERNAL_GT_BENCHMARK_V8.xlsx](results/KET_QUA_EXTERNAL_GT_BENCHMARK_V8.xlsx).",
        "",
        "### Nhật ký Sự cố Vận hành (`OP-01`, `OP-02`, `OP-03`)",
    ])
    for inc in incs:
        lines.append(f"- **`{inc['incident_id']}` (`{inc['task_id']}`):** {inc['root_cause']} -> **Chính sách xử lý:** {inc.get('policy') or inc.get('remediation')}.")

    lines.extend([
        "",
        "## 8. Sổ Đăng Ký Điểm Yếu Mô-đun (`WK-01` .. `WK-10`)",
        "",
        "| ID | Mô-đun | Mức độ | Tác động định lượng chính | Hướng khắc phục ưu tiên |",
        "|---|---|---|---|---|",
    ])
    for w in weaks:
        lines.append(f"| `{w['id']}` | `{w['module']}` | **{w['severity']}** | {w['metric_impact']} | {w['remediation']} |")

    lines.extend([
        "",
        "## 9. Cổng Nghiệm Thu (`EGT-01..EGT-08`), Tái lập & Sử dụng trong Bài báo",
        "",
        "| Gate | Nội dung | Trạng thái | Bằng chứng |",
        "|---|---|---|---|",
    ])
    for g in aud.get("acceptance_gates", []):
        lines.append(f"| `{g['gate']}` | {g['name']} | `{g['status']}` | {g['evidence']} |")

    methods_text = (
        "We evaluated OCR PDF v8.0 against externally published document parsing benchmarks using version-pinned official evaluation protocols. All predictions were generated strictly without reading ground-truth annotations. Benchmark provenance, model training overlap, input modality (digital vs. photographed), evaluator versions, hardware separation (RTX 2050 4 GB vs. Kaggle Tesla T4 16 GB), operational incidents (`OP-01`, `OP-02`, `OP-03`), and per-module failure modes (`WK-01`..`WK-10`) were logged. A separate internal 500×86 annual-report matrix remains isolated for downstream keyword-recovery evaluation rather than mixed with external full-page parsing claims."
        if all_done else
        "We are evaluating OCR PDF v8.0 against externally published document parsing benchmarks using version-pinned official evaluation protocols (full EXT-02 4 systems, EXT-01 100p all 3 systems across K1/K2/local RTX 2050 Docling, EXT-03, EXT-04, and T4 ablations AB00/03/04 + local ABL-01/02/06 completed; remaining Kaggle AB05 run pending delivery). Predictions are generated strictly without access to ground-truth annotations, with hardware classes, training-overlap caveats, and module failure modes explicitly separated."
    )
    lines.extend([
        "",
        f"**Đoạn Methods tiếng Anh (`{'FINAL' if all_done else 'INTERIM'}`):**",
        f"> {methods_text}",
        "",
        "## 10. Hạn chế & Tài liệu Tham khảo",
        "",
        "1. `Formula CDM` hiện là `NOT_EVALUATED` trên Windows; mọi tổng hợp `EXT-02` neo chặt vào cohort cố định `144` trang không công thức và `EXT-01` báo cáo riêng từng metric thành phần (`TextEdit`, `TEDS`, `RO_Edit`, `FormulaEdit`).",
        "2. `PP-StructureV3` trên `EXT-02` (`160p`) gặp `20/160` native crashes được giữ đủ trong mẫu số (`coverage = 87.50%`), đồng thời cung cấp chẩn đoán phụ `n=140` non-crash rõ ràng.",
        "3. `EXT-01` dùng stratified subset `N=100` (`seed=20261201`) và `EXT-04` có cảnh báo `KNOWN_OVERLAP` với `Docling Heron`; không so gộp trực tiếp với bảng điểm Full-1651 `reported` hoặc tuyên bố khái quát unseen trên DocLayNet.",
        "",
        "**Tài liệu tham khảo khóa tại [REFERENCES.bib](REFERENCES.bib):** `ouyang2025omnidocbench`, `li2026mdpbench`, `smock2022pubtables`, `pfitzmann2022doclaynet`, `zheng2021gte`, `vu2021mcocr`, `docling2024technical`, `livathinos2025heron`, `nassar2022tableformer`.",
        "",
    ])

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[build_markdown_report] Wrote {out_path} ({len(lines)} lines, status={status_label})")
    if copy_to_baibao and BAIBAO_DIR.is_dir():
        dst_md = BAIBAO_DIR / out_path.name
        shutil.copy2(out_path, dst_md)
        xlsx = EXT_ROOT / "results" / "KET_QUA_EXTERNAL_GT_BENCHMARK_V8.xlsx"
        if xlsx.is_file():
            shutil.copy2(xlsx, BAIBAO_DIR / xlsx.name)
        print(f"[build_markdown_report] Copied deliverables to {BAIBAO_DIR}")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_MD)
    parser.add_argument("--copy-to-baibao", action="store_true")
    args = parser.parse_args()
    build_report(args.out, copy_to_baibao=args.copy_to_baibao)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
