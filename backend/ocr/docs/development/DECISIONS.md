# Quyết định audit và dọn dự án

- PERF-39 (14/12). [Dựng KV từ bước gốc](../performance/kv_guard_20261214/PERFORMANCE_AUDIT.md). Chỉ tránh giải mã kép ở bước không đọc cache. Kiểm từng bit khi dùng lại KV. Giữ mặc định vì còn chậm hơn greedy. Hoãn GT.

- PERF-38 (14/12). [Thử KV theo độ dài](../performance/decoder_tiles_20261214/PERFORMANCE_AUDIT.md). Điểm đổi làm tròn FP32 trên dữ liệu thăm dò chỉ dùng để lên lịch, không chứng minh tính tương đương. Đối chiếu toàn bộ logits khi bật prefix_probe. Sai khác thì bỏ graph, chạy lại bằng decoder gốc. Không đưa nhánh đo tốc độ vào sản phẩm.

- PERF-37 (14/12). [Đọc lại](../performance/retry_fp32_20261214/PERFORMANCE_AUDIT.md). Hoãn xử lý chuỗi tới khi có khả năng đạt đồng thuận. Giữ đủ năm mức lề, số phiếu, vị trí và kiểm số. Thử nghiệm GPU chỉ nhìn trước trong phần graph đã ghi. Chưa bật mặc định.

- PERF-36 (14/12). [Long Line và Decoder](../performance/line_decoder_20261214/PERFORMANCE_AUDIT.md). Bật quét khoảng trắng bằng mảng với hình học giữ nguyên. Hai cờ graph_chain và prefer_wide_gaps chỉ thử nghiệm. Không tự sửa theo từ điển, giữ mọi pixel và toàn bộ kiểm tra retry.

- PERF-35 (14/12). [Theo dõi lần đọc lại](../performance/text_fidelity_20261214/ACCURACY_REGRESSION_REPORT.md). So cả chuỗi quyết định ở góc được chọn vì text_raw có thể đã qua retry. Không tự chọn bản cũ hoặc bản mới theo độ dài. Giữ ảnh và hai cách đọc để duyệt, cho phép chặn bước sau bằng `--fail-on-review`.

- PERF-34 (14/12). [Strict](../performance/spec_guard_20261214/OPTIMIZATION_PLAN.md) chỉ trả dự đoán sau khi khớp mọi bước FP32 theo đúng độ dài gốc. Nếu lỗi, bỏ cả nhóm, chạy lại greedy từ SOS và dừng thử trên predictor. Giữ mặc định greedy vì chi phí kiểm chứng cao. Không dùng mẫu xác suất để duyệt đầu ra.

- PERF-33 (14/12). [MASK và khởi tạo sớm](../performance/spec_graph_20261213/OPTIMIZATION_PLAN.md) chỉ trong đối chiếu tùy chọn. Giữ greedy, không suy rộng từ 2 trang hoặc kết luận độ chính xác theo GT. Tách setup của tài liệu khỏi thời gian tạo graph.

- PERF-32 (13/12). [Tích hợp đối chiếu decoder](../performance/spec_first_20261213/OPTIMIZATION_PLAN.md) sau PERF-31. Giữ đường xuất greedy. Học ranh giới FP32 chưa đủ đảm bảo ngoài mẫu, 2/4 lượt khởi tạo graph chậm hơn. Chỉ thử tăng tốc trong scratch.

- PERF-31 (13/12). Giữ [thử nghiệm kiểm nhiều token khi retry](../performance/retry_verify_20261213/OPTIMIZATION_PLAN.md) trong scratch. Không dùng lịch sử nhận dạng làm đáp án, không bỏ lượt đọc. Bản đồ ranh giới FP32 chỉ đúng trong phạm vi quan sát. Cần kiểm chứng ngoài mẫu và cơ chế quay lại an toàn trước khi tích hợp.

- PERF-29 (13/12). Giữ hai probe CUDA tắt. [Thử worker A](../performance/long_prefix_20261213/WORKER_SUMMARY.csv) có tín hiệu tốt ở LEC và EVF nhưng thiếu đối chứng toàn trình. [Graph dài](../performance/long_prefix_20261213/SUMMARY.csv) không ổn định.
- PERF-30 (13/12). Bật `OCR_FAST_RGB_CROPS` sau [kiểm 3.266 ảnh](../performance/crop_cost_20261213/pixels02_SUMMARY.csv). Dùng 0 để tắt. Giữ nguyên decoder, retry và thiết lập chờ Docling. [Số liệu](../performance/crop_cost_20261213/PERFORMANCE_AUDIT.md).

