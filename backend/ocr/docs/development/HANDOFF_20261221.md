# Bàn giao

21/12 · [Tích hợp sau GĐ4](../../../../docs/architecture/PLAN_REVIEW.md). Gói Windows gọi worker CPU trong môi trường OCR tách riêng. Đã kiểm nhánh từ chối lô thiếu dữ liệu. Chưa chạy lô hợp lệ hay GPU. Giữ thuật toán, model, GT, kho gốc và điểm dừng M.3–M.4.

18/12 · Codex và kiểm tra tại gốc `docs/CODEX_TEAM.md`

18/12/2026 · Ubuntu, lượt CI `50253220053` bỏ qua 10 ca bảng quét do thiếu phông hệ thống. `default_font()` dùng Noto Sans đi kèm khi cần. Chạy pytest `test_v6_scan_table_experiment.py` mô phỏng thiếu phông, đạt 15/15. Xem `scratch/ci-v8-font-no-system.xml`. Kiểm lại CI hai hệ điều hành. Chưa đo độ chính xác trên nhãn chuẩn.

18/12/2026 · OCR V8 nằm trong `backend/ocr`, mã trích xuất `0ada8700d6ff5f1a`. Xem [bản độc lập](BAN_DOC_LAP.md) và [mốc nguồn](v8-source.json) từ `ac67962`. Đã chỉnh notebook và CI. Bản sạch đạt 101 ca pytest Kaggle, snapshot và bản đồ, xem `.tmp/github-review-pytest.log` ở gốc sản phẩm. Tài liệu hiệu năng cục bộ nằm ngoài Git.

Khôi phục sổ V8, kiểm tra cấu hình qua Git tạm. Hồi quy `scripts/run_pytest_scratch.py` với unit, scientific, legacy_compat, Docling sync và 11 ca CUDA riêng đạt 3.205, còn 1 ca Linux. Xem `scratch/v8-regression-final.json`. `scripts/check_knowledge_map.py --check` báo `STALE`, cần rà lại bảy tệp đã đổi từ `dcd70cd`.

