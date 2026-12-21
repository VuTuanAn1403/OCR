# GĐ0 · Bộ thử cô lập và số đo trước refactor

[Kiến trúc A](00_MASTER_PLAN.md) · [Lộ trình](07_REFACTOR_ROADMAP.md) · [Điều kiện nghiệm thu](08_TEST_AND_ROLLBACK_PLAN.md) · [Phân công](09_AI_TEAM_ASSIGNMENTS.md)

**Kết luận của Technical Lead.** Đạt mục tiêu GĐ0 trên Windows. Đã tái hiện F1 và F2 bằng dữ liệu tổng hợp, có đối chứng lịch sử, đo được chi phí truy vấn và chạy lại từ một bản sao không có kho vận hành. Hai lỗi còn tồn tại trong sản phẩm. Chưa triển khai GĐ1 hoặc phê duyệt phát hành.

## 1. Điều gì đã được kiểm chứng?

| Tình huống | Kết quả quan sát | Kiểm tra cần đổi khi sửa ở GĐ1 |
|---|---|---|
| **F1 · Ghi JSON của B thất bại sau commit SQLite** | [Ca tiêm lỗi](../../backend/api/tests/test_phase0.py#L151) giữ A hợp lệ. Manifest có 1 ID, SQLite, danh sách và JSON xuất đều có 2 ID. Đường ghi nằm ở [App.import_one](../../backend/api/src/report_app/services/__init__.py#L264) | Bỏ đánh dấu lỗi dự kiến. Khi chưa khôi phục được B, mọi đường chỉ được thấy A. Kiểm lại sau hai lần khởi động |
| **F2 · Liên kết duyệt có ID không tồn tại** | [Playwright](../../tests/e2e/dashboard.spec.cjs#L32) mở đúng BBB trước. Khi mở ID lạ, URL vẫn mang ID lạ nhưng giao diện mở AAA, lưu lựa chọn AAA và GET chi tiết AAA với người xem QA-F2 thành công. Không có POST | Giữ đối chứng BBB. Thay kiểm tra biểu hiện lỗi bằng kiểm tra không mở AAA, không đổi lựa chọn và không ghi exposure nhầm |
| Lịch sử | Hai biến thể kho 001 đều giữ nguyên lịch sử qua xuất và hai lần mở lại dịch vụ. Revision lượt là 4, không có lỗi khóa ngoại | Dùng lại khi thử migration và quay lui. Bổ sung kiểm tra ngắt tiến trình thật ở GĐ1 |

F1 chỉ được phép thất bại do ngoại lệ riêng [PartialPublication](../../backend/api/tests/test_phase0.py#L220). Chạy thêm với `--runxfail` cho 3 đạt và đúng 1 lỗi F1, mã thoát 1. F2 chỉ đánh dấu lỗi dự kiến sau khi xác nhận đầy đủ biểu hiện lỗi. [Reporter](../../tests/e2e/required.cjs) tách F2 khỏi số ca đạt dù Playwright mặc định gộp vào tổng. [GET chi tiết](../../backend/api/src/report_app/services/__init__.py#L299) có logic ghi exposure. Chưa truy vấn trực tiếp bảng này trong lượt trình duyệt F2.

## 2. Kho thử và ranh giới

- [Fixture backend](../../backend/api/tests/test_phase0.py) dùng DB 001 tạm, hai tài liệu A và B, hai lượt, một SHA lặp, 18 chỉ báo, điểm trống và 0, hai dẫn chứng, vùng chép tay và cảnh báo. Hai người chấm mù và người phân xử dùng ba mã riêng. Hàng đợi chạy đồng bộ để hủy đúng sau A. Chưa thử tranh chấp đồng thời hoặc mất điện thật.
- [Máy chủ E2E](../../backend/scripts/ui_test_server.py) dùng FastAPI, SQLite và DTI thật trên 10 báo cáo giả cùng một nguồn để phân tích lại. PyMuPDF tạo PDF thử trong thư mục tạm. Bridge dùng phản hồi tổng hợp. Chặn chạy OCR, upload và đăng ký nguồn bên ngoài. [Trình duyệt](../../tests/e2e/synthetic.cjs) kiểm tra dấu hiệu máy chủ trước khi mở giao diện và chỉ cho phép tài nguyên tại máy chủ thử.
- [CLI OpenAPI](../../backend/api/src/report_app/cli.py#L74) dùng Settings cô lập với thư mục tạm. [Test hợp đồng](../../backend/tests/test_contracts.py) kiểm đường dẫn giả và đối chiếu từng byte. Lệnh CLI vẫn ghi tệp hợp đồng khi được gọi, nên lần xác minh thực hiện trên bản sao.
- [Số đo](../../backend/scripts/phase0_baseline.py) dùng kho tối giản riêng. Không gọi OCR, tải PDF hoặc đọc kho dữ liệu của người vận hành.

## 3. Kết quả chạy

Mốc mã là `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9` cùng thay đổi GĐ0 chưa commit. Môi trường Windows, Python 3.11.16, SQLite 3.53.1, Node 22.23.2, npm 10.9.8, Playwright 1.66.0 và Chrome 159.0.8154.108.

| Phép kiểm | Kết quả |
|---|---|
| Backend trong workspace | 88 đạt, 1 lỗi dự kiến F1. Chủ động loại 3 ca phụ thuộc cài đặt OCR hoặc dữ liệu GPU cục bộ |
| Backend trên bản sao sạch | 76 đạt, 1 lỗi dự kiến F1, 3 bỏ qua do thiếu môi trường V8, worker CPU thật và lô GPU. Không có ca GĐ0 bắt buộc nào bị bỏ qua |
| CLI và hợp đồng | OpenAPI, schema duyệt và kiểu TypeScript sinh lại giống từng byte. Hai lockfile không thay đổi. Chạy riêng OpenAPI không tạo `backend/data` |
| Frontend | 2 unit test đạt. TypeScript và Vite build thành công. Chrome trên cả hai bản đều có 6 đạt, 1 lỗi dự kiến F2, 0 bỏ qua |
| Kiểm tra chất lượng mã | Ruff check và format check đạt. Kiểm cú pháp YAML và chạy phần kiểm JUnit cục bộ. Chưa chạy GitHub Actions từ xa |
| Thử bỏ ca bắt buộc | [Workflow](../../.github/workflows/verify.yml) từ chối khi giả lập thiếu một ca hoặc có phần tử skipped rỗng. Chạy E2E chỉ chọn sơ đồ khi CI bật trả mã 1 vì thiếu sáu ca |

**Phạm vi bản sao sạch.** Sao chép có chọn lọc 107 tệp nguồn, cấu hình, hợp đồng và test cần cho ứng dụng, gồm các tệp GĐ0 mới. Không mang theo `.env`, thư mục OCR, DB vận hành, môi trường Python hay node_modules. Cài lại bằng lockfile, dùng bộ nhớ đệm gói trên máy. Đây là thư mục mới trên cùng máy Windows. Bộ test cấu hình đội AI có sẵn nhưng chưa được Git theo dõi chỉ chạy ở workspace, giải thích chênh lệch 12 ca đạt.

## 4. Mức nền trước tối ưu

Mỗi cỡ có một lượt, mỗi hồ sơ có 18 điểm máy và một quyết định. Đo riêng dashboard toàn lượt và lần mở lại một hồ sơ với cùng người xem. Mỗi đường gọi được làm nóng một lần, sau đó lấy trung vị năm lần bằng TestClient trong tiến trình. Hai cột cuối so workspace với bản sao sạch.

| Hồ sơ | API | SELECT | Hàng SQL trả về | Byte HTTP | Thời gian HTTP, ms | Giữ giao dịch ghi, ms |
|---:|---|---:|---:|---:|---:|---:|
| 10 | Dashboard | 25 | 31 | 36.250 | 16,221 / 22,497 | 0 / 0 |
| 100 | Dashboard | 205 | 301 | 93.220 | 44,983 / 49,736 | 0 / 0 |
| 1.000 | Dashboard | 2.005 | 3.001 | 662.920 | 280,045 / 280,876 | 0 / 0 |
| 10 | Chi tiết | 5 | 2 | 4.436 | 10,095 / 12,980 | 0,460 / 0,661 |
| 100 | Chi tiết | 5 | 2 | 4.436 | 11,473 / 13,174 | 1,029 / 1,213 |
| 1.000 | Chi tiết | 5 | 2 | 4.436 | 20,644 / 24,961 | 9,131 / 9,918 |

**Kết luận.** Dashboard hiện dùng `5 + 2N` SELECT và nhận `1 + 3N` hàng với bộ dữ liệu này. Đầu dò đếm hàng SQLite trả về Python, không đo số hàng SQLite quét nội bộ. Thời gian ghi tính từ sau khi lấy khóa BEGIN IMMEDIATE đến sau commit, loại thời gian chờ khóa. Mẫu xem lại có exposure từ lần làm nóng. Độ trễ bao gồm chi phí đầu dò, không đại diện mạng hay lần ghi đầu.

**Ngưỡng so sánh kỹ thuật đề xuất trước GĐ4.** Trước mỗi phép so, giữ cùng máy, phiên bản thư viện, kích thước dữ liệu và chế độ cache. So riêng danh sách toàn lượt và trang cố định 10 hồ sơ. Khi tăng từ 100 lên 1.000 hồ sơ với cùng một trang, số SELECT không tăng theo N, số hàng trả về chỉ phụ thuộc kích thước trang và phần tổng hợp. Đối chiếu thêm kế hoạch truy vấn để phát hiện đọc toàn bộ lịch sử. Nếu trung vị độ trễ hoặc thời gian giữ giao dịch ghi tăng trên 20% ở cùng cỡ dữ liệu và cùng chức năng trong hai lần đo liên tiếp, điều tra trước khi chuyển bước. Ngưỡng 20% là đề xuất của Lead, chưa phải cam kết hiệu năng.

## 5. Bốn tab MP và cách chạy lại

| Tab | Điểm đối chiếu trên nguồn tổng hợp | Ảnh chụp |
|---|---|---|
| Tổng quan | 18 chỉ báo, báo cáo AAA, mở trang và duyệt, tải tệp, kiểm chiều rộng 390 px | `mp-dashboard.png`, `mp-review.png`, `mp-mobile.png` |
| Kiểm định | Kiểm chứng nguồn, chỉ số trống khi không có GT, hai gói mù và một phân xử | `mp-checks.png`, `mp-table35.png` |
| Phân đoạn | Phân trang, lọc thực thể, tìm ERP, trở về đúng vùng ở trang 24 | `mp-segments.png` |
| Thang điểm | Chọn tập tham chiếu, xem trước, chốt và tính lại trọng số | `mp-weights.png` |

Đối chiếu [dashboard](../../tests/e2e/dashboard.spec.cjs) và [các tab](../../tests/e2e/tabs.spec.cjs). Hai bản dựng có kích thước CSS khác nhau. 10/11 ảnh chụp trùng hash, riêng `mp-checks.png` khác. Các kiểm tra chức năng đều đạt ngoài F2. Chưa xác nhận giao diện giống nhau đến từng điểm ảnh.

**Lệnh chạy lại trên bản sao thử Windows** từ thư mục gốc có Chrome và cổng 8071 trống. Lệnh sinh hợp đồng và npm ci chỉ dùng ở bản sao mới. Các ca cục bộ tùy chọn có thể truy cập môi trường OCR nếu có, nên chỉ chạy bộ thử đầy đủ trong bản sao không chứa nguồn thật.

```powershell
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
$env:CI = "1"
Push-Location backend
uv sync --locked --all-packages
uv run --locked ruff check api dti bridge scripts tests
uv run --locked ruff format --check api dti bridge scripts tests
uv run --locked python -B -X utf8 -m pytest -q -rxs -p no:cacheprovider
uv run --locked python -B -X utf8 -m report_app.cli openapi
uv run --locked python -B -X utf8 scripts/phase0_baseline.py
Pop-Location
Push-Location frontend
npm.cmd ci
npm.cmd run contract
npm.cmd run test:unit
npm.cmd run build
npm.cmd test
Pop-Location
```

Để tái hiện riêng F1, chạy `uv run --locked python -B -X utf8 -m pytest api/tests/test_phase0.py --runxfail -q` từ backend trong kho thử. Ở mốc này lệnh phải trả mã 1 với đúng sai lệch F1.

## 6. Bằng chứng và bàn giao

- **Tệp cục bộ** trong `.tmp/gd0-3d46a2/` gồm `pytest.xml`, `backend.xml`, `clean-f1.log`, `e2e-03.log`, `clean-ui.log`, `e2e-negative-required.log`, `metrics.json` và `clean-metrics.json`. Ảnh ở `.tmp/playwright/1c4b2bd3-6675-4dfd-937a-b571313f07c6/` và `.tmp/gd0-3d46a2/clean/.tmp/playwright/260b9a75-a567-48a6-8214-32b3e7546761/`. Các tệp tạm không được Git theo dõi.
- **Review độc lập.** Sau ba subagent triển khai, reviewer chỉ đọc đã đối chiếu mã và bằng chứng, kết luận APPROVE cho phạm vi GĐ0 đã rà. Lead kiểm riêng cài sạch, phép thử âm CI và số đo lặp lại. Chưa có kết quả Linux hoặc CI từ xa. Có cảnh báo deprecation của Starlette TestClient với httpx. Không đổi dependency trong GĐ0.
- **Hoàn tác.** Dừng bộ thử và máy chủ trên cổng 8071. Nếu buộc dừng trên Windows có thể còn thư mục tạm chứa dữ liệu giả. Không phục hồi đè lên kho vận hành.
- **Giới hạn.** Không chạy GPU, không dùng GT, không đánh giá accuracy. Không thay schema, thuật toán OCR hoặc DTI, hành vi duyệt sản phẩm hoặc lockfile. Chưa kiểm migration, phục hồi thật hay quyền ghi R02. Bước kế tiếp cần phê duyệt riêng cho GĐ1.
