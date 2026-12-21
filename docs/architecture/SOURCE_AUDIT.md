# Đối chiếu mã sau M.4

Đối chiếu [thiết kế V3.1](../THIET_KE_HE_THONG_V3_1.md), [kế hoạch A](00_MASTER_PLAN.md), các tài liệu 01–06, [lộ trình 07](07_REFACTOR_ROADMAP.md), [kiểm thử 08](08_TEST_AND_ROLLBACK_PLAN.md), [phân công 09](09_AI_TEAM_ASSIGNMENTS.md) và biên bản từng mốc. Các mã T dưới đây chỉ ca liên quan. Bảng phân biệt chức năng có trong mã với bằng chứng đã chạy ở cuối trang.

Đường dẫn backend tính từ [report_app](../../backend/api/src/report_app/), đường dẫn React từ [frontend/src](../../frontend/src/).

| Yêu cầu | Đường đi của dữ liệu trong mã | Kết quả đối chiếu |
|---|---|---|
| GĐ0, R10 | backend/scripts/ui_test_server.py, tests/e2e/synthetic.cjs, required.cjs, .github/workflows/verify.yml | Kho mẫu và kiểm tra hợp đồng riêng. Thêm ca bắt buộc cho lệnh thử lại kết thúc sớm |
| GĐ1, R01, R02 · T07, T14 | access.py, routes/v1/reports.py, services/reports.py, cli.py, app/Session.tsx | Kiểm quyền theo SHA, chặn phiên bản cũ ghi và ghi nhận lần xem. Giữ cảnh báo chưa lưu sau khi rời màn hình duyệt |
| R03, R04 · T02–03 | persistence/owner.py, persistence/publication.py, reconciliation/exports.py, backup.py, closures.py, cutover.py | Có khóa, kiểm công bố, phục hồi và tạo đích dừng. [M.3](M3_PREFLIGHT.md) và [M.4](M4_CUTOVER.md) dùng mã tại thời điểm diễn tập |
| GĐ2, R05 · T10a–b | drafts.py, services/inspection.py, services/reports.py, exports/__init__.py, features/assessment, features/reviews | Bổ sung bằng chứng kiểm vùng trong chi tiết và lịch sử. Duyệt nhóm có đường sang duyệt đơn để xem trang. Bỏ tự gán đã kiểm khi nhập điểm 0. Nếu cần chứng cứ mà schema cũ không lưu được, yêu cầu duyệt lại |
| R06 · T08–09 | routes/v1/documents.py, jobs/__init__.py, jobs/outcomes.py, routes/v1/jobs.py, features/jobs/index.tsx | Chọn từng lô V8 lồng trong thư mục. Giữ đầu vào chưa được xử lý khi công bố thiếu mục. Chặn ghép PDF sai hash theo vị trí. Theo dõi trạng thái từng ID kể cả khi tác vụ khác còn chạy, mở đúng hồ sơ từ kết quả |
| R07 · T04–05 | drafts.py, shared/api/drafts.ts, features/reviews/index.tsx | Có biên nhận theo người, hồ sơ và mã thao tác. Bổ sung tra lại trạng thái, phiên bản lượt và mã sự kiện trên màn hình lịch sử |
| R08, R09 · T06 | features/assessment/index.tsx, Batch.tsx, shared/api/drafts.ts, app/Workspace.tsx | Dùng chung hàng đợi. Nhớ trang và vùng đang xem theo chỉ báo trong phiên, giữ nội dung chép tay, so phiên bản, giữ nháp để xem sau, hợp nhất hoặc bỏ. Chỉ cho bỏ phần cục bộ khi không còn lệnh ghi đang chạy hoặc chờ xác định kết quả |
| GĐ3, R11 · T01, T12 | app/selection.ts, app/Workspace.tsx, features/overview, reliability, segments, rubric | URL tác vụ có ID được phân biệt với URL hồ sơ. Theo dõi kết quả từng yêu cầu, giữ thông báo nhập thành công nếu đọc lại lỗi |
| R12 · T11 | features/exports/detail.ts, shared/api/index.ts, exports/integrity.py, exports/__init__.py | CSV giữ nguồn chuyên gia, bản xuất cả lượt kiểm revision. Nhập lại qua trung gian theo mã sự kiện gốc, chặn mã trùng khác quyết định |
| GĐ4, R13 · T13, T15 | backend/scripts/pack_cpu.py, cpu_demo.py, lab.py, routes/v1/documents.py, app/Workspace.tsx | Đóng gói lại bản có bộ đọc CPU. Xem [số đo phân trang trước đây](PHASE_4.md) và [hướng dẫn](V8_LAB.md) |

## Bằng chứng của lần rà mã

- Mốc main 3499975915e5bd2c7b7524f6546f927cdbee4fc9 có thay đổi chưa commit. Tệp trước sửa, danh mục SHA-256 và log nằm trong `.tmp/source-audit-c05e`.
- Backend đạt 13 ca trong test_source_actions.py, test_phase2.py và test_flow.py::test_export_history_and_reuse. Kiểm cảnh báo, nhập, biên nhận, quyền, xung đột, lô lồng, nguồn bị thiếu và thử lại. Tệp trước đây chỉ chạy tạm cho cảnh báo và thử lại đã chuyển vào bộ thử dự án.
- Chrome đạt 3 ca phase2.spec.cjs, không bỏ qua. Riêng kiểm tra CPU dùng 12 hồ sơ tổng hợp, mở trang 2 và tra lại yêu cầu. Ca chạy lại nhanh mô phỏng phản hồi jobs, lấy chi tiết hồ sơ qua API thật của kho mẫu.
- Build CPU, build phase2, Ruff 7 tệp Python và git diff --check với cr-at-eol đạt. Đã kiểm CRC, mã backend thay đổi và JavaScript trong DTI-Windows-CPU-V8.zip. SHA-256 `e4a534ecb32c6337a352a229d43e5db0c6b323c2b135cdc63f0779b5481e809e`.
- Chưa cài ZIP mới trên máy sạch độc lập, chạy GPU, chấm chất lượng OCR, chạy toàn ma trận, CI từ xa hoặc nghiệm thu độc lập. Không thay dữ liệu hay cấu hình M.4. Bằng chứng bằng hash của bản diễn tập cũ không chứng nhận bản mã mới. Trước chuyển dịch vụ cần kiểm lại bản mã được chọn cùng nguồn tại mốc dừng.
