# 04 · SQLite và kho tệp

[Kiến trúc A](00_MASTER_PLAN.md) · [Công bố tệp](02_BACKEND_ARCHITECTURE.md) · [API](05_API_CONTRACT.md) · [Nháp](06_DRAFT_MANAGEMENT.md)

## 1. Đọc dữ liệu theo vòng đời một hồ sơ

Một nguồn OCR có thể được phân tích nhiều lần. Mỗi lượt có các hồ sơ riêng. Khi một chuyên gia lưu nháp IN2 ba lần rồi xác nhận một lần, hồ sơ có ba lần lưu nháp thành công và thêm đúng một sự kiện duyệt. Chỉ sự kiện duyệt làm tăng phiên bản quyết định và revision lượt.

```mermaid
erDiagram
    JOBS ||--o{ JOB_ITEMS : tracks
    RUNS ||--o{ REPORTS : contains
    RUNS ||--o{ EXPORTS : versions
    REPORTS ||--o{ REVIEWS : records
    REPORTS ||--o{ REVIEW_DRAFTS : holds
    REPORTS ||--o{ REVIEW_REQUESTS : receives
    REPORTS ||--o{ BLIND : assigns
    REPORTS ||--o| ADJUDICATED : resolves
    REVIEW_REQUESTS |o--o{ REVIEWS : commits
    PUBLICATIONS |o--o| REPORTS : publishes
```

Đây là quan hệ logic đề xuất, đối chiếu với [schema 001](../../backend/api/migrations/001_init.sql). Một yêu cầu có thể chưa sinh sự kiện. Quyết định cũ có thể thiếu mã yêu cầu. Giữ nguyên lịch sử và đánh dấu phần chưa đủ chứng cứ.

## 2. Bảng nào thuộc chức năng nào?

| Chủ sở hữu | Đối tượng | Dữ liệu và điều kiện cần giữ |
|---|---|---|
| `jobs` | `jobs`, bổ sung `job_items` | Ghi tập đầu vào cùng lúc nhận job. Khóa từng mục theo job và ID đầu vào. Lưu mode, bước, nguồn, biên nhận, lượt, hồ sơ nếu có, kết quả, lỗi và trạng thái hủy |
| `documents` | `runs`, `reports`, `closed_runs` | Một hồ sơ cho mỗi cặp lượt và nguồn. Đọc khi bản công bố hợp lệ và lượt đã đóng, kể cả truy cập bằng ID |
| `reviews` | `review_drafts` mới | ID nháp, hồ sơ, người đã chuẩn hóa, chỉ báo, phiên bản nền và nháp, nội dung, trạng thái, thời điểm. Tối đa một nháp mở cho mỗi bộ người, hồ sơ, chỉ báo. Giữ ID đã đóng |
| `reviews` | `review_requests` mới | Sổ chung cho lưu, hợp nhất, bỏ và xác nhận đơn hoặc nhóm. Khóa theo người, hồ sơ và mã thao tác. Loại thao tác thuộc nội dung đối chiếu, không tham gia khóa. Ghi dấu vết nội dung chuẩn hóa, tham chiếu phiên bản, trạng thái, kết quả và mã sự kiện |
| `reviews` | `reviews`, `exposure`, `blind`, `adjudicated` | Quyết định chỉ thêm mới. Lưu bằng chứng kiểm vùng cùng sự kiện, người, phiên bản nguồn và cảnh báo đã xem. Kiểm quyền theo người và SHA xuyên lượt |
| `reports`, `weights` | `exports`, `weights` | Giữ khóa [UNIQUE(run, revision)](../../backend/api/migrations/001_init.sql#L9) cho bản xuất cả lượt của backend. Ghi tập ID bất biến và phiên bản trọng số trong manifest. CSV và JSON chi tiết do React tạo nằm ngoài bảng này. Chốt trọng số dựa trên đúng phiếu và hồ sơ tham chiếu |
| Kho tệp dùng chung | `publications` mới | Mã thao tác, loại, khóa nghiệp vụ, trạng thái, đích, hash, ID liên quan, dữ liệu hoặc tham chiếu bất biến để tái dựng và căn cứ để chốt. Mỗi khóa chỉ có một bản công bố hợp lệ |

**Phân biệt phiên bản.** `draft_version` tăng khi sửa nháp. `base_row_version` là phiên bản quyết định lúc bắt đầu hoặc hợp nhất. `row_version` tăng theo quyết định của chỉ báo. `run_revision` tăng một lần cho mỗi sự kiện trong lượt. `weights_version` là phiên bản bộ trọng số.

## 3. Các giao dịch cần giữ ngắn

- **Lưu nháp.** Kiểm quyền, tra mã thao tác rồi cập nhật có điều kiện theo ID và phiên bản. Ghi biên nhận trong cùng giao dịch. Nháp cho phép nhập dở, gồm điểm null hoặc 0, lý do, nhiều dẫn chứng, trang, vùng, chép tay và trạng thái kiểm vùng.
- **Xác nhận.** Đăng ký ý định trước khi thực thi để tìm lại được sau khi đóng trình duyệt. Với cùng người, hồ sơ và tập phiên bản chỉ có một ý định xác nhận còn chờ. Trong giao dịch thực thi, kiểm lại quyền và kết quả đã có trước khi kiểm phiên bản. Kiểm tất cả dòng rồi ghi sự kiện, tăng revision, đóng đúng nháp và ghi kết quả cùng nhau. Nếu một dòng lỗi, hoàn tác cả nhóm. Xem [các trạng thái yêu cầu](06_DRAFT_MANAGEMENT.md).
- **Xem điểm.** Kiểm phân công và ghi exposure từng SHA trước khi trả gợi ý. Hai người chấm mù và người phân xử phải độc lập theo [quy tắc hiện hành](../../backend/api/src/report_app/blind/__init__.py#L144).
- **Công bố.** Không chờ GPU, bridge hoặc tạo Excel trong giao dịch. Khi chốt, kiểm lại điều kiện theo [quy trình backend](02_BACKEND_ARCHITECTURE.md). Giữ cả bản cách ly và căn cứ đối soát.

## 4. Nâng cấp và quay lui · R03

Thay [cách khởi tạo hiện tại](../../backend/api/src/report_app/persistence/__init__.py#L24) bằng migration có số phiên bản. Lấy khóa kho trước mọi khởi tạo có ghi. Dùng thay đổi bổ sung, giữ nguyên schema đã áp dụng và DB của OCR. Chỉ ghi mốc hoàn tất khi kiểm tra thành công. Bước bị ngắt phải chạy lại được.

Trước nâng cấp thực, dừng ghi, sao lưu cùng mốc SQLite và kho tệp. Thử trên DB giả từ 001 có dữ liệu cũ và hàng thiếu JSON. Đối soát số hàng, khóa ngoại, tập ID, hash, thứ tự sự kiện, phân công, nháp và mã yêu cầu. Khi quay lui, giữ backend mới quản lý kho. Bản cũ chỉ đọc qua API tương thích. Không cấp quyền truy cập trực tiếp kho mới cho [CLI cũ](../../backend/api/src/report_app/cli.py#L73) vì bước khởi tạo hoặc [phục hồi job](../../backend/api/src/report_app/jobs/__init__.py#L158) có thể ghi dữ liệu. Nếu thiếu backend tương thích, dừng truy cập kho cho đến khi khôi phục được đường đọc an toàn. Xem [T02–T03 và T14a–b](08_TEST_AND_ROLLBACK_PLAN.md).
