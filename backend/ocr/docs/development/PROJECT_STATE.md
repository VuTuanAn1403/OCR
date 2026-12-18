# Hiện trạng dự án sau audit 05/12/2026

## Hệ thống PDF ngày 17/12/2026

[P1 vòng 2](../performance/p1r2_20261217/P1R2_RESULTS.md) đã tích hợp A4 giữ nhóm GPU, cửa sổ hai token, chỉ mục vị trí token bảng và cache hình học. Bốn cờ độc lập nằm trong `vietocr_inference` và `document_layout`. Phương thức đọc vẫn là `region_tree_graph_v1`. Định danh `extraction=0ada8700d6ff5f1a` khớp mã đã đo. Dùng thư mục output mới.

Hai cặp lạnh A→B và B→A trên 10 PDF cho thời gian trung bình 17.179,32 giây (14,66 giây/trang), giảm 4,71% so với đối chứng cùng đợt và 2,38% so với 16/12. Pha A giảm 5,15%, fallback 2,41%, export 3,70% so với đối chứng cùng đợt. ASM và HDC lần lượt chậm hơn 0,33% và 0,52%. SMC 47 vẫn mất 151,56–154,03 giây. Theo dõi RAM trống, thấp nhất 0,245 GiB ở B02.

Hai bản chạy ứng viên đều khớp 1.172 trang với mốc 16/12 và đối chứng cùng cặp, kể cả dấu, số, confidence, thứ tự đọc và liên kết bảng. Có [9.639 phiếu được lược](../performance/p1r2_20261217/OMITTED_VOTES.csv) trong bằng chứng chữ. Không có lỗi OCR, timeout, crash native, OOM hoặc gai Docling warm ≥34 giây. Vẫn 25.574 cảnh báo mỗi lượt và 10/10 tài liệu `NEEDS_REVIEW`. Giữ `quality=NOT_EVALUATED` vì toàn bộ nhãn là nháp AI.

## Hệ thống PDF ngày 16/12/2026

[Nghiệm thu P1 trên 10 PDF](../performance/p1_cold_20261215_01/P1_COLD_RESULTS.md). Giữ P0.3-A/B và P1.1 đã tích hợp, gồm định danh cache adapter, bảo vệ `canvas_size` và ghi stack khi chuyển đổi Docling kéo dài. Định danh `extraction=ac7f14f21a5fedbd`, `text=876b794561a70df5`, `structure=ea9da6ebc6f62b0a`. Chạy lạnh 1.172 trang hết 17.598,36 giây, nhanh hơn 17,81% so với mốc 14/12, trung bình 15,02 giây/trang. CLI, audit và GPU PASS cả 10 PDF. Không có lỗi OCR, lỗi native hay gai warm ≥ 34 giây trong đợt này. COM 78 và ASM 9 hết fallback Docling. Khớp chuỗi 50.821 số, 1.351 bảng, 49.173 ô, công thức, chữ, confidence, nguồn và liên kết bảng. Đỉnh VRAM 3.549 MiB, SMC 47 mất 168,49 giây ở pha A. Còn 25.574 cảnh báo và cả 10 PDF đều `NEEDS_REVIEW`.

[Thử nghiệm theo từng bước](../performance/benchmark_10pdf_20261214/P1_EXECUTION_20261215.md). Không đưa A4 và fallback trực tiếp vào profile vì chưa đạt ngưỡng thời gian. Thử thứ tự đọc phát sinh thay đổi bằng chứng nối bảng GEG 16–17 hoặc làm xấu chỉ số. Chưa bật P1.4. DSER trên chữ gốc 7,226%, trên chữ xuất 7,202%, chưa đạt 6,50%. Nhãn đều là nháp AI, giữ `quality=NOT_EVALUATED`. Mọi lần chạy mới dùng thư mục đầu ra riêng.

## Mốc P0.3 ngày 15/12/2026

