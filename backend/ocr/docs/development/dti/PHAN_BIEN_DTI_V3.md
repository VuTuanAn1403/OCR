# Phản biện V3 · Tích hợp OCR V8 và chấm DTI_AR

**Bàn giao 18/12/2026.** Anti có thể dùng [thiết kế V3.1](../../../../OCR_DTI_PLATFORM/docs/THIET_KE_HE_THONG_V3_1.md), [thang chấm 18 chỉ báo](../../../../OCR_DTI_PLATFORM/docs/THANG_DIEM_18_V3_1.md), [hướng dẫn chạy](../../../../OCR_DTI_PLATFORM/README.md) và [kiểm thử triển khai](../../../../OCR_DTI_PLATFORM/docs/KIEM_THU_V3_1.md). Luồng CPU đọc đủ 10 báo cáo cũ. Luồng GPU mới được thử trên PDF giả lập. Điểm máy còn tạm và chưa có nhãn độc lập. Mục 6 bên dưới ghi nhận thời điểm phản biện ban đầu, trước khi xây dựng dự án riêng.

**Khuyến nghị cho Anti** — Giữ hướng làm lõi CPU trước. Có thể bắt đầu thử đọc dữ liệu cũ sau khi sửa hợp đồng nguồn ở mục 1. Chưa nên khóa thiết kế chấm điểm, tự kế thừa quyết định hoặc chốt trọng số nghiên cứu theo bản hiện tại.

Đọc cùng [kế hoạch V3](KE_HOACH_TICH_HOP_DTI_V3.md), [phương pháp V3](PHUONG_PHAP_DTI_AR_V3.md), [đối chiếu V3](DOI_CHIEU_18_25_V3.md) và [các quyết định ở V2](KE_HOACH_TICH_HOP_DTI_V2.md). Các dòng dẫn dưới đây tính theo bản chụp ngày 18/12/2026. Đây là nhận xét độc lập để sửa thiết kế. Ba tệp V3 được giữ nguyên.

| Mốc cần xử lý | Quyết định nên đưa vào bản sửa |
|---|---|
| Trước Mốc 1 | Đặt OCR và DATA trong Backend ở cả sơ đồ và cây thư mục. Đồng bộ đường dẫn theo mục 2. Xác định cách tìm batch, lấy hash PDF đầy đủ và nối khối với trang. |
| Trước Mốc 2 | Chốt bảng điều kiện 18 × 4, kiểm thử cả ca dương và ca âm, quy định rõ trường hợp thiếu dữ liệu, lỗi từng PDF và cách đối chiếu ảnh. |
| Trước khi duyệt hoặc tái dùng điểm | Tách trạng thái chờ xác nhận khỏi đã duyệt. Khóa phiên bản nguồn, luật, trọng số và lịch sử theo từng lượt. |
| Trước nghiên cứu | Giữ 50% AHP + 50% Entropy. Chốt cách chọn mẫu, tách tập kiểm định theo doanh nghiệp và sửa ca kiểm thử CRITIC. |

## 1. Các lỗi có thể tái hiện trên dữ liệu OCR

### 1.1. Lệnh mẫu chưa xác định cách đọc thư mục có nhiều batch

