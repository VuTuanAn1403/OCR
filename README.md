# MP Transformation · OCR V8 và DTI_AR

[![Kiểm thử ứng dụng](https://github.com/VuTuanAn1403/OCR/actions/workflows/verify.yml/badge.svg)](https://github.com/VuTuanAn1403/OCR/actions/workflows/verify.yml)
[![Kiểm thử OCR](https://github.com/VuTuanAn1403/OCR/actions/workflows/tests.yml/badge.svg)](https://github.com/VuTuanAn1403/OCR/actions/workflows/tests.yml)

MP Transformation giúp chuyên gia **đánh giá thông tin chuyển đổi số trong báo cáo thường niên**. Ứng dụng tìm dẫn chứng cho 18 chỉ báo thuộc 6 trụ cột, mở đúng vùng trên PDF để đối chiếu và lưu từng quyết định duyệt. Kết quả có thể xuất theo doanh nghiệp hoặc cả lượt phân tích.

**V3.1 đã đóng băng chức năng tại bản CPU QA1.1.** [Biên bản nghiệm thu](docs/architecture/ACCEPTANCE.md) · [Rà soát độc lập](docs/architecture/QA1_INDEPENDENT_V31.md) · [Việc bảo trì V3.2](docs/architecture/V3_2_BACKLOG.md)

[Chạy thử trên Windows](#chạy-thử-trên-windows) · [Đọc kết quả OCR có sẵn](#đọc-kết-quả-ocr-có-sẵn) · [Nhận dạng PDF mới](#nhận-dạng-pdf-mới) · [Đọc điểm](#đọc-điểm) · [Tài liệu kỹ thuật](#tài-liệu-kỹ-thuật)

## Chạy thử trên Windows

### Từ mã nguồn GitHub

Cần Windows x64, Git, Python 3.11, [uv](https://docs.astral.sh/uv/) trên `PATH`, Node.js 22.13 trở lên trong dòng 22 và npm. Lần cài đầu cần mạng để tải các thư viện. Để xem **12 báo cáo mô phỏng** trên CPU, mở PowerShell và chạy các lệnh sau. Chế độ này không cần GPU, model OCR hay PDF riêng.

```powershell
git clone https://github.com/VuTuanAn1403/OCR.git
Set-Location OCR
.\setup.cmd cpu
.\start.cmd cpu
```

Nếu trình duyệt không tự mở, truy cập [http://127.0.0.1:8074](http://127.0.0.1:8074). Các lần sau chỉ cần chạy `.\start.cmd cpu` tại thư mục gốc. Dùng `Ctrl+C` ở cửa sổ máy chủ để dừng ứng dụng.

### Nếu đã có gói CPU QA1.1

Giải nén vào thư mục có quyền ghi. Gói đã có giao diện dựng sẵn, chỉ cần uv và kết nối mạng nếu thiếu thư viện. **Lệnh trong gói ZIP khác lệnh ở thư mục mã nguồn.** Bảng dưới đây dùng cú pháp PowerShell. Chạy lệnh cài một lần, sau đó dùng lệnh mở ở dòng dưới.

| Mục đích | Từ mã nguồn | Từ gói CPU có bộ đọc | Cổng mặc định |
|---|---|---|---|
| Xem 12 hồ sơ mẫu | `.\setup.cmd cpu`<br>`.\start.cmd cpu` | `.\setup.cmd`<br>`.\start.cmd` | [8074](http://127.0.0.1:8074) |
| Đọc lô OCR V8 đã công bố | `.\setup.cmd lab`<br>`.\start.cmd lab` | `.\setup-reader.cmd`<br>`.\start-lab.cmd` | [8075](http://127.0.0.1:8075) |
| Thử nhận dạng PDF mới trên GPU | `.\setup.cmd lab-gpu`<br>`.\start.cmd lab-gpu` | Không hỗ trợ | [8075](http://127.0.0.1:8075) |
| Chạy ứng dụng đầy đủ với kho đã cấu hình | `.\setup.cmd`<br>`.\start.cmd` | Không hỗ trợ | [8000](http://127.0.0.1:8000) |

> **Lưu ý khi tải từ GitHub**
> Nút **Code → Download ZIP** tải mã nguồn. Với tệp này, dùng cột **Từ mã nguồn**. Gói CPU đã dựng sẵn có `setup-reader.cmd` và `start-lab.cmd` ngay ở thư mục gốc.

### Thử duyệt một chỉ báo ERP

1. Chọn **Chọn người duyệt**, nhập mã của bạn rồi lưu. Mở **AAA · Báo cáo thường niên 2020** trong bản demo.
2. Tại **Tổng quan**, mở **Trang 24 · IN2**. So sánh vùng được đánh dấu trong PDF với đoạn OCR mô tả hệ thống ERP đã vận hành. Máy đề xuất **2/3**.
3. Chọn dẫn chứng, nhập lý do và bấm **Lưu nháp**. Tải lại trang với cùng mã người duyệt để xem nháp. Sau khi xác nhận, mở **Lịch sử** để xem quyết định đã lưu.
4. Tải **JSON 18 Nhãn** hoặc **CSV Báo cáo** cho AAA. Chọn **Excel** để xuất cả lượt. Trong Excel, mở `Indicators_18` để so điểm máy và điểm duyệt, `Evidence` để xem nguồn và `Review_History` để tra lịch sử.

Kho demo mặc định ở `%LOCALAPPDATA%\DTI_AR\Synthetic-v1`. Mỗi trang hiển thị 10 hồ sơ. Chọn **Trang sau** để xem KKK và LLL. [Hướng dẫn sử dụng, sao lưu và phục hồi bản CPU](docs/architecture/CPU_HANDOVER.md).

## Đọc kết quả OCR có sẵn

Dùng **V8 Lab** để phân tích trên CPU mà không cần chạy lại OCR. Kho thử mặc định ở `%LOCALAPPDATA%\DTI_AR\V8-Lab-v1`, tách riêng khỏi kho demo và kho vận hành.

1. Cài và mở Lab theo bảng trên để tạo kho thử, sau đó dừng máy chủ bằng `Ctrl+C`.
2. Chép **bản sao trọn lô V8 đã công bố** vào `ocr\runs\<mã lô>` trong kho thử. Giữ manifest, báo cáo lô, SQLite, ma trận Excel, thư mục từng tài liệu và biên nhận. Đặt PDF tương ứng trong `inputs`. Một tệp `result.md` riêng lẻ chưa đủ để xác minh nguồn.
3. Mở lại Lab, chọn người duyệt và **Dùng kết quả OCR**. Chọn lô và phiên bản trọng số, sau đó theo dõi **Tác vụ OCR & DTI**. Chọn **Phân tích lại** để tạo lượt DTI mới từ cùng nguồn.

Xem [hướng dẫn V8 Lab](docs/architecture/V8_LAB.md) để chọn kho khác hoặc xử lý nguồn bị từ chối. Với ứng dụng đầy đủ, cấu hình `OCR_SEARCH_ROOTS` và `PDF_SEARCH_ROOTS` theo [backend/.env.example](backend/.env.example) rồi khởi động lại.

## Nhận dạng PDF mới

Cần bộ mã nguồn đầy đủ, GPU NVIDIA tương thích CUDA và model đã xác minh. VietOCR nhận dạng chữ, Docling xử lý cấu trúc và bảng. Gói CPU chỉ đọc kết quả OCR đã có.

1. Chuẩn bị model trong `backend/ocr/models/` theo [hướng dẫn OCR](backend/ocr/README.md#cài-đặt) và [danh mục SHA-256](backend/ocr/models/v62/runtime-models.json).
2. Chọn `lab-gpu` để thử trong kho riêng hoặc dùng ứng dụng đầy đủ. Chạy lệnh cài và mở tương ứng trong bảng trên. Lab kiểm tra môi trường và CUDA trước khi bật GPU.
3. Chọn **Nhận dạng PDF mới**. Tên tệp như `ABC_Baocaothuongnien_2024.pdf` giúp hệ thống nhận mã và năm. Có thể nhập hai trường này trên giao diện.
4. Bật **Phân tích DTI sau khi OCR hoàn tất** nếu muốn chấm ngay. Tắt tùy chọn này để chỉ chạy OCR. Nếu OCR đã công bố thành công nhưng DTI gặp lỗi, dùng lại kết quả OCR để chạy riêng bước phân tích.

Hàng đợi xử lý tuần tự. Khi một lô chỉ thành công một phần, xem lỗi của từng tài liệu và chạy lại các PDF bị lỗi trong lượt mới.

## Lối tắt trong bốn tab

| Tab | Thao tác |
|---|---|
| **1. Tổng quan và phân tích** | Đổi doanh nghiệp và năm, lọc 18 chỉ báo, so điểm 6 trụ cột, mở trang gốc hoặc duyệt theo nhóm. |
| **2. Phân tích và kiểm định** | Chọn **Xem hai nguồn chữ** để đối chiếu OCR với PDF. Xem bảng 3.5, tải kiểm định JSON, so điểm cùng trọng số hoặc quản lý chấm độc lập. |
| **3. Phân đoạn và từ khóa** | Tìm không dấu, lọc thực thể, mã và trang. Thử tìm `he thong ERP` với IN2 ở trang 24 của AAA. |
| **4. Khung điểm và trọng số** | Tra thang 0–3, tải mẫu AHP, chọn tập tham chiếu, xem trước và chốt trọng số thử nghiệm khi đủ điều kiện. |

Để thử một đoạn ngắn, chọn **+ Tải lên Báo cáo mới (PDF / OCR) → Văn bản**, nhập năm và dán nội dung dưới đây. Bản xem thử cho phép tải JSON và không tạo hồ sơ duyệt.

> Công ty đã đưa hệ thống ERP vào vận hành tại các nhà máy. Công ty đã duyệt danh mục dự án số, chưa giải ngân, chưa nêu số tiền.

Kết quả mong đợi là **IN2 = 2** và **ST2 = 1**.

## Đọc điểm

DTI_AR đo thông tin được công bố trong báo cáo thường niên. Không dùng điểm này để chứng nhận mức chuyển đổi số của doanh nghiệp.

- **Dẫn chứng** — Bộ đếm 86 từ khóa gợi ý vị trí. Lõi DTI kết hợp BM25, cụm từ và quy tắc nghiệp vụ để tìm tối đa 5 dẫn chứng cho mỗi chỉ báo. Chuyên gia có thể kiểm tra ảnh gốc hoặc chép bổ sung từ vùng PDF.
- **Điểm máy và điểm duyệt** — Mỗi chỉ báo có [thang riêng từ 0 đến 3](docs/THANG_DIEM_18_V3_1.md). Khi chưa đủ căn cứ, chọn **Thiếu dữ liệu** và ghi lý do. Điểm trụ cần đủ 3 chỉ báo. Tổng DTI_AR cần đủ 18 điểm cùng loại. Điểm máy không tự điền vào điểm duyệt.
- **Trọng số** — Điểm tạm dùng 50% AHP mẫu và 50% chia đều. Sau khi chốt trên tập tham chiếu đã duyệt, hệ thống dùng 50% AHP và 50% Entropy theo phiên bản. So sánh liên năm cần cùng thang, loại điểm và trọng số.
- **Chấm độc lập** — Tạo gói ngoại tuyến riêng cho hai người chưa xem đề xuất. Mỗi người mở `index.html` trong gói đã giải nén và xuất `submissions.json`. Nhập cả hai phiếu, xem đồng thuận rồi giao người thứ ba phân xử.

**Thay đổi trong QA1.1.** Luật ST2 phân biệt khoản giải ngân cho dự án số với khoản chi cho mục đích khác trong cùng câu. Lõi chấm điểm cũng xử lý câu OCR dài hơn 1.600 ký tự. Hồ sơ cũ giữ nguyên kết quả. Muốn áp dụng luật mới, hãy phân tích lại thành lượt mới và duyệt lại khi mã quy tắc hoặc điểm máy thay đổi.

## Kiến trúc và dữ liệu

```mermaid
flowchart LR
    A[PDF mới] --> B[OCR V8 trên GPU]
    B --> C[Xác minh nguồn trên CPU]
    D[Lô OCR đã công bố] --> C
    C --> E[Truy hồi dẫn chứng]
    E --> F[18 chỉ báo và 6 trụ cột]
    F --> G[Chuyên gia đối chiếu và duyệt]
    G --> H[Excel · JSON · CSV]
```

Giao diện React gọi FastAPI qua `/api/v1`. API và CLI dùng chung dịch vụ nghiệp vụ. OCR chạy trong các tiến trình riêng. Lõi DTI chạy trên CPU. Backend quản lý SQLite, tệp gốc, biên nhận và lịch sử duyệt.

| Thư mục | Vai trò |
|---|---|
| [backend/api](backend/api/) | FastAPI, CLI, tác vụ, quyền truy cập, lưu nháp và xuất báo cáo |
| [backend/ocr](backend/ocr/) · [backend/bridge](backend/bridge/) | OCR V8, cấu trúc tài liệu, bộ đếm từ khóa và cầu nối CPU |
| [backend/dti](backend/dti/) | Truy hồi dẫn chứng, quy tắc chấm và trọng số |
| [frontend](frontend/) | React, TypeScript, Vite và giao diện MP |
| [contracts](contracts/) · [tests/e2e](tests/e2e/) | Hợp đồng OpenAPI, lược đồ và kịch bản trình duyệt |

Các lệnh `run_ocr.py` và `run_batch.py` nằm trong `backend/ocr/`. Có thể xem [cấu trúc trước khi tích hợp](https://github.com/VuTuanAn1403/OCR/tree/52579a29ac005a88be8dfe118cfdf1e24afa0ea2) trong lịch sử Git.

**Dữ liệu và sao lưu.** Ứng dụng dành cho máy cục bộ tin cậy. Mã người duyệt do người dùng tự khai. Dừng máy chủ và tác vụ trước khi sao lưu. Với ứng dụng đầy đủ, giữ `backend/data/`, `backend/.env`, `backend/ocr/models/` và nguồn ngoài đã đăng ký. Không đưa dữ liệu chuyên gia, PDF, bí mật cấu hình hay trọng số model vào Git.

## Kiểm thử

Sau khi cài từ mã nguồn, có thể chạy các lệnh sau ở thư mục gốc.

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider -q
Pop-Location
Push-Location frontend
npm.cmd run test:unit
npm.cmd run build
Pop-Location
```

| Mốc | Bằng chứng và giới hạn |
|---|---|
| V3.1 | [Đợt tích hợp OCR](docs/TICH_HOP_OCR_V8.md) chấm lại 10 báo cáo với 1.172 trang. 180 điểm khớp lượt đối chiếu, thể hiện khả năng lặp lại. Đánh giá độ chính xác cần nhãn độc lập. |
| QA1 | [Nghiệm thu kỹ thuật](docs/architecture/ACCEPTANCE.md) ghi nhận 4 tab trên Chrome và hai vòng đo trang 10 hồ sơ trong kho mẫu 1.000 hồ sơ, lần lượt 8,706 và 10,735 ms sau khi mở kho. |
| QA1.1 | [Reviewer độc lập](docs/architecture/QA1_INDEPENDENT_V31.md) đã duyệt các sửa đổi trong phạm vi hồi quy CPU. 78 ca DTI và API đạt. Luồng ST2 đã được kiểm tra trên Chrome với nguồn mô phỏng. |

M.3 đã diễn tập trên bản sao. **M.4 chưa chuyển dịch vụ.** Xem [trạng thái chuyển kho](docs/architecture/M4_CUTOVER.md). Các đường dẫn `.tmp/`, `scratch/` và `backend/data/` trong biên bản chỉ có trên máy tạo bằng chứng.

## Tài liệu kỹ thuật

- [Thiết kế V3.1](docs/THIET_KE_HE_THONG_V3_1.md) · [Kiến trúc hệ thống](docs/architecture/01_SYSTEM_ARCHITECTURE.md) · [Kế hoạch phát triển](docs/architecture/00_MASTER_PLAN.md)
- [Backend và CLI](backend/README.md) · [API](backend/api/README.md) · [Frontend](frontend/README.md) · [OpenAPI mặc định](contracts/openapi/v1.json) · [OpenAPI CPU](contracts/openapi/cpu.json)
- [OCR V8](backend/ocr/README.md) · [DTI Engine](backend/dti/README.md) · [Danh mục chỉ báo](backend/dti/config/indicators_18.yaml)
- [Kiểm tra bốn tab](docs/KIEM_TRA_4_TAB_MP.md) · [Kiểm thử V3.1](docs/KIEM_THU_V3_1.md) · [Hướng dẫn đội Codex](docs/CODEX_TEAM.md)
