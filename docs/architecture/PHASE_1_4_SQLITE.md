# GĐ1.4 · Quyền ghi duy nhất và hiệu năng SQLite

**VERIFIED trên Windows với dữ liệu giả.** Một chủ kho giữ quyền khởi tạo, phục hồi và ghi. Trên một lượt 1.000 hồ sơ đã làm nóng, dashboard giảm từ 3.008 xuống 9 câu SELECT. Kiểm thử riêng với người xem mới ghi nhận trung vị 2,259 ms từ lúc bắt đầu câu lệnh ghi đến khi commit xong. Chưa phát hành, chưa áp dụng migration cho DB vận hành.

[Kiến trúc backend](02_BACKEND_ARCHITECTURE.md) · [Quy tắc công bố GĐ1.3](PHASE_1_3_PUBLICATION.md) · [Lộ trình](07_REFACTOR_ROADMAP.md) · [Nghiệm thu](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Cách sử dụng trên một máy

Chạy một tiến trình FastAPI cho mỗi kho. Các tab trình duyệt dùng chung tiến trình này. Khi server đang giữ kho, một CLI khởi tạo `App` riêng sẽ bị từ chối, kể cả lệnh `documents` vì khởi động có bước phục hồi. Nếu cần dùng CLI đó, dừng server bình thường và đợi job kết thúc. Không xóa tệp khóa để giành quyền ghi. Lệnh `openapi` dùng kho tạm, còn `reconcile` vẫn yêu cầu kho thử ngoại tuyến.

| Thời điểm | Cơ chế |
|---|---|
| Nhận quyền | [StoreOwner](../../backend/api/src/report_app/persistence/owner.py) lấy hai khóa hệ điều hành tại `DATA_ROOT/.dti-owner.lock` và `<DATABASE_PATH>.owner.lock`. Trùng một trong hai tài nguyên là đủ để từ chối. Nếu lấy khóa thứ hai thất bại, khóa thứ nhất được nhả. |
| Khởi động | [App](../../backend/api/src/report_app/services/__init__.py) gắn quyền vào bản cấu hình riêng. [init](../../backend/api/src/report_app/persistence/__init__.py) chuẩn bị thư mục, bật WAL và tạo schema 001 trong một giao dịch. Sau đó mới phục hồi lượt DTI. [FastAPI](../../backend/api/src/report_app/main.py) phục hồi job trước khi nhận yêu cầu. |
| Ghi thông thường | Mọi giao dịch ghi qua `connection` cần chủ hợp lệ. SQLite điều phối các luồng ghi trong cùng tiến trình. Giao dịch đọc dùng `query_only`. Kết nối của chủ có thể hoàn tất WAL khi đóng, tránh để công cụ đối soát nhận nhầm kho còn bận. |
| Dừng | FastAPI dừng hàng đợi trước khi đóng dịch vụ. Chủ kho chặn giao dịch mới khi đóng và chờ giao dịch đang giữ quyền kết thúc. Cấu hình của dịch vụ đã đóng không thể dùng quyền của lần mở sau. |
| Tiến trình chết | Hệ điều hành giải phóng khóa. Tệp khóa có thể còn nguyên. Chủ kế tiếp thử phục hồi lượt đủ căn cứ và đánh dấu job `RUNNING` hoặc `QUEUED` bị gián đoạn thành `FAILED` khi FastAPI khởi động. Job đã thành công giữ nguyên. Không tự chạy lại OCR. |

[CLI](../../backend/api/src/report_app/cli.py) và [localize_archive --apply](../../backend/scripts/localize_archive.py) cùng tuân thủ khóa. Công cụ cập nhật đường dẫn giữ quyền từ trước khi chuẩn bị thư mục và đọc SQLite đến hết sao lưu và cập nhật. GĐ1.4 chỉ thử phản ví dụ tranh quyền của công cụ này trên thư mục giả.

## 2. Vì sao giảm được thời gian chờ?

- **Dashboard** đọc các quyết định theo thứ tự revision rồi ghép với hồ sơ thuộc lượt đã xác minh. [catalog_rows](../../backend/api/src/report_app/persistence/__init__.py) bỏ ba truy vấn lặp cho mỗi hồ sơ. Số truy vấn còn phụ thuộc số lượt và bản xuất. Chi phí đọc lịch sử vẫn tăng theo số quyết định.
- **Xem chi tiết và duyệt** dùng giao dịch trì hoãn lấy khóa ghi. Kiểm hồ sơ, lịch sử và quyền chấm mù trước khi ghi trong cùng giao dịch. Nếu giao dịch khác đã thay đổi dữ liệu và SQLite từ chối nâng quyền ghi, API trả 409 và hủy giao dịch. Người dùng cần tải lại trước khi thử lại. Xung đột có thể đến từ một thao tác ghi khác trong cùng DB.
- **Tính toàn vẹn F1** vẫn yêu cầu kiểm dấu đóng, danh sách ID, manifest, nhật ký, đường dẫn và nội dung tệp. [VerifiedContent](../../backend/api/src/report_app/persistence/publication.py) nhớ tối đa 4.096 kết quả hợp lệ theo hash của hàng SQLite, JSON, gzip và thông tin cấu hình liên quan. Mỗi giao dịch vẫn đọc lại byte và tính hash. Quyền truy cập và kết quả công bố của cả lượt không được lưu qua giao dịch.
- **Giới hạn** là vẫn phải đọc mọi hồ sơ trong lượt. Khi còn nhiều lượt, nhiều bản Excel hoặc tệp dẫn chứng lớn, cần đo thêm. Các phép đo dưới đây không bao gồm bản xuất, khởi động lạnh, GPU hay truy cập qua mạng.

## 3. Đo trước và sau

[phase0_baseline.py](../../backend/scripts/phase0_baseline.py) chạy trên Windows, Python 3.11.16 và SQLite 3.53.1. Mỗi cỡ có một lượt DTI, mỗi hồ sơ có 18 chỉ báo và một quyết định. Đơn vị thời gian là ms, lấy trung vị năm lần sau một lần làm nóng. Phép so dùng lại cùng người xem, dẫn chứng rỗng và cùng môi trường cô lập. Mốc trước được đo lại từ mã GĐ1.3 ở đầu đợt.

| Hồ sơ | SELECT dashboard trước → sau | Dashboard trước → sau | Chi tiết trước → sau | Khoảng ghi khi xem lại trước → sau |
|---:|---:|---:|---:|---:|
| 10 | 38 → 9 | 18,111 → 15,661 | 17,585 → 13,075 | 10,129 → 0,030 |
| 100 | 308 → 9 | 122,215 → 59,406 | 119,064 → 43,155 | 109,971 → 0,033 |
| 1.000 | 3.008 → 9 | 1.255,787 → 541,444 | 973,689 → 336,683 | 966,130 → 0,049 |

Trước tối ưu, phép đo bắt đầu sau `BEGIN IMMEDIATE`. Sau tối ưu, phép đo bắt đầu ngay trước lệnh thay đổi đầu tiên, gồm cả thời gian chờ nếu có. Cả hai dừng sau commit. Khi xem lại, `INSERT OR IGNORE` gặp khóa đã tồn tại. **0,049 ms chỉ áp dụng cho lần xem lặp này.**

### Kiểm tra có ghi hàng mới

Dùng `--fresh-viewers --evidence-rows 100` để tạo 100 dòng dẫn chứng tổng hợp mỗi hồ sơ và một người xem khác nhau mỗi lần. Công cụ xác nhận DB chứa sáu hàng exposure sau một lần làm nóng và năm lần đo. Dẫn chứng lặp cùng mẫu giữa các hồ sơ. Không suy ra tốc độ trên tài liệu thật từ số này.

| Hồ sơ | Dashboard (ms) | Chi tiết (ms) | Từ lệnh ghi mới đến hết commit (ms) |
|---:|---:|---:|---:|
| 10 | 14,796 | 14,342 | 1,339 |
| 100 | 74,948 | 51,020 | 1,518 |
| 1.000 | 563,181 | 329,240 | 2,259 |

## 4. Kiểm thử và review

[Kiểm thử chủ kho](../../backend/api/tests/test_store_owner.py) và [kiểm thử SQLite](../../backend/api/tests/test_sqlite_performance.py) bổ sung 14 ca. Các phép kiểm dựa trên trạng thái dữ liệu và thứ tự sự kiện, không dùng ngưỡng tốc độ phụ thuộc cấu hình máy.

| Tình huống | Kết quả quan sát |
|---|---|
| Hai tiến trình cùng kho, một tiến trình có job đang chạy | Tiến trình sau bị chặn trước khi mở SQLite. Job của chủ đang chạy không bị phục hồi nhầm. |
| Dừng tiến trình chủ và mở lại hai lần | Trigger thử ghi nhận đúng một lần chuyển trạng thái mỗi job bị gián đoạn. Khóa ngoại và kiểm tra toàn vẹn đạt. |
| Dừng tiến trình giữa các câu tạo bảng 001 | Không còn một phần schema đã commit. Hai lần mở kế tiếp đều dùng được. |
| Hai yêu cầu HTTP cùng `row_version` | Một HTTP 200, một HTTP 409, đúng một quyết định, một revision và một người được ghi nhận đã xem. |
| Phân công chấm mù khi đang mở chi tiết | Phân công có thể commit trong lúc yêu cầu xem đang đọc. Yêu cầu xem bị từ chối, không tạo exposure. |
| Đổi JSON hoặc gzip cùng kích thước và mốc sửa, sửa hàng SQLite hoặc cấu hình manifest | Hệ thống phát hiện sai lệch sau khi đã làm nóng cache, ẩn cả lượt và không ghi nhận người xem. |

Ba subagent thực hiện khóa chủ kho, kiểm thử đồng thời và chuyển các fixture cũ sang vòng đời một chủ. Technical Lead tích hợp, tối ưu và kiểm thử động. Reviewer độc lập tìm thấy đường `--apply` lấy khóa quá muộn và lưu ý sai khác giữa người xem cũ và mới. Đã sửa thứ tự, thêm ca hồi quy và bổ sung phép đo. **Reviewer PASS sau khi rà lại mã tĩnh.**

## 5. Bàn giao và tái hiện

Mốc Git là `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Thư mục làm việc có thay đổi từ các đợt trước. Phạm vi mới gồm khóa, kết nối và kiểm công bố, vòng đời App/FastAPI/CLI, công cụ đường dẫn, đo hiệu năng, kiểm thử, điều kiện CI và tài liệu. Không thay schema, dependency, lockfile, giao diện hoặc hợp đồng API.

| Nhóm | Kết quả cuối cục bộ |
|---|---|
| Backend trên bản sao cô lập | 175 đạt, 3 bỏ qua do thiếu môi trường V8, GPU smoke và worker CPU. Không có lỗi hay xfail. Còn cảnh báo Starlette về httpx. |
| 14 ca mới trong tổng backend | Chạy thêm ba lượt riêng, cả ba đạt 14/14. |
| [Điều kiện CI](../../.github/workflows/verify.yml) | 12 tên bắt buộc xuất hiện đúng một lần và đạt trong JUnit. Chưa chạy GitHub Actions. |
| Kiểm cấu hình Codex trong thư mục gốc của dự án | 12 đạt, chạy riêng vì dùng tài liệu và cấu hình đội ngũ cục bộ. |
| Ruff, OpenAPI, schema và TypeScript | Lint và định dạng đạt. Ba tệp sinh và hai lockfile khớp từng byte. |
| Frontend | 2 ca đơn vị và 16 ca Playwright đạt. TypeScript và Vite build thành công. |

Lệnh dưới đây chạy từ gốc một bản sao **chỉ chứa mã nguồn** có sẵn bộ nhớ đệm phụ thuộc, không kèm dữ liệu, môi trường cũ hoặc `.env`. Dùng thư mục mới cho mỗi lần chạy. Tất cả lệnh kiểm cuối trả mã 0.

```powershell
Push-Location backend
$env:DATA_ROOT = "$PWD/synthetic-default"
uv sync --locked --all-packages --offline
.\.venv\Scripts\ruff.exe check --no-cache api dti bridge scripts tests
.\.venv\Scripts\ruff.exe format --check --no-cache api dti bridge scripts tests
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli openapi
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider --basetemp="../test-$([guid]::NewGuid())" -q --tb=short -rsx --junitxml="../final.xml"
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider -q api/tests/test_store_owner.py api/tests/test_sqlite_performance.py
.\.venv\Scripts\python.exe -B -X utf8 scripts/phase0_baseline.py
.\.venv\Scripts\python.exe -B -X utf8 scripts/phase0_baseline.py --fresh-viewers --evidence-rows 100
Pop-Location
Push-Location frontend
npm.cmd ci --offline --no-audit --no-fund
npm.cmd run contract
npm.cmd run test:unit
npm.cmd run build
npm.cmd test
Pop-Location
```

Bằng chứng cục bộ trong `.tmp/gd14-272223bf/` gồm `before.json`, `final.json`, `fresh.json`, `final.xml`, `race-1.xml` đến `race-3.xml`, `team.xml` và `clean/.tmp/playwright/a57d89cd-0fb5-4fd0-9da4-f270a1114213/`. Dữ liệu thử và kết quả tạm không đưa vào Git.

## 6. Giới hạn và bước tiếp theo

- **Phạm vi khóa** là một kho cục bộ và các ứng dụng cùng dùng giao thức khóa. SQLite client bên ngoài, bản cũ bỏ qua khóa hoặc hai cấu hình khác cả thư mục dữ liệu lẫn DB nhưng dùng chung đường dẫn xuất có thể vượt ngoài phạm vi bảo vệ. Chưa kiểm POSIX, ổ mạng hay mất điện.
- **Trước triển khai** cần chặn bản cũ mở trực tiếp kho mới, kiểm quyền đọc theo SHA và diễn tập sao lưu đồng bộ. Trên kho giả, dừng tiến trình ghi, kiểm WAL đã hoàn tất, sao lưu SQLite cùng thư mục JSON, dẫn chứng, nhật ký, trọng số và bản xuất. Phục hồi sang thư mục mới rồi đối chiếu ID, revision, lịch sử, exposure, khóa ngoại và hash qua hai lần mở. Chỉ xét migration lịch sử sau khi có bằng chứng và phê duyệt riêng.
- **Quay lui đợt thử** bằng cách dừng máy chủ thử, giữ bằng chứng và bỏ sử dụng bản dựng tạm. GĐ1.4 chưa thay DB vận hành hay công nhận lại `r2b02_v31`. Chưa nghiệm thu toàn bộ T02, T03, T07, R02 hoặc GĐ1. Không chạy OCR thật, GPU hay đo accuracy. Không commit hoặc push.
