# Bản đồ tra cứu OCR PDF

Rà soát 05/12/2026 trên checkout `codex/publish-v8-20261120`, HEAD `e8c3c81` có thay đổi chưa commit. Kiểm lại Git/identity khi tiếp quản. [Báo cáo audit](../../PROJECT_CLEANUP_REPORT.md) chứa số đo và giới hạn; không dùng số test đạt để suy accuracy.

## Chọn nguồn trước khi đọc mã

| Câu hỏi | Nguồn |
| --- | --- |
| OCR | [RGB](../performance/crop_cost_20261213/PERFORMANCE_AUDIT.md), [KV](../performance/kv_guard_20261214/PERFORMANCE_AUDIT.md), [đo](../../scripts/audit_pdf_runtime.py), [băm](../performance/prefix_reuse_20261213/PERFORMANCE_AUDIT.md), [ô](../../scripts/audit_table_tokens.py), [đo](../performance/attention_cost_20261213/PERFORMANCE_AUDIT.md) |
| Giải mã dài, dựng trang Docling, truy nguồn ô | [Đo](../performance/decoder_frontier_20261213/PERFORMANCE_AUDIT.md), [cờ](../performance/decoder_frontier_20261213/ROLLBACK.md), [ocr_bridge](../../src/ocr_structure/ocr_bridge.py), [audit_table_evidence](../../scripts/audit_table_evidence.py) |
| Tốc độ, dấu thanh, điều tra chữ thêm và ô thiếu nguồn | [Phép đo](../performance/pdf_speed_20261212/PERFORMANCE_AUDIT.md), [cờ](../performance/pdf_speed_20261212/ROLLBACK.md), [score_vietnamese_tones](../../scripts/score_vietnamese_tones.py), [build_ocr_review](../../scripts/build_ocr_review.py). Chạy hai script riêng sau OCR. |
| Quy tắc và tiếp quản | [AGENTS](../../AGENTS.md), [HANDOFF](HANDOFF.md), [quy trình](README.md) |
| Ngữ cảnh, hiện trạng, quyết định audit | [KNOWLEDGE_MAP](KNOWLEDGE_MAP.md), [PROJECT_STATE](PROJECT_STATE.md), [DECISIONS](DECISIONS.md) |
| Cài đặt/lệnh/output | [README](../../README.md), [thiết kế](../../ARCHITECTURE.md) |
| Trạng thái v8, backlog, cổng chất lượng | `scripts/check_knowledge_map.py --summary`; [registry duy nhất](../../cai%20tien%20v2/10_TRANG_THAI_V8.json), [backlog](../../cai%20tien%20v2/06_BACKLOG_V8.csv) |
| Cấu hình/model/dependency | [profiles](../../config/profiles.yaml), [model registry](../../models/v62/runtime-models.json), [manifest](../../pyproject.toml), [worker locks](../../requirements/v62), [supervisor locks](../../requirements/v63) |
| Alias và lịch sử | [module map](../../config/module_map.json), [lưu trữ v7](../../cai%20tien%20v2/09_LUU_TRU_CAI_TIEN_V7.md), [bàn giao 13/11](BAN_GIAO_CHI_TIET_20261113.md), [cleanup 04/12](CLEANUP_20261204.md) |

## Module, caller và test

Entry point: `run_ocr.py`/`run_batch.py` → `src.ocr.cli.unified` → `ocr_pipeline.cli.main`. Giữ alias `src.ocr`; import động và API bên ngoài không thể kết luận chỉ bằng caller tĩnh.

