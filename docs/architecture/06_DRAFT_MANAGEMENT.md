# 06 · Một bản nháp cho cả duyệt đơn và duyệt nhóm

[Kiến trúc A](00_MASTER_PLAN.md) · [SQLite](04_DATABASE_DESIGN.md) · [Hợp đồng API](05_API_CONTRACT.md) · [Kiểm thử](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Trải nghiệm đã chọn

Tự động lưu và nút **Lưu nháp** dùng chung hàng đợi. **Xác nhận** mới tạo quyết định chính thức. Nháp SQLite không tham gia điểm DTI, lịch sử duyệt, bản xuất hay GT.

| Thời điểm | Hành vi đề xuất |
|---|---|
| Ngừng nhập | Tự lưu sau khoảng 2 giây. Đây là giá trị khởi đầu để thử |
| Bấm Lưu nháp | Bỏ thời gian chờ và đẩy ngay bản mới nhất vào hàng đợi |
| Đang lưu mà tiếp tục nhập | Giữ thay đổi mới, không dùng phản hồi cũ để xóa trạng thái chưa lưu |
| Đổi chỉ báo, tab hoặc hồ sơ | Thử lưu ngay. Nếu chưa được xác nhận, giữ nháp trong phiên và cảnh báo trước khi bỏ |
| Đóng trình duyệt hoặc mất điện | Chỉ bảo đảm phục hồi phiên bản đã ghi thành công. Không hứa giữ được ký tự cuối đang chờ gửi |
| Mở lại | Kiểm chủ sở hữu, hồ sơ, phiên bản và quyền chấm mù. Nếu còn khớp, điền lại với nhãn Bản nháp chưa xác nhận. Nếu lệch, hiển thị hai bản để đối chiếu |

Giao diện phân biệt **Có thay đổi chưa lưu**, **Đang lưu**, **Đã lưu nháp lúc…**, **Lỗi lưu**, **Xung đột**, **Chưa rõ kết quả xác nhận** và **Đã xác nhận**. Không hiện “Đã lưu” chỉ vì đã gửi request.

**Phiên bản cũ chỉ đọc theo [R02](05_API_CONTRACT.md).** Quy trình dưới đây dành cho bản mới. Khi nhận `CLIENT_UPGRADE_REQUIRED`, dừng gửi lại và yêu cầu mở bản mới. Nếu lệnh trước đó mất phản hồi, bản mới tra lại mã cũ trước khi tiếp tục. Chỉ có thể khôi phục nội dung đã ghi thành công.

## 2. Ví dụ từ lần nhập đầu đến lúc mở lại

Chuyên gia sửa lý do từ “ERP” thành “ERP đã vận hành”, bấm Lưu nháp rồi Xác nhận. Phiên bản sau cùng phải được lưu thành công trước khi xác nhận. Nếu người dùng đóng ứng dụng khi đang chờ, lần mở tiếp theo phải biết thao tác nào còn chờ và thao tác nào đã có kết quả.

```mermaid
sequenceDiagram
    actor U as Chuyên gia
    participant F as React
    participant A as FastAPI
    participant D as SQLite
    U->>F: Sửa nội dung hoặc bấm Lưu nháp
    F->>A: PUT nháp và mã thao tác
    A->>D: Ghi nháp cùng biên nhận
    A-->>F: Phiên bản đã lưu
    U->>F: Xác nhận
    F->>F: Chờ lưu xong phiên bản mới nhất
    F->>A: Đăng ký mã và tập phiên bản
    A->>D: Ghi ý định chờ
    A-->>F: Mã đã đăng ký
    F->>A: Xác nhận với cùng mã
    alt Phiên bản đã đổi
        A-->>F: 409 và giữ nháp
    else Hợp lệ
        A->>D: Ghi sự kiện, đóng nháp và lưu kết quả
        A-->>F: Quyết định và revision
    end
    opt Mất phản hồi hoặc mở lại
        F->>A: Tra thao tác theo người và hồ sơ
        A-->>F: Kết quả hoặc trạng thái chờ
    end
```

## 3. Quy tắc đề xuất để xử lý sự cố

**R07 · Mất phản hồi.** Mỗi hàng đợi gắn với người, hồ sơ và chỉ báo. Mỗi nháp chỉ có một lần ghi đang chạy. Tạo ID nháp và mã PUT trước lần gửi đầu. Khi trả lời muộn, chỉ cập nhật đúng phiên sửa. Không để phản hồi cũ xóa thay đổi mới.

| Tình huống | Xử lý |
|---|---|
| PUT có thể đã ghi | Khi còn nội dung, gửi lại cùng mã và dữ liệu. Sau khi mở lại, tra biên nhận và tải phiên bản đã lưu. Thiếu biên nhận thì đối soát lại, không báo thành công |
| Xác nhận chuẩn bị gửi | Dừng hẹn giờ, tạm khóa sửa các dòng chọn, chờ lưu mới nhất. Nếu lưu lỗi, giữ nội dung. Đăng ký ý định cho đúng tập tham chiếu trước khi gửi lệnh thực thi |
| Mở lại khi yêu cầu còn chờ | Tìm mã theo người và hồ sơ. Hiện nội dung đã lưu để đối chiếu, cho tiếp tục cùng mã khi phiên bản còn khớp. Không tự động xác nhận khi mở lại |
| Đã ghi nhưng mất phản hồi | Sau khi kiểm quyền, tra mã trước khi kiểm nháp đã đóng. Trả lại cùng kết quả, không tạo event mới. Mã cũ mang nội dung khác trả 409 |
| Yêu cầu đã lỗi thời | Ghi trạng thái từ chối khi xác định được xung đột. Nháp bị thay đổi hoặc bỏ khiến ý định cũ hết hiệu lực. Lệnh cũ đến muộn không được mở lại nháp |

Đề xuất giữ mã, dấu vết nội dung chuẩn hóa và kết quả trong suốt vòng đời hồ sơ local. Hai lần thực thi đồng thời phải tuần tự hóa việc tra và ghi kết quả trong giao dịch. Nếu chưa rõ trạng thái, tra lại thay vì tạo mã mới. Không lưu nội dung nháp vào localStorage dùng chung. Đổi người thì bỏ dữ liệu hiển thị của phiên cũ và kiểm lại quyền kể cả lúc phục hồi.

**Đổi người dùng.** Dừng hẹn giờ, đợi lệnh đang ghi và lưu phần còn lại dưới người cũ. Nếu lỗi, giữ nguyên phiên để thử lại hoặc cho người cũ xác nhận bỏ phần chưa lưu. Khi kết quả chưa rõ, cảnh báo trước khi rời phiên và giữ khả năng tra lại theo người cũ. Khi chuyển xong, xóa dữ liệu phiên cũ, không gửi tiếp dưới tên mới và bỏ phản hồi muộn.

**R08 · Đơn và nhóm.** Một phiên bản nháp có thể có nhiều nguồn, trang, vùng chưa chép xong, điểm trống hoặc 0. Trước khi duyệt, kiểm lý do, nguồn, chép tay và cảnh báo theo quy tắc quyết định. Nếu giao diện nhóm không biểu diễn đủ dữ liệu, khóa dòng đó và cho mở duyệt đơn. Mỗi nhóm có một mã xác nhận, mỗi chỉ báo có tham chiếu nháp riêng. Một dòng lỗi giữ nguyên toàn bộ nháp và lịch sử.

**R09 · Phiên bản xung đột.** Nháp dựa trên v3 nhưng người khác đã duyệt v4. Hiển thị bản nháp cạnh quyết định v4 nếu có quyền. Người dùng có thể giữ để xem sau, hợp nhất trên v4 hoặc bỏ nháp có xác nhận. Hợp nhất tạo phiên bản nháp tiếp theo, chưa ghi quyết định. Nếu v4 đã chuyển thành v5 hoặc nháp vừa đổi, trả 409 và so sánh lại. Khi hai tab cùng sửa nháp, giữ phần chưa lưu của tab bị xung đột để đối chiếu.

**R05 · Cảnh báo khi duyệt 0.** Đối với cảnh báo liên quan, yêu cầu bằng chứng đã kiểm vùng gắn với đúng nguồn. [Đường nhập hiện tại](../../backend/api/src/report_app/exports/__init__.py#L365) gán sẵn trạng thái đã kiểm. Luồng mới phải giữ nguyên lịch sử thiếu chứng cứ, yêu cầu đối chiếu lại khi cần và tránh tự xác nhận thay người duyệt.
