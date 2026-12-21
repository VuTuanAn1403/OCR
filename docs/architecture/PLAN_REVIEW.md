# Rà soát kế hoạch sau GĐ4

Xem thêm [đối chiếu trực tiếp mã sau M.4](SOURCE_AUDIT.md) để tra đường gọi và bản ZIP mới.

Ngày 21/12/2026, chốt triển khai GĐ4 theo yêu cầu. Bản thử Windows gồm [trình diễn CPU](CPU_HANDOVER.md) và [bộ đọc V8](V8_LAB.md). Hai chế độ dùng hai kho riêng. Phạm vi chốt là mã chạy cục bộ. Việc phát hành và chuyển dữ liệu vẫn đang dừng.

## Đối chiếu theo chức năng

Bảng gộp kết quả các giai đoạn theo [lộ trình](07_REFACTOR_ROADMAP.md), [R01–R13](09_AI_TEAM_ASSIGNMENTS.md) và [T01–T15](08_TEST_AND_ROLLBACK_PLAN.md). Các mã T chỉ tới ca cần đối chiếu. Phần kiểm lại lần này ghi riêng bên dưới.

| Mục | Đã triển khai | Giới hạn bằng chứng |
|---|---|---|
| R01, R10 · T07 | Quyền theo nguồn, tách người duyệt và chấm mù, bộ thử cô lập, kiểm hợp đồng trong CI | Còn ma trận chuyển người giữa các tab và CI từ xa |
| R02, R03 · T03, T14 | Chặn ghi từ client cũ, yêu cầu tải lại, kiểm kho khi mở, sao lưu, đọc snapshot và phục hồi | Chưa nâng cấp hay hạ phiên bản trên kho vận hành |
| R04, R05 · T02, T10 | Kiểm công bố và căn cứ trọng số, đối chiếu cảnh báo khi duyệt 0, giữ vùng và đơn vị gốc | Chưa xác minh toàn bộ dữ liệu lịch sử và chất lượng OCR |
| R06 · T08–09 | Quản lý tiến trình, hủy, lưu kết quả từng nguồn, hiển thị bước và lỗi, thử lại theo nguồn | Chưa chạy suy luận GPU hay lô V8 hợp lệ trên gói mới |
| R07–09 · T04–06 | Nháp, xác nhận đơn và nhóm, biên nhận, kiểm phiên bản khi phục hồi và xử lý xung đột | Còn tổ hợp hai tab, mất phản hồi và đổi nhóm |
| R11 · T01, T12 | Giữ đúng lượt và hồ sơ ngoài trang, bỏ phản hồi cũ, tránh truy vấn lặp khi chuyển liên kết | Đã mở lại hồ sơ trang 2 trên Chrome. Còn mô phỏng mọi thứ tự trả về |
| R12 · T11 | Kiểm phạm vi xuất và revision, tách nháp khỏi kết quả, khai báo kiểu nội dung tải về | Chưa đối chiếu mọi bộ trọng số trên dữ liệu thật |
| R13 · T13, T15 | Gói Windows, phân trang và [số đo 10–1.000 hồ sơ](PHASE_4.md) | Cài mới trên cùng máy. Chưa có máy sạch độc lập và hai vòng đo tương đương |

Xem bằng chứng trước đây tại [GĐ0](PHASE_0_BASELINE.md), [GĐ1](PHASE_1_COMPLETION.md), [GĐ2](PHASE_2.md), [GĐ3](PHASE_3.md) và [GĐ4](PHASE_4.md).

## Bổ sung và kiểm tra sau khi chốt

- Bổ sung mô hình phản hồi OpenAPI và sinh kiểu TypeScript cho v1, phase2 và CPU. Cả 38, 44 và 45 thao tác tương ứng đều có schema HTTP 200. CI có thêm bước kiểm gói cài mới bằng backend/scripts/verify_handover.py.
- Phân biệt yêu cầu nâng cấp, xung đột phiên bản, mã thao tác trùng và kho bận. Khi đọc chi tiết gặp kho bận, chỉ thử đọc lại một lần sau rollback và kiểm quyền lại. Không tự gửi lại lệnh ghi. Bản trước từng có một lần HTTP 409 khi mở trang 2. Chưa xác định nguyên nhân lần đó.
- 12 ca chọn lọc đạt. Build CPU và Ruff đạt. Giải nén ZIP vào thư mục mới, cài bộ đọc, mở lại kho thử, nhận PDF mẫu, chặn lệnh GPU và client cũ. Worker CPU từ chối nguồn thiếu dữ liệu. Chrome mở đúng LLL ở trang 2 và giữ nháp sau tải lại. Trên 12 hồ sơ tổng hợp đã mở PDF, lưu nháp, khởi động lại, xác nhận, xuất, sao lưu, đọc bản sao, phục hồi và gửi lại cùng thao tác mà lịch sử vẫn chỉ có một quyết định.
- Bằng chứng cục bộ trong `.tmp/plan-c05e` gồm target.log, final-install.log, final-lab.log, final-smoke.log, final-browser.log và DTI-V8-Windows-Final.zip. SHA-256 của ZIP là `6ab75b26cd26387a04cde97527d4ff8a701f51fb7bde26ce73dcde7e5b568834`.

## Điều kiện còn lại

Sau rà soát, [M.3](M3_PREFLIGHT.md) đã xử lý tương thích hai bản xuất cũ và diễn tập phục hồi trên bản sao. [M.4](M4_CUTOVER.md) chỉ chuẩn bị đích dừng theo chỉ dẫn mới. Chưa có review độc lập bản cuối hoặc cho phép chuyển dịch vụ. Khi cần dừng, tắt máy chủ, giữ nguyên kho thử và mở bản sao đã kiểm bằng chế độ chỉ đọc.
