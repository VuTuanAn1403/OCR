# 05 · Hợp đồng giữa FastAPI và React

[Kiến trúc A](00_MASTER_PLAN.md) · [Frontend](03_FRONTEND_ARCHITECTURE.md) · [SQLite](04_DATABASE_DESIGN.md) · [Quy trình nháp](06_DRAFT_MANAGEMENT.md)

## 1. Giữ hợp đồng nhỏ và kiểm được

Đề xuất tiếp tục tiền tố `/api/v1`. Bảng dưới mô tả đích, bao gồm đường mới và trường bổ sung. Giữ tên đường hiện hành khi có thể. Trong bảng, `{id}` của assessments là mã hồ sơ. Người xem phải được xác định trước khi cấp dữ liệu hỗ trợ. Mã người dùng local là tự khai, chưa thay thế xác thực khi lên server.

| Chức năng | Yêu cầu | Kết quả và quy tắc |
|---|---|---|
| Hồ sơ | GET `/dashboard`, `/documents` | Chưa có người xem chỉ trả danh sách trung tính gồm ID, tên và năm của hồ sơ khả dụng. Loại điểm, số chỉ báo dương, gợi ý, danh sách bản xuất và số tổng hợp nhạy cảm. Phân trang theo lựa chọn, thứ tự ổn định kèm ID |
| Hồ sơ | GET `/assessments/{id}` | Tra trực tiếp, kể cả khi ID ngoài trang. Trả nguồn, điểm, phiên bản, cảnh báo khi đủ quyền. ID sai trả 404 |
| Kiểm định | GET `/assessments/{id}/validation` | Kiểm người xem trên mọi SHA được tính vào kết quả. Khi có hồ sơ bị cấm, từ chối toàn bộ phép so sánh không tách được |
| Chấm mù | POST `/blind-packages/import`, GET `/blind-packages/{id}`, POST `/blind-adjudications` | Kiểm vai trò ở từng phản hồi. Người nộp chỉ nhận biên nhận trung tính, không trả phiếu khác hoặc chỉ số so sánh máy. Áp dụng cả khi tra lại sau phân xử |
| Tác vụ | POST `/jobs`, GET `/jobs/{id}` | ID job, mode, stage, state và danh sách từng mục. Mỗi mục có input_id, source_id, report_id và run khi có, trạng thái, lỗi, hành động tiếp theo |
| Tác vụ | POST `/jobs/{id}/cancel`, `/jobs/{id}/retry` | Phân biệt đã nhận lệnh và đã dừng. Chọn ID đầu vào lỗi và bước thử lại. Thử DTI chỉ dùng nguồn đã kiểm trên CPU. OCR mới tạo lượt riêng |
| Báo cáo | POST `/exports`, GET `/exports/{id}` | Backend xuất cả lượt theo run_id, run_revision, weights_version, tập ID và thời điểm. Tải tệp phải kiểm lại quyền, hash và tên tệp được phép |

