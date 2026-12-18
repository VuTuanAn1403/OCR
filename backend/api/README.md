# API cục bộ OCR và DTI_AR

Ứng dụng và CLI cùng gọi [lớp dịch vụ](src/report_app/services/__init__.py). FastAPI dùng [cấu hình Backend](../README.md), Python 3.11 của `backend/.venv` và khóa chung [uv.lock](../uv.lock). Chạy một máy chủ cho mỗi thư mục dữ liệu. Xem [giao diện API trực tiếp](http://127.0.0.1:8000/docs) và [đặc tả tĩnh](../../contracts/openapi/v1.json).

## Các đường dẫn tương đối với `/api/v1`

| Nghiệp vụ | Đường dẫn chính |
|---|---|
| Liệt kê theo lượt | `GET /dashboard`, `GET /documents`, `GET /sources` |
| Đưa tài liệu vào hệ thống | `POST /documents/upload`, `POST /documents/register`, `POST /documents/import-ocr` |
| Hàng đợi | `POST /jobs` cho `analyze`, `ocr` hoặc `pipeline`. Theo dõi bằng `GET /jobs/{id}`. Dùng `POST /jobs/{id}/cancel` hoặc `/retry` theo trạng thái. |
| Chấm và đối chiếu | `GET /assessments/{id}?reviewer=CG01`, `GET /assessments/{id}/search?q=ERP`, `POST /assessments/{id}/reanalyze` |
| Chứng cứ | `GET /documents/{id}/pdf`, `GET /documents/{id}/keywords`, `GET /documents/{id}/pages/{page}/image` hoặc `/text` và `GET /evidence/{id}/crop` |
| Quyết định | `POST /assessments/{id}/reviews`, `POST /assessments/{id}/import` |
| Trọng số | `GET /weights/template`, `POST /weights/ahp-ballots`, `POST /weights/preview`, `POST /weights/freeze`, `GET /comparisons` |
| Chấm độc lập | `POST /blind-packages/export`, `GET /blind-packages/{id}`, `POST /blind-packages/import` và `POST /blind-adjudications` |
| Xuất | `POST /exports` theo mã lượt, sau đó `GET /exports/{id}?name=dti_report.xlsx` hoặc chọn tên tệp trong manifest. |

### Các thao tác mới trên MP

| Đường dẫn | Hành vi |
|---|---|
| `POST /documents/preview-text` | Xem thử văn bản và 18 chỉ báo, không ghi vào dữ liệu vận hành. |
| `GET /assessments/{id}/segments` | Duyệt, tìm không dấu và lọc `q, group, entity, code, page, offset, limit`. Dữ liệu trả về có các phần nguyên văn để tô thực thể an toàn. |
| `GET /assessments/{id}/verification` | So chữ gốc, thử lại luật, lấy cờ và sai khác ký tự. |
| `GET /assessments/{id}/run-verification` | So trích dẫn với lớp chữ PDF cả lượt theo yêu cầu. Mẫu số chỉ gồm các trích dẫn có thể đối chiếu. |
| `GET /assessments/{id}/validation` | Bảng 3.5, kết quả từng báo cáo và chỉ số liên quan trên tập phân xử độc lập cùng lượt. |
| `POST /assessments/{id}/reviews/batch` | Gửi `reviews` gồm 1–18 quyết định khác mã, cùng người duyệt. Hoàn tác toàn bộ nếu bất kỳ dòng nào lỗi. |

Bốn lệnh GET trên cần `reviewer` và dùng chung kiểm tra phân công chấm độc lập. Khi nhập phiếu trên web, `report_id` được đối chiếu với gói chấm. Lệnh xem trước trọng số trả `preview_id` để giao diện gửi kèm lúc chốt và phát hiện thay đổi ở điểm hoặc phiếu khảo sát.

## Duyệt và bảo toàn lịch sử

- Đọc chi tiết có ghi nhận người đã xem gợi ý để tách họ khỏi chấm độc lập. Dùng mã cá nhân nhất quán. Đây là ứng dụng cho máy tin cậy, chưa xác thực danh tính bằng tài khoản.
- Gửi đủ [trường của quyết định](../../contracts/schemas/review.schema.json). `row_version` khởi đầu bằng 0 cho từng chỉ báo. HTTP 409 yêu cầu đọc lại và đối chiếu thay đổi trước khi lưu.
- Điểm dương cần nguồn thuộc báo cáo hoặc bản chép có PDF hợp lệ. Trang bắt đầu từ 1. Vùng chép tay tùy chọn theo `[x1,y1,x2,y2]` từ 0 đến 1 theo ảnh, gốc trên trái. Đổi trang phải chọn vùng mới. Điểm 0 có cảnh báo độ phủ cần xác nhận kiểm tra. `null` lưu lý do thiếu dữ liệu.
- Bản xuất được định danh bằng lượt và phiên bản dữ liệu. Sau khi sửa, bản cũ vẫn đọc được. Chỉ nhập lại quyết định khi nguồn và điều kiện sử dụng khớp. Dữ liệu chấm độc lập đi qua luồng riêng.
- Giới hạn kết nối ở localhost. Ghi từ trình duyệt kiểm tra nguồn, công cụ nội bộ không có Origin gửi tiêu đề `X-DTI-Client: local`. Chỉ đăng ký thư mục nguồn đáng tin cậy.

## Khi đổi hợp đồng

Tại `backend/`, chạy `.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli openapi`. Sau đó chạy `npm.cmd run contract` và `npm.cmd run build` ở `frontend/`. Bộ kiểm thử đối chiếu đặc tả với API thật và kiểm tra các ví dụ [metadata](../../contracts/examples/metadata.json), [quyết định](../../contracts/examples/review.json).