[Tích hợp P0.3-A và P0.3-B](../performance/benchmark_10pdf_20261214/P03_INTEGRATION_20261215.md). Profile `unified_gpu_full_ocr` bật mặc định ba tối ưu thử lề VietOCR và dựng ảnh đồng bộ cho PDF cầu nối Docling. Mỗi chuỗi CUDA Graph chỉ được tăng giới hạn khi có đủ lịch sử và còn ít nhất 1.280 MiB VRAM trống. Định danh mới là `extraction=ed46b8c837076edd`, `text=92c61de87fc4e11e` và `structure=93a9291a845e6a58`. Giữ nguyên mô hình, khóa phụ thuộc, chính sách nhận dạng và `quality=NOT_EVALUATED`. Dùng thư mục output mới. Số liệu toàn bộ 1.172 trang ngày 14/12 thuộc định danh cũ.

## Hệ thống PDF ngày 14/12
- **Benchmark 10 PDF / 1.172 trang (14/12/2026):** Chạy lạnh toàn bộ 10 PDF (`D:\PDF\pilot`) bằng cấu hình chuẩn `unified_gpu_full_ocr` (`config/profiles.yaml`, `--assets jpeg`, `page_timeout_seconds: 180`), hoàn tất `10/10` với `CLI_EXIT_0`, `audit_exit = 0`, `ocr_errors = 0`, không còn timeout `180s` (`SMC p33` đạt `55,41s`). Fingerprint thực thi: `extraction=9fab145ee710406e`, `text=2ccf24922ee3af4b`, `structure=23805ff3a3d1ec1a` (sau chuyển đổi CRLF->LF ở `vietocr_decoder.py` không đổi logic; kiểm chứng `test_vietocr_decoder.py`: `17 passed` tại `scratch/runs/20261214-205726-85717f29`). Tổng thời gian CLI: **`21.411,90s`** (`3,284 ppm`), gồm Pha A `17.154,25s` (`80,12%`, `primary_ocr_s=14.664,63s`, `fallback_s=1.998,55s`), Pha B `3.052,83s` (`14,26%`), Export `528,29s` (`2,47%`), Overhead `676,53s` (`3,16%`); CUDA Graph hit `94,71%` (`4.486.950 / 4.737.460`), đỉnh VRAM `3.011 MiB`, đỉnh RSS `5,955 GiB`, RAM trống tối thiểu `0,221 GiB`. So với mốc 12/12 (`EVF`, `GEG`, `COM`, `ASM`), Pha A giảm **`43,98%–58,73%`** và giữ khớp từng bit chỉ số chất lượng, nhưng Pha B tăng `+95,3%..+186,8%` do các trang warm bị gai `34–50s` trong Docling và `2` crash `0xC0000005` (`FAILED_FALLBACK` tại `COM p78`, `ASM p9`). Điểm nghẽn chính: Retry Inference `SMC` (`4.832,28s`, `60,57%` block retry, max `177,50s`), `fallback_s` (`1.998,55s`), gai Docling Pha B và áp lực RAM. Đối chiếu ngoại tuyến với nhãn `AI_DRAFT` (`C:\kk_2\GT nhan`, `1.172` trang): `CER=0,1863`, `WER=0,2514`, `DSER=0,0723`, `num_recall=0,8654`, `num_precision=0,8097`, `cell_recall=0,2907`, `numeric_cell_recall=0,3402`, `shape_recall=0,3356`, `ro_displaced=0,0329`, `table_token_flagged=4.735`. Các điểm yếu nổi bật gồm cấu trúc/căn ô bảng, xáo trộn thứ tự đọc đa cột (`GEG` `0,1047`), lặp/dư chữ trên scan kém (`SMC`), dấu tiếng Việt ở trang chất lượng thấp và trang ghép đồ họa (`PRODUCT_SHOWCASE_COLLAGE` `CER=0,6129`). Xem [Giao thức đo](../performance/benchmark_10pdf_20261214/MEASUREMENT_PROTOCOL.md) và [Báo cáo hiệu năng & điểm yếu](../performance/benchmark_10pdf_20261214/PERFORMANCE_AND_WEAKNESS_AUDIT.md); `quality` vẫn giữ `NOT_EVALUATED` do toàn bộ nhãn tham chiếu là `AI_DRAFT`.
- **Đóng lab tối ưu (14/12/2026):** Đã giữ nguyên 13 tối ưu đã nghiệm thu và đang bật mặc định (`config/profiles.yaml`: `gpu_token_selection`, `cross_attention_cache`, `cuda_graph`, `split_cuda_graph`, cùng song song khởi động/hash/probe, nạp `meta`, RGB float32, tối ưu CPU và PyMuPDF `Shape`/glyph prefetch, giữ kiểm nguồn `reading_changes` và `preserve_uncertain_punctuation`). Đã gỡ 10 module lab thất bại/dở dang (`vietocr_{linear1,prefix_ffn,shared_blocks,reference,projections,prefix_probe,layer_guard,speculative,guard}.py`, `cuda_probe.py`), toàn bộ hook/cờ thử nghiệm đi kèm, 13 tệp test lab và các ca test lab trong 4 tệp test hỗn hợp; giữ nguyên `docs/performance/` và `scratch/`. Identity ngay sau đóng lab: `extraction=6164fbd51a30df4e`, `text=e7966af3653dafc3`, `structure=23805ff3a3d1ec1a`. Kiểm chứng: test mục tiêu `271 passed` (`scratch/runs/20261214-203855-e0138f6b`), hồi quy `tests/unit tests/scientific tests/legacy_compat` đạt `3.103 passed, 1 skipped (Linux-only), 0 failed` (`scratch/runs/20261214-203931-20c97b38`).

