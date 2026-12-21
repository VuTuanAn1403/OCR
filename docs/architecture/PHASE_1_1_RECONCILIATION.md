# GĐ1.1 · Đối soát lượt lịch sử và thử phục hồi trong RAM

**VERIFIED trên kho tổng hợp đã dừng.** Công cụ nhận diện lượt đủ căn cứ để bổ sung dấu đóng và thử thao tác trên SQLite trong RAM. GĐ1.1 chưa thay đổi trạng thái của `r2b02_v31`, chưa sửa F1 hoặc F2 và chưa cho phép migration vận hành.

[Lộ trình](07_REFACTOR_ROADMAP.md) · [Mức nền GĐ0](PHASE_0_BASELINE.md) · [Kiểm thử và quay lui](08_TEST_AND_ROLLBACK_PLAN.md)

## 1. Quyết định về dữ liệu lịch sử

Theo kiểm toán chỉ đọc GĐ1.0, ba lượt có 30 hồ sơ dùng lại 10 nguồn. Đối soát khi đó ghi nhận đủ 30 JSON và 540 chỉ báo. Riêng `r2b02_v31` thiếu dòng trong `closed_runs`. Thiếu dấu đóng chưa đủ để kết luận có lỗi F1. Cũng chưa có dấu vết đủ để quy một lần ghi exposure cụ thể cho F2. Đây là kết quả từ đợt trước. GĐ1.1 không mở lại kho thật.

Giữ nguyên lịch sử, xét riêng từng lượt và từng ID hồ sơ. Hai lượt có thể dùng cùng SHA mà có lịch sử duyệt khác nhau. Một lượt thiếu dấu đóng chỉ được đề nghị công nhận khi mọi đối chiếu trong phạm vi dưới đây đều đạt. Không dùng manifest đơn lẻ làm căn cứ. Nếu có sai lệch, dừng và giữ nguyên nguồn để điều tra.

| Trạng thái | Ý nghĩa | Khi chọn `--trial` |
|---|---|---|
| `eligible` | Thiếu dấu đóng, các kiểm tra đều đạt | Bổ sung 1 dòng trong RAM, chạy lại thêm 0 |
| `closed` | Đã có dấu đóng và đối soát đạt | Cả hai lần thêm 0 |
| `blocked` | Thiếu căn cứ, dữ liệu không khớp hoặc đầu vào không an toàn | Không công nhận, không trả kết quả thử thành công |

## 2. Luồng xử lý

```mermaid
flowchart TD
    A["CLI · chỉ định kho giả và lượt"] --> B["SQLite 001 chỉ đọc · kiểm tra toàn vẹn"]
    B --> C["So ID, hồ sơ, manifest, nhật ký và dẫn chứng"]
    C --> D["So lịch sử duyệt và từng phiên bản xuất"]
    B -->|Kho không an toàn| X["Dừng · giữ nguyên nguồn"]
    D -->|Có sai lệch ở bất kỳ bước nào| X
    D -->|Đạt| E{"Có dấu đóng?"}
    E -->|Chưa| F["eligible"]
    E -->|Có| G["closed"]
    F --> H{"Chế độ"}
    G --> H
    H -->|dry-run| I["In JSON"]
    H -->|trial| J["Sao chép SQLite vào RAM"]
    J --> K["Thử ghi rồi rollback · ghi hai lần và kiểm lịch sử"]
    K -->|Đạt| I
    K -->|Lỗi| X
```

- [CLI](../../backend/api/src/report_app/cli.py) yêu cầu kho và lượt tường minh. Nhánh này chạy trước khi khởi tạo `Settings` hoặc `App`, không lấy đường dẫn từ `.env`. Không có tùy chọn `--apply`.
- [Đầu vào](../../backend/api/src/report_app/reconciliation/files.py) và [điều phối](../../backend/api/src/report_app/reconciliation/__init__.py) chặn đường dẫn mặc định `backend/data`, tên lượt sai, tệp liên kết và kho còn WAL, SHM hoặc journal. Mở SQLite bằng `mode=ro&immutable=1`, bật `query_only`, kiểm hash DB trước và sau. Từ chối schema khác [001](../../backend/api/migrations/001_init.sql), lỗi toàn vẹn hoặc khóa ngoại.
- [Hồ sơ](../../backend/api/src/report_app/reconciliation/records.py) đối chiếu tập ID SQLite, tên tệp, ID trong JSON, manifest và nhật ký. Kiểm mã doanh nghiệp, năm, SHA, receipt OCR, điểm của 18 chỉ báo, phiên bản trọng số, rubric, hash cấu hình và mã lịch sử. Giữ khác biệt giữa điểm 0 và chưa chấm. Kiểm gzip, ID và trang dẫn chứng, ngữ cảnh, số sự kiện, phiên bản từng chỉ báo và bản chép tay. Lượt hủy, lỗi hoặc rỗng đều bị chặn.
- [Bản xuất](../../backend/api/src/report_app/reconciliation/exports.py) đối chiếu hash, metadata, tổng hợp và JSONL với các sự kiện của chính lượt ở từng revision. Cho phép thiếu trường `provenance` ở định dạng cũ, so đầy đủ nếu có. Kiểm nội dung locator với dòng dẫn chứng, cấu trúc XLSX, số dòng thực tế, ID và điểm chính.
- [Thử phục hồi](../../backend/api/src/report_app/reconciliation/trial.py) chỉ ghi trên bản sao `:memory:`. So tập dấu đóng và dấu vân tay của toàn bộ bảng còn lại, kể cả lịch sử duyệt, chấm mù, phân xử, exposure và bản xuất. Thử rollback rồi ghi hai lần trên cùng bản sao. Dòng duy nhất được phép thêm là ID lượt đã đối soát. Đóng kết nối sẽ hủy bản sao.