| Phạm vi | Mã cần mở | Kiểm sát phạm vi |
| --- | --- | --- |
| CLI/batch/resume/analysis | [ocr_pipeline](../../src/ocr_pipeline/README.md) | `tests/unit/test_v63_pipeline.py`, `test_analysis_run.py`, `test_stage_cache.py` |
| Config/identity/model/process | [ocr_runtime](../../src/ocr_runtime/README.md) | `tests/unit/runtime`, `test_model_identity.py` |
| Hợp đồng/provenance/hash/receipt | [contracts](../../src/ocr_contracts/README.md), [artifacts](../../src/ocr_artifacts/README.md) | `tests/unit/contracts`, `artifacts`, `test_import_contracts.py` |
| Worker/cô lập GPU | [ocr_workers](../../src/ocr_workers/README.md), [khởi động, Docling và công tắc](../performance/worker_startup_20261212/OPTIMIZATION_PLAN.md) | `test_worker_protocol.py`, `test_v63_worker_acceptance.py`, `test_worker_startup.py` |
| Render/PDF/tọa độ | [ocr_pdf_io](../../src/ocr_pdf_io/README.md) | `tests/unit/pdf_io` |
| Nhận dạng/detector/orientation | [ocr_recognition](../../src/ocr_recognition/README.md) | `tests/unit/recognition`, `test_routing.py` |
| Hiệu năng pha A, decoder/retry, E01–E07 | [audit](../performance/phase_a_20261211/PERFORMANCE_AUDIT.md), [kế hoạch](../performance/phase_a_20261211/OPTIMIZATION_PLAN.md); `scripts/{profile_phase_a,benchmark_phase_a_crops,phase_a_perf_lab}.py` | `scripts/verify_phase_a_perf_lab.py`; [hồi quy](../performance/phase_a_20261211/ACCURACY_REGRESSION_REPORT.md) |
| Đo100 trang/10 PDF, timeout và sleep | [phụ lục](../performance/phase_a_crosspdf_20261211/PERFORMANCE_AUDIT.md); `scripts/{benchmark,analyze,verify}_phase_a_crosspdf.py` | [hồi quy/HOLD](../performance/phase_a_crosspdf_20261211/ACCURACY_REGRESSION_REPORT.md); `scratch/phase_a_crosspdf_20261211_001/final_verification.json` |
| Thực thi VietOCR giữ semantics, placement live | [runtime](../../src/ocr_recognition/vietocr_runtime.py), [audit](../performance/phase_a_safe_runtime_20261211/PERFORMANCE_AUDIT.md); `config/profiles.yaml` | `tests/unit/recognition/test_vietocr_runtime.py`, `tests/unit/runtime/test_torch_placement_audit.py`; `scripts/verify_phase_a_runtime_deployment.py` |
| Mốc ASM151 trước nâng cấp | [audit](../performance/full_document_asm_20261212/PERFORMANCE_AUDIT.md), `scratch/full_document_perf_20261212_002/{run_measurement,analyze,profile_current,trace_crops}.py` | 151A/151B, 14 đối chiếu và chẩn đoán trang 148 |
| K/V và CUDA Graph trong decoder | [decoder](../../src/ocr_recognition/vietocr_decoder.py), [mốc graph rộng](../performance/decoder_replay_20261212/OPTIMIZATION_PLAN.md), [graph phân đoạn và rollback](../performance/decoder_split_20261212/OPTIMIZATION_PLAN.md) | `tests/unit/recognition/test_vietocr_decoder.py`, `scratch/decoder_split_20261212_001/{gates,cold_pairs,verify_deployment}.py` |
| Đo PDF toàn trình, chấm nhãn và phát hiện sai cột | [quy trình](../performance/pdf_system_20261212/MEASUREMENT_PROTOCOL.md), [điểm nghẽn](../performance/pdf_system_20261212/PERFORMANCE_AUDIT.md), [đánh giá](../performance/pdf_system_20261212/ACCURACY_REGRESSION_REPORT.md) | `scripts/{score_pdf_labels,audit_pdf_structure}.py`, `tests/unit/{test_score_pdf_labels,test_pdf_structure_audit}.py` |
| Dấu/bảo toàn số | [ocr_text](../../src/ocr_text/README.md) | `tests/unit/text`, `test_v6_numeric_guard.py` |
| Layout/bảng/Docling | [ocr_layout](../../src/ocr_layout/README.md), [ocr_structure](../../src/ocr_structure/README.md) | `test_v6_layout_adapters.py`, `tests/unit/structure` |
| Reading order/export/ghép trang | [ocr_document](../../src/ocr_document/README.md), [L5](../../src/ocr_document/TABLE_STITCH_V7.md) | `tests/unit/document`, `test_migration_v63_export_baseline.py` |
| Keyword/Excel/matrix | [ocr_keywords](../../src/ocr_keywords/README.md), [ocr_reporting](../../src/ocr_reporting/README.md) | `tests/unit/keywords`, `reporting`, `test_review_keyword_occurrences.py` |
| GT/chỉ số/holdout | [giao thức](../quality_assurance/GROUND_TRUTH_PROTOCOL.md), [nhãn](../../benchmark/ground_truth_tools/ANNOTATION_V6.md), [đo khoa học](../../benchmark/scientific_evaluation), [challengers](../../benchmark/challengers/README.md) | `tests/scientific`, `scripts/run_v8_evidence_chain.py` |
| Ngữ cảnh/registry | [build_dev_context](../../scripts/build_dev_context.py), [check_knowledge_map](../../scripts/check_knowledge_map.py) | `test_build_dev_context.py`, `test_check_knowledge_map.py` |

## Xác minh

Chạy bằng `.venv/Scripts/python.exe -B scripts/run_pytest_scratch.py <test> -q --capture=fd`. Runner tạo output mới và JUnit/log dưới `scratch/runs/`; không tái sử dụng `--basetemp` cũ. Hồi quy chuẩn: `tests/unit tests/scientific tests/legacy_compat`. Integration/golden thiếu input phải báo skip; test BHN dùng profile lịch sử tường minh, xem phạm vi trong báo cáo.

Đổi tài liệu/registry: `scripts/check_knowledge_map.py --check`. OCR thật: `scripts/smoke_unified.py --output output/<moi>` và `scripts/audit_batch_outputs.py --validate`. Benchmark: `benchmark/perf/run_perf.py --pdf <pdf> --ground-truth <gt> --repeat 3 --output <moi>`; quality độc lập và ngưỡng nghiệm thu vẫn theo registry/giao thức, không theo smoke.
