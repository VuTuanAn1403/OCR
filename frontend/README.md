# Giao diện MP Transformation

Bố cục MP Transformation của AI_Bao_Cao_Chuyen_Doi được lưu tại [src/mp/original](src/mp/original). Build, chạy và kiểm thử dùng hai tệp trong dự án này. `sync:mp` chỉ dùng khi muốn nhập lại thiết kế từ nguồn riêng. Khi chủ động đổi bản gốc, đối chiếu hai SHA-256 trong kiểm thử `test_original_mp_assets`.

[template.tsx](src/mp/template.tsx) đọc HTML dưới dạng văn bản, chỉ đưa các thành phần trình bày được cho phép vào React. [App.tsx](src/app/App.tsx) nối thanh chọn báo cáo, chọn lượt, bốn tab, người duyệt và lệnh tải tệp với [API V3.1](../contracts/openapi/v1.json). [inspector.tsx](src/mp/inspector.tsx) hiển thị các chỉ số và bảng. Không chạy `app.js`, nạp dữ liệu hoặc nhúng máy chủ của bản trình diễn.

| Vị trí trên giao diện | Dữ liệu hoặc hành động |
|---|---|
| Doanh nghiệp & Báo cáo Thường niên | Chọn báo cáo thuộc lượt hiện hành. Trình duyệt ghi nhớ mã báo cáo gần nhất và tên người duyệt trên máy. |
| Lượt phân tích DTI | Chọn phiên chạy thay cho bộ chọn mô hình mẫu. Chấm bằng quy tắc CPU. |
| Tổng quan | Đọc 18 điểm đề xuất, 6 trụ và thông tin kiểm chứng. Bấm vào trang ở từng dòng để mở hồ sơ duyệt. |
| Phân tích & Kiểm định Độ tin cậy | Chấm độc lập, nhập gói, xử lý bất đồng và so sánh báo cáo với cùng bộ trọng số. |
| Kiểm tra phân đoạn & Từ khóa OCR | Đọc nguồn, lượt khớp và ngữ cảnh. |
| Khung 18 Chỉ báo DTI & Trọng số | Xem thang 0–3, chọn tập tham chiếu đã duyệt, xem thử và chốt phiên bản. |
| Xuất dữ liệu | PDF gốc, CSV và JSON cho báo cáo đang chọn. Excel và các tệp trong **Bản xuất và lịch sử** áp dụng cho cả lượt. |

Xem [bản đối chiếu 4 tab](../docs/KIEM_TRA_4_TAB_MP.md) và mã xử lý [duyệt nhóm](src/mp/batch.tsx), [kiểm tra nguồn](src/mp/diagnostics.tsx), [bảng 3.5](src/mp/validation.tsx), [lọc phân đoạn](src/mp/segments.tsx) và [xem thử văn bản](src/features/jobs/preview.tsx).

## Dựng và kiểm tra

Dùng Node 22, npm và [package-lock.json](package-lock.json). Chạy trong `frontend/`. Khi sao chép dự án sang máy khác, giữ cả `src/mp/original/`. Chỉ chạy bước đồng bộ khi muốn lấy thay đổi từ giao diện gốc.

```powershell
npm.cmd ci
npm.cmd run contract
npm.cmd run build
npm.cmd run test:unit
```

Khi cập nhật giao diện MP gốc, chọn một trong hai lệnh đồng bộ rồi dựng lại. Lệnh thứ nhất dùng cấu trúc thư mục hiện tại. Lệnh thứ hai nhận tham số đường dẫn đến thư mục chứa HTML và CSS.

```powershell
npm.cmd run sync:mp
npm.cmd run sync:mp -- "C:\kk_2\update\AI_Bao_Cao_Chuyen_Doi_Gui_GVHD\AI_Bao_Cao_Chuyen_Doi\frontend"
```

Giao diện sản phẩm tại [cổng 8000](http://127.0.0.1:8000) do FastAPI phục vụ từ `dist/`. Khi phát triển, chạy Backend trước, sau đó `npm.cmd run dev` để dùng cổng 5173 với proxy `/api` sang 8000. [Biến mẫu](.env.example) có thể ghi đè trong `.env.local`. Tránh đặt bí mật trong biến `VITE_*` vì chúng được đóng gói vào mã trình duyệt.

## Thử nghiệm trên Chrome

Tại `backend/`, chuẩn bị môi trường kiểm thử bằng `uv sync --locked --all-packages`. Sau khi dựng giao diện, chạy `npm.cmd test` tại `frontend/` với Chrome và cổng 8071 trống. Trên Linux, cài Chromium cho Playwright. Biến `GD0_WEB_DIST` có thể trỏ tới thư mục build riêng bằng đường dẫn tuyệt đối.

[Máy chủ thử](../backend/scripts/ui_test_server.py) tạo kho tạm gồm SQLite, PDF tổng hợp và nguồn OCR mô phỏng. Mỗi lần chạy có kho riêng. Không cần DB vận hành, PDF gốc hay GPU. [Kịch bản dashboard](../tests/e2e/dashboard.spec.cjs) và [các tab](../tests/e2e/tabs.spec.cjs) kiểm tra bốn tab MP, 18 chỉ báo, duyệt đơn và nhóm, chấm mù, ảnh nguồn, tải tệp, trọng số và khung 390 px. Ảnh chụp nằm trong `.tmp/playwright/<mã lượt>/`.

Từ [GĐ1.2](../docs/architecture/PHASE_1_2_F2.md), liên kết duyệt và lịch sử cần ID hợp lệ. Khi màn hình báo **Không thể mở hồ sơ**, kiểm tra liên kết, mở **Danh sách** để tự chọn hoặc bấm **Về tổng quan**. Trình duyệt chỉ ghi nhớ hồ sơ sau khi phản hồi khớp với lựa chọn. Mã cũ không còn trong danh sách cũng cần người dùng chọn lại.

[Ca F2](../tests/e2e/dashboard.spec.cjs) kiểm tra cả URL, yêu cầu mạng và lượt xem trong SQLite giả. [Các ca điều hướng](../tests/e2e/navigation.spec.cjs) kiểm tra phản hồi muộn, sai hồ sơ và đổi người duyệt. [Reporter](../tests/e2e/required.cjs) từ chối ca bị bỏ qua hoặc được đánh dấu lỗi dự kiến.
