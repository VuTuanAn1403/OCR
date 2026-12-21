# 03 · Frontend React theo chức năng

[Kiến trúc A](00_MASTER_PLAN.md) · [Backend](02_BACKEND_ARCHITECTURE.md) · [Hợp đồng API](05_API_CONTRACT.md) · [Lưu nháp](06_DRAFT_MANAGEMENT.md)

## 1. Giữ trải nghiệm MP, thay dần phần bên trong

```mermaid
flowchart TB
    App["App · phiên và điều hướng"] --> MP["Bố cục MP và bốn tab"]
    MP --> Docs["documents · chọn hồ sơ"]
    MP --> Review["reviews · duyệt đơn và nhóm"]
    MP --> Jobs["jobs · tiến độ và kết quả"]
    MP --> Results["reports và weights"]
    Review --> Viewer["Trình xem PDF dùng chung"]
    Review --> Draft["Phiên sửa và hàng đợi lưu"]
    Draft --> Client["shared/api · HTTP và kiểu sinh"]
    Docs --> Client
    Jobs --> Client
    Results --> Client
    Client --> Server["FastAPI"]
```

Giữ phong cách MP Transformation và bốn tab Tổng quan, Kiểm định độ tin cậy, Phân đoạn và Thang điểm. Mỗi tab ghép các chức năng cần dùng. Tên tab không quyết định nơi lưu dữ liệu.

```text
frontend/src/
├── app/                     Phiên, URL và bố cục MP
├── features/
│   ├── dashboard/           Ghép số liệu tổng quan
│   ├── documents/           Chọn hồ sơ, trang và tìm nguồn
│   ├── jobs/                Gửi, theo dõi, hủy và thử lại
│   ├── reviews/             Đơn, nhóm, chấm mù, lịch sử và nháp
│   ├── reports/             Kiểm định, so sánh và tải tệp
│   └── weights/             Phiếu và trọng số
├── shared/
│   ├── api/                 HTTP, kiểu sinh và lỗi
│   ├── components/          Nút, bảng, hộp thoại, trạng thái
│   ├── page-viewer/         PDF, phóng to và chọn vùng
│   └── styles/              Kiểu hiển thị chung
└── main.tsx
```

Đặt biểu mẫu, hàm gọi API và xử lý trạng thái cạnh nhau trong chức năng. Ví dụ `reviews` sở hữu phiên sửa, nút Lưu nháp và xử lý xung đột. Chỉ đưa thành phần dùng ở nhiều chức năng vào `shared`. Kiểu dữ liệu truyền qua mạng tách khỏi thuộc tính component.

## 2. Ai được thay đổi trạng thái?

| Nơi quản lý | Điều cần giữ khi đổi màn hình |
|---|---|
| [App và URL](../../frontend/src/app/App.tsx#L38) | Xác định người xem trước khi lấy gợi ý. Trước khi đổi người, lưu dưới danh tính cũ. Nếu lỗi, cho quay lại hoặc xác nhận bỏ thay đổi chưa lưu. Khi đổi, hủy lịch gửi, xóa dữ liệu cũ và bỏ phản hồi muộn |
| `documents` | Tra ID trên URL trực tiếp theo quyền, kể cả khi nó ở trang 2. Nếu sai hoặc bị chặn, không chọn hồ sơ khác |
| `reviews` | Một phiên sửa cho mỗi người, hồ sơ và chỉ báo. Duyệt đơn và nhóm dùng cùng dữ liệu, giữ vùng chọn khi đổi component |
| Trình xem PDF | Giữ trang, mức thu phóng và focus. Chuyển trang và vùng đã dùng làm bằng chứng vào nháp. Escape đóng hộp thoại trên cùng |
| `jobs` | Đọc trạng thái ngay sau submit. Chờ lần đọc trước kết thúc rồi mới hỏi tiếp. Khi job kết thúc, làm mới cả danh sách và dashboard |

**Tình huống R11.** Người dùng chọn A, chuyển sang B, rồi quay về A. Mỗi lần chuyển tăng số thứ tự yêu cầu. Chỉ nhận phản hồi khớp phiên, lượt, ID và lần yêu cầu mới nhất. Áp dụng cho tìm kiếm, phân trang, dashboard và tự chuyển sau khi lưu. Nếu POST thành công nhưng GET tiếp theo lỗi, hiển thị “Đã xác nhận, chưa tải được dữ liệu mới” và cho tải lại.

## 3. Chuyển từng phần để luôn có màn hình dùng được

1. Tách phiên và chọn hồ sơ khỏi [App.tsx](../../frontend/src/app/App.tsx#L38). Bổ sung trạng thái đang tải, trống, lỗi, bị chặn và thử lại. [API client](../../frontend/src/shared/api/index.ts#L29) giữ mã HTTP và phân biệt tệp với JSON.
2. Đưa [biểu mẫu đơn](../../frontend/src/features/assessment/index.tsx#L114) và [duyệt nhóm](../../frontend/src/mp/batch.tsx#L50) vào `reviews`. Với nháp nhiều nguồn hoặc chép tay mà bảng nhóm chưa hỗ trợ, giữ nguyên và chuyển sang duyệt đơn. Xem [R07–R09](06_DRAFT_MANAGEMENT.md).
3. Thay dần các vị trí chèn HTML trong [template MP](../../frontend/src/mp/template.tsx#L4) bằng component có đầu vào rõ. Kiểm từng tab trên màn hình hẹp và rộng, bàn phím, focus và trạng thái chưa lưu trước khi bỏ selector cũ.
4. Cho [CSV, JSON và Excel](../../frontend/src/app/App.tsx#L147) hiển thị phạm vi và phiên bản xuất. CSV và JSON từ màn hình chi tiết thuộc một hồ sơ. Excel thuộc cả lượt. Tách điểm máy khỏi quyết định, lý do, trang, vùng và nguồn chuyên gia. Giữ nhiều nguồn và chép tay, loại nháp. Nếu dữ liệu vừa đổi, yêu cầu tải lại hoặc dùng đúng bản đã chụp.

**Nâng cấp và hoàn tác · [R02](05_API_CONTRACT.md).** Phiên bản cũ chỉ đọc. Giao diện có hỗ trợ chế độ này hiển thị “Chỉ đọc · Mở bản mới để chỉnh sửa”, tắt thao tác ghi, hẹn giờ tự lưu và gửi lại. Nếu tab cũ vẫn gửi lệnh, backend từ chối. Giữ phần chưa lưu trên màn hình nếu có thể và cảnh báo trước khi tải lại. Khôi phục một component MP cũ trong bản phát hành mới vẫn dùng hợp đồng mới. Quay về nguyên ứng dụng cũ thì chỉ đọc.
