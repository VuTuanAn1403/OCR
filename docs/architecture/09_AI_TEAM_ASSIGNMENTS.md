# 09 · Phân công và theo dõi các phát hiện

[Kiến trúc A](00_MASTER_PLAN.md) · [Lộ trình](07_REFACTOR_ROADMAP.md) · [Kiểm thử](08_TEST_AND_ROLLBACK_PLAN.md) · [Review lần đầu](INDEPENDENT_REVIEW.md)

## 1. Ai chịu trách nhiệm?

Áp dụng [quy tắc dự án](../../AGENTS.md). Bảng này mô tả phân công khi được phép triển khai. Một tệp chỉ có một người ghi tại một thời điểm.

| Vai trò | Phạm vi và bàn giao |
|---|---|
| Technical Lead | Chốt phạm vi, chính sách tương thích, thứ tự, chủ tệp và bằng chứng cần có trước khi chuyển giai đoạn |
| backend_engineer | FastAPI, CLI, SQLite, bridge, DTI, `backend/scripts`, OpenAPI và schema. Bàn giao dịch vụ, bộ cài, hợp đồng và đường quay lui |
| frontend_engineer | React, bốn tab MP, API client và kiểu sinh sau khi nhận OpenAPI. Đối chiếu bản build với API cùng phiên bản |
| ocr_engineer | Kiểm quy tắc biên nhận, định danh, cảnh báo và tọa độ theo [hướng dẫn OCR](../../backend/ocr/AGENTS.md). Thay đổi bên trong OCR cần phạm vi riêng |
| test_engineer | Sở hữu tệp test, fixture tổng hợp, E2E và CI. Kiểm T01–T15 và các biến thể, đo tải và diễn tập lỗi |
| benchmark_auditor | Chỉ đọc bằng chứng được phép khi thay đổi liên quan chất lượng OCR. Không dùng nhãn AI làm GT và không mở holdout |
| independent_reviewer | Lượt riêng trên bản đã ổn định, tự đọc mã và tài liệu, kiểm phản ví dụ, tính toàn vẹn dữ liệu và rollback. Nêu phần chưa kiểm |

## 2. Từ nhận xét đến điều kiện nghiệm thu

Các mã R tham chiếu báo cáo lần đầu trên bộ tài liệu cũ. Cột cuối là ca **cần chạy**. Bảng này theo dõi thay đổi thiết kế, chưa chứng nhận đã khắc phục ở ứng dụng.

| Mã | Chủ trì | Thiết kế A cần kiểm | Giai đoạn và ca |
|---|---|---|---|
| R01 | Backend | [Quyền từng SHA](02_BACKEND_ARCHITECTURE.md) và [đổi phiên](03_FRONTEND_ARCHITECTURE.md) | 1–2 · T07 |
| R02 | Lead, Backend, Frontend | [Đã chốt bản cũ chỉ đọc, bản mới được ghi](05_API_CONTRACT.md). Backend chặn ghi, frontend hiển thị trạng thái và dừng gửi lại | GĐ2 · T14a trước mở ghi. GĐ4 · T14a–b |
| R03 | Backend | [Khóa, migration 001 và quay lui](04_DATABASE_DESIGN.md) | 1–2, 4 · T03, T14a–b |
| R04 | Backend | [Công bố hoặc cách ly](02_BACKEND_ARCHITECTURE.md), kiểm lại căn cứ trọng số | 1 · T02a–b |
| R05 | Backend cùng OCR | [Kiểm vùng khi duyệt 0 và nhập lịch sử](06_DRAFT_MANAGEMENT.md) | 2–3 · T10a–b |
| R06 | Backend | [Kết quả từng nguồn](01_SYSTEM_ARCHITECTURE.md), timeout và thử lại | 1–2 · T08–T09 |
| R07 | Backend | [Tìm lại mã và kết quả sau khi đóng tab](06_DRAFT_MANAGEMENT.md) | 2 · T04–T05 |
| R08 | Frontend | [Giữ nguồn khi chuyển đơn và nhóm](03_FRONTEND_ARCHITECTURE.md) | 2 · T06 |
| R09 | Frontend cùng Backend | [Giữ, hợp nhất hoặc bỏ nháp](06_DRAFT_MANAGEMENT.md) | 2 · T06 |
| R10 | Test Engineer | [Ba danh tính, E2E cô lập và CI](08_TEST_AND_ROLLBACK_PLAN.md). Backend sửa script và sinh schema | 0, 2 · T07 và hợp đồng |
| R11 | Frontend | [ID ngoài trang và phản hồi cũ](03_FRONTEND_ARCHITECTURE.md) | 1, 3–4 · T01, T12 |
| R12 | Backend cùng Frontend | [Cùng phạm vi và phiên bản xuất](05_API_CONTRACT.md) | 2–3 · T11 |
| R13 | Test Engineer | [Đo chi phí thực và độ trễ](08_TEST_AND_ROLLBACK_PLAN.md) | 0, 4 · T15 |

## 3. Thứ tự bàn giao

1. Lead ghi nhận HEAD và thay đổi có sẵn, xác định phạm vi đọc, ghi, phụ thuộc, lệnh và điều kiện dừng. Tách tệp test khỏi phần mã sản phẩm. Giới hạn song song theo phiên, tối đa năm subagent.
2. Test Engineer dựng đối chứng. Backend và frontend làm song song phần độc lập. Backend kiểm hợp đồng trước khi frontend sinh kiểu. Lead phối hợp phần đóng gói ở thư mục gốc.
3. Mỗi nhóm nộp diff, bằng chứng và giới hạn. Nếu thay đổi ảnh hưởng đầu ra OCR hoặc cần đánh giá chất lượng, dừng phần đó để chốt phạm vi riêng.
4. Reviewer kiểm đúng phiên bản cuối, kể cả tệp mới. Chuyển phát hiện cho chủ tệp, rà lại sau sửa. Lead quyết định chuyển giai đoạn dựa trên bằng chứng.

## 4. Kết quả rà lại bản A

Hai reviewer độc lập đã đọc đủ 10 tài liệu, đối chiếu mã và kiểm lại các điểm mình nêu sau khi chỉnh tài liệu. Hai lượt cùng phát hiện sự khác nhau trong cách xác định mã yêu cầu, nên tổng cộng có năm vấn đề riêng biệt.

| Nội dung đã thống nhất ở mức thiết kế | Nơi kiểm chứng sau này |
|---|---|
| Người nộp phiếu mù chỉ nhận biên nhận trung tính | T07 |
| Mỗi mã thao tác thuộc một người và hồ sơ, đổi loại với cùng mã trả 409 | T05 |
| Lưu dưới người cũ trước khi đổi phiên, cho phép xử lý lỗi trước khi rời | T07 |
| Backend xuất cả lượt, CSV và JSON chi tiết do giao diện tạo | T11 |
| Một PDF hoàn tất chưa đủ để chấm DTI nếu lô OCR mới chưa được công bố | T08 |

Kết quả này chỉ xác nhận các đoạn liên quan đã nhất quán trong tài liệu. Sau lượt rà soát, người dùng đã chốt R02. Cần kiểm chứng chính sách này bằng T14a và T14b. Sau [GĐ0 và review độc lập](PHASE_0_BASELINE.md), nhóm đã thực hiện [GĐ1.1 trên kho giả](PHASE_1_1_RECONCILIATION.md). Chưa phê duyệt ghi vào kho vận hành hoặc phát hành.
