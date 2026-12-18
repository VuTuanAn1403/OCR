# Backend

API, CLI và DTI dùng chung Python 3.11 tại `backend/.venv`. [Workspace uv](pyproject.toml) quản lý [API](api/pyproject.toml) và [DTI](dti/pyproject.toml) bằng [uv.lock](uv.lock). OCR có ba môi trường khác và được gọi qua tiến trình riêng. Chạy lệnh dưới đây tại thư mục `backend`.

```powershell
uv sync --locked --all-packages
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli serve
```

## Cấu hình

Sao chép [.env.example](.env.example) thành `.env` khi cài mới. Biến môi trường hệ điều hành ưu tiên hơn tệp. Đường dẫn tương đối trong cấu hình tính từ `backend/`. Tham số đường dẫn của CLI tính từ thư mục gọi lệnh. Bản Windows độc lập dùng các thư mục sau. Nếu thiếu `.env`, Backend tự nhận các thư mục đã nhập bên trong `DATA_ROOT`.

```dotenv
OCR_REPO_ROOT=./ocr
OCR_SEARCH_ROOTS=./data/ocr/imports/r2b
PDF_SEARCH_ROOTS=./data/inputs/ocr_v8;./data/inputs/r2b
CATALOG_PATH=./data/reference/catalog.csv
DATA_ROOT=./data
API_HOST=127.0.0.1
API_PORT=8000
```

Danh sách thư mục dùng dấu chấm phẩy trên Windows, dấu hai chấm trên Linux. `OCR_CPU_PYTHON` có thể chỉ định trình thông dịch CPU khác của OCR. Nếu PDF chuyển vị trí, đăng ký thư mục mới bằng CLI, sau đó khởi động lại máy chủ. Việc đối chiếu dựa vào SHA-256 đầy đủ. Các thư mục thêm qua CLI được ghi trong SQLite.

| Kho mặc định | Vai trò |
|---|---|
| `data/inputs` | PDF tải lên, bộ `r2b` và bộ `ocr_v8` |
| `data/reference/catalog.csv` | Mã doanh nghiệp và năm |
| `data/ocr/imports/r2b` | Bản sao chỉ để đọc của các kết quả cũ |
| `data/backups` | SQLite và cấu hình trước chuyển đổi |
| `data/ocr/runs` | Đầu ra OCR mới, mỗi lô có SQLite riêng |
| `data/dti/runs` và `data/dti/evidence` | Manifest, điểm, chỉ mục đoạn gốc nén |
| `data/dti/weights` và `data/dti/blind_packages` | Trọng số đóng phiên bản, gói chấm độc lập |
| `data/database/dti.sqlite` | Tài liệu, tác vụ, quyết định, lịch sử, phiên bản |
| `data/exports` | Bản xuất theo lượt và revision |
| `data/cache` và `data/logs` | Bộ nhớ đệm, nhật ký tiến trình và lỗi |

## CLI

CLI ghi JSON bằng UTF-8, kể cả khi dùng đường ống PowerShell như `& $cli documents | ConvertFrom-Json`. Mỗi lần phân tích dùng mã lượt mới. Chọn một trong các lệnh dưới đây rồi thay đường dẫn ví dụ cho phù hợp. `--from` có thể lặp. Khi dùng một tài liệu đếm lại, cần đăng ký cả gốc extraction. Khi `--weights` vắng mặt, CLI lấy bản đã chốt gần nhất hoặc dùng tạm nếu chưa chốt.

```powershell
$cli = '.\.venv\Scripts\report-app.exe'
& $cli analyze --from ./data/ocr/imports/r2b/r2B02 --run-id dot01 --weights provisional
& $cli register-pdfs --root ./data/inputs
& $cli ocr --input ./data/inputs/ABC_2024.pdf --run-id ocr01
& $cli pipeline --input ./data/inputs --run-id dot02 --metadata ../contracts/examples/metadata.json
& $cli export --run-id dot01
& $cli import-reviews --id MA_HO_SO --file ./data/exports/dot01/1/review_decisions.jsonl
& $cli blind-export --run-id dot01 --rater CG01 --out ./data/dti/blind_packages/CG01
& $cli blind-import --package ./submissions.json
```

