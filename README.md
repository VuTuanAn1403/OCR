# MP Transformation · OCR V8 và DTI_AR

**Đã chốt triển khai GĐ4.** Xem [kết quả rà soát kế hoạch](docs/architecture/PLAN_REVIEW.md). Để đọc lô V8 đã công bố trên kho thử riêng, chạy `setup.cmd lab` rồi `start.cmd lab` tại gốc repo. Xem [cách dùng bộ đọc](docs/architecture/V8_LAB.md).

**Bản trình diễn CPU trên Windows** dùng kho tổng hợp riêng. Tại gốc mã nguồn chạy `setup.cmd cpu` rồi `start.cmd cpu`. Với gói ZIP đã build, xem [hướng dẫn cho máy nhận](docs/architecture/CPU_HANDOVER.md). Xem [phạm vi kiểm tra và cách đóng gói](docs/architecture/PHASE_4.md).

[![Kiểm thử ứng dụng](https://github.com/VuTuanAn1403/OCR/actions/workflows/verify.yml/badge.svg)](https://github.com/VuTuanAn1403/OCR/actions/workflows/verify.yml)
[![Kiểm thử OCR](https://github.com/VuTuanAn1403/OCR/actions/workflows/tests.yml/badge.svg)](https://github.com/VuTuanAn1403/OCR/actions/workflows/tests.yml)

**Từ báo cáo thường niên PDF đến bảng điểm chuyển đổi số có dẫn chứng.** MP Transformation chạy trên máy cục bộ. Chuyên gia có thể đối chiếu từng gợi ý với trang PDF, sửa điểm, lưu lý do và xuất kết quả theo doanh nghiệp và năm.

[Chạy thử](#chạy-thử-trên-windows) · [OCR cho PDF mới](#nhận-dạng-pdf-mới) · [Thang 18 chỉ báo](docs/THANG_DIEM_18_V3_1.md) · [Thiết kế V3.1](docs/THIET_KE_HE_THONG_V3_1.md) · [Kiểm thử](docs/KIEM_THU_V3_1.md)

```mermaid
flowchart LR
    A[PDF mới] --> B[OCR V8 trên GPU]
    B --> C[Kiểm tra kết quả OCR]
    D[Kết quả OCR đã lưu] --> C
    C --> E[Tìm dẫn chứng trên CPU]
    E --> F[18 chỉ báo · 6 trụ cột]
    F --> G[Điểm DTI_AR tạm]
    G --> H[Chuyên gia đối chiếu và duyệt]
    H --> I[Excel · JSON · CSV]
```

> **Phạm vi đánh giá**
> DTI_AR phản ánh thông tin doanh nghiệp công bố trong báo cáo thường niên. Điểm máy là đề xuất để người đọc kiểm tra. Mỗi quyết định duyệt được lưu riêng, cùng người duyệt, thời điểm và dẫn chứng.

## Chạy thử trên Windows

Cần Git, Python 3.11, [uv](https://docs.astral.sh/uv/), Node.js 22.13 trở lên trong dòng 22 và npm. Lần cài đầu cần kết nối mạng. Nếu đã có bản cài, mở [start.cmd](start.cmd) từ thư mục gốc.

### Dùng CPU để xem thử hoặc chấm lại

Chạy các lệnh PowerShell sau để cài API, DTI, bộ đọc kết quả OCR và giao diện web. Có thể dùng chế độ này trên máy không có NVIDIA.

```powershell
git clone https://github.com/VuTuanAn1403/OCR.git
Set-Location OCR
Push-Location backend
uv sync --locked --all-packages --python 3.11
Push-Location ocr
uv venv --python 3.11 .venv
uv pip install --python .venv\Scripts\python.exe --require-hashes -r requirements\v63\windows-cpu-app.lock
uv pip install --python .venv\Scripts\python.exe --no-deps -e .
Pop-Location
Pop-Location
Push-Location frontend
npm.cmd ci
npm.cmd run build
Pop-Location
.\start.cmd
```

Mở [MP Transformation](http://127.0.0.1:8000). Để thử ngay, chọn **+ Tải lên Báo cáo mới (PDF / OCR) → Văn bản**, nhập năm báo cáo và dán đoạn sau.

> Công ty đã đưa hệ thống ERP vào vận hành tại các nhà máy. Công ty đã duyệt danh mục dự án số, chưa giải ngân, chưa nêu số tiền.

Kết quả mong đợi là **IN2 = 2** và **ST2 = 1**. Chế độ này cho xem gợi ý và tải JSON, không ghi hồ sơ duyệt. Để chấm chính thức trên nguồn cũ, giữ trọn thư mục kết quả OCR, khai báo `OCR_SEARCH_ROOTS` và `PDF_SEARCH_ROOTS` trong [backend/.env](backend/.env.example) rồi khởi động lại. Xem [hướng dẫn CLI](backend/README.md).

### Nhận dạng PDF mới

OCR toàn trang cần GPU NVIDIA tương thích CUDA. VietOCR nhận dạng chữ, Docling xử lý cấu trúc tài liệu và bảng. Bộ điều phối xuất Markdown, JSON theo trang, biên nhận và ma trận từ khóa.

1. Từ thư mục gốc của bản clone, chuẩn bị các tệp mô hình trong `backend/ocr/models/` theo [hướng dẫn OCR](backend/ocr/README.md#cài-đặt) và [danh mục SHA-256](backend/ocr/models/v62/runtime-models.json). Có thể sao chép bộ mô hình đã xác minh từ một bản cài của bạn.
2. Chạy [setup.cmd](setup.cmd) để cài môi trường, dựng web và kiểm tra mô hình. Sau khi hoàn tất, mở [start.cmd](start.cmd).
3. Chọn **Nhận dạng PDF mới**. Tệp đặt tên theo mẫu `ABC_Baocaothuongnien_2024.pdf` giúp hệ thống nhận mã và năm. Có thể nhập hai trường này trên giao diện.

Kho Git chứa mã nguồn, cấu hình và thư viện đã khóa phiên bản. Trọng số mô hình, PDF, SQLite, bản xuất và dữ liệu chuyên gia được lưu riêng trên máy sử dụng.

## Cấu trúc dự án

```text
OCR/
├── backend/
│   ├── api/          FastAPI, CLI, hàng đợi, duyệt và xuất báo cáo
│   ├── ocr/          OCR V8, bộ đếm 86 từ khóa và kiểm thử OCR
│   ├── bridge/       Giao tiếp giữa API và tiến trình OCR
│   ├── dti/          Truy hồi dẫn chứng, chấm điểm và tính trọng số
│   └── data/         PDF, kết quả OCR, SQLite và bản xuất, tạo khi chạy
├── frontend/         React, TypeScript, Vite và giao diện MP
├── contracts/        OpenAPI, lược đồ và ví dụ dữ liệu
├── docs/             Thiết kế, thang điểm và biên bản kiểm thử
├── tests/e2e/        Kịch bản Playwright
├── setup.cmd
└── start.cmd
```

Nếu trước đây bạn chạy `run_ocr.py` hoặc `run_batch.py` ở gốc kho, hãy chuyển vào [backend/ocr](backend/ocr/) trước khi chạy. [Cấu trúc cũ trước khi tích hợp](https://github.com/VuTuanAn1403/OCR/tree/52579a29ac005a88be8dfe118cfdf1e24afa0ea2) vẫn có trong lịch sử Git.

## Lối tắt trong bốn tab

| Tab | Thao tác |
|---|---|
| [1. Tổng quan](http://127.0.0.1:8000/#dashboard) | Lọc trạng thái, kiểm tra nguồn, chọn **Duyệt nhiều chỉ báo** để lưu các dòng chưa duyệt đã tích chọn. |
| [2. Kiểm định](http://127.0.0.1:8000/#reliability) | Mở **Xem hai nguồn chữ** để thấy chỗ khác giữa OCR và PDF. Dùng **Đối chiếu PDF cả lượt**, tải JSON hoặc xem bảng 3.5 và kết quả phân xử. |
| [3. Phân đoạn và từ khóa](http://127.0.0.1:8000/#ner) | Tìm không dấu, lọc thực thể, mã và trang. Nhấn vào số trang để xem vùng gốc. |
| [4. Khung điểm và trọng số](http://127.0.0.1:8000/#rubric) | So ba dãy trọng số, kiểm tra tập tham chiếu và xem trước phiên bản cần chốt. |

## Phân tích mới

| Mục đích | Thao tác |
|---|---|
| Chấm kết quả OCR cũ | Bấm **+ Tải lên Báo cáo mới (PDF / OCR) → Dùng kết quả OCR**, chọn thư mục đã đăng ký. Cầu nối CPU xác minh tài liệu và đọc cấu trúc trang, đoạn, bảng. Một tệp `result.md` đứng riêng chưa đủ. |
| OCR và chấm ngay | Chọn **Nhận dạng PDF mới**, tải PDF lên hoặc chọn tệp có sẵn, bật **Phân tích DTI sau khi OCR hoàn tất**. Nếu tên tệp chưa có mã và năm, nhập cả hai. |
| Xem thử văn bản | Chọn **Văn bản** trong cửa sổ tải lên, dán nội dung hoặc chọn TXT, Markdown rồi nhập năm. Xem 18 điểm tạm và tải JSON. Bản xem thử không tạo hồ sơ duyệt. |
| Chỉ OCR | Tắt tùy chọn trên. Có thể chọn lượt này ở **Dùng kết quả OCR** sau đó. |

Theo dõi trong **Tác vụ OCR & DTI**. Nút **Phân tích lại** cạnh tên doanh nghiệp tạo lượt DTI mới từ cùng kết quả OCR. Hàng đợi thực hiện tuần tự. Có thể hủy và chạy lại. Nếu GPU đã công bố đầu ra mà phần chấm gặp lỗi, dùng kết quả đã có để phân tích lại. Với lô lỗi một phần, xem từng dòng lỗi, sửa nguồn rồi chạy riêng PDF bị lỗi trong lượt mới.

## Đọc điểm

- Bộ đếm 86 từ khóa giúp tìm vị trí. Lõi DTI tìm cả đoạn không có từ khóa, xét ngữ cảnh và điều kiện của [18 chỉ báo](backend/dti/config/indicators_18.yaml). Mỗi mức từ 0 đến 3 có mô tả riêng. Ví dụ ST2, danh mục dự án số đã duyệt, chưa giải ngân và chưa nêu số tiền được đề xuất **1**. Mức **2** cần phê duyệt và triển khai giải ngân.
- **Điểm tạm** dùng 50% AHP mẫu và 50% chia đều. Ở **tab 4**, chọn báo cáo tham chiếu đã duyệt đủ 18 điểm, xem trước các năm được dùng rồi đặt mã và chốt thử nghiệm. Khi đó áp dụng 50% AHP và 50% Entropy. Có thể nhập các phiếu AHP khảo sát. Không dùng điểm máy để khớp trọng số.
- Lượt mới mặc định chọn bộ chốt gần nhất khi đã có. Ở **tab 2**, chọn cùng một bộ trọng số để tính lại các báo cáo đã duyệt theo cùng thang. Điểm lưu trong lượt gốc không thay đổi.
- **Chấm độc lập** ở tab 2 tạo gói ngoại tuyến riêng cho hai người chưa xem đề xuất. Mỗi người giải nén, mở `index.html`, chấm và xuất `submissions.json` trước khi đóng trang. Nhập từng phiếu, kiểm tra đồng thuận và để người thứ ba phân xử. Mã người chấm do người dùng khai báo. Đây là ứng dụng nội bộ trên máy tin cậy, chưa cung cấp xác thực nhiều tài khoản.

## Đối chiếu và xuất kết quả

1. Chọn lượt phân tích, doanh nghiệp và người duyệt. Tại **Tổng quan**, mở số trang của chỉ báo để đọc ảnh trích và đoạn OCR trong ngữ cảnh.
2. Chọn dẫn chứng, nhập lý do rồi xác nhận hoặc sửa điểm. Khi OCR bỏ sót, chọn vùng trên trang PDF và chép bổ sung. Chọn **Thiếu dữ liệu** nếu chưa đủ cơ sở. Tổng duyệt cần đủ 18 điểm.
3. Dùng **Lịch sử duyệt** để xem các lần sửa. **JSON 18 Nhãn** và **CSV Báo cáo** xuất doanh nghiệp đang xem. **Excel** xuất cả lượt với sáu trang tính. **Bản xuất và lịch sử** giữ tệp tổng hợp, nhật ký quyết định và mã băm.

## Kiểm thử

Từ thư mục gốc sau khi cài đặt, chạy kiểm thử Backend và Frontend.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider -q
Pop-Location
Push-Location frontend
npm.cmd run test:unit
npm.cmd run build
Pop-Location
```

Đợt nghiệm thu V3.1 trên Windows đã chấm lại **10 báo cáo, 1.172 trang**. Cả 180 điểm đề xuất đều khớp lượt đối chiếu. Kết quả này đo khả năng lặp lại. Độ chính xác của điểm DTI cần được đánh giá trên nhãn độc lập.

- [Biên bản tích hợp OCR V8](docs/TICH_HOP_OCR_V8.md) và [kiểm tra 4 tab MP](docs/KIEM_TRA_4_TAB_MP.md) ghi kết quả và giới hạn. Liên kết tới `.tmp/`, `scratch/`, `backend/ocr/docs/performance/` và `backend/data/` trong biên bản chỉ dùng trên máy đã tạo dữ liệu.
- Trên máy có bộ dữ liệu thí điểm, chọn lượt `r2b02_v31_final` và **GEG 2020 → IN2 → trang 24** để đối chiếu dẫn chứng ERP. Ba lượt phát triển dùng cùng 10 báo cáo.

## Tài liệu kỹ thuật

| Phạm vi | Tài liệu |
|---|---|
| API, CLI, dữ liệu và biến môi trường | [Backend](backend/README.md) và [API](backend/api/README.md) |
| Nhận dạng, kiểm chứng và môi trường GPU | [OCR](backend/ocr/README.md) |
| Tìm dẫn chứng, chấm điểm và tính trọng số | [DTI](backend/dti/README.md) |
| Giao diện, hợp đồng và kiểm thử trình duyệt | [Frontend](frontend/README.md) và [OpenAPI](contracts/openapi/v1.json) |
| Đội ngũ Codex, cách giao việc và kiểm tra cấu hình | [Hướng dẫn và mẫu gọi sáu agent](docs/CODEX_TEAM.md) |

**Sao lưu** sau khi dừng ứng dụng và mọi tác vụ. Giữ trọn thư mục dự án, đặc biệt là `backend/data/`, `backend/.env` và `backend/ocr/models/`. Nếu tự đăng ký thêm nguồn ngoài qua CLI, cần sao lưu thêm nguồn đó. Tránh chia sẻ kho dữ liệu, phiếu có tên người chấm hay báo cáo gốc ngoài phạm vi được phép. Không đưa các thư mục đó vào Git.
