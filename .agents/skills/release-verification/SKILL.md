---
name: release-verification
description: Kiểm tra trước bàn giao hoặc phát hành OCR DTI theo phạm vi diff, đối chiếu CI, dependency, API, frontend, hồi quy OCR, review và bằng chứng.
---

# Xác minh ở phiên bản giao

Từ root xem HEAD, `git status --short`, `git diff`, `git diff --cached` và tệp mới.
So với trạng thái ban đầu. Kiểm ranh giới module, manifest, lock, phiên bản Python và Node,
không nâng dependency để vượt lỗi. Chọn nhóm có ảnh hưởng và ghi rõ nhóm bỏ qua.
Chạy lệnh lần lượt, lưu lỗi ngay khi xảy ra. CLI và npm có ghi tệp sinh, npm ci dựng lại
node_modules. Dùng bản làm việc riêng có cùng thay đổi nếu cần bảo toàn tệp đang sửa.

## Ứng dụng

Theo [verify.yml](../../../.github/workflows/verify.yml), trong `backend` dùng Python 3.11.

```powershell
uv sync --locked --all-packages
uv run --locked ruff check api dti bridge scripts tests
uv run --locked ruff format --check api dti bridge scripts tests
uv run --locked python -X utf8 -m pytest -q
uv run --locked python -X utf8 -m report_app.cli openapi
```

Trong `frontend`, dùng Node theo `.nvmrc`. Trên Windows có thể dùng `npm.cmd`.

```powershell
npm ci
npm run contract
git diff --exit-code -- ../contracts/openapi/v1.json src/shared/api/schema.ts
npm run test:unit
npm run build
```

Đối chiếu thêm `contracts/schemas/review.schema.json` do CLI ghi.
Nếu đang phát triển thay đổi hợp đồng, so bản sinh với bản dự kiến và giải thích mọi diff.
Chạy `npm test` cho E2E khi ảnh hưởng luồng UI, với backend thử, Chrome và cổng 8071 sẵn sàng.

## OCR và Codex

Theo [tests.yml](../../../.github/workflows/tests.yml) và [AGENTS OCR](../../../backend/ocr/AGENTS.md).
Trong `backend/ocr` chạy ca sát thay đổi trước. Khi đổi hợp đồng hoặc nhiều module chạy
hồi quy, bổ sung integration đúng tính năng và kiểm import khi đổi phụ thuộc.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 scripts/run_pytest_scratch.py tests/unit tests/scientific tests/legacy_compat -q --capture=fd
```

Chỉ chạy smoke GPU và audit thực khi cần chứng minh inference, theo hướng dẫn cục bộ,
output mới và một lượt mỗi lần. Khi cần đo chất lượng dùng [benchmark-first](../benchmark-first/SKILL.md).

Với cấu hình đội ngũ, chạy `tests/test_codex_team.py` bằng pytest từ `backend` theo lệnh trên.
Khi đổi skill OCR hoặc bản đồ, từ `backend/ocr` chạy thêm

```powershell
.\.venv\Scripts\python.exe -B -X utf8 scripts/check_knowledge_map.py --check
.\.venv\Scripts\python.exe -B -X utf8 scripts/run_pytest_scratch.py tests/unit/test_check_knowledge_map.py -q --capture=fd
```

## Bàn giao

Kiểm lại diff, `git diff --check`, `git diff --cached --check`, trạng thái Git và tài liệu.
Ghi từng nhóm, môi trường, lệnh, exit code, số đạt/lỗi/bỏ qua, artifact và giới hạn.
Tách CI cùng SHA khỏi chạy cục bộ, tách kiểm hợp đồng khỏi accuracy.
Đối chiếu review độc lập với bản cuối và xác minh lại các lỗi đã sửa.
Đưa phần chưa đạt cho Lead, không tự phát hành hoặc merge.
