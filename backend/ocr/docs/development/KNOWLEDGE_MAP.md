# Bản đồ kiến thức cho Agent

- 14/12 · [Chi phí kiểm KV](../performance/kv_guard_20261214/PERFORMANCE_AUDIT.md) · [Đo lại và hoàn tác](../performance/kv_guard_20261214/OPTIMIZATION_PLAN.md).

- 14/12 · [Tái sử dụng KV](../performance/decoder_tiles_20261214/PERFORMANCE_AUDIT.md) · [Kiểm FP32](../performance/decoder_tiles_20261214/ACCURACY_REGRESSION_REPORT.md) · [Bật tắt](../performance/decoder_tiles_20261214/OPTIMIZATION_PLAN.md).

- 14/12 · [Thời gian retry](../performance/retry_fp32_20261214/PERFORMANCE_AUDIT.md) · [Bảo toàn phiếu](../performance/retry_fp32_20261214/ACCURACY_REGRESSION_REPORT.md) · [Cách tắt](../performance/retry_fp32_20261214/OPTIMIZATION_PLAN.md).

- 14/12 · [Thời gian từng trang](../performance/line_decoder_20261214/PERFORMANCE_AUDIT.md) · [Biên ghép](../performance/line_decoder_20261214/ACCURACY_REGRESSION_REPORT.md) · [Cờ](../performance/line_decoder_20261214/OPTIMIZATION_PLAN.md).

- 14/12 · [Chi phí CPU và pha A](../performance/text_fidelity_20261214/PERFORMANCE_AUDIT.md) · [Duyệt sai khác](../performance/text_fidelity_20261214/HDC_REVIEW/OCR_REVIEW.html) · [Cách chạy](../performance/text_fidelity_20261214/OPTIMIZATION_PLAN.md).

- 14/12 · [Kiểm FP32](../performance/spec_guard_20261214/PERFORMANCE_AUDIT.md) · [Lỗi chủ động](../performance/spec_guard_20261214/ACCURACY_REGRESSION_REPORT.md) · [Cờ và rollback](../performance/spec_guard_20261214/OPTIMIZATION_PLAN.md).

- 14/12 · [MASK, retry và lịch ghi graph](../performance/spec_graph_20261213/PERFORMANCE_AUDIT.md) · [Chính sách](../performance/spec_graph_20261213/OPTIMIZATION_PLAN.md) · [FP32](../performance/spec_graph_20261213/ACCURACY_REGRESSION_REPORT.md).

- 13/12 · [Speculative Decoding](../performance/spec_first_20261213/PERFORMANCE_AUDIT.md) · [Đối chiếu FP32](../performance/spec_first_20261213/ACCURACY_REGRESSION_REPORT.md) · [Cờ và rollback](../performance/spec_first_20261213/OPTIMIZATION_PLAN.md).

- 13/12 · [Xác minh nhiều token trong retry](../performance/retry_verify_20261213/PERFORMANCE_AUDIT.md) · [Giới hạn](../performance/retry_verify_20261213/ACCURACY_REGRESSION_REPORT.md).
- 13/12 · [Crop RGB, decoder và Docling](../performance/crop_cost_20261213/PERFORMANCE_AUDIT.md) · [Hồi quy](../performance/crop_cost_20261213/ACCURACY_REGRESSION_REPORT.md) · [Tắt](../performance/crop_cost_20261213/ROLLBACK.md).
- 13/12 · [Thử attention và CUDA Docling](../performance/attention_cost_20261213/PERFORMANCE_AUDIT.md) · [Bảo toàn ký tự](../performance/attention_cost_20261213/OCR_CONTENT_INTEGRITY.md) · [Cờ](../performance/attention_cost_20261213/ROLLBACK.md).

- 13/12 · [Đo chi phí prefix, kiểm model](../performance/prefix_reuse_20261213/PERFORMANCE_AUDIT.md) · [Kiểm nguồn và dấu](../performance/prefix_reuse_20261213/OCR_CONTENT_INTEGRITY.md) · [Cờ](../performance/prefix_reuse_20261213/ROLLBACK.md).

- 13/12 · [Dựng PDF trung gian và decoder](../performance/decoder_frontier_20261213/PERFORMANCE_AUDIT.md) · [Bảo toàn nguồn ô và thanh](../performance/decoder_frontier_20261213/OCR_CONTENT_INTEGRITY.md) · [Phiên](../../scratch/dev_sessions/20261213-decoder/session.md).

- 13/12 · [P0–P10](../performance/KE_HOACH_TOI_UU_OCR_PDF_V8.md), [bằng chứng tốc độ](../performance/pdf_speed_20261212/PERFORMANCE_AUDIT.md), [5 trang HDC tự chép](../performance/pdf_speed_20261212/ACCURACY_REGRESSION_REPORT.md), [kiểm nguồn](../performance/pdf_speed_20261212/OCR_CONTENT_INTEGRITY.md). Điểm khớp bản nháp tách khỏi chất lượng trên GT độc lập.

