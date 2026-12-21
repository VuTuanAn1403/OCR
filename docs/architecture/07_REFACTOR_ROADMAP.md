# 07 · Kế hoạch refactor theo năm giai đoạn

[Kiến trúc A](00_MASTER_PLAN.md) · [Ma trận kiểm thử](08_TEST_AND_ROLLBACK_PLAN.md) · [Phân công](09_AI_TEAM_ASSIGNMENTS.md)

**Sau [GĐ0](PHASE_0_BASELINE.md) và [GĐ1.1](PHASE_1_1_RECONCILIATION.md), bản sửa [F2](PHASE_1_2_F2.md) và [F1](PHASE_1_3_PUBLICATION.md) đã qua kiểm thử trên kho giả.** Mỗi giai đoạn có kết quả quan sát được, tiêu chí dừng và đường quay lui. Chỉ di chuyển chức năng đã có kiểm thử đối chứng. Chưa ước lượng thời gian khi chưa biết nguồn lực và số đo.

```mermaid
flowchart TD
    G0["0 · Bộ thử cô lập và mức nền"] --> B1["1A · Bảo vệ kho và quyền đọc"]
    G0 --> F1["1B · Chọn đúng hồ sơ"]
    B1 --> G1["Kiểm GĐ1"]
    F1 --> G1
    G1 --> H["2A · SQLite, API, job và kiểm vùng"]
    H --> C["2B · React và nháp dùng chung"]
    C --> B3["3A · Chuyển từng module FastAPI"]
    C --> F3["3B · Thay từng màn hình MP"]
    B3 --> G4["4 · Cài đặt, đo tải và hoàn tác"]
    F3 --> G4
```

## GĐ0 · Có thể thử trên một máy không chứa dữ liệu thật

- Ghi mốc nguồn, OpenAPI, bốn tab MP và lỗi [F1, F2](../FIRST_TEAM_OPERATION.md). Dựng kho 001 tổng hợp với hai tài liệu, hai lượt, một SHA lặp, ba danh tính độc lập cho chấm mù và phân xử, 18 chỉ báo, điểm trống và 0, nhiều nguồn, cảnh báo, lô hủy và một hàng thiếu tệp.
- Cô lập script tạo OpenAPI và máy chủ E2E. Đo số truy vấn, số hàng đọc, kích thước phản hồi, độ trễ và thời gian giữ khóa. Thống nhất ngưỡng so sánh trước khi tối ưu.
- **Qua bước** khi tái hiện được sai ID và công bố dở dang trên kho giả, có đối chứng cho lịch sử và quy trình đo lặp lại được. **Quay lui** bằng cách dừng môi trường cô lập.

## GĐ1 · Đọc đúng hồ sơ và phục hồi an toàn

**Đã nghiệm thu GĐ1 ngày 21/12/2026** theo [biên bản tổng hợp](PHASE_1_COMPLETION.md) trên ứng dụng hiện tại và kho tổng hợp. Đã kiểm lại T01 với danh sách v1 đầy đủ, T02, T03 và phần quyền đọc T07. Kịch bản ID ngoài trang còn phải kiểm khi có API phân trang. Công cụ ngoại tuyến đã được review. Chưa chuyển kho thật, phát hành hoặc triển khai GĐ2.

- **1A Backend.** Khóa trước khởi tạo, migration bổ sung, danh sách nguồn bền vững, công bố hồ sơ, manifest, export và trọng số. Kiểm quyền từng SHA trên web, CLI và tệp. Dựng đường đọc tương thích R02 và chặn mở trực tiếp kho mới từ bản cũ.
- **1B Frontend.** Loại chọn dự phòng khi URL sai. Chọn người xem trước gợi ý, xử lý ID ngoài trang, phản hồi muộn và chuyển phiên. Dùng phản hồi giả cho tới khi có API tương ứng.
- **Qua bước** khi T01–T03 và phần quyền đọc T07 đạt, lịch sử giữ nguyên sau hai lần phục hồi. **Quay lui** bằng bản tương thích chỉ đọc an toàn, chặn cả đường cần ghi exposure nếu không thể ghi an toàn.

## GĐ2 · Hoàn thành một chức năng xuyên suốt

- **2A Backend.** Áp dụng R02 đã chốt. Chỉ bật ghi cho phiên bản mới sau khi kiểm T14a. Bổ sung nháp và sổ thao tác, xác nhận đơn và nhóm, nhập lịch sử, xử lý xung đột, quyền người chấm mù, bằng chứng kiểm vùng và phiên bản xuất. Bổ sung timeout, hủy worker, retry từng nguồn và kết quả khi khởi động lại. Kiểm HTTP thực rồi bàn giao OpenAPI.
- **2B Frontend.** Sinh kiểu TypeScript sau bàn giao. Nối biểu mẫu đơn và nhóm vào cùng hàng đợi SQLite. Cho đối chiếu xung đột và tra kết quả sau khi đóng tab. Hiện đúng hành động cho nguồn OCR hoặc hồ sơ DTI.
- **Qua bước** khi T04–T09, T10a, T14a và kiểm hợp đồng đạt. Chạy lại T03 sau khi có nháp và sự kiện. Chứng minh việc thêm Lưu nháp không đòi đổi thuật toán hay chạy GPU. **Quay lui** bằng cách tắt gửi tự động, giữ sổ thao tác và nháp, dùng bản tương thích đã kiểm.

## GĐ3 · Chuyển từng chức năng và component

- **3A Backend.** Giữ `reviews` vừa hoàn thành làm mẫu. Chuyển lần lượt `documents`, `jobs`, `reports`, `weights` khỏi dịch vụ tập trung. Tách quản lý tiến trình và timeout đã kiểm vào phần giao tiếp OCR. Đối chiếu HTTP và CLI sau từng lần chuyển.
- **3B Frontend.** Chuyển phần dùng chung trước, sau đó Tổng quan, Kiểm định độ tin cậy, Phân đoạn và Thang điểm. Đối chiếu nguồn trong CSV, JSON và Excel. Giữ phong cách và thao tác bàn phím.
- **Qua bước** khi T10b–T12 đạt và các bảo đảm GĐ1–2 vẫn giữ. **Quay lui** từng màn hình hoặc dịch vụ trên cùng hợp đồng trước khi bỏ mã cũ.

## GĐ4 · Bàn giao được trên máy khác

- Thử phân trang và gom truy vấn với 10, 100 và 1.000 hồ sơ giả. Chạy lại toàn bộ ma trận, cài CPU trên máy sạch, kiểm tình huống thiếu GPU, nâng cấp và quay lui. Tách kiểm giao tiếp khỏi đánh giá chất lượng OCR.
- **Qua bước** khi T13, T14a, T14b và T15 đạt, kết quả độc lập không còn vấn đề chặn trong phạm vi phát hành và người trình bày theo được một hồ sơ từ trang PDF đến bản xuất. Chỉ công bố phần đã kiểm. **Quay lui** về giao diện cũ chỉ đọc qua backend mới. Nếu backend mới không còn phục vụ đường đọc an toàn, dừng truy cập kho. Giữ nguyên kho đã nâng cấp và dữ liệu mới.

Sau từng giai đoạn, reviewer kiểm phiên bản ổn định và bằng chứng. Chỉ chuyển phần phụ thuộc khi Lead đã đối chiếu và chấp nhận kết quả.
