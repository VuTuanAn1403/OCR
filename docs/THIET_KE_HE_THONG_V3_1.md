# Thiết kế V3.1 · OCR V8 và DTI_AR trong cùng sản phẩm

**21/12/2026 · Chốt QA1.1 và đóng băng chức năng V3.1.** Không mở lại đợt rà soát toàn bộ. Lỗi nhỏ chuyển sang [V3.2](architecture/V3_2_BACKLOG.md). M.4 giữ nguyên `staged`, `activated=false`, chưa chuyển dịch vụ.

**Bản thiết kế để triển khai trên máy cục bộ.** Người dùng nhập báo cáo thường niên hoặc chọn kết quả OCR cũ, đối chiếu dẫn chứng trên trang gốc và duyệt từng chỉ báo. Điểm phản ánh thông tin được công bố trong báo cáo. Không dùng để chứng nhận mức chuyển đổi số chính thức của doanh nghiệp.

Thiết kế tiếp thu [phản biện V3](../backend/ocr/docs/development/dti/PHAN_BIEN_DTI_V3.md), [kế hoạch](../backend/ocr/docs/development/dti/KE_HOACH_TICH_HOP_DTI_V3.md), [phương pháp](../backend/ocr/docs/development/dti/PHUONG_PHAP_DTI_AR_V3.md) và [bảng đối chiếu](../backend/ocr/docs/development/dti/DOI_CHIEU_18_25_V3.md). Đây là yêu cầu và tiêu chuẩn kiểm tra. [Hướng dẫn sử dụng](../README.md), [thang điểm](THANG_DIEM_18_V3_1.md) và [biên bản kiểm thử](KIEM_THU_V3_1.md) ghi nhận hành vi và phạm vi đã kiểm chứng.

## 1. Những quyết định áp dụng

- **ST2 theo V2**. Danh mục dự án số đã duyệt nhưng chưa giải ngân, chưa có số tiền, đề xuất **1**. Đề xuất 2 khi có phê duyệt và triển khai giải ngân. Mức 3 yêu cầu số tiền hoặc tỷ lệ ngân sách được duyệt hoặc thực chi, đúng dự án và kỳ. Dự toán dự kiến có con số chưa đạt mức 3. Lưu phiên bản thang chấm.
- 18 chỉ báo thuộc CX, ST, IN, OP, CU, DA. Duyệt từng chỉ báo theo thang 0–3. Thiếu bằng chứng do dữ liệu không đủ hoặc mâu thuẫn chưa xử lý thì để trống với lý do. Không chèn điểm máy vào điểm duyệt. Với nguồn đọc được, chỉ đề xuất 0 sau khi đã tìm toàn văn. Kiểm tra vùng cảnh báo trước khi xác nhận.
- Điểm trụ bằng tổng đóng góp chia tổng trọng số của trụ khi đủ 3 chỉ báo. Chỉ tính tổng khi đủ 18 điểm cùng loại. Dùng `100 × Σ(w_i × S_i / 3)`. Chỉ làm tròn lúc hiển thị.
- Người dùng chọn tập tham chiếu đã duyệt. Trước khi khóa, hiển thị rõ điểm tạm với 50% AHP mẫu và 50% chia đều. Sau khóa dùng **50% AHP và 50% Entropy** bất biến theo phiên bản. Không tự đổi khi thêm báo cáo. Thí điểm dùng Entropy dịch 1 trên từng năm có đủ ít nhất hai doanh nghiệp và có biến thiên rồi trung bình đều các năm hợp lệ. Công khai năm bị loại, chặn khóa khi không có năm hợp lệ. CRITIC, SD và biến thể Entropy chỉ dùng so độ nhạy. Phiếu mẫu chỉ dùng thử. Nghiên cứu chính thức cần giao thức, phiếu AHP thật, đồng thuận và dữ liệu đủ chuẩn.
- Không công bố độ chính xác trước khi có nhãn độc lập. Chưa dùng AI để đề xuất điểm. Chia tập đánh giá theo doanh nghiệp trước khi chỉnh luật. 10 báo cáo r2B02 dùng để phát triển.

