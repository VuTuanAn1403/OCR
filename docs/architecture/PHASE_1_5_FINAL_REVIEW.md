# GĐ1.5 · Review độc lập cuối ngày 21/12/2026

**REQUEST_CHANGES · Chưa nghiệm thu, chưa chuyển sang migration.** Reviewer độc lập xác định một lỗi P1. Lead tái hiện trên cả chuỗi sao lưu, xác minh và phục hồi. Chỉ cập nhật biên bản và trạng thái, không sửa mã.

## P1 · ZIP chấm mù hỏng vẫn được phục hồi khi thiếu liên kết hồ sơ

[Schema 001](../../backend/api/migrations/001_init.sql#L11) cho phép `blind.report` nhận `NULL`. [Truy vấn mới](../../backend/api/src/report_app/backup.py#L192) dùng nối trong nên bỏ qua phân công đó trước bước kiểm ZIP. Bản cũ kiểm sự tồn tại của ZIP cho mọi `blind.id`. [Kiểm kê](../../backend/api/src/report_app/backup.py#L244) được dùng chung cho cả ba thao tác. Hash manifest có thể khớp từng byte của chính gói hỏng.

**VERIFIED.** Reviewer kiểm trên SQLite trong bộ nhớ, bật khóa ngoại. Một phân công chuyển sang liên kết rỗng vẫn qua integrity_check và foreign_key_check. Truy vấn cũ có một dòng, truy vấn mới không có dòng nào.

Lead kiểm lại bằng [fixture tổng hợp](../../backend/api/tests/test_phase0.py) trong thư mục tạm riêng.

1. Tạo một lượt phân tích và một phân công bằng `blind.package`, sau đó đóng ứng dụng thử.
2. Trên DB thử với khóa ngoại bật, đặt duy nhất dòng phân công đó về `report=NULL`. Ghi chuỗi thử không phải ZIP vào đúng tệp của phân công. Không can thiệp manifest.
3. `foreign_key_check` rỗng. `backup`, `verify` và `restore` đều trả `ok`. Kiểm byte xác nhận gói hỏng xuất hiện trong kho mới.

**Điều kiện rà lại.** Duyệt đủ mọi phân công, chẳng hạn dùng `LEFT JOIN`, từ chối thiếu hồ sơ, SHA hoặc payload trước khi dựng biểu mẫu. Chặn cả trường hợp ZIP còn nguyên nhưng liên kết bị mất. Bổ sung hồi quy cho ZIP nguyên, thiếu, hỏng, kể cả khi manifest được tính lại. Kiểm không công bố đích, không đổi nguồn và vẫn phục hồi được kho hợp lệ. Không tự xóa phân công hay suy đoán hồ sơ thay thế.

## Quan sát bổ sung của Lead

Trong phép thử riêng có liên kết hợp lệ, [blind.package](../../backend/api/src/report_app/blind/__init__.py#L72) trả lại cùng đường dẫn và cùng nội dung ZIP hỏng khi gọi lại cho cùng người chấm. Sao lưu đúng là chặn với `BLIND_PACKAGE` và không công bố đích trong ca này. Cần rà việc kiểm gói có sẵn trước khi cấp lại. Đã xác minh ở hàm dịch vụ, chưa thử tải qua HTTP. Đây là ghi nhận bổ sung, tách khỏi kết luận P1 của reviewer.

## Phạm vi đã rà

Không phát hiện lỗi chặn mới tại [lọc trọng số và kiểm SHA khi xuất](../../backend/api/src/report_app/access.py#L31), [launcher](../../backend/scripts/launch.py#L17) và [kiểm tra thư mục tổ tiên](../../backend/api/src/report_app/backup.py#L52). Giữ các giới hạn của [biên bản sửa](PHASE_1_5_REVIEW.md), gồm nhận dạng phiên bản, nhận dạng kho, tính đúng của ảnh so với PDF và tương thích biểu mẫu. Kết luận chỉ áp dụng cho bản dưới đây, không xác nhận OCR hay kho thật.

- Main `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Cả Lead và reviewer đối chiếu 11/11 cặp SHA-256 trước và sau theo `.tmp/gd15-review-7d96/review-hashes.json`, dấu tổng bắt đầu `83248fa7e53c0464`. Git còn 42 tệp tracked đã đổi từ trước, staged rỗng. Kiểm diff toàn repo còn lỗi khoảng trắng cũ tại dashboard.spec.cjs và tabs.spec.cjs.
- Reviewer chạy lại hai tệp test_backup.py và test_client_access.py đạt 41/41. Lead chạy từ backend với môi trường dự án, `.venv/Scripts/python.exe -B -X utf8 -m pytest -p no:cacheprovider -q -rs --tb=short` đạt 254/254, exit 0, cảnh báo Starlette. Log tại `.tmp/gd15-final-review-7d96-pytest.log`. Ruff check và format --check trên api dti bridge scripts tests đạt. Các ca hiện có không bao phủ phản ví dụ P1.
- Đối chiếu backend-final.xml và e2e-v3.log từ lần sửa, E2E cũ 17/17. Không chạy lại E2E, CI từ xa, OCR, GPU hay migration. Không sửa mã, không ghi kho vận hành.

## Ngân sách

Giữ nguyên sổ cũ 252 017 input chưa cache, 43 655 output và 5 ID. Sổ sửa sau review qua thời điểm trước phê duyệt mới ghi 269 642 chưa cache và 21 397 output, gồm 189 400 chưa cache ở phản hồi đầu khi mở lại phiên. Không xóa khoản vượt trần.

Ngoại lệ do người dùng duyệt lúc 15:12:01 UTC+7 cấp ngân sách riêng critical 120 000/35 000 và đúng một reviewer chỉ đọc. CLI ALLOW trước khi giao, fork_turns=none, 1/1 ID mới. Sổ riêng `.tmp/gd15-final-review-7d96.json`. Mốc 15:15:23 trước ghi biên bản gồm 71 989 chưa cache và 8 637 output toàn đội. Trong đó reviewer dùng 15 phản hồi, tổng input 680 632, chưa cache 61 201 và output 4 164. Mẫu lạnh thực tế đầu tiên của reviewer có 17 149 input, cache 0. Không so trực tiếp với lượt review tài liệu AI.9.

Khi có phê duyệt sửa, giữ nguyên bằng chứng này, kiểm hồi quy và giao lại cùng reviewer trên bản mới nếu còn khả dụng. Không mở thêm ID theo ngoại lệ hiện tại.