**R01 và R12.** Danh sách trung tính không tạo exposure. Trước mọi gợi ý, áp dụng [kiểm từng SHA](02_BACKEND_ARCHITECTURE.md) cho HTTP, CLI và tải tệp. CSV và JSON từ màn hình chi tiết thuộc một hồ sơ, dùng phiên bản trả cùng dữ liệu. [Bản xuất của backend](../../backend/api/src/report_app/exports/__init__.py#L34) gồm Excel, JSON tổng hợp và JSONL cho cả lượt. Nếu thiếu quyền với bất kỳ hồ sơ nào trong lượt thì từ chối xuất hoặc tải cả lượt. Khi yêu cầu Excel, gửi revision kỳ vọng. Nếu khác, trả 409 và yêu cầu tải lại hoặc trả đúng bản đã lưu có cùng mốc.

## 2. Duyệt và lưu nháp

Các đường sau nối vào `/assessments/{id}`. Mã thao tác do client tạo trước khi gửi. `request_id` dùng cho xác nhận, `operation_id` dùng cho thao tác nháp. Cả hai dùng chung khóa duy nhất gồm người đã chuẩn hóa, hồ sơ và mã. Loại thao tác và tập tham chiếu nằm trong nội dung đối chiếu. Dùng lại cùng mã cho loại khác trả 409. Đăng ký và thực thi cùng ý định xác nhận là hai bước của một thao tác.

| Thao tác | Dữ liệu gửi | Kết quả |
|---|---|---|
| GET `/drafts` | Người xem, mã chỉ báo nếu cần | Nháp đang mở của chính người đó, phiên bản nền, phiên bản nháp và mã lưu gần nhất |
| PUT `/drafts/{code}` | draft_id, operation_id, phiên bản nháp kỳ vọng, phiên bản nền, nội dung nhập dở | Phiên bản và giờ lưu. Lần đầu dùng ID mới, phiên bản nháp kỳ vọng 0 |
| POST `/drafts/{code}/resolve` | ID nháp, operation_id, phiên bản nháp và quyết định đang xem, chọn hợp nhất hoặc bỏ, nội dung nếu hợp nhất | Trả nháp nền mới hoặc trạng thái đã bỏ. Nếu một phiên bản đổi, trả 409 |
| POST `/review-requests` | request_id, loại đơn hoặc nhóm, tập tham chiếu đã lưu | Đăng ký ý định, trả mã và trạng thái chờ. Nếu trùng tập đang chờ, trả mã đã có để đối chiếu |
| GET `/review-requests` và `/review-requests/{key}` | Theo người hiện tại và hồ sơ, lọc theo nháp hoặc mã | Tìm lại mã chờ và biên nhận của chính mình. Chưa thấy kết quả không đủ kết luận thất bại |
| POST `/reviews` hoặc `/reviews/batch` | request_id đã đăng ký và đúng tập tham chiếu | Trả event, row_version cho từng dòng và run_revision cuối. Nhóm cùng người, không trùng chỉ báo, lỗi một dòng hoàn tác cả nhóm |
| POST `/import` | JSONL và thông tin nguồn gốc | Kiểm nguồn và sự kiện gốc, chống nhập trùng, kiểm bằng chứng khi duyệt 0. Không tự đóng nháp |

Mỗi tham chiếu có `code`, `draft_id`, `draft_version`, `base_row_version`. Backend lấy quyết định từ đúng phiên bản nháp đã lưu. Nếu nhận thêm nội dung khác, từ chối. Có thể dùng cùng một mã sau lỗi mạng với đúng nội dung. Xem [T04–T07](08_TEST_AND_ROLLBACK_PLAN.md).

## 3. Chính sách R02 đã chốt · Bản cũ chỉ đọc, bản mới được ghi

**Quyết định.** Sau khi chuyển đổi, chỉ phiên bản mới được thay đổi dữ liệu theo quyền của người dùng. Bản cũ chỉ được đọc qua API tương thích do backend mới phục vụ. [Schema cũ](../../backend/api/src/report_app/schemas/__init__.py#L45) và [CLI cũ](../../backend/api/src/report_app/cli.py#L124) thiếu thông tin phiên bản nháp cần thiết cho đường ghi mới.

| Đối tượng | Đọc | Ghi |
|---|---|---|
| Web và CLI mới | Theo quyền, kiểm chấm mù trên từng SHA | Cho phép qua dịch vụ nghiệp vụ, kiểm phiên bản và mã thao tác tương ứng |
| Web hoặc CLI cũ gọi API | Chỉ các thao tác đã xác minh an toàn, ví dụ danh sách hồ sơ trung tính | Từ chối trước khi thay đổi dữ liệu, kể cả gửi lại sau lỗi mạng |
| Client thiếu thông tin phiên bản hoặc chưa xác định được khả năng tương thích | Cùng giới hạn với bản cũ | Từ chối và yêu cầu nâng cấp |
| Chương trình cũ truy cập trực tiếp SQLite | Không mở kho mới. Dùng đường đọc qua API tương thích | Không cho khởi tạo, migration hoặc phục hồi job |
| Nhập lịch sử từ bản mới | Kiểm nguồn và quyền | Dùng nghiệp vụ nhập riêng, bảo toàn sự kiện nguồn |
| Quay lui toàn bộ giao diện về bản cũ | Chỉ đọc qua backend mới | Vẫn bị chặn. Thay riêng component trong bản mới không làm đổi phiên bản hợp đồng |

**Cách thực hiện đề xuất.** Giữ tiền tố `/api/v1`. Web và CLI mới gửi phiên bản hợp đồng qua `X-Client-Contract` cho API hoặc qua điểm vào CLI tương ứng. Backend đối chiếu với danh sách hợp đồng được phát hành và kiểm cấu trúc yêu cầu. Dấu phiên bản phục vụ tương thích. Quyền người dùng, quyền chấm mù và kiểm tra nghiệp vụ vẫn bắt buộc. Bản local giả định máy tin cậy.

- **Đọc an toàn.** Chỉ cho bản cũ dùng các đường đọc đã kiểm không tác động đến kho. Nếu xem điểm, phiếu hoặc tải tệp cần ghi exposure, tạo tệp hay thay đổi trạng thái thì yêu cầu nâng cấp. Không dùng riêng phương thức GET để quyết định.
- **Ghi bị chặn.** Áp dụng cả tạo hoặc hủy job, thử lại, lưu nháp, duyệt, nhập lịch sử, phân xử, chốt trọng số và tạo bản xuất. Đề xuất trả HTTP 409 với `code=CLIENT_UPGRADE_REQUIRED` và `detail` hướng dẫn mở bản mới. CLI tương thích báo lỗi và thoát với mã khác 0. Không tự động gửi lại.
- **Giới hạn.** Một chương trình mở thẳng SQLite không đi qua API. Khi nâng cấp cần tách kho mới khỏi đường dẫn mà chương trình cũ sử dụng và kiểm soát truy cập khi triển khai. Nếu chưa bảo đảm được điều này, dừng chuyển đổi. Xem [T14a–b](08_TEST_AND_ROLLBACK_PLAN.md).

## 4. Bàn giao hợp đồng

Tại mốc khảo sát, 38/38 thao tác trong [OpenAPI](../../contracts/openapi/v1.json) có phản hồi 200 với schema JSON rỗng. Backend khai báo kiểu, kiểm phản hồi thực rồi sinh OpenAPI và schema duyệt trong môi trường cô lập. Frontend sinh kiểu TypeScript, cập nhật [API client](../../frontend/src/shared/api/index.ts#L29) để hỗ trợ PUT, giữ status và phân biệt JSON với tệp. Không sửa tay tệp sinh.

- Lỗi giữ `detail` và bổ sung mã phân biệt 409 do phiên bản, nội dung trùng mã hoặc yêu cầu nâng cấp. Dùng 400 cho lỗi nghiệp vụ, 403 cho quyền, 404 cho tài nguyên không có, 422 cho đầu vào sai. Chỉ trả dữ liệu đối chiếu khi được phép. Lỗi mạng hiển thị riêng.
- Kiểm MIME và nội dung PDF, PNG, ZIP, Excel, JSON và JSONL theo đường tải. Không trả đường dẫn máy chủ trong lỗi. So sánh schema, phản hồi thực và kiểu sinh trong CI.