- PERF-27 (13/12). Giữ tắt `OCR_DOCLING_CUDA_PROBE`. [8 cặp](../performance/attention_cost_20261213/CONFIRMATION.csv) nhanh hơn ở khởi động, một trang tăng 4,92%. Biến thể trễ và ATen không đạt.
- PERF-28 (13/12). [Đối chiếu NFC theo vị trí](../performance/attention_cost_20261213/OCR_CONTENT_INTEGRITY.md) ở công cụ duyệt ngoài pipeline, giữ chữ thô và ảnh. Không tự sửa hoặc nâng hạng AI_DRAFT.

- PERF-25 (13/12). Bật `OCR_OVERLAP_MODEL_VERIFY` khi preflight. Băm đủ trước lease, CUDA và model. [8 cặp thử, 4 cặp xác nhận](../performance/prefix_reuse_20261213/SUMMARY.csv) đạt cho prepare_backend. Đặt 0 để tắt.
- PERF-26 (13/12). Giữ decoder toàn prefix. [Đối chiếu FP32](../performance/prefix_reuse_20261213/PREFIX_PARITY.csv) có sai khác, ReLU tại chỗ không tăng tốc. [Truy vết token](../performance/prefix_reuse_20261213/OCR_CONTENT_INTEGRITY.md) chỉ chẩn đoán, không cấp lại quyền sở hữu.

- PERF-23 (13/12). Bật `OCR_BRIDGE_BATCH_TEXT` và `OCR_BRIDGE_GLYPH_PREFETCH`. [Cổng dựng trang](../performance/decoder_frontier_20261213/BRIDGE_RESULTS.csv) đạt với cả hai thử riêng và ghép. Tắt từng cờ bằng 0. Không áp tỷ lệ của bridge cho toàn pha B.
- PERF-24 (13/12). Không bật cửa sổ token GPU hoặc nạp Docling trùng thời gian dựng trang. [Các phép đo](../performance/decoder_frontier_20261213/PERFORMANCE_AUDIT.md) chưa đủ ổn định. Giữ [truy vết ô](../performance/decoder_frontier_20261213/OCR_CONTENT_INTEGRITY.md) chỉ để duyệt. Vẫn hoãn 10 PDF và GT.

- PERF-21 (13/12). Bật riêng OCR_PARALLEL_FONT_CHECK sau 7/8 cặp chuẩn bị backend nhanh hơn và 16 payload khớp. Dùng 0 để tắt. Giữ tắt thử nghiệm decoder, crop và Docling mới do thiếu bằng chứng về độ ổn định hoặc ảnh hưởng riêng. [Kết quả](../performance/pdf_speed_20261212/PERFORMANCE_AUDIT.md).
- PERF-22 (13/12). Bỏ mẫu PDF tổng hợp khỏi phép chấm. Khóa [bản chép HDC](../../output/pdf/HDC_2020_5_trang_20261212/Nhan_HDC_v1/DUYET_NHAN.html) trước suy luận. Dùng AI_DRAFT chẩn đoán. Không tự sửa OCR, không thay GT hay cổng phát hành. Giữ hoãn 10 PDF.

- PERF-19 (12/12). Bật kiểm SHA-256 song song, nhập Torch sớm cho probe thứ hai với cấp quyền CUDA tuần tự, nạp trọng số VietOCR qua meta và assign có kiểm đủ state. Giữ băm mới từng lần và giới hạn ở runtime hỗ trợ. [Cờ độc lập](../performance/worker_startup_20261212/OPTIMIZATION_PLAN.md).
- PERF-20 (12/12). Giữ `OCR_DOCLING_PRELOAD` tắt sau bốn cặp chờ server trung bình chậm hơn 2,05% và worker B trên VIB chậm hơn với gói thử nghiệm. Không giảm timeout, không thay bảng hoặc tắt công thức. [Tách nguồn trước và sau sửa timeout](../performance/worker_startup_20261212/PERFORMANCE_AUDIT.md). Tiếp tục hoãn 10 PDF và chấm GT.

- PERF-17 (12/12). Dừng chuỗi chấm nhãn theo yêu cầu. Giữ [288 trang của EVF, GEG và COM](../performance/pdf_system_20261212/interim_03/BENCHMARK_RESULTS.csv), loại CLL dở dang. Hoãn chạy đủ 10 PDF và chấm GT. Không dùng nhãn hoặc dự đoán lịch sử làm đầu vào nhận dạng.
- PERF-18 (12/12). Bật `split_cuda_graph` theo batch và độ dài tiền tố sau khi [kiểm tương đương](../performance/decoder_split_20261212/ACCURACY_REGRESSION_REPORT.md). Giữ SDPA theo ảnh, tiếp tục đường gốc ngoài ngân sách ghi. [Bằng chứng](../performance/decoder_split_20261212/PERFORMANCE_AUDIT.md) giảm 51,44% ở 8 cặp trang, CLI trên 3 trang chậm 0,79%. Đặt cờ false để quay về K/V và graph rộng. Chưa có nghiệm thu GT.

