# Dùng đội ngũ Codex cho OCR và DTI

Mở **thư mục chứa [AGENTS.md](../AGENTS.md) và .git** làm dự án trong Codex.
Trên máy tích hợp, chọn `C:\kk_2\OCR_DTI_PLATFORM`. Nếu dùng CLI, chạy `codex` tại đó.
Rà soát cấu hình trước khi tin cậy dự án và bắt đầu phiên mới sau khi thay đổi.
Trên CLI 0.154.0, chỉ tin cậy thư mục cha `C:\kk_2` vẫn khiến cấu hình của repo con
bị tắt dù bốn skill có thể hiện trong danh sách. Chọn tin cậy đúng repo khi Codex hỏi
nếu đã kiểm tra cấu hình, hook và chính sách cục bộ.

Codex chính giữ vai trò Technical Lead. Gửi yêu cầu bằng lời, nêu rõ **dùng subagent**
và tên vai trò. Nếu phiên không hỗ trợ vai trò yêu cầu, Lead phải báo rõ giới hạn,
không tuyên bố đã thực hiện review độc lập. Có thể yêu cầu một vai trò chỉ đọc
ngay cả khi vai trò đó thường viết mã.

## Mẫu yêu cầu có thể dán vào Codex

| Agent | Mẫu gọi |
|---|---|
| `ocr_engineer` | Dùng subagent ocr_engineer và $ocr-pdf-knowledge-map để lần theo nguồn bbox ô bảng qua Docling. Chỉ đọc, đưa ra phản ví dụ và đề xuất test, không chạy GPU. |
| `benchmark_auditor` | Dùng subagent benchmark_auditor và $benchmark-first kiểm khả năng so cặp của hai manifest tôi cung cấp. Báo coverage, fix, harm và GT còn thiếu, không mở holdout. |
| `backend_engineer` | Dùng subagent backend_engineer và $fullstack-integration để kiểm đường hủy job khi DTI lỗi sau OCR. Chỉ đọc API, bridge và hợp đồng, báo cách tái hiện trên DB thử. |
| `frontend_engineer` | Dùng subagent frontend_engineer đối chiếu cách hiển thị lỗi 409 và thao tác trở về trang nguồn với OpenAPI. Chỉ đọc, nêu ca Playwright cần có. |
| `test_engineer` | Dùng subagent test_engineer chạy tests/test_codex_team.py trong backend và đề xuất ca âm cho cấu hình sai, không sửa tệp. |
| `independent_reviewer` | Dùng subagent independent_reviewer rà diff và tệp mới theo yêu cầu, chỉ đọc. Báo mức độ, vị trí, cách tái hiện, điều kiện còn thiếu và kết luận. |

Có thể gọi trực tiếp `$release-verification Kiểm tra theo phạm vi diff và báo phần chưa chạy`.
Các skill nằm dưới [.agents/skills](../.agents/skills). [Cấu hình](../.codex/config.toml)
giới hạn 4 subagent đồng thời, môi trường có thể cho phép ít hơn. Sáu [vai trò](../.codex/agents)
kế thừa quyền của phiên chính. Chỉ đọc, quyền ghi từng tệp và lượt GPU là quy tắc điều phối.
Nếu cần cách ly quyền ghi, dùng phiên chỉ đọc cho lượt rà soát.

Áp dụng [quy tắc AI.1–4](ai/TEAM_POLICY.md) từ lần phân công đầu tiên. Mỗi nhiệm vụ dùng
tối đa **4 subagent cộng dồn**. Lead ghi sổ kể cả khi thay người, luôn tách ngữ cảnh,
giữ suất review và chỉ giao khi công cụ báo `ALLOW`. Chọn vai trò theo phạm vi.
Xem [trạng thái dự án](ai/PROJECT_STATE.md) và [mẫu bàn giao](ai/TASK_HANDOFF.md).

## Giao việc có thay đổi mã

Ví dụ gửi Lead khi sửa lỗi luồng hủy tác vụ

