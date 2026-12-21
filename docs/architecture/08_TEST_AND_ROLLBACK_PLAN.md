# 08 · Kiểm thử và hoàn tác

[Kiến trúc A](00_MASTER_PLAN.md) · [Lộ trình](07_REFACTOR_ROADMAP.md) · [Trách nhiệm](09_AI_TEAM_ASSIGNMENTS.md)

**[GĐ0 đã ghi mức nền](PHASE_0_BASELINE.md).** Các kiểm tra đối chứng chưa thay thế nghiệm thu T01–T15 trên kiến trúc đích. Mỗi ca dùng dữ liệu tổng hợp, kho độc lập và đầu ra mới. Không dùng PDF, DB, model hay nhãn vận hành làm dữ liệu thử. Các ca dùng worker giả chỉ kiểm giao tiếp.

## 1. Ma trận nghiệm thu

| Ca | Giai đoạn và tình huống | Điều kiện đạt |
|---|---|---|
| T01 | GĐ1, 4 · URL sai, ID hợp lệ ở trang 2, chuyển A → B → A | Không mở nhầm B hoặc tạo exposure sai. ID ngoài trang được tra đúng quyền. Chỉ áp dụng phản hồi mới nhất |
| T02a | GĐ1 · Thiếu dung lượng hoặc ngắt trước và sau đổi tên, commit, đóng lượt. Đủ dữ liệu phục hồi | Sau hai lần khởi động, mỗi khóa có đúng một bản hợp lệ. Tập ID đã công bố khớp manifest, DB, danh sách và export cùng phạm vi |
| T02b | GĐ1 · Hash sai, mất nguồn không thể tái dựng, phiếu, phân công mù hoặc revision thay đổi khi chốt | Không bản nào của thao tác lỗi được hiển thị qua API, ID trực tiếp, CLI hay tải tệp. Giữ bản hợp lệ trước đó. Thử cho hồ sơ, manifest, export và trọng số theo điều kiện tương ứng |
| T03 | GĐ1, 2 · Hai chủ kho, migration 001 bị ngắt, hàng thiếu JSON, thư mục chưa có hàng DB | Chỉ một chủ ghi trước khởi tạo. Không can thiệp job sống. Chạy lại hai lần, đối chiếu khóa ngoại, lịch sử, exposure, nháp đóng và mã phát lại |
| T04 | GĐ2 · Tự lưu A chậm, sửa B, Lưu nháp rồi Xác nhận. Mất phản hồi PUT đầu và PUT cập nhật | Xác nhận đúng B một lần. PUT cùng mã trả cùng phiên bản, không làm nháp đã đóng sống lại. Phân biệt nội dung còn chờ với nội dung đã lưu |
| T05 | GĐ2 · Đóng và mở lại trước hoặc sau commit POST đơn và nhóm, hai lệnh đồng thời, thử lại sau restart | Tìm lại đúng ý định. Cùng mã và nội dung trả đúng kết quả, khác nội dung bị từ chối, sai người không đọc được. Dùng lại mã PUT cho hợp nhất hoặc mã đơn cho nhóm phải trả 409. Đếm event và revision đúng theo số quyết định |
| T06 | GĐ2 · Chuyển đơn → nhóm → đơn, hai tab, v3 → v4 → v5, bỏ nháp, một dòng nhóm lỗi | Bảo toàn nhiều nguồn, chép tay, vùng dở, null và 0. Hợp nhất phải kiểm cả hai phiên bản. Lỗi một dòng không đóng nháp hoặc ghi một phần |
| T07 | GĐ1, 2 · Máy dùng chung, đổi người giữa request, A được xem, B bị chặn, B′ cùng SHA khác lượt | Kiểm cả payload, giao diện, kiểm định, CLI, export và tải lại. Danh sách trung tính không tạo exposure. Thử xem trước rồi phân công và thứ tự ngược lại. Hai phiếu và một người phân xử khác biệt. Người chấm thứ hai nộp phiếu và tải lại sau phân xử không thấy phiếu khác hoặc so sánh máy. Thử đổi người khi chờ tự lưu và khi PUT lỗi |
| T08 | GĐ2 · Hủy trước và sau công bố lô OCR, hủy đua với hoàn tất, chết sau commit DTI của A, job xong trước lần hỏi đầu | Thử cả ba mode. GET job, manifest và giao diện khớp. Chỉ mở A khi đã có hồ sơ và lượt đóng. Khi chỉ có biên nhận PDF của lô mới chưa công bố, chặn chấm CPU. Chỉ cho phân tích khi xác minh được nguồn |
| T09 | GĐ2 · DTI lỗi sau OCR, nguồn sai hash, bridge giả im lặng, PDF lỗi riêng | Thử lại DTI không gọi GPU. Chặn nguồn sai. Chọn riêng PDF lỗi. Đo hạn chờ, hủy, đóng worker và phục vụ job kế tiếp theo ngưỡng cấu hình đã chốt trước khi chạy |
| T10a | GĐ2 · Duyệt 0 có cảnh báo Docling liên quan, đối chứng không liên quan, lịch sử thiếu chứng cứ | Duyệt đơn, nhóm, nhập HTTP và CLI cùng kiểm bằng chứng đúng nguồn. Không gán sẵn đã kiểm. Nhập lại cùng event không nhân đôi. Kiểm cả dữ liệu cũ từng bị lọc cảnh báo |
| T10b | GĐ3 · Vùng thiếu chữ, hai ô chung biên, ST2 sai đơn vị | Đối chiếu trang, tọa độ và text_raw với mẫu đã biết. Gắn cờ số không đủ căn cứ, không tự đổi đơn vị hoặc giá trị |
| T11 | GĐ3 · Chuyên gia chọn trang khác máy, xen một commit giữa GET và xuất | So hồ sơ A trên CSV và JSON chi tiết với dòng A trong Excel toàn lượt ở cùng revision. Nếu lệch, yêu cầu tải lại. Không cấp tệp cả lượt cho người chỉ được xem A. Tách phiên bản trọng số, giữ nguồn chuyên gia, null và 0, loại nháp |
| T12 | GĐ3, 4 · Bốn tab MP, rộng 390 và 1440 px, dashboard trả ngược, POST thành công rồi GET lỗi | Bàn phím, focus, vùng PDF và lịch sử đúng. Không báo ghi thất bại sau xác nhận thành công. Quay lại component tương thích vẫn giữ nháp |
| T13 | GĐ4 · Cài mới trên Windows sạch với cấu hình CPU, thiếu model hoặc GPU | Thiết lập xong, mở bằng một lệnh, đọc nguồn giả, lưu nháp, mở lại và xuất. Thiếu GPU chỉ chặn nhận dạng mới. Ghi riêng tình trạng chưa kiểm GPU thật |
| T14a | GĐ2, 4 · Web và CLI cũ, tab cũ còn mở, client thiếu phiên bản, bản mới hợp lệ | Bản cũ đọc được danh sách trung tính. Chặn GET ghi exposure và mọi lệnh ghi từ bản cũ hoặc không rõ phiên bản. Kiểm lỗi nâng cấp và trạng thái bất biến. Bản mới đủ quyền ghi thành công một lần |
| T14b | GĐ4 · Nâng cấp và quay lui, thử khởi động CLI cũ, truy cập trực tiếp và gửi lại lệnh sau mất phản hồi | Bản cũ không mở kho mới hoặc chạy phục hồi. Đường tương thích chỉ đọc. Giữ lịch sử, nháp và biên nhận. Kiểm lại T03, T05 và T14a. Nếu thiếu backend an toàn thì dừng truy cập |
| T15 | GĐ4 · Đo tải và trình bày | Trang cố định không đọc toàn bộ lịch sử. So ngưỡng đã chốt. Người nghe phân biệt nguồn OCR, điểm máy, quyết định và bản xuất qua ví dụ ERP |

