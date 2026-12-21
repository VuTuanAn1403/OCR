# Kho thử V8 · Windows

Dùng với dữ liệu kiểm thử được phép. Kho này tách khỏi kho trình diễn và kho vận hành. Không trỏ lệnh vào thư mục ứng dụng, kho cũ, thư mục đồng bộ hoặc dữ liệu đang được ghi.

## Chọn cấu hình

| Mục đích | Gói ZIP có bộ đọc | Tại gốc repo |
|---|---|---|
| Xem 12 báo cáo mô phỏng | setup.cmd rồi start.cmd | setup.cmd cpu rồi start.cmd cpu |
| Đọc lô V8 đã công bố bằng CPU | setup-reader.cmd rồi start-lab.cmd | setup.cmd lab rồi start.cmd lab |
| Nhận dạng mới bằng GPU | Không kèm model hoặc môi trường GPU | setup.cmd lab-gpu rồi start.cmd lab-gpu |

Windows x64 cần uv trên PATH và kết nối Internet để tải các gói chưa có trong cache. Lệnh setup-reader.cmd cũng cài chế độ trình diễn. Trong repo, cài giao diện cần Node và npm. Dùng gói ZIP đã build nếu chỉ cần CPU.

## Phân tích một lô

1. Chạy lệnh mở kho thử. Mặc định kho ở %LOCALAPPDATA%\DTI_AR\V8-Lab-v1 và web ở http://127.0.0.1:8075. Để chọn vị trí khác dùng start-lab.cmd "D:\V8-Lab-02" hoặc start.cmd lab "D:\V8-Lab-02" trong repo. Lần đầu dùng đường dẫn mới chưa tồn tại.
2. Dừng máy chủ bằng Ctrl+C. Đặt **bản sao** trọn lô thử đã công bố vào ocr\runs\<mã lô> trong kho mới. Bao gồm batch_input_manifest.json, batch_report.json, batch_state.sqlite, ma trận Excel và các thư mục kết quả tài liệu. Giữ nguyên biên nhận, ID và hash. Không dùng từng tệp Markdown rời. Đặt các PDF khớp trong inputs hoặc đăng ký từng PDF qua giao diện.
3. Mở lại. Chọn người duyệt, Phân tích mới, Dùng kết quả OCR và chọn lô. Kiểm tra phiên bản trọng số. Chỉ nhập mã và năm riêng khi nguồn có đúng một báo cáo. Theo dõi Tác vụ OCR & DTI.
4. Mở hồ sơ đã công bố, đối chiếu PDF và nguồn, lưu nháp, xác nhận rồi xuất. Nếu nguồn bị từ chối, đối chiếu lại bản sao với bản đã công bố. Không chỉnh biên nhận hoặc bảng tính để bỏ qua lỗi.

Bộ đọc chạy trong môi trường OCR riêng. Chế độ CPU chặn nhận dạng mới. Chế độ lab-gpu trong repo kiểm thư viện, model và CUDA trước khi bật nhận dạng. Lỗi điều kiện GPU giữ lại chức năng CPU nếu môi trường CPU hợp lệ. Không có bước nhận dạng tự động khi mở.

## Sao lưu và quay lui

Dừng ghi rồi dùng backup.cmd, readonly.cmd và restore.cmd như README.md của ZIP với đường dẫn kho V8-Lab-v1. Sau phục hồi mở bằng start-lab.cmd kèm đường dẫn đích mới. Không mở bằng start.cmd của bản trình diễn. Chỉ đọc danh sách trung tính từ snapshot đã kiểm. Giữ kho cũ khi đổi phiên bản. Không có lệnh chuyển kho vận hành hoặc hạ schema trong gói này.