[Xác minh KV](../performance/kv_guard_20261214/PERFORMANCE_AUDIT.md) · 5f51d3c52101000d. Hai trang khớp đối chứng. Pha A giảm 1,63% so với kiểm kép, chậm hơn mặc định 26,86%. Giữ tắt shared_refresh.


[Bộ nhớ KV trong decoder](../performance/decoder_tiles_20261214/PERFORMANCE_AUDIT.md) · a63c4fbbc9ac5ddb. Cờ đối chiếu prefix_probe tắt. Chỉ greedy gốc quyết định chữ. Kết quả trên nhóm ảnh rộng chưa đủ đưa vào đường xuất.

[Đọc lại và GPU](../performance/retry_fp32_20261214/PERFORMANCE_AUDIT.md) · 2c76324e143a0e5a. Giảm chi phí xét phiếu trên CPU, giữ đủ mọi lần đọc. Hai cờ thời điểm ghi và phát lại graph vẫn thử nghiệm. Chưa đạt mục tiêu giảm 30–50%.

[Dòng dài và decoder](../performance/line_decoder_20261214/PERFORMANCE_AUDIT.md) · 7189fcdbd43b9a5b. Tăng tốc tìm khoảng trắng. Giữ tắt đổi điểm cắt và chuỗi GPU. Có biến động xung GPU, chưa chứng minh độ chính xác độc lập.

[Bảo toàn chữ](../performance/text_fidelity_20261214/PERFORMANCE_AUDIT.md) · e8f1fdda1f41da77. Giảm chi phí CPU, thêm đối chiếu lần đọc lại. Hai trang pha A khớp mốc. Mẫu HDC còn lỗi thêm chữ, sai dấu và thiếu liên kết nguồn. Chưa nghiệm thu.

[Xác minh FP32](../performance/spec_guard_20261214/PERFORMANCE_AUDIT.md) · 4a9949810f60b2e3. Chế độ strict kiểm toàn bộ tiền tố trước khi xuất, mặc định tắt. Chưa giữ được 30–50% sau xác minh. Hoãn 10 PDF, GT và pha B.

[MASK và graph](../performance/spec_graph_20261213/PERFORMANCE_AUDIT.md) · b46cde84a0d88037. Đối chiếu có cờ riêng cho lần đầu, retry và lịch tạo graph. Giữ đầu ra greedy. Chỉ đo ngắn, chưa chấm GT. [Kỳ trước](../performance/spec_first_20261213/PERFORMANCE_AUDIT.md) có cách tính khởi tạo khác.