- PERF-15 (12/12). Dùng K/V encoder trong nhóm và CUDA Graph có kiểm logits, giữ batch4 FP32, EOS, retry, DPI, model và hai pha. Cờ bật độc lập, [rollback](../performance/decoder_replay_20261212/OPTIMIZATION_PLAN.md). [151 trang](../performance/decoder_replay_20261212/PERFORMANCE_AUDIT.md) giảm A 8,39% nhưng mất thêm 94,98 giây toàn trình nếu tính cả phục hồi Docling. Không công bố tăng tốc đủ chất lượng từ lần fallback.
- PERF-16 (12/12). Chấm độc lập sau CLI theo hash. 1.172 nhãn AI_DRAFT là tham chiếu chẩn đoán. Đối chứng tổng hợp mới phát hiện sai cột, không dùng lại để nghiệm thu bản sửa. [Quy trình](../performance/pdf_system_20261212/MEASUREMENT_PROTOCOL.md). Không bật dedup, đổi ngưỡng retry, staging, softmax rút gọn, native-first hay đề xuất đổi cột từ thử nghiệm chưa vượt cổng. Không đẩy kết quả lên registry.

Ngày 05/12/2026; phạm vi dọn an toàn đã được người dùng cho phép. Quyết định khoa học Q15–Q19 tiếp tục tra [HANDOFF](HANDOFF.md) và registry v8; tài liệu này không thay các quyết định đó.

| Mã | Quyết định | Căn cứ |
| --- | --- | --- |
| AUD-01 | Backup working tree/patch của cả hai checkout; không commit đè thay đổi có sẵn | Working tree chính bẩn, worktree v8 ở commit khác |
| AUD-02 | Chỉ xóa cache có allowlist/hash/ZIP, giữ toàn bộ dữ liệu và lịch sử | `scratch` có cả artifact kiểm thử và bằng chứng nghiên cứu |
| AUD-03 | Không xóa theo ít caller, AST hoặc tên phiên bản | Import động, alias tương thích, CLI và decorator có thể không có caller tĩnh |
| AUD-04 | Không nâng cấp hoặc gỡ OpenCV/Paddle trực tiếp trong runtime hiện hành | Có chung namespace và dependency bắc cầu; cần thử trong môi trường riêng |
| AUD-05 | Giữ nguyên nội dung ngữ nghĩa TOML và các pin/hash lock | Chuẩn hóa chỉ cách trình bày; lock không được sửa để ép kiểm tra qua |
| AUD-06 | Test lịch sử phải dùng profile baseline tường minh; không thêm lại profile vào sản phẩm | Integration BHN lỗi `balanced`; mọi sửa/rollback và kết quả thực chạy ghi trong báo cáo |
| AUD-07 | CER/WER không tăng trên mẫu; >10% latency là chẩn đoán theo runner sẵn có | Mẫu tổng hợp nhỏ, dirty tree và tải nền không đủ nghiệm thu chất lượng/performance tổng quát |

[Báo cáo và rollback](../../PROJECT_CLEANUP_REPORT.md) là nhật ký bằng chứng của phiên này. Thay đổi thuật toán, model, dữ liệu và kết quả nghiên cứu cần Owner phê duyệt trên đề xuất cụ thể.

## Hiệu năng pha A — 11/12/2026

