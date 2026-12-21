# FIRST TEAM OPERATION · OCR_DTI_PLATFORM

**18/12/2026 · Technical Lead · Rà soát chỉ đọc**
Nhánh `main` · HEAD `3499975915e5bd2c7b7524f6546f927cdbee4fc9` · Windows · Python 3.11.16

## 1. Kết luận điều hành

**Đội đã hoàn tất 5/5 khảo sát và một lượt phản biện độc lập.** Phiên có ba chỗ cho subagent nên không kiểm chứng được khả năng chạy cả năm cùng lúc. **Đề nghị REQUEST_CHANGES** trước khi dùng kết quả để nghiệm thu tính toàn vẹn của luồng duyệt và xuất. **Giữ HOLD đối với công bố accuracy**. Chưa đo chất lượng OCR hoặc điểm DTI trên nhãn độc lập cho bản hiện tại.

| Ưu tiên của Lead | Quyết định | Căn cứ |
|---|---|---|
| P0 | Chặn công bố hồ sơ chưa hoàn tất và chặn mở nhầm hồ sơ khi duyệt | F1, F2 ảnh hưởng trực tiếp đến tập báo cáo, lịch sử xem và đối tượng được duyệt |
| P1 | Bảo toàn trạng thái Docling, đưa cảnh báo liên quan vào duyệt 0, phân biệt nguồn máy và nguồn chuyên gia | F3–F5 ảnh hưởng khả năng truy lại quyết định |
| P1 | Sửa phép kiểm bảng cũ, xác định phạm vi chỉ số số tiền và giới hạn chia sẻ bằng chứng | B1–B3 có thể dẫn tới kết luận quá mức về chất lượng |
| P1–P2 | Bổ sung kiểm thử độc lập dữ liệu máy, hợp đồng lỗi, phục hồi theo công đoạn và giới hạn chờ bridge | F6, R1–R3 và mục 5 |

`VERIFIED` ghi rõ kiểm qua mã hay tái hiện cô lập. `HYPOTHESIS` là hậu quả chưa quan sát hoặc điều kiện chưa chứng minh. `STALE` chỉ bằng chứng lệch mốc. `NOT_EVALUATED` chỉ phần thiếu dữ liệu hoặc chưa chạy. Mức ưu tiên do Lead đề xuất theo tác động, chưa có tần suất sự cố. Không có kết luận về số hồ sơ thật bị ảnh hưởng.

**Cách tra nguồn** — mọi đường dẫn tính từ gốc kho. Trong các dẫn chứng, `API/` là [backend/api/src/report_app/](../backend/api/src/report_app/), `OCR/` là [backend/ocr/](../backend/ocr/), `DTI/` là [backend/dti/src/dti_engine/](../backend/dti/src/dti_engine/), `WEB/` là [frontend/src/](../frontend/src/). Số sau tên tệp chỉ dòng của bản làm việc này.

## 2. Lỗi đã xác nhận và đường đi của dữ liệu

### F1 · Cao · SQLite và manifest có thể công bố hai tập báo cáo khác nhau