## 2. Thiết kế sản phẩm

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
        subgraph OCR["OCR V8 · backend/ocr"]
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

#### Hành vi giao diện MP Transformation

[Đối chiếu bốn tab với Backend](KIEM_TRA_4_TAB_MP.md) mô tả bản đang chạy, các phép đo có thể tính, thao tác lưu theo nhóm và cách kiểm chứng trên lô thật.

Lấy [bố cục HTML](../frontend/src/mp/original/index.html) và [kiểu hiển thị](../frontend/src/mp/original/styles.css) làm chuẩn. Dùng React để kết nối các điều khiển với API V3.1. Không gọi máy chủ mẫu hay nhập dữ liệu trình diễn. Mở lại ứng dụng duy trì báo cáo được chọn nếu còn tồn tại.

| Tab cũ | Nội dung kết nối V3.1 |
|---|---|
| 1. Tổng quan và phân tích báo cáo | Chọn mã và năm trong lượt, hiện điểm tạm, dẫn chứng, số đã duyệt, biểu đồ 6 trụ, đối chiếu doanh nghiệp và bảng lọc 18 chỉ báo. Nút trang mở cửa sổ xem ảnh và duyệt. Có thể chọn nhiều dòng chưa duyệt để lưu cùng giao dịch, giữ kiểm soát phiên bản riêng từng dòng. |
| 2. Kiểm định độ tin cậy | Đối chiếu chữ OCR và vùng chữ PDF, tô khác biệt, xuất JSON và hiển thị bảng 3.5 từ dữ liệu của lượt. Tách chấm độc lập và so sánh cùng trọng số. Chưa có nhãn độc lập thì không công bố tỷ lệ chính xác hay chỉ số tin cậy mẫu. |
| 3. Kiểm tra phân đoạn và thực thể | Tra cứu 86 từ khóa, lọc phân đoạn theo mã, trang và bốn nhóm thực thể nhận diện bằng từ điển và quy tắc CPU. PhoBERT và dịch vụ LLM chưa bật. |
| 4. Khung 18 chỉ báo và trọng số | Hiển thị từng thang 0–3, đồng bộ biểu đồ với phiên bản đã chọn. Xem trước trên tập tham chiếu, kiểm tra thay đổi và chốt thử nghiệm. |

Bản dựng dùng trực tiếp `frontend/src/mp/original`. Chạy `npm run sync:mp` chỉ khi muốn nhập một thiết kế mới. Các thao tác lấy dữ liệu tại `/api/v1`. Dùng [start.cmd](../start.cmd) từ thư mục gốc sản phẩm để khởi động độc lập.

Thanh công cụ hỗ trợ OCR cũ và mới, phân tích lại nguồn đang chọn trên CPU, tải PDF đã xác minh, đổi người duyệt và xuất kết quả. Giữ nguyên bản ghi đã duyệt khi thay giao diện. Kiểm thử trình duyệt phải xác nhận nhận diện MP, chọn đúng doanh nghiệp và năm, đổi đủ bốn tab, xem trang, lưu quyết định, đọc lại lịch sử, tải tệp và hiển thị trên màn hình hẹp.