- PERF-01: thực hiện profiling trước; giữ ba lượt page123 không instrumentation, diagnostic/CUDA Events/Profiler riêng. Model/DPI/two-phase/retry/token horizon không đổi. [Audit](../performance/phase_a_20261211/PERFORMANCE_AUDIT.md).
- PERF-02: E01–E07 chỉ ở harness riêng, mặc định tắt, rollback khôi phục hàm/batch; chưa promote vào `src` hay sửa receipt lịch sử. Người dùng đã cho phép điều tra và thí nghiệm, không cần xin lại cho từng phép thử trong phạm vi này.
- PERF-03: không dùng text-only parity để duyệt batch/early-exit: confidence gốc phụ thuộc token sau EOS và batch lifetime, có thể đổi retry. FP16/BF16 có phản ví dụ trên fixed crops; giữ FP32 baseline. [Hồi quy](../performance/phase_a_20261211/ACCURACY_REGRESSION_REPORT.md).
- PERF-04: tái sử dụng helper KV đã đọc từ MinerU-VietOCR commit/hash đã pin; tách logger/CLI và giữ horizon/confidence gốc. Không cài dependency hay weights mới vào worker, không gọi giấy phép fork là Apache thuần.
- PERF-05: mở rộng 3 → 10 → 30 → 151 theo cổng trong [kế hoạch](../performance/phase_a_20261211/OPTIMIZATION_PLAN.md). Quality/DSER acceptance của registry không tự đổi từ audit hoặc nhãn AI_DRAFT; không chạy full ASM để bỏ qua một cổng còn lỗi.
- PERF-06: giữ E01 cap32 ở lab dù trang123 có tín hiệu nhanh hơn: hypothesis dự phòng/confidence đã đổi; không bỏ evidence khỏi phép so hoặc nới tolerance sau khi xem kết quả. E03 không có gain full-page; panel3/10/30/151 giữ chưa chạy. Hai warm run/cấu hình chưa là nghiệm thu độ ổn định; sample cap32 đầu bị pytest nền được đánh dấu và loại khỏi so sánh warm.
- PERF-07: yêu cầu mới cho phép100 trang diagnostic (10/PDF), baseline/cap32 và các probe riêng; không promote hoặc bỏ cổng nghiệm thu3/10/30/151. Mẫu khóa trước OCR; mean completed-page chỉ trên97 cùng trang không lỗi; giữ100 attempted pairs và3 baseline timeout trong CSV. [Bằng chứng](../performance/phase_a_crosspdf_20261211/PERFORMANCE_AUDIT.md).
- PERF-08: không dùng SGN raw bị gap5276s làm latency liên tục. Người dùng xác nhận sleep/đóng nắp; giữ24 observations, đo lại toàn phiên SGN với cùng worker/plan trong output mới, chọn theo resource continuity≤30s; không trừ gap để tạo số sửa chữa. Timeout của instrumentation chỉ được tăng trong request diagnostic riêng, không sửa benchmark180s.
- PERF-09: page.raw_text rỗng ở pha A không chứng minh text/numeric parity. So selected block text/text_raw và table captions/cells theo thứ tự artifact; Markdown/strict evidence riêng. Giữ bản phân tích nháp, sửa phép tổng hợp mà không sửa OCR; confidence count không phải probability delta. Quality/GT giữ NOT_EVALUATED, promotion HOLD.
- PERF-10: người dùng yêu cầu tích hợp và giữ chất lượng. Bật GPU unique-token selection sau30 trang/32 cặp chính và2 cặp hồi quy riêng đều exact, mean matched giảm6,10%. Giữ batch4/FP32, model/horizon/EOS-confidence/DPI/retry; tie/nonfinite/vocab ngoài miền integer FP32 trả CPUtopk gốc. Mask cache tiếp tục tắt vì không thêm gain rõ. [Bằng chứng](../performance/phase_a_safe_runtime_20261211/PERFORMANCE_AUDIT.md).
- PERF-11: hook placement đọc parameter hiện hành mỗi forward, giữ counters và custom/nested-device checks; không bỏ kiểm CUDA để lấy tốc độ. Source/config identity mới làm mất hiệu lực stage cũ. Rollback token bằng cờfalse; rollback code theo ZIP/hash trước sửa, giữ dirty tree và các output/GT/model/lock cũ.
- PERF-12: auxiliary controller mất process khi chưa terminal; giữ raw trạng thái cũ, xác minh PID/cây đã thoát và chạy đủ2 ca vào output mới, chọn theo supplementary_selection.json. Không sửa manifest dang dở thành COMPLETED. Exact baseline regression không thay CER/WER/DSER/numeric/table/content recall theo GT độc lập; scientific acceptance không tự promote.
- PERF-13 (12/12): benchmark RQ3 lịch sử dùng baseline tường minh `benchmark/baselines/rq3-20261202.yaml`, sao y từ source ZIP 02/12, SHA-256 `6a925c3109284e2abe11e3b190982ed43d73fb76142ddae9adff180326b422ef`. Builder xác minh hash và giữ nguyên phép kiểm delta ablation; không lấy profile sản phẩm đang phát triển làm baseline cũ, không sửa manifest/config/kết quả thực nghiệm đã đóng. Bổ sung kiểm tra chống phụ thuộc canonical profile và chống baseline bị sửa.
- PERF-14 (12/12): yêu cầu mới giới hạn **chỉ chạy đo**, chạy full ASM151 bằng source9c1/config hiện tại, output/cache mới, không sửa src hoặc bật thêm tối ưu. [Kết quả](../performance/full_document_asm_20261212/PERFORMANCE_AUDIT.md): main57m25/A52m03/B3m08; diagnostic148 sau main tách riêng, serializerNaN không che hoặc đổi thành0, dùng timing/crop đã lưu và trace4crop bổ sung. Không chạy lại151 trang để sửa dữ liệu phụ, không suy speedup từ lịch sử không paired hoặc promote GT từ coverage/anchor parity.
