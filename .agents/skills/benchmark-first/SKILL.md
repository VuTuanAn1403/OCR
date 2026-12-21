---
name: benchmark-first
description: Thiết kế hoặc kiểm toán benchmark OCR V8, so baseline với challenger, phân tích fix và harm, đánh giá đề xuất promote.
---

# So sánh có kiểm soát

Làm việc trong `backend/ocr`. Đọc [kế hoạch QA](../../../backend/ocr/docs/quality_assurance/BENCHMARK_PLAN.md),
[giao thức GT](../../../backend/ocr/docs/quality_assurance/GROUND_TRUTH_PROTOCOL.md) và
[hợp đồng adapter](../../../backend/ocr/cai%20tien%20v2/05_HOP_DONG_BENCHMARK_ADAPTER.md).
Phân biệt bản DRAFT với phần đã khóa đúng phiên bản.

1. **Baseline**. Xác minh manifest, PDF hash, phạm vi trang, cấu hình, mã và diff, model, môi trường,
   receipt và lần chạy gốc. Nếu không khớp ghi STALE. Chốt câu hỏi thực nghiệm, đơn vị ghép cặp,
   quần thể, subgroup, ngưỡng và rủi ro trước khi xem kết quả.
2. **Challenger**. Cô lập một thay đổi, dự kiến phản ví dụ, ca vốn đúng có thể bị hại và rollback.
   Giữ cùng tập tham chiếu độc lập, GT, split theo công ty, chuẩn hóa và quy tắc ghép.
   Kiểm exposure, phân quyền và preflight. Không mở holdout, chỉnh GT hoặc dùng nhãn AI để nghiệm thu.
   Thiếu điều kiện chỉ báo chẩn đoán, giữ chất lượng NOT_EVALUATED.
3. **Đo**. Giữ output riêng mỗi identity. Đổi inference cần CUDA và đủ trang, chạy tuần tự.
   Với analysis tương thích có thể dùng extraction đã xác minh. Ghi cold/warm, cache, thời gian,
   trang/phút, RAM/VRAM, retry, timeout và lỗi. Dùng evaluator trong `benchmark/scientific_evaluation`
   theo câu hỏi, như CER/WER, DER, detection, layout, reading order, TEDS, số đúng ô và đơn vị,
   formula hoặc keyword occurrence. Báo từng tử số, mẫu số và coverage.
4. **Ghép cặp**. Kiểm [paired_effects](../../../backend/ocr/benchmark/qa/paired_effects.py)
   trên cùng unit ID và giao thức. Báo fixed, harmed, still_wrong, preserved_correct theo nhóm,
   `fixed / baseline_wrong` và `harmed / baseline_correct`. Mẫu số 0 trả null kèm lý do.
   Nếu thiếu cặp, chỉ báo `observed_fix_rate` và `observed_harm_rate` trên phần đã đo.
   Giữ `fix_rate` và `harm_rate` toàn phạm vi là null với lý do `PARTIAL_OR_EMPTY_SCOPE`.
   Thiếu prediction có GT vẫn tính theo oracle. Thiếu nhãn tách riêng. Tập chỉ gồm lỗi cũ
   không đo được harm trên ca đúng.
5. **Kết luận**. Báo số cặp, bất định, sai lệch, lệnh, artifact, hash và giới hạn cho kiểm toán độc lập.
   Lead chỉ đề xuất PROMOTE khi đủ bằng chứng theo cổng đã khóa và review độc lập,
   còn thiếu thì HOLD kèm phép kiểm còn thiếu. Không tự phê duyệt hoặc đổi production.