> Dùng các subagent cần thiết. Phân tích lỗi, lập kế hoạch và rà thiết kế trước khi sửa.
> Giao test_engineer riêng backend/tests/test_jobs.py để tái hiện lỗi.
> Giao backend_engineer riêng backend/api/src/report_app/jobs/__init__.py sau khi xác nhận nguyên nhân.
> Nếu cần tệp khác, phân công lại trước khi ghi. Kiểm trường hợp hủy và retry trên dữ liệu thử.
> Đưa diff, tệp mới và kết quả cho independent_reviewer. Sửa và rà lại phát hiện,
> xác minh cuối bằng $release-verification và bàn giao. Không commit.

Lead ghi một dòng cho mỗi việc gồm người phụ trách, đầu vào, tệp được ghi,
phụ thuộc, điều kiện đạt, lệnh và bằng chứng. Ví dụ khi đổi API, backend sinh
`contracts/openapi/v1.json` và `contracts/schemas/review.schema.json`, sau đó frontend
sinh `frontend/src/shared/api/schema.ts`. Kết thúc lượt ghi trước khi chạy xác minh có sinh lại tệp.

## Tự kiểm cấu hình

Từ `backend` với môi trường đã cài, chạy

```powershell
uv run --locked python -X utf8 -m pytest tests/test_codex_team.py tests/test_audit_agent_usage.py -q
```

Bộ test nằm trong phạm vi pytest sẵn có của [verify.yml](../.github/workflows/verify.yml).
Kiểm TOML, định danh vai trò, giới hạn, metadata skill và liên kết nội bộ.
Kiểm riêng trên Codex bằng phiên mới tại root, xem danh sách skill qua `$`,
thử mẫu chỉ đọc và đối chiếu tác nhân thực được mở. Nếu thiếu, kiểm lại thư mục,
độ tin cậy của dự án và giới hạn của phiên. Xem hướng dẫn [subagent](https://developers.openai.com/codex/subagents/)
và [skill](https://developers.openai.com/codex/skills/) của Codex.

## Bàn giao tích hợp ban đầu (trước AI.1–4)

Các số liệu dưới đây là lịch sử. Cấu hình AI.1–4 và cách kiểm hiện tại nằm trong
[chính sách đội](ai/TEAM_POLICY.md).

Ngày 18/12/2026 trên Windows, HEAD `3499975` cộng thay đổi chưa commit. Phạm vi gồm
hướng dẫn, cấu hình và kiểm tra đội ngũ. Không đổi mã sản phẩm.

- **VERIFIED**. Codex CLI 0.154.0 với CODEX_HOME tạm tin cậy đúng repo.
  `--strict-config app-server` trả về giới hạn 5 qua `config/read` và 4 skill bật qua
  `skills/list`. Lượt `exec --ephemeral` dùng dịch vụ trả lời giả lập trên loopback
  ghi nhận đủ 6 tên và mô tả vai trò trong yêu cầu. Chưa chạy từng vai trò với model thật.
- **VERIFIED**. Trong `backend`, `uv sync --locked --all-packages --offline`,
  Ruff check và format theo [release-verification](../.agents/skills/release-verification/SKILL.md) đạt.
  `.venv/Scripts/python.exe -B -X utf8 -m pytest -q -p no:cacheprovider --tb=short -rs`
  đạt 87 ca gồm 12 ca cấu hình. Có cảnh báo Starlette về httpx. Chạy lại với quyền
  tạo thư mục tạm sau lỗi quyền Windows.
- **VERIFIED**. Tại `backend/ocr`, chạy bằng Python supervisor với `-B -X utf8`.
  `scripts/run_pytest_scratch.py tests/unit/test_check_knowledge_map.py tests/unit/test_build_dev_context.py tests/scientific/test_qa_paired_effects.py -q --capture=fd`
  đạt 76 ca. Bằng chứng cục bộ tại `scratch/runs/20261218-190000-9e6f4f3a/run.json`.
- **STALE**. `scripts/check_knowledge_map.py --summary` và `--check` báo 0 lỗi,
  7 tệp bằng chứng thay đổi từ `dcd70cd`. Giữ mốc cũ tới khi rà lại các bằng chứng này.
- **NOT_EVALUATED**. Chưa chạy CI từ xa, build giao diện, E2E, inference GPU hoặc
  nghiệm thu accuracy trong lượt tích hợp. Khi tiếp quản, kiểm lại trạng thái Git
  và thử giao một nhiệm vụ chỉ đọc trong phiên mới tại repo.