Nguồn `03129328a1dc4cd0`. [Tiền xử lý crop RGB](../performance/crop_cost_20261213/PERFORMANCE_AUDIT.md) giảm trung vị 22,45% riêng bước chuẩn bị trên SGN và SMC. Giữ tất cả retry. Decoder thử và chế độ chờ Docling không qua cổng. Hai cờ dò CUDA vẫn tắt. [Phạm vi kiểm tra](../performance/crop_cost_20261213/ACCURACY_REGRESSION_REPORT.md).

Nguồn `706d4c66dbde658e`. [Đo lại pha B](../performance/attention_cost_20261213/PERFORMANCE_AUDIT.md) giảm 8,55% nhưng một trang chậm 8/8, giữ tắt. Gọi trực tiếp attention chỉ giảm 0,88%. [Rà ký tự theo vị trí](../performance/attention_cost_20261213/HDC_REVIEW/OCR_REVIEW.html). Hoãn 10 file, GT độc lập chưa nghiệm thu.

Nguồn `940aa06fd0ab33fd`. [Chuẩn bị backend](../performance/prefix_reuse_20261213/PERFORMANCE_AUDIT.md) 5,00 → 4,54 giây, 4/4 cặp xác nhận nhanh hơn. HDC 120,85 s, 6 tệp khớp. [Kiểm nguồn token](../performance/prefix_reuse_20261213/OCR_CONTENT_INTEGRITY.md) còn 112 vị trí thiếu liên kết. Giữ nguyên decoder và trạng thái chưa nghiệm thu.

Nguồn `6140f4dd182aef42`. [Dựng PDF trung gian](../performance/decoder_frontier_20261213/PERFORMANCE_AUDIT.md) giảm trung vị 45,44% trên 9 trang. B cô lập giảm 3,56% trên HDC, 4/4 cặp nhanh hơn. Lượt mới 118,73 s, 6 tệp khớp. [36 ô cần duyệt](../performance/decoder_frontier_20261213/HDC_TRACE/index.html). Chưa đạt mục tiêu pha A, chưa nghiệm thu GT.

Nguồn `6de27939cd7d1585`. [Vòng tăng tốc và chẩn đoán](../performance/pdf_speed_20261212/PERFORMANCE_AUDIT.md) chỉ bật kiểm phông song song. Giữ tắt các cờ decoder, crop và Docling mới. HDC tự chép từ ảnh 5 trang, chữ 85,22%, năm thanh 78,52% theo nhãn AI_DRAFT. Còn 22 ô cần xác minh nguồn. Không dùng để nghiệm thu. Hoãn 10 PDF.

Nguồn `4c1fc7dad6801aa1`. [Khởi động worker, model và B](../performance/worker_startup_20261212/PERFORMANCE_AUDIT.md) giảm CLI 19,54% trên một cặp PDF hai trang. Đã bật ba tối ưu, giữ tắt nạp trước Docling. Chưa chứng minh giảm thời gian suy luận B. [Hồi quy và giới hạn](../performance/worker_startup_20261212/ACCURACY_REGRESSION_REPORT.md). Quality NOT_EVALUATED. Hoãn 10 PDF và chấm GT.

Mốc `e4fbae806a3710d5` dùng [graph phân đoạn](../performance/decoder_split_20261212/PERFORMANCE_AUDIT.md). 8 cặp trên 4 trang giảm 51,44% wall trang pha A. Hai cặp CLI 3 trang giảm 9,36% A nhưng tổng CLI chậm 0,79%. Đã dừng [hàng đợi 10 PDF](../performance/pdf_system_20261212/PERFORMANCE_AUDIT.md) sau 3 file hoàn tất trên bản cũ.

Mốc lịch sử `596cae43aaa152a4` dùng [K/V và CUDA Graph](../performance/decoder_replay_20261212/PERFORMANCE_AUDIT.md), giảm 11,72% trên 10 cặp và 8,39% pha A trên 151 trang. Gồm phục hồi Docling, tổng CLI dài hơn mốc cũ. Các số liệu dưới đây thuộc các lần đo trước.