## 3. Chạy lại trên dữ liệu giả

Từ thư mục `backend` của bản sao sạch, dùng Python 3.11 và kho thử ngoại tuyến có cấu trúc mặc định. Bộ thử tự tạo hồ sơ giả trong thư mục mới. Không trỏ vào kho đang hoạt động hoặc tự xóa tệp WAL để vượt kiểm tra.

```powershell
uv sync --locked --all-packages --offline
.\.venv\Scripts\ruff.exe check --no-cache api dti bridge scripts tests
.\.venv\Scripts\ruff.exe format --check --no-cache api dti bridge scripts tests
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -q -rsx -p no:cacheprovider --basetemp="../test-$([guid]::NewGuid())" api/tests/test_reconciliation.py api/tests/test_reconciliation_cli.py
```

Ví dụ với kho giả đã dựng sẵn. Thay đường dẫn bằng đường dẫn tuyệt đối tới kho thử đã dừng.

```powershell
$store = "C:\scratch\synthetic\store"
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli reconcile --data-root $store --run-id first --dry-run
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli reconcile --data-root $store --run-id first --trial
```

Kết quả thực tế từ CLI với hai hồ sơ giả và một bản xuất trước khi bỏ dấu đóng trong fixture

```json
{"run_id":"first","status":"eligible","report_count":2,"issues":[],"trial":{"first_inserted":1,"second_inserted":0,"preserved":true,"rollback_verified":true}}
```

Mã thoát 0 khi đạt, 1 khi phát hiện bất nhất, 2 khi tham số sai, kho không an toàn, không đọc được hoặc phép thử không thể xác nhận. Mỗi lần gọi `--trial` tạo bản sao mới. Vì nguồn vẫn thiếu dấu đóng, hai lần gọi riêng đều cho kết quả 1 rồi 0.

## 4. Kiểm chứng và review độc lập

Mốc `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`, có thay đổi chưa commit từ trước. Phần bổ sung gồm nhánh CLI, thư mục `reconciliation`, hai tệp kiểm thử và tài liệu kiến trúc. Không đổi migration SQL, API, giao diện, thuật toán OCR/DTI hoặc lockfile.

| Phép kiểm | Kết quả |
|---|---|
| [Đối soát và migration](../../backend/api/tests/test_reconciliation.py) | 36 đạt. Kho chính có 3 lượt × 10 hồ sơ, 10 SHA, hai bản xuất revision 0 và 4, lịch sử chấm mù và phân xử. Kiểm cả F1 khi có và khi thiếu dấu đóng |
| [CLI và cô lập](../../backend/api/tests/test_reconciliation_cli.py) | 11 đạt. Kiểm tham số, bỏ qua khởi tạo ứng dụng, liên kết cứng, tệp phụ SQLite và schema có trigger lạ |
| Toàn bộ backend trên bản sao sạch | 123 đạt, gồm 47 ca mới. 3 bỏ qua do thiếu V8, worker CPU và lô GPU. 1 xfail đúng F1 ở GĐ0. 1 cảnh báo tương thích TestClient và httpx |
| CLI qua ba tiến trình riêng | Một dry-run và hai trial. Cả 32 mục trong cây thử giữ nguyên theo phép so danh sách đường dẫn, SHA-256 và thời điểm sửa tệp |
| Ruff và Git | Lint đạt, 48 tệp đạt định dạng trên bản sao. Kiểm tra diff thường và staged đạt |

Đã chạy pytest như trên với toàn bộ thư mục kiểm thử mặc định của backend trong bản sao mã nguồn, gồm fixture GĐ0 và các tệp mới. Không sao chép kho vận hành, môi trường V8 hoặc cấu hình đội Codex. Windows chặn thư mục tạm trong sandbox nên đã chạy lại với quyền được duyệt và thư mục riêng. Bằng chứng cục bộ của lượt cuối nằm tại `.tmp/gd11-70c149f/backend3.xml` tính từ gốc dự án.

Hai subagent phụ trách đối chiếu bản xuất và kiểm thử. Technical Lead tích hợp CLI, kiểm hồ sơ, thử migration và chạy hồi quy. Reviewer độc lập ban đầu yêu cầu sửa bốn trường hợp có thể lọt qua. Nhóm đã bổ sung kiểm tra trường bắt buộc của hồ sơ, bản chép tay, toàn bộ locator và Excel bị thay bằng phiên bản cũ dù đã tính lại hash. Có thêm đối chứng cho bản chép tay hợp lệ khi OCR trả về 0 dòng. Reviewer đã rà lại và kết luận **PASS trong phạm vi kho giả đã dừng**.

## 5. Giới hạn nghiệm thu

- **NOT_EVALUATED** với kho thật, ghi đồng thời, ngắt tiến trình, hết đĩa và phục hồi sau khởi động. Chế độ immutable đòi hỏi kho tĩnh. Công cụ không khóa toàn bộ cây tệp và không thể tự chứng minh nguồn do người gọi chỉ định là dữ liệu giả.
- Chỉ xác minh sự nhất quán của SHA và receipt đã lưu. Không đọc lại PDF gốc, xác thực lại OCR, đo accuracy hoặc kiểm mọi ô Excel. Không đánh giá lại nội dung nghiệp vụ của phiếu mù. Không chạy GPU, benchmark, frontend hay E2E trong GĐ1.1.
- Chưa đạt toàn bộ T01–T03. F2 cần kiểm tra URL sai, lựa chọn và exposure. F1 cần sửa cơ chế công bố và kiểm phục hồi sau gián đoạn. Muốn ghi thật phải có bước riêng kiểm khóa, bản sao lưu, thử khôi phục và phê duyệt phạm vi. Không suy diễn quyền ghi từ trạng thái `eligible`.