**VERIFIED · tái hiện trong bộ nhớ.** [App.import_one](../backend/api/src/report_app/services/__init__.py#L264) ghi evidence, chèn hàng vào `reports`, kết thúc giao dịch rồi mới ghi `<rid>.json`. Context manager đã commit ở `API/persistence/__init__.py:9–20`. Nếu riêng lần ghi JSON đó thất bại, `App.analyze` ghi lỗi thay cho ID rồi vẫn có thể ghi manifest và đóng lượt (`API/services/__init__.py:188–212`). Danh sách đọc tất cả hàng tại dòng 288–292. [Export](../backend/api/src/report_app/exports/__init__.py#L24) kiểm lượt đã đóng hoặc có manifest rồi chọn theo run, không so với danh sách ID.

| Một tài liệu giả | ID trong manifest | Lỗi | Số hàng closed_runs | ID truy vấn xuất trả về |
|---|---|---:|---:|---|
| Ghi bình thường | good-id | 0 | 1 | good-id |
| Chỉ ghi fault-id.json ném OSError | rỗng | 1 | 1 | fault-id |

Với kết quả thứ hai, `API/jobs/__init__.py:228–230` suy ra `FAILED`. Đã chạy câu SELECT của export, chưa tạo tệp Excel. Nếu lỗi xảy ra ở bước ghi manifest và cả hai dấu hoàn tất đều vắng, export có chặn. Cần chỉ cho phép xem, duyệt và xuất các ID đã công bố đầy đủ, có cách đối soát sau gián đoạn.

### F2 · Cao · Liên kết duyệt có ID lạ mở hồ sơ khác

**VERIFIED · mã React và API, kiểm riêng tác động lên chấm mù.** Mở `#review/khong-ton-tai/IN2/dashboard/` khi chỉ có B. [App.tsx](../frontend/src/app/App.tsx#L38) dòng 38–49 chọn B theo số chỉ báo dương, dòng 64–85 lưu lựa chọn và GET B kèm reviewer. Dòng 134 và 386–400 đối chiếu với ID đã chọn rồi truyền B vào Assessment. Có kiểm phản hồi đến muộn, nhưng ID dự phòng đã sai ngay từ đầu.

`API/routes/v1/__init__.py:181–183` → `API/services/__init__.py:299–308,316–320` ghi `exposure` theo SHA và người xem. Trong SQLite bộ nhớ, gọi `App.viewed` rồi `blind.check` cùng người và SHA bị từ chối đúng như `API/blind/__init__.py:27–29`. Tác động này có thể xảy ra trước khi lưu. UI vẫn hiện công ty và năm của B. Chỉ khi người dùng lưu mới POST tới B (`WEB/features/assessment/index.tsx:106–126,152–154`). Chưa chạy trình duyệt hoặc xác nhận có người từng duyệt nhầm.

### F3 · Cao · Cảnh báo cấu trúc có thể không tới bước duyệt điểm 0

**VERIFIED · tái hiện có điều kiện.** [Thiết kế V3.1](THIET_KE_HE_THONG_V3_1.md#L10) và [thang điểm](THANG_DIEM_18_V3_1.md#L10) yêu cầu kiểm tra vùng cảnh báo liên quan. `OCR/src/ocr_document/validation.py:265–269,389` sinh cảnh báo Docling. `NEEDS_REVIEW` vẫn có thể qua xác minh nguồn (`OCR/src/ocr_pipeline/analysis_run.py:114–120`). `API/adapters/__init__.py:150–160` chuyển trạng thái và dữ liệu validation.

[DTI extract](../backend/dti/src/dti_engine/source/__init__.py#L16) dòng 16–23, 99–103 chỉ đưa vào danh sách độ phủ hai mẫu cảnh báo mất chữ, dòng bị loại và trang không có dòng đọc được. `API/services/__init__.py:49–50,237–255,362–368,454–455` giữ tổng số cảnh báo riêng và chỉ chặn điểm 0 theo danh sách độ phủ. UI đơn và nhóm theo cùng điều kiện tại `WEB/features/assessment/index.tsx:405–428`, `WEB/mp/batch.tsx:58,170`.

Trên trang giả có một đoạn đọc được, không có dòng bị loại, lần lượt đưa từng cảnh báo vào `extract` và chuyển bản đồ trả về cho `App.save` với `coverage_checked=false`, lý do và phiên bản hợp lệ.

| Cảnh báo duy nhất | Trang trong bản đồ độ phủ | Lưu ST2 = 0 |
|---|---|---|
| Docling trả kết quả một phần hoặc lỗi chuyển đổi | Không có | Được lưu |
| Docling thất bại và dùng fallback | Không có | Được lưu |
| Dòng bị giữ ngoài văn bản bởi A1 | Trang 1 | Bị chặn |

Cần phân loại cảnh báo cấu trúc có thể làm thiếu chứng cứ theo trang và vùng. Chưa có cơ sở để chặn tất cả cảnh báo OCR hoặc kết luận mọi điểm 0 đều sai.

### F4 · Trung bình · Ghép vùng Docling thay trạng thái và lặp lỗi

**VERIFIED · tái hiện cô lập.** V8.0.0 dùng `unified_gpu_full_ocr`, Docling mọi trang và `on_error: fallback` (`OCR/src/ocr_runtime/version.py:3`, `OCR/config/profiles.yaml:5,44–56`). Pha A lưu vùng tại `OCR/src/ocr_workers/text_page.py:151–156`. Server gắn `partial_success` khi bắt lỗi log, client giữ trạng thái (`ocr_workers/docling_server.py:291–297`, `ocr_structure/docling_client.py:254,340–341` dưới `OCR/src/`).

[RegionStructureExtractor](../backend/ocr/src/ocr_structure/region_views.py#L18) dòng 19–24, 39–42, 60, 85–86 sao chép metadata đầu tiên khi tách hai nửa trang, cộng lại lỗi và ghi success. [Cổng pha B](../backend/ocr/src/ocr_workers/phase_structure.py#L13) dòng 21–23 và 70–89 cho kết quả sau với cùng phản hồi đầu tiên `partial_success`, lỗi E.

| Phương án | Trạng thái tổng | Lỗi | fallback | raise |
|---|---|---|---|---|
| Không chia vùng | partial_success | E | Từ chối | Từ chối |
| Hai vùng paired-folio-gutter-v1, vùng sau thành công | success | E, E | Chấp nhận | Từ chối |

Danh sách lỗi vẫn kích hoạt cảnh báo ở validator. Ngoại lệ `DoclingStructureError` có đường giữ chữ pha A và yêu cầu duyệt riêng tại `OCR/src/ocr_structure/enrichment.py:45–59`. Chưa biết tần suất trên PDF thật.

### F5 · Trung bình · CSV không phân biệt nguồn máy và nguồn duyệt

**VERIFIED · mã.** [CSV giao diện](../frontend/src/app/App.tsx#L169) dòng 169–197 lấy điểm và lý do từ quyết định nhưng luôn lấy Trang và Trích dẫn từ `v.evidence[0]`. Khi máy đề xuất trang 3 và chuyên gia chỉ chọn trang 9, CSV vẫn ghi trang 3. Chép tay và chọn nhiều nguồn cũng không thể hiện đầy đủ. `WEB/mp/inspector.tsx:33–37` thiếu trường nguồn ở kiểu quyết định. API vẫn lưu evidence và transcription (`API/services/__init__.py:444–475`), Excel backend phân biệt nguồn ở `API/exports/__init__.py:218–239`. Phạm vi lỗi là CSV của React.

### F6 · Trung bình · Hợp đồng duyệt không mô tả xung đột thực tế

**VERIFIED · mã và OpenAPI đã phân tích.** Hai POST `/api/v1/assessments/{id}/reviews` và `/reviews/batch` cùng tiền tố chỉ khai báo 200 với schema rỗng và 422 trong [v1.json](../contracts/openapi/v1.json), khớp `WEB/shared/api/schema.ts:1354–1423`. Gửi lại cùng `row_version` có thể nhận 409 qua `API/services/__init__.py:442–443` và `API/main.py:48–57`. `WEB/shared/api/index.ts:18–30` giữ thông báo nhưng bỏ HTTP status, mặc định `api<T = any>`. UI đơn có nút tải lại. Cơ chế chống ghi đè vẫn tồn tại. Test so khớp schema ở `backend/tests/test_contracts.py:9–19` không phát hiện trường hợp cả hai bản cùng thiếu.

## 3. Benchmark, GT và tính toàn vẹn dữ liệu

### B1 · VERIFIED · Chỉ số bảng cũ cho điểm tuyệt đối với số sai

[compute_table_accuracy](../backend/ocr/benchmark/evaluate.py#L122) dòng 122–146 cho khớp nếu một chuỗi chứa chuỗi kia. Một ô dự đoán có thể được dùng nhiều lần. Lead gọi hàm cô lập với hai ô chuẩn **100, 1000**. Chỉ dự đoán **10** được 1,0. Đảo thành **1000, 100** cũng được 1,0. Chỉ dự đoán **3** được 0,0. Không có bảng chuẩn trả `None`.

`OCR/tests/golden/test_golden_accuracy.py:9–25` yêu cầu trung bình bảng ≥ 95%, in CER/WER và còn các điều kiện khác. Điểm thành phần này có thể tạo cảm giác an toàn sai. Không suy ra cả bộ golden đạt. Nhánh không có bảng còn có thể lỗi định dạng `None` tại dòng 19 nếu qua được điều kiện số trang (`OCR/benchmark/evaluate.py:288–296`). Giữ chỉ số cũ ở mức chẩn đoán cho đến khi có kiểm ghép ô một-một, địa chỉ, đơn vị và dữ liệu thiếu.

### B2 · VERIFIED · Phạm vi của numeric_cell_exact và phép so cặp

Bộ scientific có kiểm chuỗi NFC, bảng và địa chỉ ô. Đơn vị nằm trong chính chuỗi được so. Nếu ô vẫn là 100 nhưng tiêu đề riêng đổi “triệu đồng” thành “đồng”, phép đo này vẫn có thể tính đúng. [Kế hoạch benchmark](../backend/ocr/docs/quality_assurance/BENCHMARK_PLAN.md#L21) dòng 3, 21 còn là DRAFT và yêu cầu kiểm cả đơn vị. Đây là khoảng trống về phạm vi, chưa có bằng chứng sai số tiền thực tế.

- Dưới `OCR/benchmark/scientific_evaluation/`, xem `structured_scoreboard.py:75–102`, `numeric_metric.py:154–171`, `scorecard_counts.py:68–71,169–173`. Tỷ lệ dùng TP/(TP+FN), lưu thêm số ô thừa. Đơn vị mẫu cấu trúc là trang.
- `OCR/benchmark/qa/paired_effects.py:70–101,135–156` kiểm cả phần thừa. Sửa ô A và làm sai ô B trên cùng trang có thể vẫn là `still_wrong` cho trang ở hai phía. Muốn báo số ô được sửa và bị hại cần ghép theo ô. Khi thiếu cặp, hàm giữ tỷ lệ toàn phạm vi là null và tách tỷ lệ quan sát được. Đây là kiểm soát cần giữ.

### B3 · VERIFIED về nội dung trung gian · HYPOTHESIS về lộ dữ liệu

`OCR/benchmark/qa/paired_effects.py:149–165,181–186,235–238` gắn `AGGREGATE_ONLY` cho JSON sau xác minh nhưng vẫn có document ID, hash PDF, trang, vùng, phân tầng, kết quả từng đơn vị và `count_inputs`. CLI ghi nguyên đối tượng tại `OCR/benchmark/qa/__main__.py:76–81`. Nhánh chưa sẵn sàng trả comparisons rỗng. `report.py:65–80,186–195` có bước tổng hợp riêng. Chưa có chứng cứ JSON chi tiết đã ra ngoài. Phân quyền riêng artifact đối soát nội bộ và bản tổng hợp, dùng ID giả để kiểm trường được phép xuất.

### Điều kiện để đánh giá lại accuracy

- **STALE.** [Mốc OCR](../backend/ocr/docs/development/v8-source.json#L2) ghi SOURCE `ac67962`, verified_head `dcd70cd` ngày 21/11/2026. [Registry](../backend/ocr/cai%20tien%20v2/10_TRANG_THAI_V8.json#L5) và `--summary` ghi extraction cũ `d585dc6a7ac523f8`. Lead tính lại bằng `OCR/src/ocr_runtime/fingerprint.py:92–128`, được extraction `0ada8700d6ff5f1a`, analysis `cc2cd38a0318db39`, publication `c2ab029d377d40d6`. Khớp mốc extraction trong HANDOFF dòng 7 không đủ để kế thừa accuracy.
- **Bảy tệp lệch bằng chứng** dưới `OCR/src/` gồm `ocr_document/document_furniture.py`, `ocr_recognition/line_context.py`, `ocr_recognition/vietnamese_seq2seq_engine.py`, `ocr_runtime/model_registry.py`, `ocr_structure/docling_client.py`, `ocr_structure/ocr_bridge.py`, `ocr_text/unicode_normalizer.py`. Chưa kết luận cả bảy đều có lỗi. Bản đồ ghi 38 việc và 11 pha DONE, nhưng G02 về GT, G03 về layout và thứ tự đọc, G04/L6 về bảng còn PARTIAL.
- **NOT_EVALUATED.** Registry dòng 707–716 ghi cổng dấu 99,99% chưa nghiệm thu. Tổng hợp lịch sử cho 4 PDF, 93.481 vị trí, cỡ mẫu hiệu dụng 4.704, h03 lỗi 1,037%, `gate_clustered=FAIL`. Điều kiện ghi nhận là tối thiểu 29.956 vị trí hiệu dụng và 0 lỗi. Các số này thuộc mốc cũ. Không mở holdout, không tính lại trên HEAD.
- [Giao thức GT](../backend/ocr/docs/quality_assurance/GROUND_TRUTH_PROTOCOL.md#L3) dòng 3, 17–26, 47–56 còn DRAFT ngoài ngoại lệ §7. Cần xác minh quyền, người giữ holdout, nguồn nhãn độc lập, phân xử mù, chia theo công ty và kiểm lịch sử tiếp xúc. Chưa chứng minh rò rỉ giữa các tập. Không dùng nhãn AI hoặc trạng thái job làm GT.
- Trước đo mới, khóa manifest, hash PDF, phạm vi trang, GT, chuẩn hóa, mã, model, cấu hình, môi trường và receipt. Chạy preflight rồi so baseline và challenger trên cùng đơn vị. Báo tử số, mẫu số, độ phủ, bất định theo nhóm, CER/WER, lỗi dấu, bảng, đơn vị, địa chỉ ô và thứ tự đọc. Có GT nhưng thiếu dự đoán vẫn tính lỗi theo giao thức. Thiếu nhãn thì tách riêng. Báo fixed, harmed, still_wrong, preserved_correct cùng mẫu số lỗi cũ và đúng cũ. DTI cần nhãn riêng cho truy hồi top 5 và mức của 18 chỉ báo.

## 4. Rủi ro chưa xác nhận và giới hạn phục hồi

| Mã | Quan sát và giới hạn | Cách kiểm tiếp |
|---|---|---|
| R1 · Cao | `API/adapters/__init__.py:22–57` giữ khóa khi chờ `stdout.readline()` không timeout. `backend/bridge/ocr_cpu_worker.py:127–136` trả lời sau xử lý. `API/jobs/__init__.py:153–167,192–195,238–243` dùng một worker và cờ hủy. Chưa quan sát treo thật. | Worker giả còn sống nhưng im lặng. Đo giới hạn chờ, hủy, đóng và phục hồi job kế tiếp. Phân biệt với timeout Docling của pipeline. |
| R2 · Trung bình | Với A OCR thành công và B lỗi, retry pipeline chuyển sang analyze khi có ít nhất một thành công. B vẫn lỗi nếu công bố giữ nguyên. Đây là hành vi có chủ đích khi DTI hỏng sau công bố, chưa phải lỗi chạy lại GPU. Nhãn “Chạy lại” dễ khiến người dùng kỳ vọng phục hồi B. | Tách “Chấm lại DTI” và “Thử lại PDF lỗi”. Kiểm `API/jobs/__init__.py:199–215,245–259`, `API/services/__init__.py:179–195`, `WEB/features/jobs/index.tsx:329–339`, `backend/tests/test_jobs.py:65–97` và thiết kế V3.1 dòng 90, 272. |
| R3 · Trung bình | `OCR/src/ocr_structure/enrichment.py:65–77` dùng hai biên đóng. Tâm block số ở x=50 có thể khớp cả ô [0,50] và [50,100] còn trống. Chưa xác nhận số lặp đến export hay DTI. | Theo cùng source ID qua chọn bảng, căn lại, export và DTI. Đánh dấu mơ hồ, không tự chỉnh giá trị. |

**Kiểm soát còn hiệu lực.** `API/adapters/__init__.py:203–227` kiểm revision, batch, SHA workbook và projection. `App.analyze` đối chiếu SHA biên nhận hoàn tất khi có publication. `DTI/retrieval/__init__.py:62–85` ràng buộc nhánh ghép ô số ST2 theo trạng thái duyệt, năm, tiêu đề và đơn vị. `API/services/__init__.py:34–50,237–241` tách điểm máy và duyệt, đặt điểm máy trống khi dưới nửa số trang có nội dung. `DTI/weighting/__init__.py:162–188` chỉ tính tổng khi đủ 18 điểm. Các kiểm soát này chưa đo độ chính xác thực tế.

## 5. Kiểm thử, CI và thứ tự cải thiện

**Phạm vi đã thấy trong kho** — kiểm kê tệp và lệnh theo workflow, chưa có số ca chạy ở SHA này.

- [verify.yml](../.github/workflows/verify.yml#L14) chạy trên Windows, kiểm Python, sinh hợp đồng, diff OpenAPI và schema.ts, unit frontend và build. `backend/pyproject.toml:8` tách `api/tests`, `dti/tests`, `tests`. `backend/api/tests/test_flow.py:101,367–380` có kiểm 409 và độ phủ, `backend/dti/tests/test_engine.py:124–136` có ST2 với đơn vị rõ và suy luận.
- `frontend/package.json:9–12` tách Playwright khỏi unit. Có hai ca định dạng ở `frontend/tests/format.test.mjs` và sáu khai báo Playwright trong `tests/e2e/{dashboard,tabs}.spec.cjs`. Hai workflow không gọi Playwright. `frontend/playwright.config.ts:13–18` dùng `backend/scripts/ui_test_server.py:13–40` sao chép DB và evidence cục bộ, `dashboard.spec.cjs:54–75` cần hồ sơ cụ thể. Dữ liệu này nằm ngoài Git. `tabs.spec.cjs:258` còn có điều kiện skip. Không đưa bản sao DB vận hành lên runner.
- [tests.yml](../.github/workflows/tests.yml#L182) dòng 182–205 chạy OCR trên Ubuntu và Windows, gồm unit, scientific, legacy và integration keyword. Kiểm kê `test_*.py` dưới `OCR/tests` được 224 tệp unit, 52 scientific, 1 legacy_compat, 4 integration, 1 golden. Dòng 213–249 dành toàn bộ integration, golden và GPU cho các lựa chọn chạy thủ công. Dòng 293–316 tách NOT_RUN. Thiếu runtime hoặc dự đoán có thể skip tại `OCR/tests/integration/test_docling_sync_backend.py:9–14`, `OCR/tests/golden/test_golden_accuracy.py:9–11`, `backend/tests/test_jobs.py:103–109`.

**Kế hoạch giao việc sau kiểm toán** — các ca dưới đây là đề xuất mới hoặc mở rộng, chưa sửa mã.

| Thứ tự | Chủ trì và phối hợp | Điều kiện hoàn tất |
|---|---|---|
| 1 · P0 · F1 | Backend + Test | Tiêm lỗi trước và sau commit, khi ghi JSON và manifest. Sau phục hồi, ID được phép duyệt, danh sách, manifest và export phải nhất quán. Không để hồ sơ lỗi xuất hiện hay retry sinh bản trùng trong một lượt. |
| 2 · P0 · F2 | Frontend + Test | URL sai báo không tìm thấy, không đổi lựa chọn, không GET chi tiết hồ sơ thay thế, không POST hoặc thêm exposure. Đối chứng URL đúng và đổi nhanh giữa hai lượt. |
| 3 · P1 · F3–F4 | OCR + Backend/DTI + Frontend | Kiểm ma trận không vùng/hai vùng, partial có và không lỗi, ngoại lệ, fallback/raise. Giữ đúng trạng thái và số sự kiện. Cảnh báo ảnh hưởng bằng chứng hiện đúng trang và chặn 0 khi chưa đối chiếu ở cả duyệt đơn và nhóm. |
| 4 · P1 · B1–B3 | Test + OCR, Auditor kiểm độc lập | Ô cắt số, trùng, hoán vị, sai đơn vị ngoài ô, thiếu/thừa ô, fix và harm cùng trang. Bản công bố không có dữ liệu chi tiết bị giới hạn. Auditor không tự duyệt kết quả. |
| 5 · P1 · F5–F6, CI | Frontend + Backend + Test | Tạo fixture tổng hợp tách dữ liệu thật. Chạy Playwright trong CI, kiểm nội dung CSV với nhiều nguồn và chép tay, thử hai phiên cùng phiên bản. Khai báo kiểu phản hồi 200/409 rồi sinh kiểu, kiểm giữ bản nháp khi xung đột. |
| 6 · P1–P2 · R1–R3 | Backend + OCR + Test | Đặt giới hạn chờ bridge, xác minh hủy và tiếp tục. Phân biệt lô OCR lỗi một phần với lỗi DTI sau công bố. Kiểm ô chung biên. Chỉ xét lại STALE sau khi đối chiếu bảy thay đổi và bằng chứng mới. |

## 6. Đánh giá hoạt động của AI Engineering Team

**Điều phối thực tế.** Lead giao ba phiên đầu cho OCR, Benchmark và Backend. Khi có chỗ trống, Lead giao Frontend rồi Test. Mỗi agent nhận phạm vi đọc và trả báo cáo riêng trong hội thoại. Sau đủ năm kết quả, Lead mở phiên reviewer mới không kế thừa hội thoại, chỉ giao danh sách giả thuyết cần phản chứng và yêu cầu kiểm mã, caller, test. Lead giữ trách nhiệm duy nhất ghi báo cáo. Tên vai trò được giao theo các tệp `.codex/agents/*.toml`. Chưa chứng minh Codex tự nạp cấu hình vai trò từ kho con khi phiên mở tại thư mục cha, hoặc cô lập quyền ghi ở cấp hệ điều hành.

| Agent | Kết quả độc lập | Đánh giá bằng chứng |
|---|---|---|
| ocr_engineer | F4 và R3. Lần theo pha A, client, ghép vùng, cổng pha B và fallback. | Hoàn thành. Chưa kiểm được map do WinError 5, Lead đã kiểm lại. R3 thiếu bằng chứng qua export. |
| benchmark_auditor | B2, B3, kiểm giao thức, registry, hash và mẫu số. | Hoàn thành. Chưa chứng minh lộ dữ liệu, độ độc lập thực tế của GT hoặc accuracy hiện tại. Giữ đúng giới hạn truy cập. |
| backend_engineer | F1, R1, R2. Chỉ ra thứ tự commit, hàng đợi, kiểm hash và phục hồi. | Hoàn thành. F1 được Lead tái hiện. Chưa tái hiện bridge treo. R2 được thu hẹp theo thiết kế và test. |
| frontend_engineer | F2, F5, F6. Đối chiếu route, trạng thái React, OpenAPI và trường CSV. | Hoàn thành. Có dẫn chứng mã, chưa có phép thử trình duyệt hoặc bằng chứng người dùng từng lưu nhầm. |
| test_engineer | B1, kiểm kê suite, Playwright, phụ thuộc fixture và bước tùy chọn của CI. | Hoàn thành. Phản ví dụ B1 được Lead tái hiện. Không có kết quả CI thực chạy trên SHA này. |
| independent_reviewer | REQUEST_CHANGES. Kiểm lại 10 nhóm, gồm F1–F6, R2, B1, B2 và CI Playwright. | Hoàn thành độc lập qua mã. Phân biệt ghi exposure với lưu quyết định, CSV với Excel, retry CPU với phục hồi OCR, paired theo trang với theo ô. Không xác minh lại map hoặc số lịch sử. |

**Ai thiếu bằng chứng?** Không agent nào thiếu dẫn chứng mã cho nhiệm vụ khảo sát. Những phần còn thiếu được ghi riêng trong bảng. R1, R3 và khả năng lộ dữ liệu ở B3 chưa có xác nhận độc lập về sự cố. Không dùng số báo cáo đồng thuận để nâng mức tin cậy.

**Trùng lặp và hiệu quả Lead.** Backend và Frontend cùng đọc hợp đồng duyệt. Test và Auditor cùng chạm đánh giá bảng nhưng phát hiện ở hai bộ đo khác nhau. OCR và Backend gặp nhau ở trạng thái và cảnh báo. Các phần giao này giúp kiểm chéo. Lead bổ sung F3 khi lần theo đường từ validation đến lưu điểm 0, kiểm lại mốc và chạy đối chứng trong bộ nhớ. Điều phối đạt mục tiêu khảo sát và tách reviewer, còn thiếu phép thử tải năm agent đồng thời. Lượt sau nên giao rõ người phụ trách từng hợp đồng xuyên tầng ngay từ đầu và thống nhất mẫu phản ví dụ tối thiểu. `backend/tests/test_codex_team.py:25–66` kiểm cấu hình và liên kết, không đo năng lực phối hợp.

## 7. Nhật ký kiểm chứng và giới hạn

- Lead kiểm `git remote -v`, `git branch --show-current`, `git rev-parse HEAD`, `git --no-optional-locks status --short`, diff thường và staged. Ban đầu đã có thay đổi README.md và `OCR/docs/development/HANDOFF.md`, các mục chưa theo dõi `.agents/`, `.codex/`, `AGENTS.md`, `backend/tests/test_codex_team.py`, `docs/CODEX_TEAM.md`, `docs/ocr_codex_ai_team_integration_prompt.md`. Không có diff staged. Chỉ thêm báo cáo này.
- Các vai trò dùng Git chỉ đọc, `rg -n`, `Get-Content`. Dùng thêm `ConvertFrom-Json -AsHashtable` cho OpenAPI, `rg --files` và `Group-Object` cho kiểm kê. Lead đối chiếu SHA-256 bằng `Get-FileHash`. Dưới `OCR/benchmark/`, `scientific_evaluation/structured_scoreboard.py` có hash `941ad77df810d169ae0d90efc9abe7fd2b90ba24777543fb09d22b19f22c0b78`, `qa/paired_effects.py` có hash `499d73d63b767e2a03c545036c5a6882b41917c9c94b493205b47a7c56e73032`.
- Tại `backend/ocr`, chạy `.\.venv\Scripts\python.exe -B -X utf8 scripts/check_knowledge_map.py` riêng với `--summary` và `--check`. Ban đầu cả hai exit 2 do WinError 5 ở thư mục Git tạm. Chạy lại với quyền cho phép thao tác tạm, cả hai exit 0, **0 lỗi, 0 cảnh báo, 1 STALE**. Không render, không lưu snapshot. Số lỗi kiểm tra cấu trúc bản đồ độc lập với trạng thái chất lượng.
- Tại `backend`, Lead dùng `.\ocr\.venv\Scripts\python.exe -I -B -S -X utf8 -` qua stdin. Nạp định nghĩa hàm/lớp từ mã bằng AST, dùng đối tượng giả cho trang, Docling, bridge và ghi tệp. F1 dùng DDL `api/migrations/001_init.sql`, SQLite `mode=memory&cache=shared`, giao dịch thật, `App.analyze/import_one`, giả lập bước trích xuất, tính điểm và `atomic`. F2 kiểm phần `viewed/check`. F3 dùng đoạn chữ và cảnh báo giả với `extract/save`. F4 dùng hai phản hồi giả, không dựng PDF. B1 dùng chuỗi nhân tạo. Các phép kiểm cô lập và truy vấn `code_fingerprints()` đều exit 0. Không lưu script hay log riêng. Phản ví dụ và đầu ra cần đối chiếu được ghi trong từng mục.
- **NOT_EVALUATED** cho pytest đầy đủ, build, Playwright, CI trực tiếp, inference, tốc độ, RAM/VRAM, độ chính xác trên GT và sự cố thực tế. Không chạy benchmark GPU, không mở holdout, không dùng PDF hay DB vận hành, không sửa model, profile, lockfile, GT, Knowledge Map, HANDOFF hoặc mã nguồn. Không commit hay push.
