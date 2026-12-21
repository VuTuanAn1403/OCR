# GĐ3 · Chuyển dịch vụ và giao diện

Ngày 21/12/2026, main tại 3499975915e5bd2c7b7524f6546f927cdbee4fc9. Người dùng chốt [mốc triển khai GĐ2](PHASE_2.md). Tiếp tục trên kho tổng hợp. Giữ điểm dừng M.3, không chuyển kho M.4 và không phát hành.

## Phạm vi đã triển khai

- **3A**. App giữ vòng đời và các phương thức tương thích cho HTTP và CLI. Tách services/documents.py, jobs.py, reports.py và weight_lookup.py. Tách các nhóm routes/v1. Quản lý tiến trình ngoài chuyển sang adapters/process.py. Bridge CPU giữ hạn chờ và hủy. Phân tích lại hồ sơ trong GĐ2 lưu cả chủ job và hash hoàn tất.
- **3B**. Tách phiên, không gian làm việc, mẫu giao diện và dữ liệu kiểm tra chung. Bốn màn hình nằm trong features/overview, reliability, segments và rubric. Phần mp giữ đường import cũ. Giữ chung hàng đợi nháp. Phân biệt xác nhận thành công với lỗi đọc lại.
- **T10b**. services/inspection.py giữ văn bản gốc, ô, trang và tọa độ. Cảnh báo khi thiếu chữ hoặc khung, ô chồng nhau có diện tích, đơn vị ST2 thiếu, suy đoán hoặc mâu thuẫn. Không sửa điểm, giá trị hoặc đơn vị.
- **T11**. Reports.detail chụp run_revision cùng lịch sử và nguồn quyết định. CSV và JSON đọc lại đúng hồ sơ trước khi tải. Excel kiểm quyền cả lượt và phiên bản trong giao dịch. Web cũ tương thích gửi If-Match khi đã nâng giao diện, dti-2 dùng revision. Giữ hành vi cho client dti-1.5 chưa gửi điều kiện. Tiêu đề Excel ghi lượt và revision. Không lấy nháp làm nguồn.

## Kiểm tra tập trung tại máy

Thư mục .tmp/gd3-c05e lưu mã trước chuyển, before.json, after.json và bằng chứng cục bộ. Không đưa tệp thử vào dữ liệu vận hành.

| Kiểm tra | Kết quả |
|---|---|
| Ruff và đối chiếu OpenAPI trực tiếp bằng contracts.py | Đạt, cả hai hợp đồng khớp |
| pytest chọn các ca test_flow về xuất, CLI và phân đoạn, test_phase2, job retry và nguồn bảng ST2 | 14 đạt trong target.log |
| Kiểm kỹ thuật bổ sung bằng test_sources.py và compare.mjs | 2 đạt trong sources.log. Dữ liệu compare.json và compare.csv có nguồn máy trang 1, nguồn chuyên gia và chép tay trang 2. Đã chặn revision cũ sau khi duyệt |
| Build mặc định và phase2 | Đạt với dependency đã có |
| Chrome dashboard, tabs và weights | 3 đạt trong ui.log, gồm 390 và 1440 px. Chạy lại dashboard sau bổ sung If-Match đạt trong export-ui.log |
| Chrome phase2.spec.cjs | 2 đạt trong phase2-ui.log. Reporter kiểm danh sách bắt buộc riêng cho chế độ GĐ2 |
| Git diff --check với cr-at-eol và staged | Đạt |

Giới hạn còn lại gồm review độc lập, CI từ xa, ma trận đầy đủ hai tab và khôi phục GĐ2, mô phỏng dashboard trả ngược và mất GET sau commit trên từng màn hình, kiểm focus và chuyển lại giao diện cũ trên mọi độ rộng. Các ca cục bộ của Lead không thay thế nghiệm thu độc lập. Chưa chạy toàn bộ hồi quy, không chạy GPU mới. Chưa đánh giá chất lượng OCR.

Khi cần quay lui, dừng fixture, bảo toàn kho thử và đối chiếu từng nhóm với .tmp/gd3-c05e/before cùng danh sách SHA-256. Giữ cặp client và API tương thích. Không reset cây làm việc, không dùng bản trước GĐ2 để mở kho có nháp.

## Chốt triển khai

Ngày 21/12/2026 theo yêu cầu người dùng, chốt mốc mã để triển khai GĐ4. Giữ nguyên phạm vi bằng chứng và giới hạn nghiệm thu ở trên. Bản đối chiếu cục bộ nằm trong .tmp/gd4-c05e/before.