Dùng `--metadata` cho [khai báo theo mã tài liệu](../contracts/examples/metadata.json). Mã `*` chỉ áp dụng khi có một tài liệu. Nếu chỉ rõ ngành, ghi thêm `industry_source`. Danh mục hiện tại chỉ đủ xác định mã và năm, ngành thiếu giữ `UNKNOWN`. Chế độ CLI trả mã thoát 1 nếu có tài liệu lỗi. Xem `errors` trong manifest trước khi quyết định chạy lại. Chỉ gọi một máy chủ cho mỗi kho dữ liệu.

### Duyệt, kiểm định và so sánh

Lấy `id` từ `documents`. Dùng mã người xem riêng cho chấm có gợi ý. Mở điểm máy sẽ ghi nhận người đã xem gợi ý và ảnh hưởng đến điều kiện chấm độc lập trên cùng tài liệu. Các lệnh ghi dưới đây dùng dữ liệu do người duyệt cung cấp. Thay các mã viết hoa bằng mã thật khi thực hiện.

```powershell
& $cli documents
& $cli assessment --id MA_HO_SO --reviewer CG01
& $cli search --id MA_HO_SO --query "vận hành ERP"
& $cli verify --id MA_HO_SO --reviewer CG01
& $cli review --id MA_HO_SO --file ./quyet-dinh.json
& $cli validate --id MA_HO_SO --reviewer CG01
& $cli blind-status --id MA_HO_SO
& $cli adjudicate --file ./phan-xu.json
```

`review` nhận một [quyết định](../contracts/schemas/review.schema.json) hoặc đối tượng `{"reviews":[...]}` gồm tối đa 18 mã khác nhau của cùng người duyệt. Lấy `row_version` vừa đọc, dùng 0 nếu chưa có quyết định. `import-reviews` dành cho nhật ký JSONL do hệ thống xuất. Cần cùng biên nhận, phiên bản thang, cấu hình, mã chấm, điểm gợi ý và dẫn chứng còn hợp lệ. `adjudicate` nhận `id`, `reviewer` và `values` theo [hợp đồng](../contracts/openapi/v1.json) sau khi đã nhập hai phiếu độc lập.

```powershell
& $cli ahp-ballot --file ./phieu-ahp.json
& $cli weights-preview --id HO_SO_A --id HO_SO_B --survey
& $cli weights-freeze --id HO_SO_A --id HO_SO_B --survey --version NAM_DOT --preview-id MA_XEM_TRUOC --reviewer NGUOI_CHOT
& $cli compare --version NAM_DOT
```

Chỉ chọn hồ sơ đã duyệt đủ 18 chỉ báo. Dùng cùng tập, cùng tùy chọn và `preview_id` từ lần xem trước. Bỏ `--survey` ở cả hai lệnh khi dùng AHP mẫu để thí điểm. Ghi phiên bản mới khi chốt, giữ nguyên các lượt cũ. `compare` tính lại để so sánh theo phiên bản đã chọn.

Khi đọc từ `data/ocr/runs`, cả CLI và web kiểm tra ma trận tại chính thư mục lô, phiên công bố trong SQLite và mã băm `COMPLETED.json`. Sau khi chuyển kho, giữ trọn thư mục lô. Nếu hủy khi chấm, manifest giữ hồ sơ đã xong và ghi lỗi cho tài liệu chưa xử lý.

## Kiểm tra

Chạy [setup.cmd](../setup.cmd) khi cài lần đầu trên máy mới. [Kiểm tra môi trường](scripts/check_runtime.py) đọc các khóa V8, SHA-256 của model và tham chiếu tại kho đang dùng. [Chuyển liên kết cũ](scripts/localize_archive.py) dành riêng cho cơ sở dữ liệu V3.1 ban đầu, đã thực hiện một lần. Xem [biên bản](../docs/TICH_HOP_OCR_V8.md) trước khi phục hồi dữ liệu.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 scripts/check_runtime.py
.\.venv\Scripts\ruff.exe check api dti bridge scripts tests
.\.venv\Scripts\ruff.exe format --check api dti bridge scripts tests
.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider -q
```

[Kiểm thử thực tế](../docs/KIEM_THU_V3_1.md) nêu cấu hình GPU và phạm vi đánh giá. Các thư mục `.tmp` nằm ngoài kho dữ liệu vận hành và dành riêng cho thử nghiệm.
