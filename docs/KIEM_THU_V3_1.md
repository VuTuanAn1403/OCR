# Kiểm thử tích hợp MP Transformation, OCR V8 và DTI_AR

**Ngày 18/12/2026 trên máy Windows cục bộ** · [Mở ứng dụng](http://127.0.0.1:8000) · [Hướng dẫn sử dụng](../README.md) · [Thiết kế và ca nghiệm thu](THIET_KE_HE_THONG_V3_1.md) · [Thang 18 chỉ báo](THANG_DIEM_18_V3_1.md)

Khởi động bản tích hợp bằng [start.cmd](../start.cmd). Máy chủ cục bộ phục vụ giao diện và API trên cùng cổng 8000. [Biên bản OCR V8 độc lập](TICH_HOP_OCR_V8.md) ghi lại kiểm thử GPU, đối chiếu dữ liệu và hồi quy mới nhất. Các liên kết tới dữ liệu và ảnh kiểm thử chỉ có hiệu lực trên máy đã chạy thử.

Phần [kiểm tra bốn tab MP](KIEM_TRA_4_TAB_MP.md) ghi rõ chức năng đã bổ sung, kết quả so chữ PDF và phạm vi các chỉ số.

## 1. Kết quả theo mốc thiết kế

| Mốc | Việc đã kiểm chứng | Giới hạn |
|---|---|---|
| 0 · Tách phân hệ | Backend dùng Python 3.11 và uv. Frontend dùng Node 22, npm. Cấu hình dữ liệu mặc định nằm trong Backend. Kiểm tra thư mục có dấu và khoảng trắng, đường dẫn dữ liệu độc lập, hợp đồng API và sơ đồ Mermaid. Định danh trích xuất OCR trước và sau tích hợp là `0ada8700d6ff5f1a`. | Tiến trình điều phối và hai worker chạy tại `backend/ocr`. Các model được kiểm lại theo registry cục bộ. |
| 1 · Nguồn cũ | Chạy CPU với lô r2B02. Xác minh lại 10 biên nhận, SHA-256, số trang và liên kết đến PDF. Máy chủ chính trả đúng hash PDF GEG và COM, trả ảnh PNG trang 24 và 29. Thử sai hash hoàn tất, sai bản dựng, trang xoay 90°, CropBox và khung không khớp. | Trạng thái OCR của cả 10 báo cáo là `NEEDS_REVIEW`. Việc xác minh tệp không bảo đảm độ chính xác của chữ. |
| 2 · Điểm máy | Kiểm thử dương và âm theo 18 mã, nhiều trạng thái ST2, bảng có đơn vị và năm, phủ định, xung đột, khớp sai và các mức tổng 0, 66,67, 100, thiếu điểm. Đọc lại Excel và kiểm hash các tệp xuất. | Các tình huống giả lập chỉ kiểm logic. Số ca bỏ sót, sai mức và truy hồi trong 5 gợi ý trên dữ liệu thật cần nhãn chuẩn độc lập. |
| 3 · Giao diện MP | Thử Chrome trên bản sao SQLite. Đổi SMC và GEG, lưu lựa chọn qua lần tải lại, lọc IN, mở ảnh trang 24, xem ảnh cắt, chọn vùng chép, lưu và đọc lịch sử. Chuyển bốn tab, tải PDF, CSV, JSON và Excel. Kiểm chiều rộng 390 px và tác vụ phân tích lại. API kiểm tra xung đột ghi 409. | Không ghi các quyết định thử vào hồ sơ thật. Tên chuyên gia là mã tự khai trên máy tin cậy. |
| 4 · Duyệt và trọng số | Thử chốt bộ bất biến trên dữ liệu giả lập, CR, đồng thuận, độ nhạy, phân tách người chấm, gói chấm độc lập, nhập và phân xử. | Lượt thật vẫn là `PROVISIONAL`. Người dùng chưa chọn tập đủ nhãn được duyệt. Chưa có bộ trọng số nghiên cứu. |
| 5 · OCR mới | Thử GPU thật trên PDF giả lập. Đã chạy cả OCR kèm DTI, OCR riêng rồi chấm CPU, và lô có lỗi một phần. Kiểm thử hủy cây tiến trình con. Mô phỏng lỗi DTI sau công bố để kiểm tra chạy lại không cần lặp GPU. | Chưa đánh giá trên một lô lớn PDF mới. Chưa bật AI cho phần đề xuất điểm DTI. |

Kiểm thử CLI trên Windows dùng bảng mã cũ `cp1252` để xác nhận đầu ra JSON vẫn đọc được bằng UTF-8. Đợt hồi quy cuối đã kiểm tra [các lệnh CLI và giao dịch duyệt](../backend/api/tests/test_flow.py), từ chối nhập quyết định khi nguồn hoặc phiên bản chấm đã đổi, tìm tác vụ cũ ngoài 80 mục gần nhất, đóng lượt bị hủy và ghi từng tài liệu còn dở. [Kiểm thử tác vụ](../backend/tests/test_jobs.py) kiểm tra đường dẫn khi chuyển kho và từ chối ma trận hỏng ở cả cấp lô lẫn tài liệu. Xem [đối chiếu 180 điểm và tệp xuất](../.tmp/acceptance-v31/replay-comparison.json).

## 2. Giao diện gốc và luồng kiểm tra

Đối chiếu [hai tệp giao diện đã đồng bộ](../frontend/src/mp/original) với SHA-256 gốc. React sử dụng lại HTML và CSS rồi lấy dữ liệu qua API. Giao diện chỉ hiển thị các chỉ số có đủ dữ liệu để đo.

| Tệp | SHA-256 |
|---|---|
| `index.html` | `f07de38dba530bc97c6911701480e44a9850c128d8c98d15ecfd361852ac0c28` |
| `styles.css` | `484c25ace63e7ae4cfe56f7c0e977df5beff60889f964b4ec9e69a00d6c81252` |

[Màn hình tổng quan](../.tmp/mp-dashboard.png) · [Đối chiếu trang gốc](../.tmp/mp-review.png) · [Màn hình hẹp](../.tmp/mp-mobile.png) · [Sơ đồ đã dựng](../.tmp/architecture.png)

Tại **Lượt phân tích DTI**, chọn `r2b02_v31_final`, sau đó chọn **GEG · Báo cáo thường niên 2020**. Ở tab đầu, mở **Trang 24 · IN2**. Khung màu cam định vị đoạn nói về triển khai và vận hành ERP. Xem cả ngữ cảnh trước khi xác nhận. Tại COM 2024, xem OP1 ở trang PDF 29. Với SMC, tab thứ ba hiển thị 8 lượt khớp. Kiểm tra tự động cho thấy trang 48 chứa mã hợp đồng không được dùng làm dẫn chứng cho 18 mã. Các số trang là số trang PDF tính từ 1.

## 3. Số liệu kiểm tra lần chạy CPU

[Manifest lượt phân tích](../backend/data/dti/runs/r2b02_v31_final/manifest.json) · [Excel](../backend/data/exports/r2b02_v31_final/0/dti_report.xlsx) · [JSON](../backend/data/exports/r2b02_v31_final/0/dti_summary.json) · [Manifest bản xuất](../backend/data/exports/r2b02_v31_final/0/export_manifest.json)

| Báo cáo | Trang PDF | Lượt khớp | Đề xuất máy trên 0 | DTI_AR máy tạm / 100 |
|---|---:|---:|---|---:|
| SMC 2020 | 73 | 8 | — | 0,00 |
| EVF 2020 | 84 | 7 | ST1 = 1 | 2,00 |
| GEG 2020 | 90 | 29 | ST2 = 1, IN2 = 2, OP2 = 1, DA1 = 1, DA3 = 1 | 11,92 |
| COM 2024 | 114 | 4 | ST2 = 1, OP1 = 2 | 5,71 |
| CLL 2024 | 116 | 1 | — | 0,00 |
| VIX 2020 | 116 | 1 | — | 0,00 |
| LEC 2020 | 119 | 3 | — | 0,00 |
| SGN 2020 | 127 | 6 | ST2 = 1 | 1,90 |
| ASM 2020 | 151 | 2 | — | 0,00 |
| HDC 2020 | 182 | 5 | — | 0,00 |
| **Tổng** | **1.172** | **66** | **9 đề xuất dương trên 180** | — |

Đây là dữ liệu phát triển của 10 doanh nghiệp. Hai lượt cũ trong danh sách sử dụng lại các PDF này. Ngành chưa có nguồn xác nhận nên giữ `UNKNOWN`. Có 0 quyết định chuyên gia tại lần xuất 0. Điểm máy 0 nghĩa là luật chưa tìm được dẫn chứng đủ điều kiện. Không dùng bảng trên để xếp hạng mức chuyển đổi số thực tế.

Kiểm lại 6 trang tính qua HTTP bằng openpyxl. Số dòng dữ liệu tương ứng là `DTI_Summary` 10, `Indicators_18` 180, `Pillars_6` 60, `Evidence` 196, `Weights` 18 và `Review_History` 0. Cột dẫn chứng chứa cả ứng viên cần kiểm tra. Tệp `review_decisions.jsonl` trống là đúng ở phiên bản này. Ba tệp tải về khớp SHA-256 trong manifest. Mã tính và cấu hình khớp lần lượt với tiền tố `43b33d43f7e5` và `909ffa81ce0b`.

## 4. Kiểm thử kỹ thuật

| Bộ kiểm tra | Kết quả trên máy này |
|---|---|
| Ruff kiểm lỗi và định dạng | Đạt với 39 tệp Python. |
| pytest của Backend | 75 đạt. Starlette cảnh báo thư viện httpx trong TestClient sắp thay đổi. |
| TypeScript và Vite | Dựng được bản MP trong `frontend/dist`. |
| Kiểm thử định dạng | 2 đạt, phân biệt thiếu dữ liệu và điểm 0, hiển thị trạng thái trọng số. |
| Playwright trên Chrome | 6 đạt. Kiểm tra Mermaid, giao diện, duyệt nhóm, lọc và đối chiếu nguồn, chốt thử, xem thử văn bản và luồng hai phiếu đến phân xử trên bản sao. |
| Kiểm tra tài liệu và lịch sử Git của kho nguồn | Xem [đợt hồi quy OCR](TICH_HOP_OCR_V8.md). Các kiểm tra này tách khỏi kết quả 75 ca của Backend tích hợp. |

Từ thư mục gốc dự án tích hợp, có thể kiểm tra lại bằng các lệnh sau. Xem [điều kiện kiểm thử Chrome](../frontend/README.md) trước khi chạy trên máy khác.

```powershell
Set-Location backend
.\.venv\Scripts\ruff.exe check api dti bridge scripts tests
.\.venv\Scripts\ruff.exe format --check api dti bridge scripts tests
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider -q
Set-Location ..\frontend
npm.cmd run test:unit
npm.cmd run build
npm.cmd test
```

Các ca thử GPU dùng NVIDIA RTX 2050 với dữ liệu giả lập trong `.tmp/gpu-smoke` tách khỏi dữ liệu vận hành. [smoke01](../.tmp/gpu-smoke/audit_v31.json) nhận dạng và nối DTI. [smoke02](../.tmp/gpu-smoke/audit_smoke02.json) chỉ nhận dạng, sau đó chạy CPU thành [smoke02_cpu](../.tmp/gpu-smoke/dti/runs/smoke02_cpu/manifest.json). [smoke03](../.tmp/gpu-smoke/dti/runs/smoke03/manifest.json) công bố 2 tài liệu hợp lệ, lưu lỗi mở PDF hỏng TESTC và chỉ chấm 2 tài liệu hợp lệ. Kiểm tra gợi ý ST2 = 1 và IN2 = 2 trên văn bản thử. Có thể chạy lại [kịch bản GPU](../backend/scripts/smoke.py) bằng mã lượt mới khi cần.

## 5. Điều kiện đánh giá sau thí điểm

Chọn tập tham chiếu và tập kiểm định theo doanh nghiệp, tách khỏi nhóm đã dùng để chỉnh quy tắc. Để hai người chấm độc lập trước khi xem gợi ý. Ghi đồng thuận và xử lý bất đồng. Chỉ sau khi đủ quyết định mới chốt thử nghiệm 50% AHP và 50% Entropy theo năm. Trước đó, màn hình ghi **Điểm tạm**, dùng 50% AHP mẫu và 50% chia đều. Nếu thử bổ sung AI, so sánh các phương án trên cùng tập giữ riêng, cùng nguồn OCR, cùng thang và cùng phiên bản trọng số.