[V3 §4.4, dòng 319–322](KE_HOACH_TICH_HOP_DTI_V3.md#L319) truyền `r2B02` cho một lệnh dự kiến xây dựng. [Hàm hiện tại](../../../src/ocr_pipeline/analysis_run.py#L43) nhận một tài liệu, một batch có manifest, hoặc thư mục chứa trực tiếp các tài liệu. Nó không tự đi xuống thêm một cấp batch.

| Đầu vào thử trực tiếp với `discover_sources` | Kết quả |
|---|---|
| `[r2B02]` | Một bản ghi lỗi thiếu `result.md`, không có báo cáo hợp lệ |
| `sorted(r2B02.glob("run_*"))` | 10 bản ghi, 10/10 qua `verify_source`, tổng 1.172 trang, cả 10 vẫn mang `NEEDS_REVIEW` |

**Sửa** — Cho phép lặp `--from` hoặc thêm chế độ đọc nhiều batch. Nếu nhận thư mục cha, liệt kê có thứ tự các thư mục con có `batch_input_manifest.json`, giữ từng dòng lỗi theo manifest, báo riêng thư mục chạy thiếu manifest và xử lý trùng mã tài liệu. Không quét đệ quy tìm mọi `result.md` vì có thể bỏ sót tài liệu hỏng hoặc lấy trùng lượt đếm lại. Dòng 320 cần đặt đường dẫn có khoảng trắng trong dấu nháy, ví dụ `--root "D:\PDF\pilot"`.

### 1.2. Chỉ rõ trường chứa SHA-256 của PDF gốc

[V3 §3.1, dòng 236–239](KE_HOACH_TICH_HOP_DTI_V3.md#L236) nói lấy hash từ manifest nhưng [§3.2](KE_HOACH_TICH_HOP_DTI_V3.md#L251) chỉ nêu `file_hash`. [Mã export](../../../src/ocr_workers/phase_export.py#L44) cắt trường này còn 16 ký tự. Cả 10 manifest thực đều như vậy. Trường đầy đủ trong 10/10 nguồn là **`manifest.gpu_runtime.pdf_render_view.source_pdf_sha256`**. Nó khớp với `keyword_counts.pdf_sha256`, manifest đầu vào batch và SHA-256 tính lại từ PDF gốc.

**Sửa** — Sau khi xác minh extraction, đối chiếu các giá trị SHA-256 đầy đủ hiện có. Chỉ mở ảnh từ PDF có hash 64 ký tự khớp. Phân biệt `source_pdf_sha256` với `view_pdf_sha256` của bản dựng trong bộ nhớ. Nguồn cũ thiếu trường lồng vẫn có thể dùng hash đầy đủ từ nguồn đã kiểm khác. Nếu chỉ còn tiền tố hoặc các nguồn mâu thuẫn thì khóa ảnh và yêu cầu xử lý. Đăng ký lại PDF chỉ giải quyết đường dẫn PDF. Với lượt đếm lại, [verify_source](../../../src/ocr_pipeline/analysis_run.py#L138) còn cần truy cập đúng extraction gốc trong `source.json`.

### 1.3. Khóa nối đúng là `spans[].block_ids[] → pages[].items[].id`

[V3 §3.2, dòng 247](KE_HOACH_TICH_HOP_DTI_V3.md#L247) viết `block_ids / source_id`, dễ khiến người làm adapter nối nhầm. Đo trên các chunk loại `paragraph`, `list_item`, `table` của 10 báo cáo, đếm từng lượt tham chiếu trong các span, kể cả khi một chunk chứa nhiều khối.

| Kiểm tra cùng trang | Số lượt |
|---|---:|
| Khớp trực tiếp `item.id` | 34.211 / 34.211 |
| Khớp trực tiếp `item.source_id` | 0 / 34.211 |
| Khớp `item.id` nhưng thiếu giá trị `column_id` | 18.348 / 34.211 |

[Bộ kiểm tra hợp đồng](../../../src/ocr_document/contract_schema.py#L519) lập chỉ mục theo `item.id` và kiểm tra lại trang. Ví dụ COM trang 6 có đuôi `b0002` ở ID xuất và `b000002` ở ID nguồn. Không suy ra ID kia bằng cách thêm số 0.

**Sửa** — Nối theo tài liệu, trang và `item.id`, sau đó giữ cả `source_id` để truy nguồn. Khi thiếu cột, dùng nhóm bài, thứ tự đọc, khoảng cách, hình học và dấu ngắt để kiểm tra tính liên tục. Nếu chưa chắc, hiển thị hai đoạn riêng. Không loại mọi đoạn thiếu cột hoặc xem hai giá trị rỗng là bằng chứng cùng cột.

### 1.4. OCR đã có thông tin tiêu đề ở một phần bảng

[V3 §3.2, dòng 248–250](KE_HOACH_TICH_HOP_DTI_V3.md#L248) mô tả ô chỉ có hàng, cột, chữ và khung. [Schema ô](../../../src/ocr_document/contract_schema.py#L77) còn có `column_header`, `row_header`, `row_section`, `spans` và `bbox_source`. [Schema bảng](../../../src/ocr_document/contract_schema.py#L194) hỗ trợ `caption`, `caption.unit_chunk_id` và `row_hierarchy`.

Trong 49.173 ô của 1.351 bảng, có 37.585 ô mang giá trị `column_header` khác null, trong đó 4.069 ô mang `column_header=true`. Có 4.562 ô mang `row_header=true`, 21 bảng có phân cấp dòng, 3 bảng có chú thích và chưa gặp `unit_chunk_id`. Có 2.346 ô dùng khung cả bảng, đều trống chữ thô trong mẫu. Các con số này mô tả dữ liệu xuất, chưa đánh giá độ chính xác nhận dạng.

**Sửa** — Ưu tiên tín hiệu có nguồn, phân biệt `false` và thiếu trường, rồi mới suy luận phần thiếu. Lưu riêng nguồn của nhãn hàng, cột, năm, đơn vị và ô số. Thử bảng có hai kỳ cạnh nhau, ô gộp, chú thích phía dưới, đơn vị thuộc bảng khác. Nếu thiếu đơn vị chỉ làm mất căn cứ mức 3, vẫn được xét mức 2 khi có dẫn chứng vận hành độc lập. Nếu mất căn cứ thiết yếu của cả chỉ báo thì dùng `NOT_EVALUATED`.

### 1.5. Chạy OCR mới cần xử lý cả batch thành công một phần

[V3 §1 và Mốc 2](KE_HOACH_TICH_HOP_DTI_V3.md#L87) nên giữ lại quy tắc trong [V2 §4](KE_HOACH_TICH_HOP_DTI_V2.md#L260). [CLI](../../../src/ocr_pipeline/cli.py#L153) trả mã 1 nếu chỉ một tài liệu không thành công. [Công bố ma trận](../../../src/ocr_pipeline/publication.py#L46) còn có bước xác nhận sau khi kiểm Excel. `COMPLETED.json` của một PDF chưa chứng minh batch đã công bố xong.

**Ca nghiệm thu** — Một batch có hai PDF tốt và một PDF lỗi. Sau khi tiến trình đã thoát, đối chiếu [batch_report.json](../../../src/ocr_pipeline/batch.py#L176) và [phiên bản đã công bố](../../../src/ocr_pipeline/batch_store.py#L57). Chấm hai PDF thành công đã xác minh, giữ một dòng lỗi. Nếu bị ngắt giữa chuẩn bị và xác nhận, chờ phục hồi. Chạy lại DTI không khởi động GPU và không sửa dữ liệu OCR.

## 2. Kiến trúc và cấu trúc thư mục yêu cầu cho V3.1

[Sơ đồ V3](KE_HOACH_TICH_HOP_DTI_V3.md#L25) đang tách OCR và kho dữ liệu ra ngoài Backend. V3.1 cần đưa cả hai về Backend, giữ [vai trò OCR trong V2](KE_HOACH_TICH_HOP_DTI_V2.md#L11) và thay vị trí `var/` bằng `backend/data/`. Khi thử nghiệm, giữ gốc chạy OCR cũ vì [định danh chạy](../../../src/ocr_pipeline/backend.py#L163) và [khóa cache theo pha](../../../src/ocr_pipeline/scheduler.py#L103) phụ thuộc đường dẫn.

### 2.1. Kiến trúc tổng thể

**Quyết định giao diện ngày 18/12/2026.** Dùng lại **AI BÁO CÁO CHUYỂN ĐỔI – MP Transformation** làm trang mặc định. Giữ dải tiêu đề xanh, thanh chọn doanh nghiệp và báo cáo, bốn tab ngang, bốn thẻ chỉ số, hai biểu đồ thanh và bảng 18 chỉ báo có nút mở trang gốc. Các chức năng duyệt, tác vụ và xuất mở từ chính trang MP. Giữ nguyên mã cùng dữ liệu của bản trình diễn và các màn hình duyệt cũ của OCR. Bổ sung tệp khởi động cùng hướng dẫn bản tích hợp trong thư mục ứng dụng mẫu.

**Backend quản lý OCR, DTI, API và toàn bộ dữ liệu.** Frontend chỉ trao đổi với API. Người dùng mở trang gốc, tìm kiếm và tải báo cáo qua API, không truy cập trực tiếp đường dẫn máy chủ hoặc SQLite. CLI và API dùng chung dịch vụ. Các mũi tên giữa kho dữ liệu và bộ tính mô tả luồng dữ liệu. Dịch vụ Backend chịu trách nhiệm đọc và ghi, lõi DTI không mở cơ sở dữ liệu.

```mermaid
flowchart TB
    subgraph FE["FRONTEND · MP Transformation"]
        UI["Chọn doanh nghiệp · Báo cáo · Tác vụ OCR"]
        RV["Tổng quan 18 chỉ báo · Kiểm chứng · Đối chiếu nguồn"]
        OUT["Khung DTI và trọng số · So sánh · Xuất báo cáo"]
    end
    subgraph BE["BACKEND"]
        subgraph API["API và dịch vụ dùng chung với CLI"]
            HTTP["FastAPI /api/v1"]
            CLI["report-app"]
            JOB["Quản lý tài liệu và tác vụ"]
            BR["Cầu nối CPU"]
            REVIEW["Duyệt, lịch sử và quản lý trọng số"]
            EXPORT["Xuất Excel và JSON"]
            HTTP <--> JOB
            HTTP <--> REVIEW
            HTTP --> EXPORT
            CLI --> JOB
            CLI --> EXPORT
        end
        subgraph OCR["OCR V8"]
            SUP["Điều phối CPU"] --> A["VietOCR GPU"] --> B["Docling GPU"]
            B --> K["Xuất dữ liệu và đếm 86 từ khóa"]
            VERIFY["Xác minh nguồn OCR"]
        end
        subgraph DTI["DTI Engine · CPU"]
            SRC["Đọc nguồn đã xác minh"] --> EV["Tìm và lọc dẫn chứng"]
            EV --> SCO["Đề xuất 18 điểm"]
            W["50% AHP + 50% Entropy"] --> TOTAL["6 trụ cột và DTI_AR"]
            SCO --> TOTAL
        end
        subgraph DATA["DATA · backend/data"]
            PDF[("PDF")]
            RAW[("Kết quả OCR và SQLite từng batch")]
            DB[("SQLite DTI và lịch sử duyệt")]
            RUN[("Kết quả DTI và dẫn chứng")]
            WEIGHTS[("Trọng số đã chốt")]
            FILES[("Excel và JSON")]
            CACHE[("Bộ nhớ đệm và nhật ký")]
        end
        JOB --> PDF
        JOB --> SUP
        PDF --> SUP
        K --> RAW
        JOB --> BR
        BR --> VERIFY
        RAW --> VERIFY
        VERIFY --> SRC
        TOTAL --> REVIEW
        REVIEW <--> DB
        REVIEW --> RUN
        REVIEW --> WEIGHTS
        WEIGHTS --> W
        DB --> EXPORT
        EXPORT --> FILES
        JOB --> CACHE
    end
    UI <--> HTTP
    RV <--> HTTP
    OUT <--> HTTP
```

| Lựa chọn của người dùng | Cách thực hiện |
|---|---|
| Chỉ OCR | PDF → OCR V8 → xuất cấu trúc → đếm 86 từ khóa → xác nhận công bố. Dừng sau OCR. |
| Phân tích nguồn cũ | Chọn kết quả → cầu nối CPU xác minh → tìm dẫn chứng → đề xuất 18 điểm → DTI_AR tạm → chuyên gia duyệt → xuất. Không gọi GPU. |
| OCR mới kèm DTI | Bật tùy chọn trước khi chạy. Sau khi OCR kết thúc và công bố, phân tích riêng từng tài liệu hợp lệ. Nếu DTI lỗi, chạy lại riêng phần phân tích. |

### 2.2. Cấu trúc thư mục đích

Các tên trên cùng một dòng cách nhau bằng dấu phẩy là các mục cùng cấp. Các thư mục môi trường và dữ liệu sinh trên máy được trình bày để người vận hành biết vị trí.

```text
OCR_DTI_PLATFORM/
├── backend/
│   ├── api/
│   │   ├── src/report_app/
│   │   │   ├── main.py, cli.py
│   │   │   ├── routes/v1/, schemas/, services/
│   │   │   ├── jobs/, adapters/, persistence/
│   │   │   └── exports/, blind/, core/
│   │   ├── migrations/, tests/
│   │   └── pyproject.toml, README.md
│   ├── ocr/                             # Đích sau chuyển đổi, hiện dùng OCR_REPO_ROOT
│   │   ├── src/
│   │   │   ├── ocr_pipeline/, ocr_runtime/, ocr_workers/
│   │   │   ├── ocr_recognition/, ocr_layout/, ocr_structure/
│   │   │   ├── ocr_document/, ocr_pdf_io/, ocr_text/
│   │   │   ├── ocr_keywords/, ocr_reporting/
│   │   │   └── ocr_contracts/, ocr_artifacts/, ocr/
│   │   ├── config/, assets/, scripts/, tests/, third_party/
│   │   ├── models/v62/runtime-models.json
│   │   ├── requirements/
│   │   │   ├── v62/
│   │   │   │   ├── text-gpu.in, docling-gpu.in
│   │   │   │   ├── windows-text-gpu.lock, linux-text-gpu.lock
│   │   │   │   └── windows-docling-gpu.lock, linux-docling-gpu.lock
│   │   │   └── v63/
│   │   │       ├── cpu-app.in, cpu-app.constraints.txt
│   │   │       └── windows-cpu-app.lock, linux-cpu-app.lock
│   │   ├── .venv/, .venv-v62/text/, .venv-v62/docling/
│   │   └── pyproject.toml, run_ocr.py, run_batch.py, README.md
│   ├── dti/
│   │   ├── src/dti_engine/
│   │   │   ├── contracts/, source/, retrieval/
│   │   │   └── evidence/, scoring/, weighting/
│   │   ├── config/
│   │   │   ├── indicators_18.yaml, keyword_mapping.yaml
│   │   │   └── exclusions.yaml, ahp_demo.json, schemas/
│   │   ├── tests/
│   │   └── pyproject.toml, README.md
│   ├── bridge/ocr_cpu_worker.py
│   ├── data/                            # Dữ liệu do Backend quản lý, không đưa vào Git
│   │   ├── inputs/
│   │   ├── ocr/runs/<ocr_run_id>/
│   │   │   ├── batch_state.sqlite, batch_input_manifest.json, batch_report.json
│   │   │   ├── logs/
│   │   │   └── <document_id>/
│   │   │       ├── result.md, document.json, extraction.json, manifest.json
│   │   │       ├── keyword_counts.json, keyword_two_tier.json
│   │   │       └── ocr_receipt.json, COMPLETED.json, pages/, images/, …
│   │   ├── dti/
│   │   │   ├── runs/<dti_run_id>/
│   │   │   ├── evidence/
│   │   │   ├── weights/<version>/weights.json
│   │   │   └── blind_packages/
│   │   ├── database/dti.sqlite
│   │   ├── exports/<dti_run_id>/<revision>/
│   │   │   ├── dti_report.xlsx, dti_summary.json
│   │   │   └── review_decisions.jsonl, export_manifest.json
│   │   ├── cache/pages/, cache/crops/
│   │   └── logs/api/, logs/dti/
│   ├── scripts/, tests/
│   ├── pyproject.toml, uv.lock, .python-version, .venv/
│   └── .env.example, .env, README.md
├── frontend/
│   ├── src/
│   │   ├── app/, pages/, mp/             # Giao diện MP Transformation mặc định
│   │   ├── features/
│   │   │   ├── dashboard/, documents/, jobs/, keywords/, assessment/
│   │   │   └── reviews/, blind/, comparison/, weights/, exports/
│   │   ├── shared/api/, shared/ui/, shared/page-viewer/, shared/charts/
│   │   └── main.tsx
│   ├── public/, tests/
│   ├── package.json, package-lock.json, node_modules/, .nvmrc
│   └── .env.example, .env.local, README.md
├── contracts/openapi/v1.json, contracts/schemas/, contracts/examples/
├── docs/, tests/e2e/, .github/workflows/
└── .gitignore, README.md, start.cmd
```

### 2.3. Quản lý thư viện và môi trường

| Phân hệ | Khai báo và khóa phiên bản | Môi trường thực chạy |
|---|---|---|
| OCR CPU và cầu nối | `backend/ocr/pyproject.toml` nhóm app, `requirements/v63/` | `backend/ocr/.venv/` với PyMuPDF, Pydantic, PyYAML, psutil, OpenPyXL |
| VietOCR | `backend/ocr/requirements/v62/text-gpu.in` và lock hệ điều hành | `backend/ocr/.venv-v62/text/` |
| Docling | `backend/ocr/requirements/v62/docling-gpu.in` và lock hệ điều hành | `backend/ocr/.venv-v62/docling/` |
| API và CLI | `backend/api/pyproject.toml` và `backend/uv.lock` | `backend/.venv/` với FastAPI, Uvicorn, SQLite và OpenPyXL |
| Lõi DTI | `backend/dti/pyproject.toml` và `backend/uv.lock` | `backend/.venv/` dùng CPU |
| Web | `frontend/package.json`, `package-lock.json` và `.nvmrc` | `frontend/node_modules/` với React, TypeScript, Vite, Tailwind và ECharts |

Bốn môi trường Python và một bộ thư viện Node.js. Đồng bộ bằng `uv sync --locked --all-packages` tại Backend và `npm ci` tại Frontend. Workspace uv chỉ gồm API và DTI. Giữ các lock Windows và Linux riêng của OCR. Không đưa dữ liệu thực, môi trường, khóa bí mật, `.env`, `.env.local` hoặc `node_modules/` vào Git.

### 2.4. Dữ liệu và cấu hình

Mẫu `backend/.env.example` dùng một gốc lưu trữ. Các dòng chú thích nêu giá trị suy ra, chỉ bật khi cần ghi đè. Mọi đường dẫn cấu hình tương đối tính từ `backend/`. `OCR_CPU_PYTHON` mặc định theo `OCR_REPO_ROOT` và hệ điều hành.

```dotenv
APP_ENV=development
API_HOST=127.0.0.1
API_PORT=8000
OCR_REPO_ROOT=./ocr
# OCR_CPU_PYTHON=./ocr/.venv/Scripts/python.exe
DATA_ROOT=./data
# PDF_STORAGE=./data/inputs
# OCR_OUTPUT=./data/ocr/runs
# DTI_OUTPUT=./data/dti/runs
# DATABASE_PATH=./data/database/dti.sqlite
# WEIGHTS_PATH=./data/dti/weights
# EXPORT_PATH=./data/exports
# CACHE_PATH=./data/cache
# LOG_PATH=./data/logs
# PDF_SEARCH_ROOTS=
# OCR_SEARCH_ROOTS=
```

| V3 | Đích V3.1 | Bên quản lý |
|---|---|---|
| `var/inputs/` | `backend/data/inputs/` | API tiếp nhận PDF và đăng ký hash |
| `var/ocr/runs/` | `backend/data/ocr/runs/` | OCR giữ nguyên `batch_state.sqlite` ở từng lượt và kết quả theo từng tài liệu |
| `var/dti/runs/` | `backend/data/dti/runs/` | Dịch vụ phân tích lưu kết quả, dẫn chứng ở `backend/data/dti/evidence/` |
| `var/dti/db/` | `backend/data/database/` | API lưu quyết định chuyên gia và lịch sử trong `dti.sqlite` |
| `var/dti/weights/` | `backend/data/dti/weights/` | Dịch vụ trọng số lưu phiên bản bất biến |
| `var/dti/blind_packages/` | `backend/data/dti/blind_packages/` | Dịch vụ chấm độc lập tách gói từng chuyên gia |
| `var/dti/exports/` | `backend/data/exports/` | Dịch vụ xuất Excel và JSON theo lượt và phiên bản |
| `var/dti/cache/` | `backend/data/cache/` | Dịch vụ dựng ảnh trang và vùng trích dẫn |
| `var/dti/logs/` | `backend/data/logs/` | Backend ghi nhật ký API, DTI. Nhật ký OCR gốc ở từng batch. |

### 2.5. Chuyển tiếp và nghiệm thu

Trong giai đoạn chạy thử đặt `OCR_REPO_ROOT=../../OCR_pdf` từ `OCR_DTI_PLATFORM/backend/` để gọi đúng `C:\kk_2\OCR_pdf` hiện tại. Không chép mã thành hai bản, không chuyển môi trường ảo, đầu ra cũ, đường dẫn nguồn của lượt đếm lại hay sửa biên nhận. Đăng ký đường dẫn PDF và OCR cũ với quyền chỉ đọc. Kết quả mới ghi vào kho dữ liệu Backend.

Khi chuyển thật sang `backend/ocr/`, kiểm kê cả Docker, Kaggle, benchmark, nghiên cứu, CI, đóng gói, tài nguyên và script. Xác minh mọi batch đã đóng, dựng môi trường từ lock, kiểm tra import và lệnh cũ, kiểm một PDF mới, một batch mới và 10 nguồn cũ. Nếu định danh chạy thay đổi, dùng đầu ra mới. Khi kiểm tra thất bại, trỏ lại bản OCR cũ và giữ riêng đầu ra mới để điều tra.

**Không cố định mã băm của một phiên phát triển cho mọi lần nâng cấp.** [V3 dòng 357, 379](KE_HOACH_TICH_HOP_DTI_V3.md#L357) dùng `0ada8700d6ff5f1a` làm hằng số. Giá trị này đúng với checkout kiểm tra hôm nay. Khi thay đổi riêng DTI, so trước và sau với cùng phiên bản OCR. Khi chính OCR nâng cấp, lập mốc mới và thử lại khả năng đọc cả hai thế hệ nguồn. Băm mã nguồn không bao quát phiên bản model, môi trường và cấu hình.

**Tách việc có thể làm song song.** Bảng ngành 228 mã và 3–5 PDF giàu dẫn chứng nên được chuẩn bị sớm. V3 đã có `UNKNOWN` và từ điển chung, nên có thể thử adapter trên 10 nguồn có sẵn ngay. Đòi đủ bảng ngành trước Mốc 1 sẽ trì hoãn kiểm tra đọc dữ liệu. Giữ yêu cầu dữ liệu ngành cho phân tích theo ngành và chốt nghiên cứu. Ở Mốc 2 cần có ảnh đối chiếu mẫu hoặc công cụ mở trang, vì Mốc 2 yêu cầu kiểm toán thủ công nhưng trình xem đầy đủ tận Mốc 3.

**Giữ một cách dựng ảnh có thể kiểm lại.** Dùng PyMuPDF cho bản đầu là hợp lý. Dải phiên bản ở [V3 dòng 213](KE_HOACH_TICH_HOP_DTI_V3.md#L213) chưa bảo đảm khớp bản thực chạy. Ưu tiên worker riêng dùng [processing_pdf](../../../src/ocr_pdf_io/document_view.py#L9) và lock OCR, hoặc kiểm thử tương đương nếu dùng môi trường API. Khi có hash bản dựng, đối chiếu và báo sai lệch. Thêm phiên bản bộ dựng và loại ảnh vào khóa cache. Mẫu 1.172 trang đều dùng tọa độ thường, cần mẫu bổ sung cho xoay và CropBox.

### 2.6. Điều Anti cần kiểm tra khi sửa V3.1

- Đồng bộ kiến trúc, cây thư mục, thuyết minh trách nhiệm, cấu hình, ví dụ lệnh, API, lộ trình và ca nghiệm thu theo cùng một gốc dữ liệu. Xóa các mặc định cũ của V3 trong bản mới.
- Kiểm tra sơ đồ chỉ có hai khối sản phẩm cấp cao. Dữ liệu, OCR và cả hai loại SQLite nằm đúng phạm vi Backend. Không lưu tài liệu hoặc đường dẫn máy chủ trong mã trình duyệt.
- Thử đổi riêng `DATA_ROOT`, kiểm chỗ lưu PDF, OCR mới, kết quả, trọng số, cache, nhật ký và bản xuất. Kiểm cả thư mục chứa khoảng trắng.
- Duy trì các điều kiện kiểm chứng trong mục 1 và mục 3–6. Giữ nguyên ba tài liệu V3 làm mốc đối chiếu.

## 3. Chấm điểm, duyệt và bảo toàn quyết định

### 3.1. Thang chấm đã thay đổi ở ST2

[Bảng V3, dòng 262–267](KE_HOACH_TICH_HOP_DTI_V3.md#L262) mới minh họa 3 trong 18 mã. [Dự án mẫu, dòng 241](../../../../update/AI_Bao_Cao_Chuyen_Doi_Gui_GVHD/AI_Bao_Cao_Chuyen_Doi/backend/dti_schema.py#L241) và V2 dùng điều kiện phê duyệt **và** triển khai giải ngân ở ST2 mức 2. V3 dùng phê duyệt **hoặc** đang giải ngân.

> Ví dụ giả lập — Hội đồng quản trị đã phê duyệt danh mục dự án chuyển đổi số năm 2024. Đến cuối kỳ chưa giải ngân. Báo cáo không nêu số tiền.

**Quyết định V3.1 của người dùng** — Trường hợp trên đề xuất mức 1. Giữ điều kiện V2 cho mức 2, có cả phê duyệt danh mục và triển khai giải ngân. Mức 3 xét riêng số tiền hoặc tỷ lệ, kỳ và dự án số được duyệt hay thực chi. Đưa ví dụ vào kiểm thử hồi quy. Chênh một mức ở ST2 làm tổng thay đổi `100 × w_ST2 / 3` điểm.

**Trước khi viết đủ luật** cần một bảng cho 18 mã × 4 mức, ghi điều kiện đủ, điều kiện loại, bằng chứng tối thiểu, ví dụ đúng, ví dụ gần đúng và xử lý thiếu dữ liệu. Giữ cả dẫn chứng phản bác trước khi cắt còn 5 kết quả hiển thị. Kiểm tra hệ thống đang vận hành và dự án dự kiến nâng cấp cùng xuất hiện. Tám lượt khớp hợp đồng ở SMC trang 48 phải đóng góp **0 dẫn chứng hợp lệ từ các lượt đó**. Không suy ra tổng DTI của SMC bằng 0.

### 3.2. Có thể vượt qua nghiệm thu bằng cách luôn trả 0

[Cổng Mốc 2](KE_HOACH_TICH_HOP_DTI_V3.md#L359) đòi mọi kết quả dương có nguồn và một số ca nhiễu không sinh điểm. Một bộ luật luôn trả 0 vẫn thỏa hai điều kiện này. Cần thêm ca dương đã được người đọc xác nhận, trải các mức 1–3, cả đoạn văn và bảng. Trên bộ phát triển, ghi số ca tìm được trong 5 gợi ý, số bỏ sót, số sai mức và lý do. Tách ca giả lập kiểm logic khỏi báo cáo thật. Kết quả này chỉ phục vụ phát triển.

### 3.3. Tránh để gợi ý cũ trở thành phê duyệt mới

[V3 §4.2, dòng 293–296](KE_HOACH_TICH_HOP_DTI_V3.md#L293) chưa xác định trạng thái nào được tính vào tổng đã duyệt và tập tham chiếu. Hai khung trùng 100% vẫn có thể đổi từ “chưa triển khai” thành “đã triển khai”, đổi năm ở tiêu đề hoặc đổi đơn vị ở ngoài khung. Điểm 0 do tìm không thấy dẫn chứng thường không có khung để so.

| Tình huống | Đề xuất xử lý |
|---|---|
| Nguồn, thang, doanh nghiệp–năm, quy trình và chứng cứ khớp hoàn toàn | Có thể dùng lại quyết định cùng phạm vi, giữ ID sự kiện gốc. Lưu riêng chênh lệch với gợi ý mới. |
| PDF giữ nguyên, biên nhận OCR đổi | Dùng IoU để tìm lại vị trí. Đưa quyết định cũ vào hàng chờ đối chiếu, ưu tiên trường hợp thay đổi chữ, số, kỳ, đơn vị, tiêu đề, độ phủ hoặc thiếu khung. Chưa tính vào điểm đã duyệt hay tập tham chiếu đến khi xác nhận. |
| PDF hoặc thang chấm thay đổi | Tạo lượt đánh giá mới. Chỉ cho xem lịch sử ở chế độ có gợi ý. |
| Chấm mù | Không nhập quyết định có gợi ý vào phiếu độc lập. Khóa mã người chấm, mã gói, phiên bản thang và lịch sử tiếp xúc trước khi cấp gói và kiểm lại khi nhập. |

Quyết định cần lưu được nhiều nguồn và trường hợp không có dẫn chứng. Giữ mã phiên bản thuật toán hoặc hash mã DTI cạnh `config_sha256` vì luật Python có thể thay đổi dù YAML giữ nguyên. Thêm mã bộ dữ liệu, phiên bản từ điển và định danh lượt đếm lại. Cùng một biên nhận OCR có thể đi kèm nhiều lần phân tích từ khóa.

**Gói chấm độc lập** ở [dòng 309–312](KE_HOACH_TICH_HOP_DTI_V3.md#L309) cần kèm thang 18 chỉ báo trung lập, biểu mẫu trả lời, lý do thiếu, cách đánh dấu vùng ảnh và mã nguồn. Thống nhất tìm kiếm chuỗi cố định hay cho phép regex, vì dòng 361 chỉ cho phép chuỗi cố định. Khi chấm độc lập trên ảnh, chuyên gia có thể chỉ ra đoạn OCR bỏ sót. Cần lưu trang, vùng và bản chép tay để đối chiếu ngoài ID khối OCR. Báo riêng tỷ lệ tìm được, tỷ lệ có đủ dữ liệu và sai số chấm trên các cặp hợp lệ. Không coi hai gói rời là bằng chứng tự thân về tính độc lập.

## 4. Phản biện phương pháp tính

### 4.1. Giữ quyết định 50% AHP và 50% Entropy

[V2 dòng 332](KE_HOACH_TICH_HOP_DTI_V2.md#L332) ghi rõ lựa chọn này. [Phương pháp V3 dòng 100](PHUONG_PHAP_DTI_AR_V3.md#L100) mở lại lựa chọn giữa Entropy, CRITIC và SD cho công thức chính. Tiền đăng ký giúp kiểm soát nghiên cứu nhưng chưa thay thế quyết định sản phẩm.

- **Chính thức** dùng `w_i = 0,5 × AHP_i + 0,5 × Entropy_i` và `DTI_AR = 100 × Σ(w_i × S_i / 3)`. Chọn tập tham chiếu do người dùng chỉ định, sử dụng điểm chuyên gia đã duyệt đủ 18 chỉ báo, đóng băng một bộ trọng số cho mọi năm. Thêm báo cáo mới không tự đổi điểm đã công bố.
- **Trước khi chốt** hiển thị điểm tạm với nửa trọng số khách quan phân bổ đều. Phân biệt điểm máy và điểm đã duyệt. Thiếu một chỉ báo thì bộ điểm đó chưa có tổng.
- **Nghiên cứu** so sánh các giá trị dịch Entropy, CRITIC, SD, AHP thuần và trọng số đều. Hiển thị riêng tác động lên tổng và thứ hạng. Bất kỳ thay đổi công thức chính nào đều cần quyết định và phiên bản mới.

### 4.2. Ví dụ Entropy đúng, ca kiểm thử CRITIC cần sửa

Tính lại [5 cột giả lập](PHUONG_PHAP_DTI_AR_V3.md#L65) bằng Python cho các tỷ số lần lượt `31,00256` với công thức mẫu ở A_rare1/B, `5,53107` với C/D và `5,73695` với A_rare3/B khi dịch 1. Đây là tỷ số **độ phân kỳ trước khi trộn AHP**. Không thể suy ra mức chênh lệch tương ứng của điểm doanh nghiệp hay kết luận phương pháp nào chính xác hơn trên mẫu thật.

[Ca kiểm thử 6](KE_HOACH_TICH_HOP_DTI_V3.md#L384) yêu cầu CRITIC cho tỷ số 1. Với đúng hai cột C và D đã nêu, `D = C + 2`, tương quan bằng 1. Theo [chính công thức V3](PHUONG_PHAP_DTI_AR_V3.md#L90), hai lượng thông tin đều bằng 0. Phép chia là `0/0`. Nếu dùng trọng số đều dự phòng thì tỷ số 1 đến từ cơ chế dự phòng.

| Dữ liệu thử | Kết quả cần kiểm |
|---|---|
| Chỉ C, D hoạt động, 16 cột còn lại hằng | Tổng thông tin bằng 0. Báo suy biến, chỉ dùng tạm, chặn chốt nghiên cứu. |
| C, D và B_gradual theo đúng thứ tự đã nêu, 15 cột còn lại hằng | Lượng thông tin xấp xỉ `0,034823`, `0,034823`, `0,104237`. Khi đó tỷ số hai cột đầu bằng 1 có ý nghĩa. |
| Cột D đảo thứ tự các doanh nghiệp, C và B giữ nguyên | Độ lệch chuẩn không đổi nhưng tương quan thay đổi. CRITIC có thể cho hai trọng số khác nhau. |

### 4.3. Tính theo năm là một giả thuyết nên thử

[Danh mục](../../../../BaiBao/Kiem_tra_2000_20261204/Danh_muc_500_ban_ghi.csv) đúng là có 500 cặp mã–năm, 228 mã và 100 mã mỗi năm. Chưa có căn cứ gọi đó là 100 doanh nghiệp độc lập đã đủ điều kiện mỗi năm. BMC có mặt cả 5 năm và 73 mã chỉ xuất hiện một lần. Sau khi tách tập kiểm định và lọc đủ điểm duyệt, số đủ điều kiện sẽ phụ thuộc dữ liệu thực tế.

[Phương pháp V3 dòng 28–48](PHUONG_PHAP_DTI_AR_V3.md#L28) cho rằng phương sai trung bình 5 năm co còn khoảng 1/5. Nếu cùng phương sai và tương quan giữa từng cặp năm là `ρ`, tỷ lệ là `(1 + 4ρ)/5`. Với `ρ = 0,8` tỷ lệ là 0,84. Nếu điểm từng doanh nghiệp giữ nguyên qua các năm, lấy trung bình vẫn giữ nguyên giá trị của từng doanh nghiệp. Chưa thể kết luận nhóm một năm chi phối khi chưa có điểm.

**Phương án kiểm chứng** — Chia tập theo doanh nghiệp trước khi chỉnh luật. Đánh dấu 10 hồ sơ đã xem và các báo cáo được chọn vì giàu dẫn chứng là tập phát triển. Dùng duy nhất tập tham chiếu đã duyệt để ước lượng. So phương án từng năm với trung bình theo doanh nghiệp, năm gốc và gộp chung. Nếu chọn theo năm, ghi rõ số hợp lệ từng năm, ngưỡng, danh sách năm, hệ số từng năm và cách xử lý năm suy biến trong `weights.json`.

Ví dụ hai doanh nghiệp được duyệt nhưng mỗi doanh nghiệp ở một năm khác nhau. Điều kiện [FROZEN_PILOT dòng 120](PHUONG_PHAP_DTI_AR_V3.md#L120) có thể đạt trên toàn tập, nhưng mỗi năm chỉ có một hàng nên Entropy chia cho `ln(1) = 0`. Yêu cầu ít nhất hai doanh nghiệp và có biến thiên **trong từng năm sử dụng** khi chạy phương án này. Không còn năm hợp lệ thì giữ `PROVISIONAL`. Không tự chuyển sang cách gộp khác.

## 5. Đối chiếu 18 chỉ báo với 25 nhóm

Kiểm tra [bảng V3](DOI_CHIEU_18_25_V3.md#L34) hai chiều với [CSV](MA_TRAN_18x25.csv) cho kết quả **450/450 ô khớp**. Trong [PDF Phụ lục II cục bộ](../../../../update/Bo%20tieu%20chi/7qdphu-luc-iibo-chi-so-dnl-1751506100799907342255.pdf), đếm được 140 đề mục. Cả 77 lượt dẫn mã và trang đều tìm thấy, tương ứng 73 mã khác nhau. Việc này kiểm được mã và trang. Hai ví dụ đọc trực tiếp cho thấy cần xem lại mức độ gần về nội dung.

- **ST2, trang 18.** [Dòng 42](DOI_CHIEU_18_25_V3.md#L42) gán G cho cả 2.3.1, 2.3.2 và 2.3.3. Ngân sách được duyệt có thể hỗ trợ 2.3.1. Đo hiệu quả bằng KPI và thay đổi quyết định dựa trên kết quả là hai yêu cầu bổ sung. Đề nghị chuyên gia cân nhắc P cho 2.3.2 và 2.3.3 khi chứng cứ chỉ nói về ngân sách.
- **CU2, trang 49.** [Dòng 51](DOI_CHIEU_18_25_V3.md#L51) cần phân biệt nội dung đào tạo kỹ năng số, phương thức học trực tuyến và hoạt động phát triển nhân tài nói chung. Một khóa học trực tuyến về nội quy chưa đủ chứng minh đào tạo kỹ năng số. Rà lại G cho 5.2.6 và điều kiện dùng 5.2.7.

[Dòng 13–19](DOI_CHIEU_18_25_V3.md#L13) nêu ví dụ quy mô doanh nghiệp và tần suất cao của IN2, OP1, CU1. Danh mục hiện có bốn cột, không chứa dữ liệu quy mô, sàn giao dịch hay tần suất chỉ báo. Đề nghị bỏ ví dụ gắn mã cụ thể khi thiếu nguồn. Gọi ba chỉ báo trên là nhóm chỉ có quan hệ P, chờ thống kê trước khi nói phổ biến. Ghi rõ việc dùng khung năm 2025 để đọc hồi cứu báo cáo 2020–2024. Giữ đúng phạm vi DTI_AR đo thông tin công bố, không quy đổi sang mức đánh giá chính thức.

## 6. Phạm vi kiểm chứng và cách kiểm lại

Checkout OCR `ac67962` có thay đổi cục bộ. Tiền tố SHA-256 của kế hoạch, phương pháp và đối chiếu V3 lần lượt là `df00017ad908`, `5137def8b1a9`, `ac3ff8d52076`. Đã kiểm bằng Python CPU của OCR với `-B -X utf8`, chưa chạy OCR mới, chưa đo độ chính xác chấm DTI. Có thể chạy đoạn dưới từ gốc OCR để kiểm lại khóa nối.

```python
import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
from ocr_pipeline.analysis_run import discover_sources, verify_source

root = Path("scratch/r2b/output/r2B02")
print(discover_sources([root])[0]["source_error"])
rows = discover_sources(sorted(root.glob("run_*")))
total = matched = by_source = no_column = 0
for row in rows:
    source = verify_source(Path(row["source_dir"]))
    path = Path(source["source_dir"])
    doc = json.loads((path / "document.json").read_text(encoding="utf-8"))
    pages = json.loads((path / "extraction.json").read_text(encoding="utf-8"))["pages"]
    items = {(p["page"], i["id"]): i for p in pages for i in p["items"]}
    ids = {(p["page"], i.get("source_id")) for p in pages for i in p["items"]}
    for chunk in doc["chunks"]:
        if chunk["type"] not in {"paragraph", "list_item", "table"}:
            continue
        for span in chunk["spans"]:
            for block in span["block_ids"]:
                key = (span["page"], block)
                total += 1
                matched += key in items
                by_source += key in ids
                no_column += key in items and not items[key].get("column_id")
print(len(rows), total, matched, by_source, no_column)
```

**Kiểm tra nền OCR** — `scripts/check_knowledge_map.py --check` báo thiếu `cai tien v2/10_TRANG_THAI_V8.json`, đã ở trạng thái xóa trước khi phản biện. Chạy `scripts/run_pytest_scratch.py` với ba tệp `test_check_knowledge_map.py`, `test_import_contracts.py` và `test_ci_workflow.py` trong `tests/unit` cho [60 đạt, 1 lỗi](../../../scratch/runs/20261218-012553-96f4000d/run.json). Lỗi duy nhất là `test_real_checkout_map_has_no_errors` do thiếu cùng tệp. Chưa chạy toàn bộ CI. Ghi riêng lỗi nền này khi so trước và sau, chưa thể tuyên bố đạt điều kiện toàn bộ CI ở Mốc 0.
