# GĐ1.5 · Bàn giao sau sửa P1 ngày 21/12/2026

**APPROVE của cùng reviewer trong phạm vi hai P1. Chưa nghiệm thu toàn GĐ1.5.** Hai ca E2E chưa đạt ở lượt đầu và chưa chạy lại trên bản cuối khi sổ chuyển HANDOFF. Giữ nguyên [kết luận trước sửa](PHASE_1_5_FINAL_REVIEW.md) làm bằng chứng lịch sử.

## Bản sửa

- [Kiểm kê](../../backend/api/src/report_app/backup.py#L135) duyệt mọi phân công bằng LEFT JOIN. Thiếu liên kết, SHA hoặc payload thì dừng với BLIND_ASSIGNMENT. Không tự tạo lại liên kết. Kiểm đủ ba đường backup, verify và restore kể cả khi manifest đã được cập nhật.
- [Cấp lại](../../backend/api/src/report_app/blind/__init__.py#L51) kiểm đường dẫn, dựng lại biểu mẫu từ hồ sơ và dùng [bộ kiểm tra ZIP chung](../../backend/api/src/report_app/blind/archive.py). Gói thiếu, sai, tráo hoặc hỏng bị từ chối. Không ghi đè gói cũ. Ca HTTP kiểm gói hợp lệ trả 200 và gói hỏng trả 400.
- Reviewer phát hiện thêm lỗi tạo lần đầu. Bản cuối render vào thư mục tạm trước giao dịch ghi. Sau đó kiểm lại SHA, điều kiện chấm và số phân công, công bố ZIP trước khi commit. Lỗi render tạm thời không lưu phân công, có thể thử lại. Nếu tiến trình dừng sau đổi tên và trước commit có thể còn ZIP chưa đăng ký. Không khẳng định giao dịch nguyên tử giữa hệ tệp và DB. Giữ giới hạn kiểm nội dung ảnh và tương thích biểu mẫu đã nêu trước đó.

## Bằng chứng cục bộ

Trên main 3499975915e5bd2c7b7524f6546f927cdbee4fc9. Tệp trước và log trong .tmp/gd15-p1-7d96/. Dấu tổng b65d149f694bd09e. SHA-256 đầu của backup.py là b5ddea64dd, blind/__init__.py bcacade29b, blind/archive.py mới dd325a7ab6 và api/tests/test_backup.py f5caa031a0. Giữ các thay đổi không liên quan.

- Tám ca mới thất bại trước sửa, sau đó bộ trọng tâm đạt 49/49. Reviewer tự chạy tám ca, phát hiện vấn đề render. Ca thứ chín thất bại trước sửa bổ sung. Reviewer cùng ID đã rà delta mã và test cuối, không chạy lại toàn bộ.
- Lead chạy trong backend bằng .venv/Scripts/python.exe -B -X utf8 -m pytest -p no:cacheprovider -q -rs --tb=short. Bản đầu 262 đạt, bản cuối **263 đạt**, exit 0, một cảnh báo Starlette về httpx. Ruff check và format --check với --no-cache trên api dti bridge scripts tests đạt. Log full2.log.
- Frontend npm.cmd test trên máy chủ tổng hợp ở bản đầu đạt **15/17**, không bỏ qua. Ca tabs nhận 409 khi tải ảnh trang 3. Ca blind không thấy dòng 0/18 sau mở lại. Xem e2e.log. Chưa xác định nguyên nhân hoặc kết quả bản cuối. Không dùng kết quả cũ 17/17 thay thế. Cần chạy riêng E2E trên bản cuối khi ngân sách cho phép, kiểm từng lỗi còn lại trước khi nghiệm thu.

## Chi phí và giới hạn

Dùng lại sổ gd15-final-review-7d96 từ 08:12:01.367 UTC, trần critical 120 000/35 000, không mở ID mới. Mốc 15:24:17 UTC+7 trước ghi tài liệu có 72 phản hồi, 102 393 input chưa cache, 20 823 output, 85,328% mức nhiệm vụ. So mốc 34 phản hồi của báo cáo trước (73 031/10 546) tăng 29 362/10 277 kể cả phần trả lời trước. Các sổ cũ được giữ riêng. Không migration, không dùng kho thật, không chạy OCR hay phát hành. Khi hoàn tác so từng tệp với bản lưu, gỡ riêng thay đổi lần này kể cả tệp mới, không reset cây làm việc.
