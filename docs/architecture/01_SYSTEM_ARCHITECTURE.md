# 01 · Hệ thống chạy ở đâu?

[Kiến trúc A](00_MASTER_PLAN.md) · [Backend](02_BACKEND_ARCHITECTURE.md) · [Thử cài và hoàn tác](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Một máy cục bộ

```mermaid
flowchart TB
    Browser["Trình duyệt · React đã build"] -->|localhost| App
    CLI["CLI"] -->|Cùng nghiệp vụ| App
    subgraph App["Ứng dụng Python"]
        API["FastAPI và các module"] --> DTI["DTI · CPU"]
        API --> DB[("SQLite ứng dụng")]
        API --> Files["Kho tệp và manifest"]
    end
    API -->|Khi có PDF mới| GPU["Tiến trình OCR V8 · GPU"]
    GPU --> Sources["Kết quả OCR và biên nhận"]
    API --> Worker["Bridge · worker CPU"]
    Worker -->|Kiểm tra và đọc| Sources
```

FastAPI phục vụ giao diện đã build. CLI dùng chung các hàm nghiệp vụ. Với kho đang có chủ quản lý, lệnh ghi phải chuyển qua chủ đó hoặc trả thông báo bận. Chỉ một tiến trình được phục hồi hoặc điều phối ghi trên cùng kho. [Worker CPU](../../backend/bridge/ocr_cpu_worker.py#L117) đọc nguồn và dựng ảnh. DB của lô OCR tách biệt với SQLite ứng dụng.

## 2. Ba cách xử lý tài liệu

| Chế độ | Đầu vào và kết quả | Khi gặp lỗi |
|---|---|---|
| `ocr` | PDF mới → nguồn OCR đã công bố | Chọn riêng PDF lỗi cho lượt mới. Chưa có hồ sơ DTI để mở |
| `pipeline` | PDF mới → OCR → kiểm nguồn → DTI → hồ sơ | Nếu OCR đã công bố hợp lệ, chạy lại phần DTI trên CPU |
| `analyze` | Nguồn có sẵn → kiểm nguồn → DTI → lượt mới | Từ chối nguồn sai hash. Chỉ thử lại khi xác minh được |

**Hủy giữa lô.** Với [lô OCR mới](../../backend/api/src/report_app/adapters/__init__.py#L203), chỉ có `COMPLETED.json` của một PDF chưa đủ. Phải xác minh công bố cả lô, mã lô, revision, workbook, danh sách kết quả và hash biên nhận từng mục. Nếu thiếu, giữ chứng cứ, chặn phân tích và thử lại DTI đến khi đối soát thành công. Ứng dụng không tự sửa DB OCR để hợp thức hóa kết quả.

Một nguồn có thể xuất hiện ở nhiều lượt. Phân biệt mã nguồn, mã lượt và mã hồ sơ. Giữ văn bản gốc `text_raw`, trang, vùng, phép đổi tọa độ, mã nguồn và hash biên nhận. DTI đề xuất 18 điểm thuộc 6 trụ cột. Điểm chưa xác định là null, chỉ tính tổng duyệt khi đủ 18 điểm.

## 3. Cài một lần, mở bằng một lệnh

**Hiện tại.** [start.cmd](../../start.cmd) kiểm hai môi trường Python và `frontend/dist`, sau đó gọi [launcher](../../backend/scripts/launch.py#L31). [README gốc](../../README.md) mô tả đường cài CPU và các bước chuẩn bị model cho [setup.cmd](../../setup.cmd). Chưa xác minh bộ cài mới.

**Đích đề xuất.** Cùng một phiên bản web và API, kèm danh sách phiên bản tương thích. Một bước thiết lập cho cấu hình đã chọn, sau đó dùng `start.cmd`. Bản phát hành có web đã build. Máy vận hành không cần chạy Vite hoặc tự bật worker.

| Cấu hình | Thành phần | Kiểm tra trước khi dùng |
|---|---|---|
| CPU | API, DTI, trình đọc nguồn OCR, giao diện và SQLite | Đủ môi trường, quyền ghi kho, phiên bản DB, đường dẫn PDF và nguồn đã xác minh |
| Bổ sung GPU | Cấu hình CPU cùng OCR V8, model và GPU tương thích | Kiểm môi trường, model và hash trước khi cho nhận dạng mới. Nếu thiếu thì giữ luồng CPU và báo điều kiện thiếu |

Khi nâng cấp, [chính sách R02](05_API_CONTRACT.md) giữ phần đọc an toàn cho phiên bản cũ. Chỉ khởi động backend mới trên kho đã nâng cấp. Nếu phát hiện tiến trình cũ đang giữ kho, dừng nâng cấp và báo rõ lý do. Không tự kết thúc tiến trình khác.

Đặt dữ liệu ngoài vùng thay mã ứng dụng. Trước nâng cấp phải dừng ghi, sao lưu đồng bộ SQLite và tệp, kiểm phiên bản rồi mới mở kho. [T13 và T14a–b](08_TEST_AND_ROLLBACK_PLAN.md) là điều kiện bàn giao cài đặt.

## 4. Khi cần lên server

Bản local chỉ lắng nghe trên máy cục bộ. Mã người dùng tự khai trên máy tin cậy có giới hạn khi ai đó cố ý giả danh. Trước khi phục vụ nhiều máy, bổ sung xác thực và phân quyền phía server, kiểm quyền tải tệp, xác định chủ job và cách nhận lại job khi worker chết. Đo tải ghi và nhu cầu lưu trữ rồi mới quyết định đổi DB hoặc tách tiến trình ứng dụng.
