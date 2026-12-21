# GĐ2 · Luồng duyệt trên kho tổng hợp

Ngày 21/12/2026, giữ nguyên [điểm dừng M.3](M3_PREFLIGHT.md). M.4 chưa chuyển kho, chưa phê duyệt phát hành. GĐ2 có sổ Critical riêng 120.000 input chưa cache và 35.000 output, tiếp tục đo từ thời điểm phê duyệt. Tái sử dụng người kiểm thử và reviewer độc lập.

Phạm vi theo [lộ trình](07_REFACTOR_ROADMAP.md) và [ma trận](08_TEST_AND_ROLLBACK_PLAN.md). Kiểm phiên bản trước ghi, tính nguyên tử và phục hồi nháp, thao tác và quyết định, phân quyền, nguồn, xuất, job, hợp đồng và giao diện. Chỉ bật thử nghiệm trong máy chủ tổng hợp tách biệt. Tắt máy chủ thử để dừng. Giữ kho thử cần đối chiếu tách khỏi kho vận hành. Không dùng lệnh cũ để mở kho GĐ2.

## Chốt triển khai ngày 21/12/2026

Theo yêu cầu người dùng, chốt mốc triển khai trên kho tổng hợp để chuyển GĐ3. Lưu danh sách hash và bản trước thay đổi trong .tmp/gd3-c05e. Chưa nghiệm thu độc lập hoặc cho phép chuyển kho, phát hành. Trong GĐ3 đã bổ sung chủ job và kiểm biên nhận khi phân tích lại từ hồ sơ.

## Tiếp tục 21/12/2026 · c05e

Đã triển khai tiếp 2A và 2B trên kho tổng hợp, giữ M.3 và M.4. Phần dưới tiêu đề Mốc cũ là lịch sử. Chưa nghiệm thu độc lập toàn GĐ2.

- Jobs và jobs/outcomes.py lưu danh sách nguồn, giới hạn chủ job và dựng lại kết quả từ công bố OCR, manifest và lượt đã đóng. GET job có result.items, mỗi mục có source, report_id, published, retry. POST /jobs/{id}/retry?source=… dùng mã nguồn lỗi của chính job. Hủy là yêu cầu, chờ trạng thái cuối. Khi đã có công bố, thử phân tích CPU sau đối chiếu biên nhận. Khi lỗi OCR, chỉ chạy lại PDF đã chọn nếu hash còn khớp. Cầu nối CPU mặc định chờ 120 giây, hạn dừng 3 giây, có thể cấu hình BRIDGE_TIMEOUT_SECONDS và BRIDGE_SHUTDOWN_SECONDS. Hạn này áp dụng cho giao tiếp với worker CPU, không giới hạn toàn lô GPU.
- Duyệt đơn và nhóm lưu lựa chọn theo từng cảnh báo Docling và vùng cần kiểm. Phiếu điểm 0 gắn với mã chỉ báo, nguồn, rubric và tập cảnh báo. Đọc lại validation.json của hồ sơ cũ khi cần, đối chiếu hash theo receipt. Không chứng minh người dùng thực sự đọc trang. Lịch sử cũ thiếu bằng chứng vẫn giữ nguyên, nhập điểm 0 có cảnh báo thiếu bằng chứng bị từ chối. Bản xuất JSONL mang coverage_proof. POST /exports cần run và revision, sai phiên bản trả 409.
- Luồng đơn và nhóm dùng chung hàng đợi, dòng phức tạp có nút mở duyệt đơn. Khi tab khác đổi người, giữ sửa đổi chưa gửi trong bộ nhớ tab cũ đến khi mở lại đúng người và đúng hồ sơ. Đóng tab sẽ mất phần chưa ghi lên máy chủ.
- CLI trên kho tổng hợp GĐ2 đã tạo và dừng máy chủ dùng cờ toàn cục --client-contract dti-2 trước lệnh import-reviews với --phase2-root, hoặc trước backup, verify-backup, restore với --phase2. Giữ nguyên kho thử và phục hồi vào thư mục mới. Không mở kho này bằng ứng dụng cũ.

### Phạm vi đã xác minh cục bộ

HEAD main 3499975915e5bd2c7b7524f6546f927cdbee4fc9. Dấu vết trước và sau trong .tmp/gd2-c05e/baseline.json và after.json. Lệnh kiểm backend trong backend với PYTHONPATH trỏ api/tests.

```powershell
uv run --locked python -X utf8 -m pytest -q --tb=short ../.tmp/gd2-c05e/test_smoke.py api/tests/test_phase2.py api/tests/test_backup.py tests/test_jobs.py tests/test_contracts.py api/tests/test_client_access.py
```