### 2.2. Cấu trúc thư mục sản phẩm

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
│   ├── ocr/                             # Bản OCR V8 độc lập với thư mục dự phòng
│   │   ├── src/
│   │   │   ├── ocr_pipeline/, ocr_runtime/, ocr_workers/
│   │   │   ├── ocr_recognition/, ocr_layout/, ocr_structure/
│   │   │   ├── ocr_document/, ocr_pdf_io/, ocr_text/
│   │   │   ├── ocr_keywords/, ocr_reporting/
│   │   │   └── ocr_contracts/, ocr_artifacts/, ocr/
│   │   ├── config/, assets/, scripts/, tests/, third_party/
│   │   ├── models/                      # Trọng số, ONNX, Docling, registry v62
│   │   ├── docs/, benchmark/, research/, kaggle/, docker/
│   │   ├── requirements/
│   │   │   ├── v62/
│   │   │   │   ├── text-gpu.in, docling-gpu.in
│   │   │   │   ├── windows-text-gpu.lock, linux-text-gpu.lock
│   │   │   │   └── windows-docling-gpu.lock, linux-docling-gpu.lock
│   │   │   └── v63/
│   │   │       ├── cpu-app.in, cpu-app.constraints.txt
│   │   │       └── windows-cpu-app.lock, linux-cpu-app.lock
│   │   ├── .venv/, .venv-v62/text/, .venv-v62/docling/
│   │   ├── .venv-tests/                # Hồi quy OCR và tương thích, tùy chọn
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
│   │   ├── inputs/                      # PDF nhập mới, ocr_v8/ và r2b/
│   │   ├── reference/catalog.csv         # Danh mục doanh nghiệp và năm
│   │   ├── ocr/imports/r2b/              # Bản sao nguồn đã hoàn tất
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
│   │   ├── backups/                    # Phiên bản SQLite và .env trước khi chuyển
│   │   ├── database/dti.sqlite
│   │   ├── exports/<dti_run_id>/<revision>/
│   │   │   ├── dti_report.xlsx, dti_summary.json
│   │   │   └── review_decisions.jsonl, export_manifest.json
│   │   ├── cache/pages/, cache/crops/
│   │   └── logs/api/, logs/dti/
│   ├── scripts/                           # check_runtime.py, localize_archive.py, launch.py
│   ├── tests/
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
└── .gitignore, README.md, setup.cmd, start.cmd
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

Khi vận hành cần bốn môi trường Python và một bộ thư viện Node.js. Môi trường tùy chọn `backend/ocr/.venv-tests` chứa bộ `app,test,legacy` và PyTorch CPU cho kiểm thử tương thích. Hai worker GPU giữ riêng thư viện khóa của mình. [setup.cmd](../setup.cmd) dùng khi cài trên máy Windows mới. Đồng bộ bằng `uv sync --locked --all-packages` tại Backend và `npm ci` tại Frontend. Workspace uv chỉ gồm API và DTI. Giữ các lock Windows và Linux riêng của OCR. Không đưa dữ liệu thực, môi trường, khóa bí mật, `.env`, `.env.local` hoặc `node_modules/` vào Git.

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
PDF_SEARCH_ROOTS=./data/inputs/ocr_v8;./data/inputs/r2b
OCR_SEARCH_ROOTS=./data/ocr/imports/r2b
CATALOG_PATH=./data/reference/catalog.csv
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

### 2.5. Vận hành độc lập và nghiệm thu

Một thư mục `OCR_DTI_PLATFORM` chứa mã nguồn, tài nguyên, bản dựng web và dữ liệu cần để vận hành. `OCR_pdf` là bản dự phòng chỉ đọc trong lần chuyển này. Không dùng liên kết thư mục, ánh xạ ổ đĩa hoặc đường dẫn dự phòng tự động. Mọi tiến trình OCR do API gọi dùng gốc, thư viện, model và cache của sản phẩm. Máy chạy cần Python 3.11, phần cứng và driver CUDA cho OCR mới. Đọc kết quả cũ và chấm DTI dùng CPU.

