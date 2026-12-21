---
name: fullstack-integration
description: Kiểm thay đổi xuyên FastAPI, bridge OCR, SQLite, DTI, OpenAPI và React khi có lỗi dữ liệu, duyệt, tác vụ hoặc thay đổi API.
---

# Theo một hồ sơ từ nguồn tới màn hình

Chọn một ca có thể lặp lại bằng dữ liệu thử. Đối chiếu [kiến trúc](../../../docs/THIET_KE_HE_THONG_V3_1.md)
và [ca tích hợp](../../../docs/KIEM_THU_V3_1.md) với mã hiện tại. Xác định endpoint, ID tài liệu,
lượt và phiên bản, trang nguồn, trạng thái mong đợi và giá trị cần bảo toàn.

1. Lần theo `backend/api/src/report_app` từ routes/v1 qua schemas, services, jobs đến persistence.
   Kiểm HTTP status, validation, lỗi, transaction SQLite và xung đột ghi 409 bằng DB tạm.
   Kiểm lưu rồi đọc lại, không thay lịch sử duyệt hay đồng nhất điểm máy với điểm đã duyệt.
2. Qua `backend/bridge/ocr_cpu_worker.py`, kiểm giao thức tiến trình, receipt, hash, trang,
   vùng và tọa độ. Đọc [quy tắc OCR](../../../backend/ocr/AGENTS.md). Thử sai hash,
   hủy, retry, lô lỗi một phần và lỗi DTI sau khi OCR đã công bố. Xác minh đường phân tích lại
   sử dụng kết quả hợp lệ, không khởi chạy GPU thừa.
3. Truy dấu cùng nguồn qua `backend/dti/src/dti_engine` từ retrieval đến evidence, scoring
   và weighting. Phân biệt thiếu dữ liệu với điểm 0. Kiểm phiên bản trọng số và lý do đề xuất.
4. Backend sinh OpenAPI và schema duyệt bằng CLI. Sau bàn giao, frontend sinh
   `frontend/src/shared/api/schema.ts`. So tên, kiểu, enum, null, trường tùy chọn,
   lỗi và ví dụ dưới `contracts`. Không sửa tay tệp sinh. Dùng lệnh và lưu ý bảo toàn
   thay đổi trong [release-verification](../release-verification/SKILL.md).
5. Đối chiếu `frontend/src/shared/api/index.ts` và `frontend/src/app/App.tsx` với response thật
   trên dữ liệu thử. Thử tải chậm, rỗng, lỗi, hủy và tải lại sau duyệt. Kiểm truy về PDF,
   vùng nguồn, lý do, lịch sử và bản xuất. Không để phản hồi cũ ghi đè lượt mới.

Chọn ca từ `backend/tests/test_contracts.py`, `backend/tests/test_jobs.py`,
`backend/api/tests/test_flow.py`, `backend/dti/tests`, `frontend/tests` và `tests/e2e`.
Báo các bước đã kiểm, điểm đầu tiên lệch hợp đồng, lệnh tái hiện và phần chưa chạy.