- [Worker, VietOCR và Docling](../performance/worker_startup_20261212/PERFORMANCE_AUDIT.md) · [Cờ và rollback](../performance/worker_startup_20261212/OPTIMIZATION_PLAN.md) · [Hồi quy](../performance/worker_startup_20261212/ACCURACY_REGRESSION_REPORT.md). Nguồn `4c1fc7dad6801aa1`. [Graph phân đoạn](../performance/decoder_split_20261212/PERFORMANCE_AUDIT.md) và [chẩn đoán hệ thống](../performance/pdf_system_20261212/PERFORMANCE_AUDIT.md). Hoãn 10 PDF và GT.

Cập nhật 05/12/2026. Đọc [AGENTS](../../AGENTS.md) → [HANDOFF](HANDOFF.md) → một hàng trong [PROJECT_MAP](PROJECT_MAP.md). Dùng `rg` để tìm caller/test trước khi mở rộng phạm vi.

- Trạng thái khoa học duy nhất: `cai tien v2/10_TRANG_THAI_V8.json`; dùng `scripts/check_knowledge_map.py --summary`. Tài liệu này không sao chép hoặc nâng trạng thái quality.
- Runtime pha A đã tích hợp: [số đo/giới hạn](../performance/phase_a_safe_runtime_20261211/PERFORMANCE_AUDIT.md), [hồi quy](../performance/phase_a_safe_runtime_20261211/ACCURACY_REGRESSION_REPORT.md); source9c1fed70de1318a6, evidence `scratch/phase_a_safe_runtime_20261211_001`.32 trang/34 cặp exact; GPU token có guard, batch4/FP32, mask cache tắt. GT độc lập NOT_EVALUATED, không đổi registry theo performance/parity.
- Full ASM151, chỉ đo12/12: [audit](../performance/full_document_asm_20261212/PERFORMANCE_AUDIT.md), [quality](../performance/full_document_asm_20261212/ACCURACY_REGRESSION_REPORT.md); main57m25/A52m03/B3m08, primary87,50%fullwall. Diagnostic148 tách riêng:394/476retrycrop,10.634decodersteps; serializerNaN giữ raw, boundedtrace hoàn tất. Source/config không đổi, không bật tối ưu mới; GT NOT_EVALUATED. Evidence `scratch/full_document_perf_20261212_002`.
- Hiện trạng audit: [PROJECT_STATE](PROJECT_STATE.md); chính sách đã áp dụng: [DECISIONS](DECISIONS.md); số đo/lỗi/rollback: [PROJECT_CLEANUP_REPORT](../../PROJECT_CLEANUP_REPORT.md).
- Hiệu năng pha A 11/12: [audit](../performance/phase_a_20261211/PERFORMANCE_AUDIT.md), [E01–E07](../performance/phase_a_20261211/OPTIMIZATION_PLAN.md), [hồi quy](../performance/phase_a_20261211/ACCURACY_REGRESSION_REPORT.md). Benchmark và profiler tách riêng; evidence cục bộ `scratch/phase_a_perf_20261211`, không nâng quality theo speed/crop parity.
- Phụ lục100 trang/10 PDF: [số đo, lỗi và bottleneck](../performance/phase_a_crosspdf_20261211/PERFORMANCE_AUDIT.md), [HOLD](../performance/phase_a_crosspdf_20261211/ACCURACY_REGRESSION_REPORT.md); evidence `scratch/phase_a_crosspdf_20261211_001`. 97 cặp hoàn tất,3 baseline timeout; SGN sleep được quarantine và rerun, giữ mọi raw attempt. Pha A chưa điền page.raw_text: so selected block/cell strings và Markdown, không dùng trường rỗng làm text parity.
- Module và dependency: `config/module_map.json`, `pyproject.toml`; đồ thị AST và package đầy đủ ở thư mục bằng chứng được ghi trong báo cáo. Heuristic không chứng minh code chết.
- Worker chữ/Docling dùng hai lock riêng ở `requirements/v62`; CPU app dùng `requirements/v63`. `requirements.txt` và extras in-process là dải hỗ trợ, không thay lock tái lập.
- Không nạp PDF, weights, corpus JSON, toàn bộ log hoặc lịch sử phiên vào ngữ cảnh. Đọc manifest/tóm tắt, rồi đúng artifact cần kiểm.
- `GT_RESULTS`, benchmark, input/output, model, bài báo và lịch sử `scratch` phải giữ; `REVIEW_REQUIRED` là danh sách cần xác minh, không phải danh sách xóa.

Dùng byte tài liệu để theo dõi kích thước ngữ cảnh; chưa đo token nên không công bố mức tiết kiệm token.