## 2. Bằng chứng bắt buộc

- **GĐ0.** Thay phụ thuộc DB cục bộ của [máy chủ E2E](../../backend/scripts/ui_test_server.py#L13) bằng kho giả từ đầu. Chạy được từ checkout sạch. CI phải báo lỗi khi ca bắt buộc bị bỏ qua. Dùng dữ liệu đối chứng để tái hiện F1, F2 và so hành vi trước, sau.
- **GĐ2.** Mở rộng [kiểm hợp đồng](../../backend/tests/test_contracts.py#L9) và [CI ứng dụng](../../.github/workflows/verify.yml#L14) để so HTTP thực, JSON, tệp, MIME, lỗi, trường cũ và diff OpenAPI, `review.schema.json`, kiểu TypeScript. T14a phải thử nháp đang mở, import trùng, mất phản hồi, thao tác job, chấm mù, trọng số và xuất tệp. So sánh trước và sau từng lệnh bị chặn trên kho giả cô lập. Số event, revision, nháp, biên nhận, exposure, job và tệp phải giữ nguyên. Kiểm cả trường hợp phiên bản mới thiếu quyền.
- **GĐ4.** So 10, 100 và 1.000 hồ sơ với cùng cỡ trang, lịch sử, kích thước nội dung và điều kiện cache. Tách client lấy toàn bộ. Ghi số truy vấn, số hàng đọc, dung lượng phản hồi, thời gian giữ khóa, độ trễ và thứ tự trang. Mức `5 + 2N` là ước tính từ mã dashboard cũ, cần đo lại.
- **Mọi đợt.** Ghi phiên bản, diff, lệnh, môi trường, fixture, số đạt, lỗi, bỏ qua và giới hạn. Các phép đo GPU, GT độc lập và accuracy cần phạm vi riêng.

## 3. Diễn tập hoàn tác

1. Dừng ghi và đối chiếu job còn chạy. Ghi nhận thao tác đang chuẩn bị, nháp, revision và khóa kho.
2. So DB với tệp, manifest và biên nhận. Giữ nguyên phần không đủ chứng cứ, chặn truy cập liên quan.
3. Giữ backend mới phục vụ đường đọc an toàn. Không hạ schema phá hủy hoặc phục hồi đè lịch sử mới. Khóa cả GET có tác dụng ghi và đường CLI cũ tự khởi tạo.
4. So tập ID, thứ tự quyết định, nguồn, hash, quyền, nháp và kết quả phát lại. Chỉ mở ghi cho phiên bản mới khi một chủ kho đã hoàn tất đối soát và reviewer xác nhận bằng chứng.