1. Chụp bản mã nguồn đang có trên đĩa, kể cả thay đổi chưa commit. Chép model, hồ sơ cấu hình, từ khóa, lock, tài nguyên đóng gói, Docker, Kaggle, benchmark, kiểm thử và nghiên cứu. Không nhập lịch sử Git, cache, tệp tạm hay môi trường đánh giá thử nghiệm vào đường chạy sản phẩm.
2. Tạo riêng môi trường cho tiến trình điều phối và hai worker. Kiểm tra nơi import, phiên bản thư viện, hash model, preflight CUDA và đầu ra mới. Không tái sử dụng launcher trỏ về nơi cũ. Giữ bộ khóa gốc để truy xuất phiên bản.
3. Chép hai bộ PDF và danh mục vào `data`, kiểm tra SHA-256. Chép nguồn OCR đã đăng ký vào `ocr/imports` để tra cứu. Giữ nguyên manifest, đường dẫn lịch sử trong biên nhận, chữ OCR, hash và bản xuất đã công bố. Không resume vào lô nhập. Các lượt mới luôn có thư mục riêng.
4. Sao lưu SQLite và cấu hình trước khi đổi. Đổi liên kết đang sử dụng của hồ sơ DTI và chỉ mục PDF trong giao dịch, chỉ sau khi khớp SHA-256, nguồn OCR và biên nhận. Không đổi điểm, người duyệt, lịch sử hay trọng số. Khi có lỗi, hoàn tác giao dịch và giữ bản cũ nguyên trạng.
5. Kiểm thử đọc lại 10 nguồn đang dùng, so 180 điểm trên lượt cuối, kiểm thử PDF đơn và theo lô, cầu nối OCR → DTI, xuất dữ liệu, bốn tab và kiểm tra chặn truy cập nguồn ngoài. Ghi kết quả thực trong [biên bản tích hợp](TICH_HOP_OCR_V8.md). Kiểm thử diễn ra trong kho riêng, không tạo quyết định chuyên gia hay chốt trọng số trong kho vận hành.

Đường dẫn `original`, `source`, `extraction` và chỉ mục PDF nội bộ lưu tương đối từ `DATA_ROOT`. Chỉ mục tra theo SHA-256 trước khi đọc. Đường dẫn gốc trong biên nhận chỉ dùng để truy xuất lịch sử. Kiểm tra sau khi khôi phục bằng [check_runtime.py](../backend/scripts/check_runtime.py). Xem [biên bản tích hợp](TICH_HOP_OCR_V8.md) để kiểm tra nguồn, số lượng và giới hạn.

## 3. Hợp đồng dữ liệu và giao diện

- Cầu nối chạy bằng Python CPU của OCR. Chấp nhận tài liệu, batch, thư mục nhiều batch. Gọi `discover_sources` theo từng batch, `verify_source` truy ngược extraction, so SHA-256 đầy đủ với `gpu_runtime.pdf_render_view.source_pdf_sha256`, PDF và các hash có nguồn. Không coi tiền tố `file_hash` hoặc `result.md` đơn lẻ là bằng chứng. Mỗi lỗi có bản ghi riêng. Với OCR mới chỉ chuyển tài liệu thành công đã công bố, chờ tiến trình thoát.
- Nối `document.json` qua trang và `spans[].block_ids[] → items[].id` ở `extraction.json`. Lưu thêm `source_id`, chữ thô, bbox, trang, cảnh báo. Tôn trọng tiêu đề và tọa độ ô đã có. Giữ riêng đơn vị, năm, dòng, cột và phần suy luận. Không nối đoạn qua cột, bảng hay tiêu đề không liên quan.
- Dùng 86 từ khóa làm gợi ý. Tìm cả đoạn không khớp từ khóa qua BM25 và cụm từ theo từng chỉ báo. Bỏ dấu có kiểm soát. Lọc phủ định, chủ thể, kỳ, tài chính và kế hoạch. Phát hiện mâu thuẫn trước khi chọn tối đa 5 dẫn chứng. Dùng mức cao nhất đủ điều kiện. Xem trang và ảnh cắt qua worker PyMuPDF theo đúng chính sách dựng và phép xoay. Thiếu PDF hoặc hash sai thì khóa ảnh.
- CLI `report-app` và HTTP `/api/v1` dùng chung dịch vụ tài liệu, tác vụ OCR/DTI, điểm, tìm kiếm, duyệt, trọng số, chấm độc lập, so sánh và xuất báo cáo. Chạy cục bộ 127.0.0.1. Kiểm tra nguồn yêu cầu ghi, chỉ dùng thư mục đã đăng ký và ID cho truy cập web. Mở web không tự chạy GPU.
- SQLite WAL, khóa lạc quan bằng `row_version`, trả 409 nếu có thay đổi đồng thời. Lưu điểm máy, quyết định, lý do, người duyệt, thời điểm, nhiều nguồn hoặc chép tay. Biên nhận OCR khác phải xác nhận lại. Khi khớp hoàn toàn PDF, biên nhận, mã, năm, quy trình, thang và dẫn chứng còn hợp lệ, có thể tái dùng sự kiện gốc. Chấm mù tách gói, không gợi ý, không tái dùng nhãn hỗ trợ. Tính đồng thuận trước phân xử.
- Bản xuất đọc theo cùng phiên bản, gồm 6 trang tính, JSON, nhật ký quyết định và manifest. Đọc kiểm trước khi công bố, giữ các bản cũ và báo khi đã có thay đổi. Khi so sánh liên năm phải dùng cùng thang, loại điểm và trọng số.