74 đạt, 1 cảnh báo TestClient. Gồm 6 ca kiểm kỹ thuật cục bộ của Lead trong thư mục tạm, không thuộc CI. Đã kiểm worker im lặng, hủy và yêu cầu tiếp, ngắt sau commit A trước B, chọn retry và đổi hash, quyền job, revision xuất, kiểm vùng và nhập lại, hai lần phục hồi. Ruff check api/src/report_app đạt. Đã sinh lại OpenAPI thử và TypeScript, build:phase2 và 2/2 Chrome đạt. Xem smoke.log, build.log, browser.log. Đã bổ sung lệnh vào verify.yml. Chưa chạy CI từ xa, toàn bộ hồi quy mặc định trên bản mới, ma trận đầy đủ hai tab và các thời điểm ngắt ở cả ba mode, CLI GĐ2 đầu cuối và review độc lập. Không chạy inference GPU mới. Chất lượng OCR NOT_EVALUATED.

## Mốc cũ · Bàn giao phần đã kiểm

**Trạng thái NOT_EVALUATED cho toàn GĐ2.** Cửa sổ tài khoản chạm HANDOFF. Mốc 68 phản hồi ghi 87.975 input chưa cache và 21.795 output, 90% tài khoản. Giữ sổ gd2-7d96 và cả hai ID đã tái sử dụng. Không có ID mới. Chưa chuyển kho, chưa chạy inference hoặc đánh giá chất lượng OCR.

Nền main `3499975915e5bd2c7b7524f6546f927cdbee4fc9` có sẵn 42 tệp tracked thay đổi và 82 tệp mới, staged rỗng. Đối chiếu SHA-256 riêng cho phạm vi GĐ2. Không commit. Chế độ mặc định giữ hợp đồng dti-1.5. Hợp đồng thử dti-2 và các bảng nháp, biên nhận, xác nhận kiểm vùng chỉ khởi tạo khi bật phase2 trên Settings cách ly. Dùng duy nhất máy chủ fixture tạo kho tạm, không trỏ tới dữ liệu thực. Không dùng phiên bản cũ của ứng dụng để truy cập thư mục này.

- **T04–06 một phần.** Đã kiểm lưu và gửi lại PUT, đăng ký ý định, thực thi đồng thời và sau restart, chặn mã trùng khác nội dung, kiểm phiên bản khi hợp nhất, xác nhận nhóm và hoàn tác nhóm lỗi. Chạy Chrome trên giao diện thử để lưu, tải lại và xác nhận. Reviewer chỉ ra P2 khi mất phản hồi PUT rồi phiên khác bỏ nháp. Đã đối chiếu nháp đang mở trước khi xóa nội dung cục bộ. Chrome giữ nội dung và báo xung đột khi gửi lại. Reviewer xác nhận riêng P2 này.
- **T07, T10a, T14a một phần.** Đã kiểm quyền nháp theo người, từ chối người chấm mù và phiên bản cũ, chặn xác nhận 0 thiếu hoặc sai mã đối chiếu cảnh báo. Mã đối chiếu gắn nội dung cảnh báo với nguồn. Chưa chứng minh người dùng thật sự kiểm từng vùng. Nhập điểm 0 có cảnh báo đang bị chặn để duyệt lại.
- **Chưa nghiệm thu.** Còn kiểm chuyển qua lại đơn và nhóm, nháp phức tạp, hai tab thay đổi quyết định nhiều lần, phục hồi ý định trên UI, xử lý chuyển người kể cả từ tab khác và khi gửi lỗi. Chưa kiểm toàn ma trận HTTP và CLI, kiểm vùng theo cảnh báo liên quan và nhập lịch sử, xuất phiên bản, backup và hoàn tác T03 trên schema mở rộng. T08–09 về timeout, hủy, khôi phục worker và retry từng nguồn chưa triển khai trong đợt này. Chưa review độc lập toàn bộ GĐ2.

## Tái hiện trên Windows

Trong backend dùng `uv sync --locked --all-packages`, `uv run --locked ruff check api dti bridge scripts tests`, `uv run --locked ruff format --check api dti bridge scripts tests` và `uv run --locked python -X utf8 -m pytest -q --tb=short`. Ruff đạt. 286 kiểm thử đạt gồm 8 ca mới, một cảnh báo deprecation TestClient. Sinh hợp đồng bằng `uv run --locked python -X utf8 -m report_app.cli openapi --phase2`.

Trong frontend dùng dependency sẵn có, chưa chạy cài sạch npm ci. `npm.cmd run contract:phase2`, `npm.cmd run test:unit` và cả hai build đạt. Chạy hai chế độ lần lượt với cổng 8071 trống.

```powershell
npm.cmd run build:phase2
$env:GD0_WEB_DIST = (Resolve-Path ../.tmp/gd2-web).Path
$env:DTI_PHASE2 = '1'
npm.cmd test -- phase2.spec.cjs
npm.cmd run build -- --outDir ../.tmp/gd2-legacy
$env:GD0_WEB_DIST = (Resolve-Path ../.tmp/gd2-legacy).Path
$env:DTI_PHASE2 = '0'
npm.cmd test
```

Chrome đạt 2/2 ca thử GĐ2 và 17/17 ca hồi quy GĐ1, không bỏ qua. Log cục bộ trong `.tmp/gd2-7d96` gồm backend.log, browser.log, legacy.log, phase2-build.log và legacy-build.log. Kiểm diff trên Windows với `git -c core.whitespace=cr-at-eol diff --check` để nhận diện đúng xuống dòng CRLF. Chưa kiểm CI.