21/11/2026. Xuất bản `codex/publish-v8-20261120` tại `dcd70cd`, [OCR_pdf/main](https://github.com/VuTuanAn1403/OCR_pdf), hợp nhất `37ca301`, giữ reading-order/Markdown V8.0.0. Khóa `BASELINE-V8-20261119-002` (`7745704`, LOCKED, 37 model) không nhận dạng extraction mới. [Kết quả công khai](../../benchmark/evidence/v8_publication_20261121.json). Log và receipt chỉ có cục bộ.

## Q15–Q19 · 19/11/2026

- **Q15 A:** `PROMOTE` C1 bất biến `006`, Q6 B/Q7 A, baseline `1a6864c`.
- **Q16 B:** `HOLD` C2 `×2`, `V8-050`; giữ tắt `recognition_line_upscale`, [candidate](../../config/candidates/v8_050_line_upscale2.yaml).
- **Q17 A:** `PROMOTE` C4 `vgg_transformer`, `V8-065`; [profile](../../config/profiles.yaml), [model registry](../../models/v62/runtime-models.json). Audit 17 `absent`/207 `missing_from_table`: `scratch/v8/v8_065_table_number_absent_audit_20261119.json`.
- **Q18 A:** `PROMOTE` C5 `PP-DocLayout_plus-L`, `V8-070`; ONNX pha A, Heron pha B.
- **Q19 A:** `PROMOTE` `V8-160`, `8.0.0`; alias `v7.0`/`v6.3`. Holdout dấu giữ `FAIL` (`1,037% > 0,01%`), `quality` giữ `NOT_EVALUATED`.

## Đã đóng lộ trình, chưa nghiệm thu chất lượng

- [Backlog](../../cai%20tien%20v2/06_BACKLOG_V8.csv): **38 DONE**, không còn TODO/IN_PROGRESS. [Registry](../../cai%20tien%20v2/10_TRANG_THAI_V8.json): **11/11 pha DONE** (`R1, P0–P9`); năng lực bảng G04/L6 vẫn `PARTIAL`.
- GT cũ: 1.255 ô số/43 bảng/23 trang, reading order AAA 4 trang, keyword dev 718 trang. [Lựa chọn](../../cai%20tien%20v2/bao_cao/CANDIDATE_SELECTION_DOSSIER.md), [baseline](../../cai%20tien%20v2/bao_cao/BASELINE_LOCK_REPORT.md). Các lượt cũ chưa nghiệm thu mã trích xuất mới.

## Cập nhật

- [DTI V2](dti/KE_HOACH_TICH_HOP_DTI_V2.md) · [V3 → V3.1](dti/PHAN_BIEN_DTI_V3.md)
- 17/12 push ocr_pdf/main 353eca7. [CI](https://github.com/VuTuanAn1403/OCR_pdf/actions/runs/50073418676) 19 đạt, 2 bỏ qua. README ac67962 khớp GitHub, pytest 36/36.

- **17/12 [P1 vòng 2](../performance/p1r2_20261217/P1R2_RESULTS.md)**. Đã bật A4, cửa sổ 2 token, chỉ mục bảng và cache hình học. `0ada8700d6ff5f1a` khớp bản đo. Hai cặp lạnh 10 PDF giảm 4,71%, 14,66 giây/trang. Cả hai khớp chữ, điểm, số, thứ tự và bảng 1.172 trang với [mốc 16/12](../performance/p1_cold_20261215_01/P1_COLD_RESULTS.md). Pytest 3.202 đạt, 1 bỏ qua. Smoke GPU đạt. Theo dõi RAM, SMC 47, ASM và HDC. Nhãn AI, `NOT_EVALUATED`. Dùng output mới.
- **15/12 [P0.1 + P0.2](../performance/benchmark_10pdf_20261214/P0_DIAGNOSTICS_20261215.md)**. Pha A 20/20 trang khớp 1.289 khối, thử lề mọi phạm vi 53,07% thời gian OCR mẫu. Docling 5×20 lượt, không tái hiện crash/gai warm. Tách riêng parser có dấu AV khi dựng ảnh (77/80). PDFium đổi ô trên 7/20 trang. Giữ cấu hình.
- **14/12 [Benchmark](../performance/benchmark_10pdf_20261214/PERFORMANCE_AND_WEAKNESS_AUDIT.md)** ([giao thức](../performance/benchmark_10pdf_20261214/MEASUREMENT_PROTOCOL.md)). 10 PDF, 1.172 trang, `9fab145ee710406e`, `21.411,90s`, `3,284 ppm`, audit 10/10. Docling fallback COM p78, ASM p9. Nhãn `AI_DRAFT`, `quality: NOT_EVALUATED`.
- **14/12 [Đóng lab](PROJECT_STATE.md)**. Giữ 13 tối ưu mặc định, gỡ 10 module thử. [FFN 65–124](../performance/ffprefix_20261214/PERFORMANCE_AUDIT.md) · [khởi động 12/12](../performance/worker_startup_20261212/PERFORMANCE_AUDIT.md).
- **05/12 Frontend/backend & Audit:** `ocr_pipeline/{cli,backend,scheduler}.py` chạy CLI → CPU → subprocess/JSON (`workers=1`, A→B→export); `scripts/serve_review_sheets.py` chỉ duyệt HTML. Giữ `REVIEW_REQUIRED` ([báo cáo](../../PROJECT_CLEANUP_REPORT.md), [quyết định](DECISIONS.md)). Dọn scratch 05/12 xóa 517 thư mục `runs/*/pytest` (`C:/kk_2/_scratch_review_20261205/KET_QUA_XOA_517_LUOT.md`).
- **04/12**. Xem [nhật ký lưu trữ](CLEANUP_20261204.md).
- **23/11–03/12**. Các báo cáo nghiên cứu và kho `GT_RESULTS` thuộc môi trường cũ. Bản tích hợp chỉ dùng [tổng quan công nghệ](../../TONG_QUAN_CONG_NGHE.md) và [lịch sử](CLEANUP_20261204.md#bàn-giao-lịch-sử-được-giữ) làm tài liệu tham khảo.

- 21/12/2026 · [GĐ2](../../../../docs/architecture/PHASE_2.md) chỉnh bên ứng dụng gọi bridge CPU, thêm hạn chờ, hủy và thử lại theo nguồn. Không đổi model, extraction hay thuật toán. Kiểm kỹ thuật trong .tmp/gd2-c05e/smoke.log tại gốc tích hợp. Bản đồ V8 báo SOURCE ac67962, verified_head dcd70cd STALE. Không chạy inference mới, chất lượng NOT_EVALUATED.

- 21/12/2026 · [GĐ3](../../../../docs/architecture/PHASE_3.md) tách phần quản lý tiến trình ứng dụng sang report_app/adapters/process.py. Thêm cờ kiểm dữ liệu vùng và đơn vị tại dịch vụ kiểm định. Kiểm chọn lọc .tmp/gd3-c05e/target.log và sources.log. Không đổi inference, không đánh giá lại chất lượng.

- 21/12/2026 · [GĐ4](../../../../docs/architecture/PHASE_4.md) chỉ dùng SyntheticBridge với PDF mẫu trong bản CPU. Không đóng gói model, không thực hiện nhận dạng mới. Log ứng dụng tại .tmp/gd4-c05e/installed-smoke.log và browser.log. Giữ nguyên trạng thái OCR.