Checkout chính: `C:/kk_2/OCR_pdf`, nhánh `codex/publish-v8-20261120`, HEAD `e8c3c81`; working tree có thay đổi trước phiên. Worktree `OCR_pdf_wt_v8int` ở nhánh/commit riêng và được giữ nguyên. Xem [báo cáo](../../PROJECT_CLEANUP_REPORT.md) cho kết quả thực chạy, phạm vi nghiệm thu và đường dẫn backup.

- Không thay kiến trúc, thuật toán, model, dữ liệu gốc, GT hoặc kết quả nghiên cứu. Dọn cache theo allowlist có hash/ZIP; chuẩn hóa trình bày manifest không đổi dependency.
- Baseline hồi quy: 2.899 passed, 1 skipped. Integration baseline: 1 failed (BHN dùng profile đã bỏ), 5 passed, 2 skipped. BHN sau sửa đã đạt 1 test; integration/golden còn lại đạt 5 passed, 2 skipped. Hồi quy đầy đủ sau dọn: 2.899 passed, 1 skipped; chi tiết trong báo cáo/JUnit cuối phiên.
- Sáu môi trường qua kiểm dependency metadata. Worker chữ/Docling khớp lock. Supervisor có ba pin lệch lock CPU; OpenCV/Paddle có namespace chồng lấn tại một số môi trường, giữ `REVIEW_REQUIRED`. Probe thực tế PPStructure đang load Paddle 3.2.2 CPU dù có metadata Paddle GPU 3.3.1.
- Benchmark trước/sau dùng cùng PDF tổng hợp/GT/config và ba lượt OCR thật. Đây là kiểm tra hồi quy mẫu nhỏ, không phải nghiệm thu corpus nghiên cứu; quality trong registry không đổi.
- Bản đồ trạng thái: `scripts/check_knowledge_map.py --summary`; không dùng hiện trạng audit này làm nguồn thay thế registry.

Việc Owner cần xem: lựa chọn xử lý môi trường OpenCV/Paddle trong venv mới, đồng bộ supervisor với lock, giao thức/GT/threshold cho benchmark đại diện và các ứng viên code chưa rõ caller. Không tự xóa hoặc sửa thuật toán để giải các mục này.

## Hiệu năng pha A — 11/12/2026

Đã profile lại ASM trang 123 trên RTX 2050, tách baseline không instrumentation khỏi CUDA Events/PyTorch Profiler. Nút thắt được đo là decoder full-prefix và lượng crop retry; model load/crop/preprocessing không giải thích phần lớn latency. [Audit và bằng chứng](../performance/phase_a_20261211/PERFORMANCE_AUDIT.md), [E01–E07 và các cổng mở rộng](../performance/phase_a_20261211/OPTIMIZATION_PLAN.md).

Thử nghiệm ở scripts riêng, cờ mặc định tắt và rollback theo context; không sửa `src`, weights, locks, GT hoặc output V8.0 cũ. CSV benchmark phân biệt full-page, crop-only, cold/warm/cache và diagnostic; không quy tốc độ crop thành tốc độ toàn tài liệu. Trạng thái quality trong registry giữ nguyên; kết quả hồi quy hiện tại xem [báo cáo](../performance/phase_a_20261211/ACCURACY_REGRESSION_REPORT.md).

Batch32 giữ lifetime nhóm gốc có tín hiệu giảm 40,3% trên hai warm run trang123, nhưng đổi confidence và một hypothesis dự phòng: giữ ở lab, chưa promote. E03 parity đạt nhưng không nhanh hơn. Panel nghiệm thu3/10/30/151 và checkpoint từng trang chưa triển khai.

