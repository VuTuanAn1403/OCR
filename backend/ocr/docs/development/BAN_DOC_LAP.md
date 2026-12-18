# Kiểm tra OCR V8 sau khi tích hợp

Thư mục `backend/ocr` là bản phân phối mã nguồn. Các lệnh kiểm tra dành cho nhà phát triển cần Git trên máy và môi trường `.venv-tests`. Không cần tạo kho Git lồng bên trong Backend. Hệ thống OCR và DTI khi chạy không dùng các tệp kiểm thử dưới đây.

- [Sổ trạng thái](../../cai%20tien%20v2/10_TRANG_THAI_V8.json), các tài liệu V8, bộ tra cứu và tài liệu QA lấy từ phiên bản `ac679628b8c2dd34e6a2d41a5399d447c5c5191d`. Mốc đã đánh giá của sổ vẫn là `dcd70cd`.
- [V8 source](v8-source.json) lưu SHA-256 của 75 tệp dẫn chứng tại mốc đã đánh giá, chuẩn hóa LF cho văn bản giống trình kiểm tra. Tệp [ZIP đối chiếu](v8-source.zip) chứa các byte gốc của bốn tệp cấu hình được Git lưu tại `ac67962` cùng ba tài liệu nguồn và 17 mục lưu trữ tại `08f7602`. Trình kiểm tra xác minh SHA-256 của ZIP trước khi đọc và chỉ đọc mục được chỉ định. Không dùng tệp đang kiểm làm mẫu.
- [Kiểm tra bản đồ](../../scripts/check_knowledge_map.py) đối chiếu tên tệp, ký hiệu, phiên bản, nội dung đã sinh, kích thước, liên kết, chứng cứ và bản xuất. Chạy `scripts/check_knowledge_map.py --check` để kiểm tra tính nhất quán. Thêm `--require-fresh` để yêu cầu mọi tệp dẫn chứng còn đúng với mốc cũ. Trạng thái `STALE` có nghĩa đã có thay đổi kể từ lần rà soát đó, không tự ghi nhận phê duyệt mới.
- [Bộ đọc bản tham chiếu](../../scripts/source_snapshot.py) áp dụng quy tắc Git trong thư mục tạm cho bản độc lập. Kiểm thử VietOCR dùng `core.autocrlf=false`, đọc dữ liệu qua `git cat-file --filters` rồi đối chiếu từng byte và kiểm tra CRLF hoặc LF. Trong bản checkout OCR có Git riêng, các kiểm tra tiếp tục dùng lịch sử của chính kho đó.

Chạy từ `backend/ocr` trên Windows.

```powershell
.\.venv-tests\Scripts\python.exe -B -X utf8 scripts/check_knowledge_map.py --check
.\.venv-tests\Scripts\python.exe -B -X utf8 scripts/run_pytest_scratch.py tests/unit tests/scientific tests/legacy_compat tests/integration/test_docling_sync_backend.py -q --capture=fd --tb=short
```

Xem kết quả thực tế tại `OCR_DTI_PLATFORM/docs/TICH_HOP_OCR_V8.md`. Các lệnh chạy trong `scratch/runs` của bản tích hợp. Giữ bản OCR dự phòng tách riêng.