### 3.1. Tính toàn vẹn khi chạy lại

- CLI và web dùng chung dịch vụ. Các tác vụ trong kho lưu đường dẫn từ `DATA_ROOT`, tra cứu theo ID kể cả khi không còn trong 80 tác vụ gần nhất. Xem [các lệnh Backend](../backend/README.md).
- Với OCR mới, xác minh ma trận bên cạnh `batch_report.json` bằng SHA-256, so phiên công bố trong SQLite và kiểm từng `COMPLETED.json`. Áp dụng khi đọc lại một tài liệu hoặc nhiều lô. Tệp Excel tại đường dẫn lịch sử không được dùng thay cho bản hiện tại.
- Hủy giữa các tài liệu sẽ ghi danh sách hồ sơ đã xử lý và tài liệu chưa hoàn tất vào manifest, đánh dấu lượt bị hủy. Nếu có công bố hợp lệ trước khi DTI gặp lỗi thì có thể chạy lại bước phân tích trên CPU.
- Khi nhập sự kiện cũ, kiểm tra thêm mã băm cấu hình, mã chấm, từ điển, kết quả đếm, văn bản, dấu hoàn tất và điểm máy. Nếu khác phải duyệt lại. Hệ thống giữ riêng lịch sử và gợi ý đối chiếu.

## 4. Trình tự và ca nghiệm thu

| Mốc | Kết quả cần kiểm |
|---|---|
| 0 | Cấu hình đường dẫn, lock và dữ liệu mới tách khỏi OCR. Kiểm lại fingerprint trước và sau. |
| 1 | Đọc 10 nguồn cũ, 1.172 trang bằng CPU. Loại hash sai, giữ dòng lỗi và đối chiếu gốc. |
| 2 | Luật có ca dương và âm, ST2 đủ trạng thái. SMC trang 48 không tạo dẫn chứng từ mã hợp đồng. Kiểm tổng 0, 66,67, 100 và thiếu điểm. Chạy CLI xuất tệp đọc lại được. |
| 3 | Web tiếng Việt mở trang, trích vùng, sửa và lưu lịch sử, thử trùng phiên, đóng mở lại, xuất Excel và JSON. |
| 4 | Kiểm tập đã duyệt, trọng số bất biến, phiếu AHP, độ nhạy, gói độc lập, nhập lặp, phân xử. Chưa đạt điều kiện nghiên cứu khi thiếu dữ liệu thật. |
| 5 | OCR mới tùy chọn nối DTI, thử lỗi cục bộ, hủy và chạy lại. Đánh giá AI và độ chính xác là đợt nghiên cứu sau khi có nhãn độc lập. |
