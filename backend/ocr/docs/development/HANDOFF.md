# Bàn giao OCR V8

## 22/12/2026 · Gộp kho nghiên cứu

Nơi phát triển chính là `OCR_DTI_PLATFORM/backend/ocr`. Chạy OCR V8 từ đây với supervisor `.venv` và hai worker `.venv-v62/text`, `.venv-v62/docling`. Cần CUDA cho trích xuất mới. Chạy từ khóa và phân tích lại kết quả đã xác minh trên CPU. Xem [bản độc lập](BAN_DOC_LAP.md), [mốc nguồn](v8-source.json) và [bản đồ kiến thức](KNOWLEDGE_MAP.md).

Đối chiếu trước chuyển giữa nguồn `ac67962` và kho tích hợp `d4521b5` gồm cả thay đổi chưa commit. 331 tệp Python trong src, 4.241 tệp model, 13 tệp cấu hình và 10 PDF khớp SHA-256. Các script Kaggle, kiểm tra bản đồ và font cho bài thử bảng có điều chỉnh riêng trong bản tích hợp. Không ghi đè chúng từ kho cũ.

Bằng chứng máy cục bộ ở `C:/kk_2/_merge_20261222`. Mốc GPU một trang trong `lead/before gpu/single_audit.json`. Mốc CPU mới ở `lead/before.cpu/result.json` gồm 10 PDF, 1.172 trang, 180 điểm và 66 lượt từ khóa. So với lượt lưu trước đây, điểm và lý do giữ nguyên, danh sách dẫn chứng ST2 của một báo cáo đã khác trước khi chuyển. Xem `lead/before.cpu/historical-diff.json`. So sánh sau chuyển với mốc cùng phiên bản mã.

## Phạm vi và giới hạn

- Ghi nhận kiểm tra kỹ thuật. Chất lượng độc lập vẫn `NOT_EVALUATED`. Không thay đổi registry, kết quả đánh giá dấu hoặc danh tính trích xuất. Mốc bằng chứng `dcd70cd` còn `STALE` do bảy tệp thay đổi.
- Giữ nguyên nhãn, dữ liệu đánh giá kín, lịch sử phân tập, biên nhận, model và các mục chưa xác minh. Không suy ra vị trí hiện tại của `GT_RESULTS` từ nhật ký cũ.
- Gói Windows dùng worker CPU trong môi trường riêng. Không chuyển dịch vụ hoặc thay đổi trạng thái M.3–M.4. Các tài liệu GĐ2–GĐ4 của nền tảng nằm tại `docs/architecture` ở gốc dự án.
- Xem [bàn giao nguyên bản đến 21/12](HANDOFF_20261221.md) cho lịch sử tích hợp, các giới hạn CI, quyết định V8 và đường dẫn bằng chứng tại thời điểm ghi nhận.

## Kết quả chuyển đường dẫn ngày 22/12

- `C:/kk_2/OCR_pdf` đã được chuyển qua `C:/kk_2/OCR_history` sang `C:/kk_2/OCR_archive/repo` để lưu lịch sử Git và dữ liệu nghiên cứu riêng. Không dùng kho lưu làm môi trường chạy. 16 script trong `research/external_gt/adapters` tìm gốc OCR theo vị trí tệp. Trước khi dùng dữ liệu thực nghiệm, xác nhận nguồn được phép và chọn đích ghi mới.
- `lead/gpu_checks.ps1 after` chạy CUDA trên một trang, hai PDF hợp lệ và một PDF hỏng. Hai tệp hợp lệ hoàn tất, tệp hỏng trả `FAILED_DOCUMENT`. Cấu hình thử thiếu model trả `MODEL_MISSING`. Ca một trang cần duyệt nội dung. `lead/verify_cpu.ps1 after` cho kết quả khớp từng byte với mốc CPU nêu trên. Đã chặn truy cập đường dẫn cũ và kho lưu ở tầng Python khi thử.
- Dựng lại EXT-GT, PP-Structure và Vintern khi cần theo `C:/kk_2/_merge_20261222/PHUC_HOI.md`. Đã kiểm phiên bản và đầu ra mẫu. PP-Structure chạy CPU, Vintern dùng CUDA với mẫu trọng số. Giữ các model, hai worker GPU và bản nhập `backend/data/ocr/imports/r2b` đúng phiên bản trước khi nâng cấp. Các bản lưu dùng chung một số tệp đã đối chiếu SHA-256.
- `scripts/check_knowledge_map.py --check` còn 1 mục STALE, hết 5 lỗi bàn giao. 36 ca `tests/unit/test_check_knowledge_map.py` đạt. Kiểm lại bản đồ và đối chiếu bằng chứng khi thay mã hoặc dữ liệu.

## Kho lưu nén ngày 22/12

Đã phục hồi thử 29.323 tệp trong 81 gói, ghép lại 20 bộ đầu ra và kiểm 2.344 trang. Đã kiểm biên nhận liên kết hai pha của 10 PDF, mỗi pha 1.172 trang. Khi cần đọc lại nghiên cứu cũ, xem `C:/kk_2/OCR_archive/PHUC_HOI.md` và `Danh_muc_goi.csv`. Cần ghép lại các phần đã lưu nén trước khi dùng bộ công cụ công thức hoặc tái hiện một lượt đã đóng gói. Lịch sử Git dùng chung ở `OCR_archive/repo`. Không xóa hay di chuyển riêng kho này.
