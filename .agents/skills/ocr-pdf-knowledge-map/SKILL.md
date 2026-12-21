---
name: ocr-pdf-knowledge-map
description: Tra trạng thái V8, tầng OCR PDF tiếng Việt, module, test, kiến trúc, backlog, cổng dấu và bằng chứng khi tiếp quản hoặc điều tra OCR trong OCR_DTI_PLATFORM.
---

# Tra cứu OCR V8 trong kho tích hợp

Dùng [skill gốc](../../../backend/ocr/.claude/skills/ocr-pdf-knowledge-map/SKILL.md)
làm chỉ mục chung, đặc biệt bảng câu hỏi ở mục 2. Dùng đường dẫn tương đối của từng
tài liệu theo vị trí tài liệu đó. Chạy lệnh từ `backend/ocr` sau khi đọc
[AGENTS](../../../backend/ocr/AGENTS.md) và [HANDOFF](../../../backend/ocr/docs/development/HANDOFF.md).

```powershell
git status --short
git rev-parse HEAD
.\.venv\Scripts\python.exe -B -X utf8 scripts/check_knowledge_map.py --summary
```

Trên Linux dùng Python supervisor. Exit 2 thì báo lỗi nguồn và dừng kết luận trạng thái.
Nếu có lỗi kiểm tra, nêu lỗi trước. Đối chiếu HEAD kho tích hợp, SOURCE của bản OCR,
`verified_head` và thay đổi chưa commit. Với STALE ghi rõ mốc và evidence bị ảnh hưởng.
Nguồn trạng thái duy nhất là [registry](../../../backend/ocr/cai%20tien%20v2/10_TRANG_THAI_V8.json).
Không nâng trạng thái theo báo cáo cũ, số test hay kết quả tốc độ.

- Tìm tầng và ký hiệu qua [layers](../../../backend/ocr/.claude/skills/ocr-pdf-knowledge-map/references/layers.md),
  chọn test từ [PROJECT_MAP](../../../backend/ocr/docs/development/PROJECT_MAP.md), kiểm caller bằng `rg`.
- Đọc phần liên quan của [ARCHITECTURE](../../../backend/ocr/ARCHITECTURE.md) và
  [constraints](../../../backend/ocr/.claude/skills/ocr-pdf-knowledge-map/references/constraints.md).
  Mốc V7 trước V8-160 là lịch sử. Kiểm phiên bản qua [version.py](../../../backend/ocr/src/ocr_runtime/version.py)
  và tuân thủ AGENTS hiện hành, kể cả identity của worker Docling.
- Tra [KNOWLEDGE_MAP](../../../backend/ocr/docs/development/KNOWLEDGE_MAP.md) và
  [evidence](../../../backend/ocr/.claude/skills/ocr-pdf-knowledge-map/references/evidence.md).
  Kiểm sự tồn tại và quyền đọc từng artifact, ghi rõ nguồn chỉ có cục bộ.
- Chỉ khi phạm vi có cập nhật trạng thái, theo [refresh](../../../backend/ocr/.claude/skills/ocr-pdf-knowledge-map/references/refresh.md).
  Không tự đổi mốc xác minh để xóa cảnh báo.

Trả mốc, độ mới, năng lực, chất lượng độc lập, điểm chặn và bước tiếp có nguồn
`đường_dẫn::ký_hiệu`. Thiếu GT giữ `NOT_EVALUATED`.
