# GĐ1.5 · Kiểm tra lại E2E ngày 21/12/2026

Tiếp nối [hai sửa lỗi P1](PHASE_1_5_P1.md). Chỉ dùng kho tổng hợp. Chưa migration, chưa chạy trên kho vận hành, chưa phát hành. Không thay đổi frontend, timeout hoặc tiêu chí kiểm thử E2E.

## Nguyên nhân và thay đổi

Trước sửa, toàn bộ E2E đạt 16/17. Khi chạy cặp riêng cả hai ca đều lỗi. Bảng kiểm định thiếu dữ liệu và có HTTP 409. Bốn kiểm thử API tái hiện 409 khi giữ một giao dịch ghi SQLite trong lúc đọc lại ảnh, xác minh, kiểm định hoặc trạng thái chấm mù. Lệnh INSERT OR IGNORE vẫn cần khóa ghi ngay khi cặp SHA và người xem đã có.

Sau kiểm tra chấm mù, hai đường đọc dùng chung record_exposures trong giao dịch hiện tại. Chỉ ghi SHA còn thiếu cho đúng người xem, truy vấn theo lô tối đa 500 SHA. Lần đầu cần ghi vẫn có thể nhận 409 khi kho bận. Kiểm thử thứ năm xác nhận sau khi nhả khóa người hợp lệ ghi đủ hai SHA và người bị cách ly vẫn bị chặn.

Reviewer độc lập gd15_final_review được dùng lại, không tạo ID mới. APPROVE cho thay đổi ba tệp dưới backend/api sau khi rà mã và kiểm thử. Lead chạy các bộ kiểm thử. Tiền tố SHA-256 của bản được rà là src/report_app/access.py d9042535a2d3, src/report_app/services/__init__.py 68225f2000cf và tests/test_client_access.py 8290034bf601.

## Bằng chứng cục bộ

Các log trong `.tmp/gd15-e2e-7d96/` ghi nhận các kết quả sau.

- baseline.log và pair0.log ghi lần chạy trước sửa. red.log có 4 lỗi và 1 đạt, green.log đạt 5/5.
- Ruff check và format đạt trên 64 tệp. full.log ghi 268/268 đạt, một cảnh báo Starlette về httpx.
- pair1.log đạt 2/2. final.log ghi npm.cmd test đạt 17/17 trong 40,1 giây, không bỏ qua.
- repeat.log đạt 4/6 khi dùng --repeat-each=3 chung một máy chủ. Lượt đầu lưu ST2 và OP2 cho AAA. Hai lượt tabs sau chờ mục Chọn ST2 tại tabs.spec.cjs dòng 50. Đây là giới hạn khi dùng lại dữ liệu đã duyệt. Ba lần khởi động riêng trên kho mới (fresh1.log đến fresh3.log) đều đạt 2/2, tổng 6/6.
- git diff --check toàn cây còn cảnh báo khoảng trắng có sẵn tại tests/e2e/dashboard.spec.cjs và tests/e2e/tabs.spec.cjs. Không sửa hai tệp đó. Khi hoàn tác, so từng tệp với bản lưu cùng đường dẫn trong thư mục log, chỉ gỡ phần thay đổi của lượt này.

## Đo token

Sổ cục bộ gd15-e2e-7d96.json đo từ 08:25:25.021 UTC. Lead áp dụng mức complex cho nhiệm vụ kiểm tra lại E2E liên tầng, trần 80 000 input chưa cache và 20 000 output. Giữ nguyên số cũ của ba sổ riêng lần lượt 252 017/43 655, 269 642/21 397 và 104 194/23 382. Không cấp thêm ID.

Mốc 15:33:55 UTC+7 trước khi ghi biên bản gồm 42 phản hồi của Lead và reviewer, tổng input 5 026 391, đã cache 4 975 177, chưa cache 51 214, output 12 217. Mức sử dụng nhiệm vụ 64,017%, tài khoản 5 giờ 66%. Khi đối soát tiếp, dùng lại mốc bắt đầu và cả hai log để tính cả phần kết thúc.

## Bàn giao bổ sung ngày 21/12/2026

Khép lại lỗi lặp nêu trên. Chỉ sửa tests/e2e/tabs.spec.cjs (98a4f4104b30). Lần đầu vẫn lưu ST2 và OP2. Lần sau kiểm cả hai bị loại khỏi duyệt nhóm. Luôn kiểm QA-MP và lý do đúng theo từng mã, cho phép có chỉ báo khác đã duyệt. Bản thử đếm tổng hai dòng đạt 6/6 nhưng toàn bộ chỉ đạt 16/17 do có dòng thứ ba. Bản cuối tabs3.log chạy tabs và blind ba lượt chung kho đạt 6/6, tabs-final3.log đạt 17/17, không bỏ qua. Reviewer cũ APPROVE cả diff và thay đổi cuối bỏ đếm tổng. Không migration.

Sổ cũ cộng dồn lúc 15 giờ 43 phút 38 giây trước bàn giao có 67 133 input chưa cache và 16 868 output, 84,34%. Giữ nguyên trần 80 000/20 000 và hai ID gồm Lead cùng reviewer.