Theo yêu cầu tiếp theo, đã đo diagnostic **100 trang/10 PDF**, baseline batch4 và physical cap32; 240 observations gồm lượt lặp. Có97 cặp hoàn tất: mean41,19→27,83s/trang (giảm32,4%); baseline timeout3 trang SMC20/48/71, candidate không lỗi trên100 trang. OCR chính/bổ sung chiếm hơn99% wall, decoder và retry/orientation còn long tail. [Phụ lục100 trang](../performance/phase_a_crosspdf_20261211/PERFORMANCE_AUDIT.md), [hồi quy/HOLD](../performance/phase_a_crosspdf_20261211/ACCURACY_REGRESSION_REPORT.md); không phải đã đo toàn1172 trang hoặc đã nghiệm thu chất lượng. SGN original có khoảng gián đoạn5276s phù hợp xác nhận sleep/đóng nắp; giữ raw, dùng full-session rerun liên tục, không tự trừ gap. Source sản phẩm không đổi; independent GT metrics vẫn NOT_EVALUATED.

Trong97 cặp hoàn tất,3 trang đổi selected text,1 trang đổi chuỗi số (SMC45); không triển khai batch32. 40 phép lặp cùng case giữ exact projection. page.raw_text chưa điền ở pha A: phép so nội dung dùng selected blocks/cells và Markdown, không dùng trường rỗng làm chứng cứ parity.

## Tích hợp thực thi pha A — 11/12/2026

Theo yêu cầu mới, source hiện tại `9c1fed70de1318a6` tối ưu thu device từ parameter live và chọn token GPU có bảo vệ tie/nonfinite; canonical profile bật `gpu_token_selection`, giữ mask cache tắt, batch4/FP32/DPI/retry/horizon/model/hai pha. [Báo cáo mới](../performance/phase_a_safe_runtime_20261211/PERFORMANCE_AUDIT.md): trên30 trang có chủ đích mean56,88→53,41s (giảm6,10%);32 trang riêng biệt/34 cặp đều exact projection,0 processing errors.29 baseline mới khớp output lịch sử. COM chậm hơn trên mẫu3 trang; không tuyên bố mọi trang đều nhanh hơn hoặc hết mọi timeout. [Hồi quy và giới hạn GT](../performance/phase_a_safe_runtime_20261211/ACCURACY_REGRESSION_REPORT.md), [cấu hình/rollback](../performance/phase_a_safe_runtime_20261211/OPTIMIZATION_PLAN.md). Báo cáo/source/receipt cũ giữ nguyên; các đoạn audit trên mô tả thời điểm trước tích hợp. Registry scientific quality không đổi từ kiểm bảo toàn baseline.

Kiểm tra12/12:2.922 passed,1 Linux-only skip,0 failed; smoke sản phẩm đủ A→B/Docling→export, GPU/coverage PASS,0 lỗi và5 review warnings giữ nguyên. Worker thật xác nhận113 GPU token steps. Baseline RQ3 cũ được tách khỏi canonical profile, xác minh byte/hash thay vì sửa cấu hình thực nghiệm đã đóng. Kết quả kiểm hash/source/process cuối tại [deployment verification](../performance/phase_a_safe_runtime_20261211/deployment_verification.json); independent GT accuracy vẫn NOT_EVALUATED.

## Đo nguyên ASM151 — 12/12/2026, chỉ đo

Theo yêu cầu mới, chạy trọn151 trang bằng source/config hiện tại, không sửa hoặc bật tối ưu mới. [Báo cáo](../performance/full_document_asm_20261212/PERFORMANCE_AUDIT.md): CLI57m25s, A52m03s/B3m08s, đủ coverage/GPU source gate,151 Docling success; validation0errors/2.781 warnings NEEDS_REVIEW. OCR chính chiếm97,11% page timers A/87,50% wall toàn pipeline.14 anchors/11 trang khớp strict projection. Diagnostic148:82 first-pass+394 retry crop,10.634 decoder steps; retry87,56% recognition wall. Trace4crop:decoder95,03% associated GPU activity. Diagnostic serializerNaN giữ raw lỗi, thu tiếp bounded trace riêng; không sửa OCR. Số diagnostic không trộn latency main. Source9c1fed70de1318a6/config không đổi; GT/quality registry vẫn NOT_EVALUATED. Các mốc chưa chạy full151 ở mục trước là lịch sử trước yêu cầu này.
