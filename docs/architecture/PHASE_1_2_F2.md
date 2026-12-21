# GĐ1.2 · Ngăn mở nhầm hồ sơ khi duyệt và xem lịch sử

**VERIFIED trên Chrome và kho tổng hợp.** Liên kết thiếu ID, ID trống hoặc ID không tồn tại dừng ở thông báo **Không thể mở hồ sơ**. Trong 12 tình huống lỗi, giao diện giữ nguyên URL và lựa chọn đã lưu, không mở cửa sổ duyệt, không gọi API đánh giá, không gửi POST và không ghi nhận thêm doanh nghiệp đã xem.

[Lộ trình](07_REFACTOR_ROADMAP.md) · [Đối chứng GĐ0](PHASE_0_BASELINE.md) · [Kiểm tra T01](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Vì sao F2 nguy hiểm

Ở GĐ0, sau khi mở đúng BBB, một liên kết chứa ID lạ vẫn khiến giao diện mở AAA. React dùng báo cáo có nhiều chỉ báo dương nhất khi tra cứu ID thất bại. Trình duyệt lưu ID đó trước khi nhận phản hồi. [Backend xử lý lượt xem](../../backend/api/src/report_app/services/__init__.py#L299) ghi nhận người đã tiếp xúc với gợi ý theo SHA ngay khi đọc chi tiết. Vì vậy, chỉ kiểm tra có gửi quyết định duyệt hay không sẽ bỏ sót tác động của F2.

## 2. Hành vi sau sửa

| Đầu vào | Hành vi |
|---|---|
| Liên kết duyệt hoặc lịch sử hợp lệ | Ưu tiên ID trên URL, kể cả khi hồ sơ thuộc lượt khác với lựa chọn đã lưu |
| ID lạ, rỗng, thiếu hoặc lựa chọn cũ hết hiệu lực | Hiện cảnh báo, không tự mở hồ sơ dự phòng. Người dùng có thể chọn trong **Danh sách** hoặc bấm **Về tổng quan** |
| Mở **Danh sách** từ liên kết lỗi | Giữ lượt phân tích của hồ sơ đã lưu nếu còn hợp lệ. Chỉ yêu cầu chi tiết khi người dùng chọn báo cáo |
| Server từ chối hoặc trả sai ID, lượt, mã doanh nghiệp, năm hoặc nguồn | Không dùng phản hồi để mở hồ sơ hoặc thay đổi lựa chọn đã lưu |
| Chuyển A → B → A hoặc đổi người duyệt | Bỏ phản hồi từ lần mở trước. Chỉ cập nhật hồ sơ của lần chọn và người xem hiện tại |
| Vào tổng quan lần đầu, chưa có lựa chọn | Giữ quy tắc mặc định của giao diện hiện hành. Đây là trường hợp không có yêu cầu mở một ID cụ thể |

[Hàm chọn hồ sơ](../../frontend/src/app/selection.ts) phân biệt thiếu ID bắt buộc với chưa có lựa chọn. [App](../../frontend/src/app/App.tsx) kiểm tra trước khi gọi API và trước khi lưu `mp-document`. [Biểu mẫu duyệt](../../frontend/src/features/assessment/index.tsx) dùng báo cáo đã đối chiếu khi mở, tránh gọi GET chi tiết hai lần. Khi tải lại sau lưu hoặc nhập lịch sử, biểu mẫu kiểm tra danh tính phản hồi.

## 3. Bằng chứng hồi quy

[Ca F2](../../tests/e2e/dashboard.spec.cjs#L32) chạy với người xem riêng `QA-F2`. [Máy chủ thử](../../backend/scripts/ui_test_server.py#L192) đọc bảng `exposure` của kho giả, nối với báo cáo theo SHA. Đường dẫn kiểm tra chỉ tồn tại trên máy chủ thử. Dữ liệu đối chứng AAA và BBB có SHA khác nhau.

| Thời điểm | Doanh nghiệp đã xem trong SQLite giả |
|---|---|
| Trước khi vào trang | Không có |
| Mở đúng BBB bằng liên kết duyệt | Chỉ BBB, đúng một GET chi tiết |
| Đổi hash và tải lại mỗi biến thể lỗi trên hai tuyến | Vẫn chỉ BBB |
| Người dùng chủ động về tổng quan | Vẫn chỉ BBB, lựa chọn và màn hình trở lại BBB |

Số tình huống lỗi bằng 2 tuyến × 3 dạng ID × 2 cách điều hướng. [Bộ điều hướng](../../tests/e2e/navigation.spec.cjs) bổ sung 9 ca. Playwright chủ động đảo thứ tự trả lời, mô phỏng HTTP 403, đổi ID, lượt và kiểm tra tham số người xem của từng GET khi đổi phiên. Đối chứng chuyển lượt dùng phản hồi mô phỏng. Bộ dashboard cũng mở hai lượt khác ID qua tác vụ DTI trên kho giả.

Một lượt thử mở danh sách ban đầu thất bại khi có nhiều lượt. Danh sách hiện lượt mới nhất thay vì lượt chứa hồ sơ từng xem. Đã sửa cách chọn lượt, lưu sẵn AAA làm đối chứng, xác nhận không tải ngầm AAA rồi chủ động mở BBB. [Reporter](../../tests/e2e/required.cjs) đã loại ngoại lệ lỗi dự kiến cho F2, từ chối bỏ qua hoặc đánh dấu lỗi dự kiến và yêu cầu cả hai nhóm F2, navigation khi chạy CI.

## 4. Kiểm tra cuối

Thực hiện cục bộ trên Windows với Node 22.23.2 và Python 3.11. Mốc `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9` có thay đổi chưa commit từ các giai đoạn trước. Dùng bản sao chỉ chứa mã cần thiết và fixture, không sao chép kho vận hành hoặc môi trường OCR. Dựng ứng dụng và sinh hợp đồng trong bản sao riêng. Windows chặn thao tác của npm trong sandbox nên đã chạy lại bằng quyền được duyệt trên bản sao.

| Kiểm tra | Kết quả |
|---|---|
| TypeScript, Vite và 2 unit test hiện có | Đạt |
| Chrome headless trên máy chủ thử cổng 8071 | 16/16 đạt, không bỏ qua, không còn xfail F2 |
| Backend trên bản sao sạch | 123 đạt, 1 xfail F1 đã biết, 3 bỏ qua do thiếu V8, worker CPU và lô GPU. Có cảnh báo tương thích TestClient và httpx |
| OpenAPI, schema duyệt và TypeScript sinh lại | Khớp từng byte với bản trong dự án. Hai lockfile giữ nguyên |
| Ruff, Prettier cho tệp liên quan và Git diff | Đạt |

Tái hiện trong bản sao sạch đã có cache dependency. Chạy từ thư mục gốc bản sao với cổng 8071 trống.

```powershell
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
$env:CI = "1"
Push-Location backend
uv sync --locked --all-packages --offline
.\.venv\Scripts\ruff.exe check --no-cache api dti bridge scripts tests
.\.venv\Scripts\ruff.exe format --check --no-cache api dti bridge scripts tests
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli openapi
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider -q -rsx --basetemp="../test-$([guid]::NewGuid())" --junitxml="../backend.xml"
Pop-Location
Push-Location frontend
npm.cmd ci --offline --no-audit --no-fund
npm.cmd run contract
npm.cmd run test:unit
npm.cmd run build
npm.cmd test
Pop-Location
```

Bằng chứng cục bộ tại `.tmp/gd12-ea39eae/backend.xml` và `.tmp/gd12-ea39eae/clean/.tmp/playwright/5492b82f-1f75-4449-a793-8fadfae1b665/`, gồm ảnh `F2.png` và ảnh các tab. Không đưa kho tạm vào Git.

## 5. Phạm vi và bàn giao

Hai subagent phụ trách đối chứng F2 cùng reporter và các ca điều hướng bất đồng bộ. Technical Lead sửa luồng chọn hồ sơ, thêm cách quan sát SQLite giả, tích hợp và chạy kiểm thử. Đã bổ sung đối chứng khác lượt và kiểm tham số người xem theo góp ý. Reviewer độc lập rà lại mã tĩnh và kết luận **PASS cho F2 GĐ1.2**.

- **Giới hạn T01.** [Dashboard v1](../../backend/api/src/report_app/routes/v1/__init__.py#L68) hiện trả toàn bộ danh sách. Khi chuyển sang API phân trang cần tra cứu trực tiếp theo quyền trước khi kết luận ID không tồn tại. Chưa nghiệm thu toàn bộ 1B, T01 hoặc cơ chế phân quyền mới. Bỏ phản hồi muộn không hoàn tác một GET hợp lệ đã được server xử lý trước khi đổi trang.
- **Triển khai.** Chưa phát hành hoặc thay `frontend/dist` vận hành. Bản sửa không cần đổi schema. Để quay lui bản thử, dừng máy chủ thử và bỏ sử dụng bản dựng tạm. Bản trước còn F2 nên không dùng để duyệt liên kết có ID chưa xác minh.
- **Tiếp theo.** F1 vẫn mở. Chưa áp dụng migration, sửa dữ liệu lịch sử, chạy GPU hoặc đo accuracy. Không commit hay push.
