# GĐ1.3 · Công bố hồ sơ và bản xuất nhất quán

**VERIFIED trên dữ liệu giả.** Bản sửa F1 chặn việc mở, duyệt và xuất một lượt DTI khi SQLite và kho tệp không khớp. Đã thử dừng tiến trình đột ngột và mở lại hai lần. Chưa phát hành, chạy migration hay mở DB vận hành cho đợt kiểm thử này.

[Kiến trúc A](00_MASTER_PLAN.md) · [Đối soát lịch sử](PHASE_1_1_RECONCILIATION.md) · [F2](PHASE_1_2_F2.md) · [Điều kiện nghiệm thu](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Khi nào người dùng được xem kết quả?

Trước đây, một hàng trong `reports` có thể tồn tại dù việc ghi JSON thất bại. Nay **cả lượt** phải có dấu đóng trong `closed_runs` và vượt qua phép đối chiếu. Nếu một hồ sơ bị hỏng sau công bố, danh sách ẩn cả lượt đó. Lượt khác còn hợp lệ vẫn dùng được. Các đường gọi trực tiếp cho hồ sơ đã tồn tại nhưng không đạt kiểm tra trả HTTP 409 trước khi ghi nhận lượt xem hay quyết định duyệt.

```mermaid
flowchart TD
    A["Ghi danh sách nguồn và thông tin lượt vào .pending"] --> B["Ghi dẫn chứng và JSON trước khi commit từng hồ sơ"]
    B --> C["Ghi kết quả từng nguồn, manifest và nhật ký"]
    C --> D{"Khớp với SQLite và đủ nguồn?"}
    D -->|Có| E["Commit dấu đóng trong closed_runs"]
    D -->|Không| F["Giữ lại để đối soát, ẩn cả lượt"]
    E --> G{"Đọc lại có còn khớp?"}
    G -->|Không| F
    G -->|Có| H["Cho phép xem và duyệt"]
    G -->|Có| I["Xuất theo phiên bản đã kiểm tra"]
```

- [App.analyze và import_one](../../backend/api/src/report_app/services/__init__.py) lưu từng hồ sơ. Nếu ghi JSON lỗi, giao dịch hồ sơ đó bị hủy. [staged_files](../../backend/api/src/report_app/services/publication.py) chỉ chuyển tệp khớp nội dung vừa ghi sang `.unpublished` sau khi xác minh chưa có hàng đã commit. Các hồ sơ thành công trước đó được giữ lại.
- [finish và recover](../../backend/api/src/report_app/services/publication.py) đối chiếu danh sách nguồn, kể cả số lần lặp. Khi nguồn lỗi hoặc bị hủy, kết quả phải ghi nhận các nguồn này. Một lượt đã đóng có thể công bố phần thành công kèm danh sách lỗi. Điều kiện công nhận tự động một lượt lịch sử vẫn theo quy trình đối soát riêng.
- [published_ids và verify_run](../../backend/api/src/report_app/persistence/publication.py) so tập ID, JSON từng hồ sơ, manifest, nhật ký, trọng số, cấu hình, trường cần để xem chi tiết và dẫn chứng nén. Hồ sơ mới lưu thêm SHA-256 của tệp dẫn chứng. Hồ sơ cũ thiếu hash này vẫn phải đọc được và đạt kiểm tra cấu trúc. Kết quả được dùng lại trong phạm vi giao dịch. [Dashboard](../../backend/api/src/report_app/routes/v1/__init__.py) đọc lượt, hồ sơ và bản xuất trong cùng giao dịch SQLite.
- [export](../../backend/api/src/report_app/exports/__init__.py) dựng bản xuất theo phiên bản và lịch sử duyệt ngoài khóa ghi. Trước khi đổi tên thư mục và đăng ký, hệ thống lấy khóa ghi, kiểm lại dữ liệu nguồn và hash các tệp. Nếu phiên bản đổi, thao tác dừng và giữ bản hợp lệ trước đó.
- [Kiểm tra bản xuất](../../backend/api/src/report_app/exports/integrity.py) và [đối soát ngoại tuyến](../../backend/api/src/report_app/reconciliation/exports.py) kiểm `export_manifest.json`, `dti_summary.json`, `review_decisions.jsonl` và `dti_report.xlsx`. Tạo lại giá trị kỳ vọng theo phiên bản xuất để so tiêu đề và từng ô của sáu trang tính kể cả khi hash đã được tính lại. Số thực dùng sai số tương đối 1e-14. Phép so này không đánh giá định dạng trình bày Excel. Bản xuất cũ hợp lệ vẫn tra được theo đúng phiên bản.

## 2. Nếu ứng dụng dừng đột ngột

| Điểm dừng trên kho giả | Hành vi đã kiểm tra |
|---|---|
| Sau ghi JSON đầu tiên, trước commit hồ sơ | Tệp còn trên đĩa không làm hồ sơ hiển thị. Chặn xuất lượt thiếu dữ liệu. |
| Sau commit hồ sơ cuối, trước khi gọi `finish` | Khi mở lại, chỉ suy ra thành công nếu các hàng đã lưu khớp đủ danh sách nguồn trong yêu cầu có checksum. |
| Trước ghi manifest, sau ghi tệp tạm, sau đổi tên manifest hoặc sau ghi nhật ký | Hoàn tất từ yêu cầu đã lưu nếu đủ căn cứ. Không ghi đè manifest có nội dung khác. |
| Sau đổi tên thư mục xuất, trước khi đăng ký SQLite | Lần yêu cầu xuất lại kiểm toàn bộ bản hiện có đúng phiên bản rồi đăng ký một lần. Lần sau trả cùng bản. |

[Kiểm thử gián đoạn](../../backend/api/tests/test_publication.py) chạy tiến trình con, gọi `os._exit(79)` tại bảy vị trí, mở lại hai lần và kiểm khóa ngoại cho các trường hợp phục hồi thành công. SQLite và hệ thống tệp vẫn có hai cơ chế ghi riêng. Chưa kiểm mất điện, độ bền sau sự cố ổ đĩa hoặc hai tiến trình cùng sở hữu kho.

**Lưu ý khi mở ứng dụng.** Mã mới có thể ghi khi khởi động nếu tìm thấy lượt chưa đóng có yêu cầu trong `logs/dti/.pending` và xác minh đầy đủ. Không chạy thử bằng cách trỏ vào kho thật. Lượt lịch sử thiếu dấu đóng và thiếu yêu cầu này, gồm trường hợp `r2b02_v31` đã ghi nhận ở GĐ1.0, sẽ bị ẩn. Bảo toàn lịch sử và công nhận sau đối soát bằng đợt migration được phê duyệt riêng. Không tạo dấu đóng thủ công.

## 3. Bằng chứng kiểm thử

Mốc Git trước bàn giao là `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Có thay đổi từ các giai đoạn trước trong thư mục làm việc. Đợt này sửa luồng backend, công cụ đối soát, bộ dữ liệu đo giả, test, CI và tài liệu. Không đổi schema SQLite, hợp đồng API, giao diện, model, PDF, GT, profile hoặc lockfile. Không chạy OCR thật, GPU hay đánh giá accuracy.

| Kiểm tra cục bộ | Kết quả |
|---|---|
| Backend Python 3.11.16, SQLite 3.53.1 | 161 đạt, 3 bỏ qua, 0 lỗi, 0 xfail. Ba ca phụ thuộc môi trường OCR V8, GPU và worker. Có cảnh báo tương thích Starlette TestClient với httpx. |
| [Đối chứng F1](../../backend/api/tests/test_phase0.py) và [quy tắc CI](../../.github/workflows/verify.yml) | Đủ 7 ca bắt buộc trong JUnit, mỗi ca chạy đúng một lần và đạt. Đã bỏ đánh dấu lỗi dự kiến của F1. |
| [Công bố](../../backend/api/tests/test_publication.py) và [bản xuất](../../backend/api/tests/test_publication_exports.py) | 22 và 14 ca, đã tính trong backend. Bao gồm lỗi ghi, thiếu dấu đóng, JSON, gzip hoặc trường cần thiết, sai ô Excel, đổi phiên bản và thử lại. |
| [Đối soát](../../backend/api/tests/test_reconciliation.py) và [CLI](../../backend/api/tests/test_reconciliation_cli.py) | 37 và 11 ca, đã tính trong backend. |
| Ruff, OpenAPI, schema, TypeScript, lockfile | Lint và định dạng đạt. Ba tệp sinh và hai lockfile khớp từng byte với bản làm việc. |
| Frontend Node 22.23.2, Chrome | 2 kiểm thử đơn vị và 16 ca Playwright đạt, gồm hồi quy F2. TypeScript và Vite build thành công. |

Lệnh tái hiện từ gốc **bản sao mã nguồn cô lập** trên Windows có sẵn bộ nhớ đệm phụ thuộc và Chrome. Không sao chép kho vận hành, cấu hình riêng hoặc tệp `.env`. Dùng thư mục mới cho mỗi lần chạy.

```powershell
Push-Location backend
$env:DATA_ROOT = "$PWD/synthetic-default"
uv sync --locked --all-packages --offline
.\.venv\Scripts\ruff.exe check --no-cache api dti bridge scripts tests
.\.venv\Scripts\ruff.exe format --check --no-cache api dti bridge scripts tests
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli openapi
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider --basetemp="../test-$([guid]::NewGuid())" -q --tb=short -rsx --junitxml="../final.xml"
.\.venv\Scripts\python.exe -B -X utf8 scripts/phase0_baseline.py
Pop-Location
Push-Location frontend
npm.cmd ci --offline --no-audit --no-fund
npm.cmd run contract
npm.cmd run test:unit
npm.cmd run build
npm.cmd test
Pop-Location
```

Bằng chứng cục bộ nằm dưới `.tmp/gd13-6c16da3/` gồm `final.xml`, `final-baseline.json` và `clean/.tmp/playwright/63076b8e-84eb-40f9-9f43-656250ef9b4e/`. Đây là kết quả chạy tại máy, chưa chạy GitHub Actions.

## 4. Chi phí kiểm tra và điều kiện triển khai

[Phép đo CPU](../../backend/scripts/phase0_baseline.py) dùng một lượt tổng hợp, dẫn chứng rỗng, không có bản xuất, một lần làm nóng và năm lần đo. Bảng ghi trung vị. Bộ dữ liệu đã bổ sung JSON và dẫn chứng cho từng hồ sơ nên không so trực tiếp tỷ lệ tăng giảm với GĐ0.

| Hồ sơ | Dashboard (ms) | SELECT dashboard | Chi tiết (ms) | Giữ khóa ghi khi xem chi tiết (ms) |
|---:|---:|---:|---:|---:|
| 10 | 17,749 | 38 | 16,776 | 9,937 |
| 100 | 112,448 | 308 | 89,453 | 82,733 |
| 1.000 | 1.256,517 | 3.008 | 968,070 | 957,995 |

**Ưu tiên trước triển khai** là giảm chi phí đọc cả lượt trong giao dịch ghi nhận lượt xem. Ở 1.000 hồ sơ, gần một giây giữ khóa có thể làm thao tác ghi khác phải chờ. Cần đo thêm với tệp dẫn chứng và bản xuất lớn, kiểm tra đồng thời và chạy lại các ca hỏng dữ liệu sau tối ưu. Chưa nghiệm thu toàn bộ T02, T03 hoặc quyền ghi duy nhất trước khởi tạo.

## 5. Review và bàn giao

Ba subagent phụ trách bản xuất, kiểm thử bản xuất và đối chứng hồi quy cùng CI. Technical Lead tích hợp quy tắc công bố, phục hồi, các đường đọc và kiểm thử gián đoạn. Reviewer độc lập kiểm mã ở lượt riêng, yêu cầu bổ sung điểm ngắt, kiểm trường cần để mở chi tiết, gzip cũ và phản ví dụ sai ô Excel sau khi cập nhật hash. Sau sửa và chạy lại hồi quy, reviewer **PASS trong phạm vi review tĩnh GĐ1.3**. Technical Lead thực hiện kiểm thử động.

**Quay lui bản thử** bằng cách dừng máy chủ thử, ngừng sử dụng bản dựng tạm và giữ bằng chứng. Không dùng bản cũ để ghi vào kho đã được bản mới xử lý. Trước khi chuyển sang kho thật, cần kiểm soát chủ ghi, thử sao lưu và phục hồi đồng bộ DB với kho tệp, đối soát lịch sử và có phê duyệt riêng. Chưa commit hoặc push.
