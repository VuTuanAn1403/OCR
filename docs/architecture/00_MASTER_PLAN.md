# OCR_DTI_PLATFORM · Kế hoạch kiến trúc A

**[GĐ1.4](PHASE_1_4_SQLITE.md) đã kiểm tra quyền ghi duy nhất và hiệu năng SQLite trên kho giả. Chưa triển khai lên kho vận hành.** [Backend](02_BACKEND_ARCHITECTURE.md) · [Frontend](03_FRONTEND_ARCHITECTURE.md) · [Kế hoạch refactor](07_REFACTOR_ROADMAP.md) · [Điều kiện nghiệm thu](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Một ứng dụng, chia theo chức năng

Giữ một backend FastAPI có các module nghiệp vụ (Modular Monolith). Tổ chức React theo cùng tên chức năng (Feature-Based). Phát hành web và API cùng phiên bản. Tách tiến trình OCR vì phụ thuộc mô hình và GPU. Chạy DTI trên CPU trong ứng dụng. Dùng SQLite và kho tệp trên máy cục bộ.

```mermaid
flowchart TB
    User["Chuyên gia"] --> UI["React · giao diện MP"]
    UI -->|HTTP| API["FastAPI · một ứng dụng"]
    API --> J["Tác vụ"]
    API --> R["Hồ sơ và duyệt"]
    API --> E["Báo cáo và trọng số"]
    J <-->|PDF và nguồn| OCR["OCR V8 · GPU"]
    J <-->|Nguồn và điểm| DTI["DTI · CPU"]
    J --> Store[("SQLite và kho tệp")]
    R --> Store
    E --> Store
```

Mũi tên từ module đến kho biểu thị backend chịu trách nhiệm lưu. Nguồn OCR đã có đi qua bước kiểm tra rồi đến DTI. Xem [ranh giới tiến trình và cài đặt](01_SYSTEM_ARCHITECTURE.md).

## 2. Chọn thiết kế theo thứ tự ưu tiên

| Ưu tiên | Quyết định | Cách chứng minh |
|---|---|---|
| 1 · Dễ phát triển | Mỗi tính năng có nơi xử lý rõ ở cả hai phía. Chỉ tách phần dùng chung khi có nhu cầu cụ thể | Thêm Lưu nháp trong `reviews`, hợp đồng và SQLite. Kiểm thử được mà không sửa thuật toán OCR hay DTI |
| 2 · Dễ triển khai | Một bản phát hành, một lệnh mở sau cài đặt. Chuẩn bị cấu hình CPU và phần bổ sung GPU | Diễn tập trên máy sạch, nâng cấp và hoàn tác trên kho giả. Người dùng không phải mở từng dịch vụ |
| 3 · Dễ thuyết trình | Một sơ đồ tổng quan và một ví dụ xuyên suốt | Người nghe chỉ ra nơi sinh điểm máy, nơi chuyên gia xác nhận và cách tìm lại trang nguồn |

**Ví dụ trình bày.** OCR đọc đoạn nói về ERP ở trang 12. DTI đề xuất điểm và dẫn chứng. Chuyên gia đối chiếu với PDF, sửa lý do rồi lưu nháp. Chỉ sau khi xác nhận, quyết định mới đi vào báo cáo. Có thể giải thích toàn bộ luồng mà chưa cần mở mã nguồn.

## 3. Tìm mã theo việc cần làm

| Chức năng | React · `features/` | FastAPI · `modules/` | Quy tắc |
|---|---|---|---|
| Hồ sơ | `documents` | `documents` | Trả đúng hồ sơ được phép xem |
| Tác vụ | `jobs` | `jobs` | Phân biệt nguồn OCR và kết quả DTI |
| Duyệt | `reviews` | `reviews` | Đơn và nhóm dùng chung nháp, kiểm phiên bản và chấm mù |
| Báo cáo | `reports` | `reports` | Ghi rõ phạm vi, phiên bản và nguồn chuyên gia |
| Trọng số | `weights` | `weights` | Kiểm lại căn cứ trước khi chốt |

Dashboard và bốn tab MP kết hợp dữ liệu từ các chức năng trên. Tên thư mục là đích dự kiến. Đọc [sơ đồ hiện tại](../KIEN_TRUC_BACKEND_FRONTEND.md) để tìm mã trước khi chuyển.

## 4. Quyết định và phạm vi triển khai

- **Đã chốt.** Chạy local trước, chuẩn bị ranh giới lên server. Giữ phong cách MP, chuyển dần thành component React. [Tự lưu và nút Lưu nháp](06_DRAFT_MANAGEMENT.md) dùng chung [SQLite](04_DATABASE_DESIGN.md). Chỉ xác nhận mới thay đổi lịch sử duyệt.
- **Đề xuất kỹ thuật.** Hai cấu hình cài đặt, tên module, bảng mới, thời gian tự lưu và [hợp đồng API](05_API_CONTRACT.md) cần kiểm chứng trên dữ liệu giả.
- **Đã chốt R02.** Phiên bản cũ chỉ đọc dữ liệu được phép qua API tương thích. Chỉ phiên bản mới được ghi theo quyền nghiệp vụ. Ví dụ, một tab cũ còn mở sau nâng cấp có thể xem danh sách trung tính nhưng phải tải lại bản mới để lưu nháp. [Ma trận quyền](05_API_CONTRACT.md) áp dụng cả khi quay lui.
- **Hiện tại.** Đã chốt triển khai tới [GĐ4](PHASE_4.md). [Rà soát kế hoạch](PLAN_REVIEW.md) ghi nhận bộ đọc V8, kiểm tra gói Windows và các điều kiện còn mở trước khi chuyển kho.
- **Mốc lịch sử tới GĐ1.3.** [GĐ0](PHASE_0_BASELINE.md) tái hiện F1 và F2. [GĐ1.1](PHASE_1_1_RECONCILIATION.md) thử đối soát và phục hồi trong RAM. [GĐ1.2](PHASE_1_2_F2.md) chặn mở hồ sơ thay thế khi liên kết sai. [GĐ1.3](PHASE_1_3_PUBLICATION.md) kiểm tính nhất quán trước khi cho xem, duyệt và xuất. Chưa thay schema, nâng dependency hoặc đo accuracy. Giữ nguyên dữ liệu vận hành, model, PDF gốc, GT, profile, lockfile và Knowledge Map.

## 5. Điểm kiểm soát

[Đánh giá ban đầu](../FIRST_TEAM_OPERATION.md) và [review độc lập lần đầu](INDEPENDENT_REVIEW.md) là căn cứ. Bản review ghi mã băm và số dòng của **bản trước**. Xem [bảng theo dõi R01–R13 và phân công](09_AI_TEAM_ASSIGNMENTS.md) cho bản A. Mốc mã khảo sát là `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Việc bổ sung thiết kế chưa chứng minh hệ thống đã vượt kiểm thử.
