# DTI · Bản trình diễn CPU trên Windows

Gói này dùng 12 báo cáo mô phỏng. Mọi điểm và nguồn trong gói dùng để minh họa. Không dùng gói để mở kho vận hành. Các mã người duyệt do người dùng tự khai trên máy tin cậy.

Nếu gói có tệp V8-LAB.md, xem thêm hướng dẫn đó để cài bộ đọc lô V8 trên CPU bằng setup-reader.cmd. Hai chế độ dùng kho riêng.

## Mở ứng dụng

1. Cần Windows x64, uv có trên PATH và quyền tải các gói đã khóa từ PyPI nếu máy chưa có cache. Giải nén toàn bộ gói vào thư mục riêng có quyền ghi. Tránh mở trực tiếp từ cửa sổ ZIP.
2. Chạy setup.cmd một lần. uv chọn Python 3.11 và cài thư viện theo backend/uv.lock. Giao diện đã được build sẵn. Không cần Node, CUDA hoặc model.
3. Chạy start.cmd. Mở http://127.0.0.1:8074 nếu trình duyệt không tự mở. Chọn mã người duyệt. Dữ liệu được tạo ở %LOCALAPPDATA%\DTI_AR\Synthetic-v1. Muốn thử kho mới, dùng start.cmd "D:\DTI-demo-02" với đường dẫn mới nằm ngoài thư mục đã giải nén. Không dùng thư mục có tài liệu thật.
4. Dừng máy chủ bằng Ctrl+C trong cửa sổ chạy trước khi sao lưu hoặc đổi phiên bản. Đóng tab không dừng máy chủ.

## Theo một quyết định ERP

Chọn AAA năm 2020. Mở IN2 ở Tổng quan và theo dẫn chứng về trang PDF. So đoạn chữ gốc với đề xuất của máy. Nhập lý do riêng, bấm Lưu nháp, tải lại bằng cùng mã người duyệt. Nháp chưa ảnh hưởng điểm. Xác nhận rồi mở Lịch sử duyệt để xem quyết định và người duyệt.

Xuất CSV hoặc JSON của AAA và Excel toàn lượt. So mã báo cáo, phiên bản lượt, trọng số và dòng IN2. Trong Excel, Indicators_18 tách điểm máy và điểm duyệt. Evidence tách nguồn máy, chuyên gia và chép tay. Nếu có quyết định mới, tải lại trước khi xuất. Danh sách có 10 hồ sơ mỗi trang. Dùng Trang sau để xem KKK và LLL. Bộ lọc và thao tác xem điểm chỉ áp dụng trang hiện tại.

CPU hỗ trợ phân tích nguồn mẫu có sẵn. Nhận dạng PDF mới bị khóa trong gói trình diễn. Không có phép đo chất lượng OCR từ các PDF này.

## Sao lưu, đổi phiên bản và quay lui

Dùng cửa sổ Command Prompt tại thư mục gói. Các đường dẫn dưới đây là ví dụ. Thư mục đích phải mới và có thư mục cha sẵn. Khi dùng kho tùy chọn thay đường dẫn nguồn cho đúng.

\`\`\`bat
backup.cmd "%LOCALAPPDATA%\DTI_AR\Synthetic-v1" "D:\DTI-backup-01"
readonly.cmd "D:\DTI-backup-01"
\`\`\`

Chế độ chỉ đọc kiểm bản sao trước khi hiển thị danh sách trung tính, không cung cấp điểm, nháp, lịch sử, API ghi hoặc tải tệp. Dừng bằng Ctrl+C. Để thử phiên bản mới, giải nén riêng, chạy setup.cmd của bản mới và phục hồi vào đường dẫn mới.

\`\`\`bat
restore.cmd "D:\DTI-backup-01" "D:\DTI-restored-01"
start.cmd "D:\DTI-restored-01"
\`\`\`

Đối chiếu nháp, quyết định, lịch sử và bản xuất trước khi dùng tiếp. Nếu đổi phiên bản lỗi, dừng ghi, giữ cả hai kho, dùng readonly.cmd với bản sao đã kiểm. Nếu đã phát sinh thay đổi mới, sao lưu riêng trước khi quay lui. Không ghi đè kho mới bằng bản cũ. Không có đường tự động hạ schema hay hợp nhất hai kho. Nếu không kiểm tra được bản sao thì dừng truy cập.
