# Kế hoạch V3 · Tích hợp OCR PDF V8 và hệ thống đánh giá chuyển đổi số DTI_AR

**Trạng thái** · Tài liệu thiết kế chuẩn hóa sau phản biện V2. Cấu trúc, lệnh và API bên dưới là đích triển khai; chưa có mã DTI chạy được trong checkout này. Bộ tài liệu V2 gốc được giữ nguyên làm mốc tham chiếu lịch sử.

**Mục tiêu sản phẩm** · Người dùng đăng ký PDF mới hoặc chọn kết quả OCR đã xác minh, kiểm tra 86 từ khóa gốc, tra cứu dẫn chứng theo đoạn văn và bảng biểu, duyệt 18 chỉ báo trên 6 trụ cột, kiểm thử độ nhạy trọng số và xuất điểm `DTI_AR` theo doanh nghiệp và năm. Hệ thống vận hành theo hướng **Core-First**: hoàn thiện lõi tính toán CPU, cầu nối nguồn và CLI xuất dữ liệu trước khi dựng giao diện web và hàng đợi OCR GPU.

[Phương pháp tính và kiểm tra độ nhạy V3](PHUONG_PHAP_DTI_AR_V3.md) · [Đối chiếu 18 chỉ báo với 25 nhóm V3](DOI_CHIEU_18_25_V3.md) · [Ma trận CSV](MA_TRAN_18x25.csv) · [Bản V2 lịch sử](KE_HOACH_TICH_HOP_DTI_V2.md)

## Tóm tắt thay đổi trọng yếu từ V2 sang V3

1. **Không di chuyển `OCR_pdf` vào `backend/ocr/`:** Tách workspace ngang hàng `dti_platform/` gọi `OCR_pdf` qua cấu hình `.env` (hoặc đặt ngoài `src/` nếu bắt buộc dùng chung một kho), bảo toàn 100% `extraction_fingerprint()`, `ocr_identity()`, 3 môi trường Python sẵn có, CI, Docker, Kaggle và lịch sử Git của nhánh OCR V8.
2. **Đảo lộ trình sang Core-First:** Xây dựng và nghiệm thu xong cầu nối nguồn, lõi `dti_engine`, SQLite và bộ xuất Excel/JSON qua CLI trên 10 báo cáo thật `r2B02` cùng 3–5 báo cáo giàu dẫn chứng trước khi dựng FastAPI, React và hàng đợi OCR GPU.
3. **Nâng cấp phương pháp trọng số và bảng dữ liệu mất cân bằng:** Tính trọng số khách quan theo từng lát cắt năm (mỗi năm 100 doanh nghiệp độc lập) rồi lấy trung bình; bổ sung **CRITIC** và độ lệch chuẩn (**SD**) trên thang chuẩn hóa cố định `x/3` vào báo cáo độ nhạy để xử lý thiên lệch 5,53 lần theo mức trung bình của Entropy dịch trục; bổ sung kiểm tra đồng thuận liên chuyên gia cho AHP.
4. **Khớp sát dữ liệu thực của OCR V8:** Bổ sung PDF Registry tra cứu theo `pdf_sha256` (do đường dẫn tuyệt đối trong `manifest.json` trỏ ra ngoài dự án), mở rộng cửa sổ ngữ cảnh theo trang và luồng đọc của `extraction.json` thay vì chỉ dựa vào `section_id`, suy luận header và đơn vị bảng trong `document.json`, tách rõ `NOT_EVALUATED` với cảnh báo độ phủ ảnh, thống nhất dựng ảnh bằng PyMuPDF (trì hoãn `PDF.js`), và áp dụng cơ chế thừa kế quyết định 2 mức khi OCR nâng cấp.
5. **Tách gói chấm độc lập rời và chuẩn bị sớm dữ liệu ngoài mã:** Đóng gói **Standalone Blind Package** riêng cho từng chuyên gia với tìm kiếm literal thuần túy để tránh rò rỉ gợi ý trên máy dùng chung; đồng thời chuẩn bị ngay từ Mốc 0 nguồn 3–5 PDF giàu DTI và bảng phân ngành ICB/VSIC cho 228 doanh nghiệp.

---

## 1. Kiến trúc tổng thể (Không xâm lấn `OCR_pdf` V8)

**`OCR_pdf` giữ nguyên gốc vận hành độc lập.** Hệ thống DTI đứng ở workspace ngang hàng `dti_platform/` (hoặc thư mục ứng dụng độc lập ngoài `src/`), tương tác với OCR V8 qua hai giao diện sạch: (1) cầu nối CPU giữ sống đọc và xác minh nguồn theo `discover_sources` / `verify_source`, và (2) tiến trình con điều phối `run_batch.py` ở giai đoạn sau khi chạy OCR mới trên GPU.

```mermaid
flowchart TB
    subgraph OCRREPO["OCR_pdf · Giữ nguyên gốc hiện hữu"]
        direction TB
        OCR_RUN["run_batch.py và cli.py"]
        OCR_GPU["Pha A VietOCR và pha B Docling trên GPU"]
        OCR_OUT["Markdown, JSON và 86 từ khóa literal_v1"]
        OCR_VER["discover_sources và verify_source"]
        OCR_RUN --> OCR_GPU --> OCR_OUT
    end

    subgraph DTIAPP["dti_platform · Hệ thống phân tích và kiểm duyệt DTI"]
        direction TB
        subgraph CORE["backend/dti · Lõi phân tích thuần CPU"]
            direction LR
            D1["Đọc adapter và PDF Registry"] --> D2["Chỉ mục BM25, suy luận bảng và lọc nhiễu"]
            D2 --> D3["Bộ luật Python 18 chỉ báo"]
            D3 --> D4["AHP, Entropy, CRITIC và DTI_AR"]
        end
        subgraph API["backend/api và bridge · Điều phối, lưu trữ và xuất"]
            direction TB
            BRG["ocr_cpu_worker.py chạy qua .venv OCR"]
            REG["Đăng ký PDF theo SHA-256 và dựng ảnh PyMuPDF"]
            SRV["CLI report-app, FastAPI 127.0.0.1 và hàng đợi GPU"]
            DB["SQLite WAL, lịch sử duyệt và bản xuất bất biến"]
            BLD["Gói chấm độc lập rời và đối soát Kappa"]
            SRV <--> BRG
            SRV <--> REG
            SRV <--> DB
            SRV <--> BLD
        end
        subgraph FE["frontend · Web kiểm duyệt cục bộ"]
            direction LR
            F1["Hàng đợi và tài liệu"]
            F2["18 chỉ báo, radar và trang ảnh PyMuPDF"]
            F3["Trọng số, độ nhạy, so sánh và xuất"]
        end
        BRG --> D1
        D4 --> SRV
        SRV <--> F1
        SRV <--> F2
        SRV <--> F3
    end

    subgraph DATA["DỮ LIỆU · Kho lưu trữ cục bộ"]
        P[("PDF gốc và thư mục OCR đã xác minh")]
        V[("var/dti: SQLite, runs, weights, exports và cache")]
    end

    P --> OCR_RUN
    OCR_OUT --> P
    P --> OCR_VER
    OCR_VER <--> BRG
    P --> REG
    DB <--> V
    SRV -.->|"Gọi tiến trình riêng ở Mốc 5"| OCR_RUN
```

**Ba luồng nghiệp vụ** được tách nhịp theo lộ trình Core-First:

| Luồng | Đường đi | Giai đoạn kích hoạt | Điều kiện kết thúc |
|---|---|---|---|
| Chỉ chạy OCR | Chạy trực tiếp `OCR_pdf/run_ocr.py` hoặc `run_batch.py` (sau đó mở qua Web ở Mốc 5) | Sẵn có ngay, giữ nguyên 100% | Kết quả OCR, `COMPLETED.json`, biên nhận và Excel 86 từ khóa giữ nguyên không đổi. |
| Phân tích DTI từ kết quả OCR đã có | `report-app` / API → cầu nối CPU `verify_source` → `dti_engine` → SQLite & bản xuất | **Ưu tiên từ Mốc 1–2** | Chỉ chạy trên CPU; không khởi động OCR hay Docling GPU; không ghi vào thư mục OCR nguồn. |
| Chạy OCR mới rồi chấm DTI | `report-app pipeline` / Web Queue → tiến trình con `OCR_pdf/run_batch.py` → đóng GPU → `verify_source` → `dti_engine` | CLI từ Mốc 2; Web Job Queue ở Mốc 5 | Đợi GPU giải phóng hoàn toàn và xác nhận biên nhận OCR trước khi chấm DTI. Nếu DTI lỗi, chạy lại riêng DTI. |

---

## 2. Tổ chức thư mục, ranh giới và quản lý môi trường

### Lý do kiến trúc: không di chuyển `OCR_pdf` vào `backend/ocr/`

Đối chiếu mã nguồn thực tế của `OCR_pdf` (mốc Git `ac67962`) cho thấy việc di chuyển toàn bộ kho OCR xuống `backend/ocr/` gây rủi ro lớn hơn lợi ích:

1. **Phá vỡ `ocr_identity` của toàn bộ cache và batch cũ:** Dù `extraction_fingerprint()` chỉ băm đường dẫn tương đối trong `src/**/*.py` và `scripts/docling_structure_worker.py` ([fingerprint.py](file:///C:/kk_2/OCR_pdf/src/ocr_runtime/fingerprint.py#L64-L81)), hàm `ocr_identity()` trong [backend.py](file:///C:/kk_2/OCR_pdf/src/ocr_pipeline/backend.py#L51-L89) và [backend.py](file:///C:/kk_2/OCR_pdf/src/ocr_pipeline/backend.py#L163-L168) băm cả **đường dẫn tuyệt đối** của `model_hashes`, `lock_hashes`, `config["bridge_font"]`, `config["text_detector"]["model_path"]`, `text_python` và `docling_python`. Đổi gốc thư mục sẽ vô hiệu hóa toàn bộ stage cache cũ và buộc dựng lại cả 3 môi trường ảo (`.venv`, `.venv-v62/text`, `.venv-v62/docling`) do đường dẫn Python tuyệt đối trên Windows.
2. **Bán kính ảnh hưởng lớn tới test, CI và hạ tầng khác:** Gốc `OCR_pdf` hiện có `docker/`, `kaggle/`, `research/`, `research_notes/`, `third_party/`, `reports/`, `scratch/`, `pytest.ini`, `MANIFEST.in`, các môi trường thử nghiệm V8 (`.venv-v8-*`), và **37 tệp test** tham chiếu `PROJECT_ROOT`, `run_batch.py` hoặc `.venv-v62`. Đặc biệt, [test_ci_workflow.py](file:///C:/kk_2/OCR_pdf/tests/unit/test_ci_workflow.py#L14-L15) kiểm cứng `.github/workflows/tests.yml` từ gốc repo.
3. **Trạng thái worktree hiện tại chưa sạch:** Nhánh OCR V8 vẫn đang hoàn thiện cổng dấu (diacritic holdout) với nhiều thay đổi chưa commit; di chuyển nguyên khối lúc này dễ làm đứt lịch sử `git log` và xung đột hợp nhất.

Do [fingerprint.py](file:///C:/kk_2/OCR_pdf/src/ocr_runtime/fingerprint.py#L64-L81) không chạm tới các thư mục nằm ngoài `OCR_pdf` (và trong `OCR_pdf` cũng chỉ băm `src/**/*.py` cùng `scripts/docling_structure_worker.py`), giải pháp mặc định của V3 là **tách repo ngang hàng `dti_platform/`**.

```text
C:\kk_2\
├── OCR_pdf/                              # Giữ nguyên 100% vị trí, mã nguồn, lock và 3 venv V8
│   ├── src/ocr_*/                        # Bảo toàn extraction_fingerprint() = 0ada8700d6ff5f1a
│   ├── config/
│   ├── requirements/{v62,v63}/
│   ├── .venv/                            # Python 3.11 CPU supervisor OCR
│   ├── .venv-v62/{text,docling}/         # Hai worker GPU pha A và B
│   ├── run_ocr.py
│   └── run_batch.py
│
└── dti_platform/                         # Không gian làm việc mới cho hệ thống DTI
    ├── backend/
    │   ├── dti/                          # Phân tích và chấm điểm thuần CPU
    │   │   ├── src/dti_engine/
    │   │   │   ├── contracts/            # Lược đồ nguồn, dẫn chứng, điểm, độ phủ, phiên bản
    │   │   │   ├── source/               # Adapter đọc document.json, extraction.json, keyword_counts.json
    │   │   │   ├── retrieval/            # Chỉ mục có dấu, BM25, gợi ý bỏ dấu có kiểm soát
    │   │   │   ├── evidence/             # Mở rộng cửa sổ theo cột/luồng, suy luận bảng, lọc nhiễu BCTC
    │   │   │   ├── scoring/              # Hàm luật Python chuẩn hóa cho 18 chỉ báo
    │   │   │   └── weighting/            # AHP, đồng thuận chuyên gia, Entropy theo năm, CRITIC, SD, DTI_AR
    │   │   ├── config/                   # Dữ liệu cấu hình thuần túy (YAML/JSON có schema kiểm tra)
    │   │   │   ├── indicators_18.yaml
    │   │   │   ├── keyword_mapping.yaml
    │   │   │   ├── exclusions.yaml
    │   │   │   ├── ahp_demo.json
    │   │   │   └── schemas/
    │   │   ├── tests/
    │   │   ├── pyproject.toml
    │   │   └── README.md
    │   │
    │   ├── api/                          # FastAPI, CLI report-app, quản trị duyệt và xuất bản
    │   │   ├── src/report_app/
    │   │   │   ├── main.py
    │   │   │   ├── cli.py
    │   │   │   ├── routes/v1/            # documents, jobs, assessments, reviews, blind, weights, exports
    │   │   │   ├── schemas/
    │   │   │   ├── services/             # PDF Registry, dựng ảnh PyMuPDF, duyệt, so sánh, xuất
    │   │   │   ├── jobs/                 # Quản lý tiến trình OCR/DTI, polling SQLite và hủy cây tiến trình
    │   │   │   ├── adapters/             # Giao tiếp persistent bridge và gọi run_batch.py qua subprocess
    │   │   │   ├── persistence/          # SQLite WAL, khóa lạc quan, lịch sử thêm mới
    │   │   │   ├── exports/              # Excel 6 sheet, JSON, review_decisions.jsonl, manifest
    │   │   │   ├── blind/                # Đóng gói và nhập lại Standalone Blind Package
    │   │   │   └── core/                 # Cấu hình .env, đường dẫn an toàn, phiên cục bộ, log
    │   │   ├── migrations/
    │   │   ├── tests/{unit,integration,contract}/
    │   │   ├── pyproject.toml            # Phụ thuộc FastAPI, Uvicorn, OpenPyXL, PyMuPDF và dti_engine
    │   │   └── README.md
    │   │
    │   ├── bridge/                       # Chạy bằng Python CPU của OCR_pdf (.venv)
    │   │   └── ocr_cpu_worker.py         # Tiến trình stdio giữ sống gọi discover_sources và verify_source
    │   ├── pyproject.toml                # Workspace uv gồm hai thành viên: api và dti
    │   ├── uv.lock
    │   ├── .python-version               # 3.11
    │   ├── .venv/                        # Môi trường CPU dùng chung cho api và dti
    │   ├── .env.example                  # OCR_REPO_ROOT, OCR_CPU_PYTHON, DTI_DATA_DIR, PDF_SEARCH_ROOTS
    │   ├── .env                          # Không đưa lên Git
    │   └── README.md
    │
    ├── frontend/                         # Xây dựng từ Mốc 3 (React + TypeScript + Vite)
    │   ├── src/
    │   │   ├── app/
    │   │   ├── pages/
    │   │   ├── features/{dashboard,documents,jobs,keywords,assessment,reviews,blind,comparison,weights,exports}/
    │   │   ├── shared/
    │   │   │   ├── api/                  # Client sinh từ contracts/openapi/v1.json
    │   │   │   ├── ui/
    │   │   │   ├── page-viewer/          # Ảnh trang PyMuPDF + lớp phủ SVG tô bbox; PDF.js trì hoãn về Mốc 5+
    │   │   │   └── charts/               # ECharts (radar 6 trụ cột, biểu đồ độ nhạy)
    │   │   └── main.tsx
    │   ├── tests/{unit,component}/
    │   ├── package.json
    │   ├── package-lock.json
    │   ├── .nvmrc                        # Node.js v22 LTS (khớp môi trường cục bộ v22.23.2)
    │   ├── .env.example
    │   └── README.md
    │
    ├── contracts/
    │   ├── openapi/v1.json
    │   ├── schemas/
    │   └── examples/
    ├── docs/                             # Tham chiếu hoặc liên kết về tài liệu thiết kế DTI
    ├── tests/e2e/
    ├── scripts/
    ├── var/                              # Loại khỏi Git
    │   ├── inputs/                       # Kho PDF đã đăng ký
    │   ├── ocr/runs/                     # Đầu ra OCR mới do report-app pipeline tạo
    │   └── dti/
    │       ├── db/dti.sqlite
    │       ├── runs/<run_id>/
    │       ├── weights/<version>/
    │       ├── exports/<run_id>/<revision>/
    │       ├── cache/                    # LRU cache ảnh trang và ảnh crop
    │       ├── blind_packages/           # Gói chấm độc lập theo chuyên gia
    │       └── logs/
    └── README.md
```

*Phương án dự phòng nếu chính sách tổ chức bắt buộc dùng chung một kho Git:* đặt toàn bộ khối `dti_platform/` vào một thư mục con ở gốc `OCR_pdf/dti_platform/` (nằm ngoài `src/` và `scripts/docling_structure_worker.py`, tách CI và `uv.lock` riêng) mà **tuyệt đối không dời `src/`, `config/`, `tests/` hay `.venv*` của `OCR_pdf`**. Thư mục `var/` đã nằm trong `.gitignore` của `OCR_pdf`.

### 2.1. Quản lý thư viện và môi trường theo phân hệ

Hệ thống giữ nguyên **3 môi trường của OCR V8** và bổ sung **1 workspace `uv` CPU** cùng **1 bộ Node.js**.

| Phân hệ | Nơi khai báo và khóa phiên bản | Nơi cài tại máy | Thư viện và vai trò chính |
|---|---|---|---|
| OCR · điều phối CPU | `OCR_pdf/pyproject.toml` nhóm `app` và `OCR_pdf/requirements/v63/` | `OCR_pdf/.venv/` | PyMuPDF (`1.28.2`), Pydantic, PyYAML, psutil, OpenPyXL. Chạy `bridge/ocr_cpu_worker.py` và điều phối `run_batch.py`. |
| OCR · GPU pha A | `OCR_pdf/requirements/v62/text-gpu.in` và lock `text-gpu` | `OCR_pdf/.venv-v62/text/` | PyTorch, VietOCR, ONNX Runtime GPU, OpenCV và NumPy. Không chỉnh sửa. |
| OCR · GPU pha B | `OCR_pdf/requirements/v62/docling-gpu.in` và lock `docling-gpu` | `OCR_pdf/.venv-v62/docling/` | Docling Slim, PyTorch, OpenCV và NumPy. Không chỉnh sửa. |
| DTI · lõi CPU | `dti_platform/backend/dti/pyproject.toml` và `dti_platform/backend/uv.lock` | `dti_platform/backend/.venv/` | Chỉ mục văn bản, BM25, suy luận bảng, bộ luật 18 chỉ báo, AHP, Entropy, CRITIC, SD, DTI_AR. Không phụ thuộc HTTP, SQLite hay GPU. |
| API · dịch vụ và CLI | `dti_platform/backend/api/pyproject.toml` và `dti_platform/backend/uv.lock` | `dti_platform/backend/.venv/` | FastAPI, Uvicorn, Pydantic, OpenPyXL, **`pymupdf>=1.24.0,<=1.28.2`** (khóa tương thích OCR), `dti_engine`, `sqlite3`. Dựng ảnh trực tiếp trong tiến trình hoặc pool riêng. |
| Frontend · web | `dti_platform/frontend/package.json` và `package-lock.json` | `dti_platform/frontend/node_modules/` | React, TypeScript, Vite, Tailwind CSS và ECharts. Giao diện kiểm duyệt xây ở Mốc 3. |

**Quy tắc đồng bộ:** Chạy `uv sync --locked --all-packages` từ `dti_platform/backend/` và `npm ci` từ `dti_platform/frontend/`. Không cài thư viện web vào môi trường của `OCR_pdf`, và không cài Docling, PyTorch hay `dti_engine` vào `OCR_pdf/.venv/`.

### 2.2. Trách nhiệm và ranh giới phân hệ

| Thành phần | Quyền sở hữu | Ranh giới nghiêm ngặt |
|---|---|---|
| `OCR_pdf` | PDF → OCR GPU → Docling → 86 từ khóa → `verify_source` | Không nhập bất kỳ mã hay cấu hình DTI nào; bảo toàn `extraction_fingerprint()` và mọi kiểm thử gốc. |
| `backend/bridge` | Tiến trình stdio chạy bằng `OCR_pdf/.venv` để gọi `discover_sources` và `verify_source` | Chỉ truyền JSON đã xác thực qua ống dẫn chuẩn; không chạy GPU hay ghi vào thư mục OCR nguồn. |
| `backend/dti` | Đọc cấu trúc OCR, truy xuất, lọc nhiễu, chấm 18 chỉ báo, trọng số, `DTI_AR` | Thuần CPU và xác định (deterministic); không đọc trực tiếp HTTP, SQLite, PDF nhị phân hay trạng thái UI. |
| `backend/api` | PDF Registry, dựng ảnh PyMuPDF, SQLite WAL, khóa lạc quan, xuất bản, gói mù, job OCR | Hai giao diện CLI (`report-app`) và HTTP dùng chung một tầng dịch vụ; mọi điểm chính thức do Backend tính và kiểm tra. |
| `frontend` | Trình bày bảng điểm, radar 6 trụ, ảnh trang + bbox, màn hình duyệt và kiểm tra độ nhạy | Gọi `/api/v1` qua client sinh từ `contracts/openapi/v1.json`; không tự tính hay tự làm tròn điểm lưu trữ. |
| `contracts` | OpenAPI `v1.json` và schema JSON trao đổi | Kiểm tra tương thích ngược trong CI khi Backend hoặc Frontend thay đổi. |

---

## 3. Hợp đồng dữ liệu OCR ↔ DTI và xử lý thực tế V8

### 3.1. Xác minh nguồn & PDF Registry theo `pdf_sha256`

- **Cầu nối CPU giữ sống (`ocr_cpu_worker.py`):** Thay vì khởi tạo tiến trình Python mới cho từng thao tác, `backend/api` giữ một worker con chạy bằng `OCR_CPU_PYTHON` (`OCR_pdf/.venv`) giao tiếp JSON qua stdin/stdout để gọi trực tiếp `ocr_pipeline.analysis_run.discover_sources` và `verify_source`. Với nguồn là lượt đếm lại (`analysis_run_v1`), cầu nối truy ngược về extraction gốc qua `source.json` và kiểm lại toàn bộ mã băm. Tệp `result.md` đơn lẻ thiếu `COMPLETED.json` và `ocr_receipt.json` hợp lệ bị từ chối ở chế độ chính thức.
- **PDF Registry tra cứu theo `pdf_sha256`:** Kiểm chứng 10 nguồn pilot `r2B02` cho thấy cả 10 `manifest.json` đều lưu `file_path` ở dạng đường dẫn tuyệt đối ngoài dự án (`D:\PDF\pilot\...`). Nếu kiểm tra đường dẫn chỉ dựa vào `manifest.file_path`, hệ thống bảo mật sẽ tự chặn toàn bộ 10 báo cáo mẫu hoặc gãy khi chuyển sang máy khác. Do đó, `report-app` cung cấp lệnh đăng ký thư mục PDF hợp lệ (`PDF_SEARCH_ROOTS`, mặc định gồm `var/inputs/`):
  - Lập chỉ mục `(pdf_sha256 → danh sách đường dẫn hợp lệ sau resolve())`.
  - Khi cần dựng ảnh trang hoặc trích cắt minh chứng, Backend tra PDF theo `pdf_sha256` lấy từ `keyword_counts.json`/`manifest.json` trong các thư mục đã đăng ký (ưu tiên `manifest.file_path` nếu nó nằm trong vùng cho phép và khớp SHA-256), xác minh không đi ra ngoài root qua symlink/path traversal, và kiểm nhanh `(file_size, mtime_ns)` trước khi băm xác nhận SHA-256.
  - Nếu không tìm thấy PDF khớp `pdf_sha256` hoặc hash sai lệch, khóa toàn bộ ảnh minh chứng và báo rõ trạng thái thiếu PDF nguồn.
- **Ánh xạ doanh nghiệp, năm và ngành:** Đọc [Danh_muc_500_ban_ghi.csv](file:///C:/kk_2/BaiBao/Kiem_tra_2000_20261204/Danh_muc_500_ban_ghi.csv) bằng mã hóa `utf-8-sig` (xử lý UTF-8 BOM ở cột đầu `company_code`). Chuẩn hóa khoảng trắng và chữ hoa ở mã/tên tệp (thực tế `OCR_pdf/inputs` đang có tệp `VIB_Baocaothuongnien_2024 .pdf` chứa dấu cách trước `.pdf`). Bỏ giới hạn năm 2022–2025 của dự án mẫu để nhận đủ 2020–2024+. **Không mặc định ngành ngân hàng (`NH`)**: tra bảng phân ngành chuẩn (ICB/VSIC) có nguồn và phiên bản riêng; khi chưa có phân ngành đã xác minh, gắn nhãn `UNKNOWN` và dùng bộ từ khóa chung. Mọi suy luận thời gian trong câu văn (quá khứ, hiện tại, kế hoạch) neo theo `report_year`, không theo ngày hệ thống.
- **Tái sử dụng 86 từ khóa làm gợi ý, giữ bất biến OCR:** Đọc `keyword_counts.json` và phần biến thể đã chấp nhận (`approved`) của `keyword_two_tier.json` để làm hạt giống gợi ý dẫn chứng; luôn tìm kiếm lại toàn văn cho đủ 18 chỉ báo kể cả khi báo cáo đạt 0/86 cụm từ khóa. Không ghi bất kỳ tệp nào vào thư mục OCR nguồn.

### 3.2. Schema thực tế từ `document.json`, `extraction.json` và `manifest.json`

Thiết kế adapter nguồn phải bám đúng cấu trúc thực tế đã kiểm tra trên `COM 2024` và `GEG 2020`, không dựa vào giả định lý tưởng:

- **Ranh giới mục (`sections`) và mở rộng cửa sổ ngữ cảnh:** Thực tế `document.json["sections"]` có thể gộp rất thô (ở `COM 2024`, một mình mục `s0081` chứa tới 446/1.886 chunks; ở `GEG 2020`, `s0024` chứa 702 chunks, `s0025` chứa 552 chunks, `s0001` trải từ trang 7 tới trang 90, và có tiêu đề nhỏ nhầm cấp như `"21 HĐQT cần sở hữu"`). Do độ dài trung bình chunk chữ/bảng ở COM chỉ là 32,1 từ, bộ lập chỉ mục mở rộng cửa sổ lân cận (mục tiêu ~150 từ, tối đa 300 từ) **phải bị chặn bởi ranh giới trang vật lý, `column_id`, `article_group_id`, thứ tự đọc `reading_order_index` lấy từ `extraction.json` (khớp qua `block_ids` / `source_id`) và dấu ngắt tiêu đề** — chỉ nối qua ranh giới trang khi trang tiếp theo có dấu hiệu nối tiếp câu/đoạn cùng luồng văn bản, tuyệt đối không nối ngang qua bảng biểu hoặc hai cột báo khác nhau.
- **Suy luận bảng biểu (`tables`) từ ô thô:** Trong `document.json["tables"]`, mỗi bảng gồm `table_id, section_id, pages, num_rows, num_cols, engine, needs_review, cells` (với mỗi ô chỉ có `row, col, row_span, col_span, text_raw, text_corrected, bbox`) và `table_stitch.logical_tables` hiện rỗng (`[]`), các bảng nhiều trang đang `KEPT_SEPARATE`. Do chưa có trường riêng cho header, đơn vị hay năm:
  - Chuẩn hóa mã định danh ô bất biến dạng `{table_id}:r{row}:c{col}`.
  - Thuật toán suy luận bảng tự động xác định hàng tiêu đề (`row 0..h` dựa trên cấu trúc text và dòng lặp lại), ghép nội dung từng dòng dữ liệu kèm nhãn hàng–cột tương ứng, và đọc 1–2 chunk văn bản ngay phía trên cùng trang (theo `reading_order_index` hoặc tọa độ `y`) để trích xuất ngữ cảnh **đơn vị tính** (ví dụ `tỷ đồng`, `triệu đồng`, `%`) và **kỳ/năm** (`2024`, `31/12/2024`), lưu kèm cảnh báo mức độ tin cậy của suy luận.
- **Trường kiểm tra nguồn thực có:** Đọc tín hiệu kiểm định từ `extraction.json` cấp trang (`ocr_structure_bridge`, `source_dispositions`, `rejected_ocr_lines`, `layout_review`, `coordinate_space`, `transforms`, `width`, `height`), cấp chunk/ô (`needs_review`, `bbox`, `spans`, `confidence`), cùng `manifest.json` (`configuration.pdf_render_policy`, `file_hash`, `total_pages`, `selected_pages`) và `validation.json`. Không phụ thuộc vào khóa `docling` cấp trang không tồn tại trong schema `extraction.json` hiện hành.

### 3.3. Truy xuất, lọc nhiễu và kiến trúc luật 18 chỉ báo trên CPU

1. **Truy xuất hai tầng:** Chỉ mục chính chạy khớp cụm từ chính xác và BM25 trên văn bản có dấu (`text_corrected` giữ ánh xạ ngược về `text_raw`). Chỉ mục phụ bỏ dấu và chuẩn hóa `đ/d` chỉ dùng để mở rộng **ứng viên** cho cụm từ có từ 2 âm tiết trở lên khi văn bản OCR bị lỗi dấu, bắt buộc đi qua bộ lọc ngữ cảnh trước khi được đề xuất. Các từ viết tắt ngắn (`AI`, `BI`, `ERP`, `CRM`, `RPA`, `IoT`) bắt buộc kiểm tra ranh giới từ và sự đồng xuất hiện của ngữ cảnh công nghệ để chặn sai lệch kiểu đại từ `"ai"` hay rác OCR (`"PLEA AI"`). Không bao giờ sửa chữ OCR để làm khớp truy vấn.
2. **Bộ lọc nhiễu báo cáo thường niên Việt Nam:** Tách và gắn cờ giảm ưu tiên/loại trừ đối với: mục lục, header/footer lặp lại, thuyết minh nguyên giá và khấu hao phần mềm trong Báo cáo tài chính (`"Chương trình phần mềm máy tính"`, tài sản cố định vô hình đơn thuần không mô tả triển khai/vận hành mới), số hợp đồng kèm chuỗi số (`"hợp đồng thuê tài chính số 8180803401"`), khẩu hiệu chung không gắn công nghệ (`"đổi mới phong cách"`), và danh sách nhân sự/chức danh lãnh đạo chung (`"Hội đồng quản trị"`, `"Ban Tổng Giám đốc"`). Các khoản đầu tư phần mềm/hệ thống có thuyết minh rõ tên dự án, kỳ, phạm vi hoặc hạng mục chuyển đổi số vẫn được giữ lại cho `ST2` hoặc `IN2`.
3. **Kiến trúc tách Cấu hình dữ liệu và Luật Python:**
   - **Dữ liệu thuần khai báo** đặt trong `backend/dti/config/` (YAML/JSON có JSON Schema kiểm tra khi nạp và băm thành `config_sha256`): định nghĩa 6 trụ cột, 18 chỉ báo (`rubric_version`), bộ từ điển ánh xạ 86 từ khóa OCR sang nhiều chỉ báo, từ đồng nghĩa, danh sách mẫu loại trừ BCTC/hợp đồng, và ma trận AHP mẫu (`DEMO`).
   - **Luật suy luận và kiểm tra ngữ cảnh** viết bằng các hàm **Python thuần có unit test** trong `dti_engine/scoring/` (không tự chế ngôn ngữ luật DSL phức tạp trong YAML): kiểm tra phủ định (`không`, `chưa`, `tạm dừng`, `ngừng`), phân loại thì thời gian so với `report_year` (dự kiến/kế hoạch tương lai → mức 1 trừ `ST1`/`ST2` có tiêu chí riêng), gán chủ thể (phân biệt công ty báo cáo với đối tác, khách hàng hoặc xu hướng thị trường chung), phân biệt `ST2` (dự toán đề xuất vs ngân sách đã phê duyệt vs thực chi), gom nhóm tối đa **5 dẫn chứng độc lập** (đã khử trùng cửa sổ giao nhau, phân xử đồng hạng theo trang và mã khối), và chọn **mức điểm cao nhất có đủ bằng chứng** thay vì cộng dồn theo tần suất.
   - Nếu tồn tại hai dẫn chứng mâu thuẫn thực sự về cùng một hệ thống trong cùng kỳ (phân biệt với trường hợp hệ thống đang vận hành mức 2 và có thêm kế hoạch nâng cấp mức 3 tương lai), giữ nguyên cả hai nguồn và đưa sang trạng thái xung đột chờ chuyên gia phân xử.

| Mức | Hệ thống và vận hành (ví dụ IN2) | Chiến lược số (ST1) | Ngân sách/đầu tư CĐS (ST2) |
|---:|---|---|---|
| 0 | Không có dẫn chứng hợp lệ (sau lọc nhiễu BCTC/hợp đồng) | Không có dẫn chứng chiến lược số | Không có dẫn chứng đầu tư số phù hợp |
| 1 | Dự kiến, đang khảo sát hoặc lên kế hoạch triển khai ERP tại 20 đơn vị | Định hướng chung chưa có lộ trình phê duyệt | Chủ trương ưu tiên nguồn lực, dự toán chưa phê duyệt |
| 2 | ERP đã đưa vào vận hành thực tế | Lộ trình chính thức đã phê duyệt, có giai đoạn và mục tiêu | Danh mục dự án đã phê duyệt hoặc đang giải ngân |
| 3 | Vận hành đồng bộ kèm số liệu phạm vi/kết quả gắn trực tiếp với hệ thống | Có KPI định lượng và đánh giá kết quả thực hiện chiến lược | Nêu rõ khoản, kỳ và quy mô ngân sách được duyệt hoặc thực chi gắn dự án CĐS |

### 3.4. Phân tách `NOT_EVALUATED` khả thi với Cảnh báo độ phủ

Do bộ quy tắc CPU không thể tự suy đoán một vùng ảnh không đọc được chứa nội dung thuộc chỉ báo nào trong 18 chỉ báo, V3 phân tách rạch ròi ba tình huống sau:

- **`NOT_EVALUATED` tự động ở mức tài liệu:** Kích hoạt khi nguồn OCR hỏng biên nhận, thiếu trang so với `manifest.json`, tệp `document.json`/`extraction.json` rỗng hoặc tỷ lệ trang có nội dung đọc được thấp hơn ngưỡng cấu hình. Toàn bộ 18 chỉ báo giữ trống kèm lý do cụ thể.
- **`NOT_EVALUATED` tự động ở mức chỉ báo:** Chỉ kích hoạt khi tồn tại **mâu thuẫn nội bộ không thể phân xử tự động** về cùng hệ thống/cùng kỳ hoặc thiếu thành phần bắt buộc để kết luận (ví dụ trích được hệ thống ở bảng nhưng mất tiêu đề/đơn vị do trang hỏng), chặn xuất tổng đã duyệt cho đến khi chuyên gia phân xử.
- **Không thấy dẫn chứng trên nguồn hợp lệ (`0` + Cảnh báo độ phủ):** Đề xuất điểm `0` kèm mô tả phạm vi đã quét. Nếu tài liệu có vùng ảnh không đọc được (`large_unread_image_regions`), dòng bị loại (`rejected_ocr_lines`) hoặc cảnh báo OCR nghiêm trọng ở các trang ứng viên, hệ thống gắn **Cảnh báo độ phủ (Coverage Warning)** liệt kê cụ thể danh sách số trang cần chuyên gia mở ảnh PDF kiểm tra trực tiếp trước khi chọn giữa `0`, tự chép văn bản bổ sung từ ảnh PDF (`human_transcription`), hoặc tự đánh dấu `NOT_EVALUATED`.
- **Lọc cảnh báo OCR thông minh:** Ưu tiên gắn lên giao diện những cảnh báo (`needs_review`, nghi vấn sai dấu, `diacritic_retry`, cảnh báo số) **giao trực tiếp với đoạn trích, con số hoặc ô bảng dùng để chấm điểm**, thay vì biến cờ `NEEDS_REVIEW` ở cấp tài liệu (xuất hiện ở 10/10 báo cáo pilot `r2B02`) thành lỗi phủ trắng toàn bộ 18 chỉ báo.

---

## 4. Lưu trữ, kiểm duyệt, ảnh minh chứng và chấm độc lập

### 4.1. Hình ảnh và Hệ tọa độ thống nhất (PyMuPDF-first)

Kiểm chứng toàn bộ 10 báo cáo `r2B02` cho thấy 100% sử dụng `pdf_render_policy: normalized_memory_v1` và hệ tọa độ `pdf_points_top_left`. Để loại bỏ hoàn toàn rủi ro lệch tọa độ (`CropBox`, `/Rotate`, trục tọa độ) và chi phí tải PDF hàng chục MB khi vừa dùng `PDF.js` ở trình duyệt vừa dùng `PyMuPDF` ở máy chủ:

- **Dùng một bộ dựng ảnh duy nhất từ Mốc 3 (`PyMuPDF`):** Backend dựng cả **ảnh trang đầy đủ** (trả về kèm kích thước chuẩn hóa để Frontend vẽ lớp phủ SVG tô chính xác từng `bbox` dẫn chứng và chuyển nhanh tới vùng trích dẫn) lẫn **ảnh cắt cận cảnh (`target` và `context`)**, sử dụng hàm công khai tái lập đúng logic `processing_pdf()`, xoay trang `pdf_points_top_left_rotated` (`90/180/270°`), kiểm sai số kích thước trang `0,2 pt` và `valid_bbox` của [review_packet.py](file:///C:/kk_2/OCR_pdf/src/ocr_pipeline/review_packet.py#L135-L170) (tuyệt đối không import hàm nội bộ `_crop`).
- **Xử lý nút thắt hiệu năng:** Không khởi tạo tiến trình Python mới hay băm lại toàn bộ PDF cho mỗi request `GET /evidence/{id}/crop`. Vì `backend/api` khóa `pymupdf` cùng dải tương thích với OCR (`>=1.24.0,<=1.28.2`), dịch vụ ảnh dùng một worker hoặc pool nội bộ giữ cache có giới hạn dung lượng trên đĩa và RAM, khóa theo `(pdf_sha256, render_policy, page, transforms_hash, bbox_norm, dpi)` và kiểm nhanh `(size, mtime_ns)` trước khi băm lại khi cần.
- Nếu không khớp kích thước hoặc `bbox` ngoài khung trang, khóa tô khung và hiển thị ảnh nguyên trang kèm cảnh báo rõ ràng. Trì hoãn hỗ trợ `PDF.js` (kèm HTTP `206 Range`) về giai đoạn mở rộng sau khi luồng PyMuPDF đã nghiệm thu xong.

### 4.2. SQLite chung, khóa lạc quan và thừa kế quyết định 2 mức (`review_decisions.jsonl`)

- **Kho dữ liệu tập trung:** Một tệp SQLite dùng chung (`var/dti/db/dti.sqlite`, chế độ WAL, giao dịch ngắn, khóa lạc quan qua cột `row_version` trả về `HTTP 409 Conflict` khi hai thao tác sửa đụng nhau). Lưu tách bạch: tài liệu & PDF Registry, nguồn OCR đã xác minh, tác vụ, lượt chạy phân tích (`run_id`), điểm đề xuất máy, danh sách dẫn chứng, **quyết định chuyên gia**, bản chép tay của người duyệt khi OCR sai, nhật ký thay đổi dạng chỉ thêm (`append-only`), và các phiên bản trọng số.
- **Thừa kế quyết định 2 mức (`review_decisions.jsonl`):** Mỗi quyết định xuất/nhập mang mã sự kiện UUID duy nhất, `pdf_sha256`, `ocr_receipt_sha256`, `company_code`, `report_year`, `indicator_code`, `rubric_version`, `page`, `bbox` dẫn chứng, điểm duyệt, lý do và loại quy trình (`assisted` vs `blind`). Khi chạy lại trên phiên bản thuật toán DTI hoặc phiên bản OCR mới:
  1. **Mức 1 (`EXACT_MATCH`):** Khớp toàn bộ `pdf_sha256` + `ocr_receipt_sha256` + `indicator_code` + `rubric_version` + doanh nghiệp–năm + nguồn dẫn chứng còn hợp lệ → tự động kế thừa trạng thái đã duyệt, hiển thị song song chênh lệch với điểm máy mới (nếu thuật toán DTI thay đổi).
  2. **Mức 2 (`PDF_ANCHORED_CARRY_OVER`):** Khớp `pdf_sha256` + `indicator_code` + `rubric_version` + doanh nghiệp–năm, nhưng `ocr_receipt_sha256` thay đổi (ví dụ sau khi OCR V8.1 cải thiện cổng dấu) → đối chiếu vùng nguồn theo `(page, bbox IoU >= 0,5)`. Giữ quyết định cũ dưới trạng thái `CARRIED_OVER_SPOT_CHECK` (không xóa công sức duyệt tay trên hàng nghìn chỉ báo), chỉ đẩy vào hàng chờ **bắt buộc rà lại** những chỉ báo mà văn bản tại `bbox` nguồn thay đổi nội dung số/ngữ nghĩa hoặc điểm đề xuất mới đổi so với lần trước.
  3. Khác `pdf_sha256` hoặc tăng `rubric_version`: không tự áp dụng, đưa vào hàng chờ chấm mới có hiển thị bản cũ để tham khảo. Không nhân đôi sự kiện khi nhập lặp và không tự ghi đè xung đột.

### 4.3. API, Web kiểm duyệt và Gói chấm độc lập rời (Standalone Blind Package)

- **Giao diện Web (Mốc 3):** FastAPI + Uvicorn trên `127.0.0.1`; Frontend dùng React, TypeScript, Vite, Tailwind, ECharts; khi đóng gói được Backend phục vụ tĩnh cùng nguồn. Mở trình duyệt không bao giờ tự kích hoạt OCR. Kiểm tra `Origin` trên mọi yêu cầu ghi (`POST/PATCH/PUT/DELETE`), khóa truy cập tệp ngoài danh mục đã đăng ký sau `resolve()`, thoát mã HTML khi hiển thị text OCR, và chống tiêm công thức Excel khi xuất bảng.
- **Màn hình và API cốt lõi (`/api/v1`):**
  - Tài liệu & Tổng quan (`GET /dashboard`, `GET /documents`, `POST /documents/register`, `POST /documents/import-ocr`)
  - Đọc trang & 86 từ khóa (`GET /documents/{id}/pages/{n}/image`, `GET /documents/{id}/pages/{n}/text`, `GET /documents/{id}/keywords`)
  - Phân tích & Duyệt có gợi ý (`GET /assessments/{id}`, `GET /evidence/{id}/crop`, `GET /assessments/{id}/search`, `POST /assessments/{id}/reviews` với khóa lạc quan `row_version`)
  - Trọng số & Độ nhạy (`POST /weights/ahp-ballots`, `POST /weights/preview`, `POST /weights/freeze`)
  - Chấm độc lập & Đối soát (`POST /blind-packages/export`, `POST /blind-packages/import`, `POST /blind-adjudications`)
  - So sánh & Xuất bản (`GET /comparisons`, `POST /exports`, `GET /exports/{id}`)
  - Hàng đợi tác vụ OCR/DTI (`POST /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/cancel`, `POST /jobs/{id}/retry` — bật đầy đủ luồng OCR GPU từ Mốc 5)
- **Tách Gói chấm độc lập rời (`Standalone Blind Package` ở Mốc 4):** Để đảm bảo không rò rỉ gợi ý và không xung đột phiên khi hai chuyên gia chấm mù trên máy cục bộ, thay vì chỉ chia sẻ chung giao diện web, hệ thống hỗ trợ xuất ra tệp/thư mục **Gói chấm độc lập tự chứa** cho từng mã chuyên gia (`rater_A`, `rater_B`). Trong gói chấm độc lập:
  - Chỉ chứa ảnh trang PDF đã kiểm chứng hash, văn bản trang thuần và công cụ **tìm kiếm khớp chuỗi chính xác / regex do người chấm tự gõ**.
  - **Tuyệt đối loại bỏ** điểm máy, thứ hạng BM25, danh sách 86 từ khóa hay ánh xạ từ điển gợi ý của `dti_engine`, tên ảnh gợi ý và quyết định của người khác.
  - Sau khi hoàn thành độc lập, hai gói được nhập ngược vào `report-app` / Web để tính **Cohen's kappa trọng số bậc hai liên người chấm (Inter-Rater)**, ghi lại lịch sử tiếp xúc gợi ý (một người từng duyệt có gợi ý trên báo cáo `X` bị tự động loại khỏi tư cách chấm mù cho chính báo cáo `X`) và phân xử tạo tập nhãn vàng độc lập.

### 4.4. Bản xuất bất biến và giao diện lệnh `report-app`

- **Bản xuất bất biến:** SQLite là nguồn chân lý duy nhất cho quyết định đã duyệt. Mỗi lần xuất đóng băng một thư mục `var/dti/exports/<run_id>/<revision>/` từ **một giao dịch đọc duy nhất** trên SQLite, ghi rõ `db_revision`, `weights_version`, `weights_state`, `rubric_version`, `config_sha256` và thời điểm xuất. Xuất 6 sheet Excel (`DTI_Summary`, `Indicators_18`, `Pillars_6`, `Evidence`, `Weights`, `Review_History`), `dti_summary.json`, `review_decisions.jsonl` và `export_manifest.json`, đọc kiểm lại số dòng và tổng điểm trước khi hoàn tất nguyên tử. Khi có chỉnh sửa sau lần xuất, giao diện đánh dấu các bản xuất cũ là `STALE`.

```powershell
# Mốc 1–2 · Đăng ký kho PDF và chạy phân tích DTI thuần CPU trên nguồn OCR cũ
report-app register-pdfs --root D:\PDF\pilot --root var\inputs
report-app analyze --from C:\kk_2\OCR_pdf\scratch\r2b\output\r2B02 --run-id dti_r2b02_v1
report-app export --run-id dti_r2b02_v1

# Mốc 3 · Mở Web kiểm duyệt cục bộ trên 127.0.0.1
report-app serve --host 127.0.0.1

# Mốc 4 · Xuất/nhập gói chấm độc lập và chạy phân tích với bộ trọng số đã chốt
report-app blind-export --run-id dti_pilot --rater rater_a --out var\dti\blind_packages\rater_a
report-app blind-import --package var\dti\blind_packages\rater_a\submissions.json
report-app analyze --from var\ocr\runs\ocr_002 --run-id dti_003 --weights var\dti\weights\v1\weights.json

# Mốc 2 (CLI) & Mốc 5 (Web) · Điều phối chạy OCR mới qua OCR_pdf/run_batch.py rồi nối sang DTI
report-app pipeline --input var\inputs --ocr-output var\ocr\runs\ocr_002 --run-id dti_002
```

---

## 5. Tóm tắt phương pháp tính DTI_AR và đối chiếu QĐ 1567/QĐ-BKHCN

Phần đặc tả đầy đủ nằm trong hai tài liệu V3 đi kèm; tóm tắt các nguyên tắc cốt lõi để nhóm triển khai bám sát:

- **Công thức tổng hợp:** Với điểm nguyên `S_i` thuộc `{0, 1, 2, 3}` trên 18 chỉ báo thuộc 6 trụ cột và bộ trọng số `w_i = 0,5 × a_i + 0,5 × e_i` (tổng bằng 1), tính `DTI_AR = 100 × Σ(w_i × S_i / 3)` và chuẩn hóa từng trụ trên thang 0–100 từ 3 chỉ báo thành phần. Chỉ tính điểm tổng/trụ khi đủ chỉ báo hợp lệ; không thay thiếu bằng 0 hay trộn điểm máy vào ô duyệt trống.
- **Ba nâng cấp phương pháp luận V3 trong [PHUONG_PHAP_DTI_AR_V3.md](PHUONG_PHAP_DTI_AR_V3.md):**
  1. **Xử lý bảng dữ liệu mất cân bằng theo lát cắt năm:** Trong 228 mã của 500 bản ghi có tới 73 mã chỉ xuất hiện 1 năm và 31 mã xuất hiện 4–5 năm, còn mỗi năm từ 2020 đến 2024 đều chứa đúng **100 doanh nghiệp duy nhất**. V3 chọn mặc định tính trọng số khách quan riêng cho từng năm rồi lấy trung bình qua các năm (tránh làm co phương sai nhóm nhiều năm và tránh trộn xu hướng số hóa 2020→2024 với khác biệt giữa doanh nghiệp).
  2. **Kiểm soát thiên lệch mức trung bình bằng CRITIC và SD:** Thực nghiệm số cho thấy phép dịch `c = 1` trong Entropy tuy hạ tỷ số ví dụ thưa `A_rare1 / B_gradual` từ `31,00` xuống `1,07`, nhưng vẫn còn thiên lệch **`5,53 lần`** giữa hai chỉ báo cùng phương sai `[0×5, 1×5]` và `[2×5, 3×5]`, và **`5,74 lần`** với `[3, 0×9]` so với `[1,1,2,2,2,2,3,3,3,3]`. Do đó, V3 đưa thêm **CRITIC** và **SD** trên thang chuẩn hóa biên cố định `x/3` (tỷ số `[0,1] / [2,3]` bằng **`1,00`**) vào báo cáo độ nhạy bắt buộc và quy trình tiền đăng ký lựa chọn công thức trước khi chốt `FROZEN_RESEARCH`.
  3. **Kiểm tra đồng thuận liên chuyên gia trong AHP:** Bên cạnh tỷ số nhất quán `CR < 0,10` (dùng `RI = 0,58` cho `n = 3` và `RI = 1,24` cho `n = 6` theo Saaty 1980), V3 yêu cầu tính mức độ đồng thuận (như `Kendall's W` và phân tán từng cặp) trước khi gộp trung bình nhân AIJ, ngăn tình trạng các phiếu đối nghịch (`5` và `1/5`) tự triệt tiêu thành ma trận nhóm có `CR` đẹp giả tạo.
- **Bổ sung phạm vi pháp lý trong [DOI_CHIEU_18_25_V3.md](DOI_CHIEU_18_25_V3.md):** Giải trình lý do chọn Phụ lục II (Doanh nghiệp lớn, 25 nhóm, 140 tiêu chí) của Quyết định 1567/QĐ-BKHCN làm khung tham chiếu thống nhất cho toàn bộ mẫu niêm yết thay cho Phụ lục I (SME), đồng thời giải trình khoảng trống cấu trúc của 3 chỉ báo công bố phổ biến (`IN2`, `OP1`, `CU1`) hiện chỉ có liên hệ một phần (`P`) và chưa có liên hệ trực tiếp (`G`).

---

## 6. Lộ trình bàn giao Core-First, bằng chứng thực tế và ca kiểm thử

### Lộ trình 6 mốc triển khai (Mốc 0 → Mốc 5)

| Mốc | Công việc kỹ thuật & dữ liệu | Điều kiện nghiệm thu bắt buộc |
|---|---|---|
| **0 · Nền tảng tách biệt & Dữ liệu đầu vào** | Tạo workspace `dti_platform/`, khóa `backend/uv.lock`, cấu hình `.env` trỏ tới `OCR_pdf`. Song song chuẩn bị ngoài mã: xác minh 3–5 PDF giàu DTI (ứng viên `FPT, MBB, MWG, TPB 2024`, `PNJ 2023`, kiểm tra thêm `VIB_Baocaothuongnien_2024 .pdf` sẵn trong `inputs/`) để chạy OCR V8 mẫu; lập nguồn phân ngành ICB/VSIC cho 228 mã. | `OCR_pdf` đạt 0 thay đổi (`extraction_fingerprint() = 0ada8700d6ff5f1a`), toàn bộ test import và CI của OCR đạt; danh sách PDF phát triển và bảng ngành được đăng ký bản v1. |
| **1 · Cầu nối nguồn & PDF Registry** | Xây `ocr_cpu_worker.py` persistent bridge (`discover_sources`, `verify_source`), PDF Registry tra theo `pdf_sha256`, adapter đọc `document.json`/`extraction.json`/`manifest.json`/`validation.json` kèm suy luận header/đơn vị bảng và ranh giới luồng đọc. | Đọc và kiểm tra toàn vẹn được toàn bộ 10 nguồn `r2B02` (1.172 trang) và ánh xạ đúng cả 10 tệp PDF gốc qua `pdf_sha256` hoàn toàn trên CPU. |
| **2 · Lõi `dti_engine` + CLI + Xuất (Cổng Core-First)** | Hoàn thiện chỉ mục 2 tầng, lọc nhiễu BCTC/hợp đồng, bộ luật Python 18 chỉ báo, `PROVISIONAL` DTI, quy tắc `NOT_EVALUATED`/độ phủ, SQLite WAL, CLI `report-app analyze/export/pipeline`, xuất Excel 6 sheet, JSON và `review_decisions.jsonl`. | **Cổng bắt buộc trước khi làm Web:** Chạy và kiểm toán thủ công trên 10 nguồn `r2B02` và 3–5 báo cáo giàu DTI; mọi điểm dương truy vết được tận ô/đoạn nguồn; SMC p48 và khấu hao phần mềm CLL không gây dương tính giả; hoàn tất tối ưu cấu trúc bằng chứng trước khi đóng băng API. |
| **3 · API & Web Kiểm duyệt (PyMuPDF-First)** | Dựng FastAPI `127.0.0.1`, sinh `contracts/openapi/v1.json`, dựng React + TS + ECharts, xem trang & crop thống nhất bằng PyMuPDF + SVG bbox overlay kèm LRU cache, luồng duyệt có gợi ý, khóa lạc quan `409`, cảnh báo độ phủ và cảnh báo bản xuất `STALE`. | Hai màn hình xem trang PDF/bbox (kể cả trang xoay) và duyệt 18 chỉ báo chạy ổn định; sửa đồng thời trả `409`; file xuất khớp SQLite theo `db_revision`. |
| **4 · Nghiên cứu, Trọng số & Chấm độc lập** | Nhập phiếu AHP + `CR` + kiểm tra đồng thuận; tính Entropy theo lát cắt năm, CRITIC (`x/3`), SD và báo cáo độ nhạy; bật 3 trạng thái chốt (`PROVISIONAL` / `FROZEN_PILOT` / `FROZEN_RESEARCH`); xuất/nhập **Standalone Blind Package** cho 2 chuyên gia + tính Kappa + phân xử; thừa kế quyết định 2 mức. | Kiểm tra gói chấm mù rò rỉ = 0 (API + tệp + chỉ hỗ trợ tìm literal); tái lập 100% điểm lịch sử với `weights.json` cố định; bài kiểm thừa kế IoU sau tái OCR đạt. |
| **5 · Điều phối OCR GPU trên Web & Mở rộng** | Bổ sung Web Job Queue gọi `OCR_pdf/run_batch.py` (đọc tiến độ `mode=ro` từ `batch_state.sqlite`, cơ chế hủy an toàn giết trọn cây tiến trình con theo cơ chế `process_tree`/Job Object để nhả VRAM và GPU lease). Chỉ sau khi có tập nhãn độc lập mới thử nghiệm PhoBERT/LLM hoặc bổ sung `PDF.js` vector viewer. | Test ngắt/hủy tác vụ GPU trên Windows không để sót tiến trình con hay kẹt `gpu_lease`; so sánh AI thực hiện trên tập kiểm định đã khóa theo giao thức đăng ký trước. |

### Bằng chứng đã kiểm khi lập kế hoạch

Kiểm chứng trực tiếp tại mốc Git `ac67962` (có thay đổi cục bộ chưa commit; `extraction_fingerprint = 0ada8700d6ff5f1a`) bằng `OCR_pdf/.venv/Scripts/python.exe -B`:

- **10 nguồn OCR V8 hoàn chỉnh trong `OCR_pdf/scratch/r2b/output/r2B02`:** Cả 10 đều vượt qua `discover_sources` + `verify_source` và giữ trạng thái `NEEDS_REVIEW`, tổng cộng 1.172 trang và 25.574 cảnh báo OCR; toàn bộ 10 PDF gốc tương ứng vẫn tồn tại và khớp SHA-256 tại `D:\PDF\pilot\` (dẫn chứng lý do cần PDF Registry theo `pdf_sha256`):
  - 8/10 báo cáo thuộc năm **2020** (`SMC` 73 tr., `EVF` 84 tr., `GEG` 90 tr., `VIX` 116 tr., `LEC` 119 tr., `SGN` 127 tr., `ASM` 151 tr., `HDC` 182 tr.) và 2/10 thuộc năm **2024** (`COM` 114 tr., `CLL` 116 tr.).
  - 8/10 báo cáo chỉ khớp 1–2 cụm từ khóa khác nhau trong 86 từ khóa gốc (ví dụ `SMC 2020` có 8 lượt `"tài chính số"` là mã hợp đồng ở trang 48; `CLL 2024` và `SMC 2020` có `"phần mềm"` chủ yếu trong bảng khấu hao TSCĐ vô hình). Chỉ `GEG 2020` (9 cụm khác nhau / 29 lượt khớp ở bộ đếm và nhiều dẫn chứng toàn văn), `EVF 2020` (5/7) và một phần `COM 2024` (2/4) có nội dung số rõ nét.
- **Đặc trưng cấu trúc thực tế đã đo trong `document.json` và `extraction.json`:**
  - `COM 2024` có 1.886 chunks (1.736 text/table, độ dài trung bình **32,1 từ/chunk**; 1.261/1.886 chunks mang `needs_review=True`), 105 bảng; mục `s0081` chứa tới 446 chunks.
  - `GEG 2020` có 3.943 chunks, 27 mục và 216 bảng; `s0024` chứa 702 chunks, `s0025` chứa 552 chunks, `s0001` trải dài trang 7–90.
  - Toàn bộ 10 nguồn có `table_stitch.logical_tables = []`, `coordinate_space = pdf_points_top_left`, `pdf_render_policy = normalized_memory_v1`, và trong `extraction.json` sử dụng `ocr_structure_bridge` / `source_dispositions` / `layout_review` (không dùng khóa `docling` ở cấp trang).
- **Thực trạng danh mục & thư mục `inputs/`:** [Danh_muc_500_ban_ghi.csv](file:///C:/kk_2/BaiBao/Kiem_tra_2000_20261204/Danh_muc_500_ban_ghi.csv) chứa 500 dòng (228 mã duy nhất, đúng 100 DN mỗi năm 2020–2024, thiếu cột ngành, có UTF-8 BOM). Các mã ứng viên giàu DTI (`FPT`, `MBB`, `MWG`, `TPB 2024` và `PNJ 2023`) đã có tên trong CSV nhưng chưa xác minh file PDF vật lý hay kết quả OCR V8; thư mục `OCR_pdf/inputs/` hiện chỉ chứa 10 PDF khác (trong đó có `VIB_Baocaothuongnien_2024 .pdf` có dấu cách thừa ở tên tệp).

### Ca kiểm thử bắt buộc khi triển khai

1. **Bất biến OCR (Mốc 0–5):** Sau mỗi thay đổi của `dti_platform`, `extraction_fingerprint()` trong `OCR_pdf` vẫn giữ `0ada8700d6ff5f1a`; `tests/unit/test_import_contracts.py` và `tests/unit/test_ci_workflow.py` pass nguyên trạng; thư mục OCR nguồn hoàn toàn chỉ đọc đối với `dti_engine` và `report-app`; lỗi của DTI không thay đổi trạng thái hoàn tất hay bảng đếm 86 từ khóa của OCR.
2. **PDF Registry & Bảo mật đường dẫn:** Tra cứu thành công 10 PDF `r2B02` khi đặt ở `var/inputs/` hoặc thư mục cấu hình khác đường dẫn gốc trong `manifest.json`; từ chối đọc tệp ngoài root đã đăng ký hoặc symlink trỏ ra ngoài; phát hiện ngay khi `pdf_sha256` sai lệch.
3. **Suy luận bảng & ranh giới cửa sổ:** Không ghép nối lẫn lộn chunk sang mục/bảng/cột bên cạnh trong các mục khổng lồ như `COM s0081` (446 chunks) hoặc `GEG s0024` (702 chunks); đọc đúng đơn vị và năm từ chunk đứng ngay phía trên bảng dù `table_stitch.logical_tables` rỗng.
4. **Lọc nhiễu & Ngữ cảnh 18 chỉ báo:** `SMC 2020` trang 48 giữ 8 lượt trong bộ đếm OCR nhưng cho điểm 0 ở DTI; bảng khấu hao phần mềm (`CLL`, `SMC`), câu `"đổi mới phong cách"`, đại từ `"ai"`, chức danh `"Hội đồng quản trị"` không tự tạo điểm dương; câu kế hoạch tương lai có con số không nâng IN2 lên 3; tách riêng dự toán chưa duyệt và ngân sách đã duyệt/thực chi cho `ST2`; phát hiện đúng phủ định, nhầm chủ thể và xung đột cùng hệ thống–cùng kỳ.
5. **Thang điểm, Độ phủ & Hệ tọa độ ảnh:** Đủ 18 chỉ báo bằng `0`, `2`, `3` cho `DTI_AR` đúng `0`, `66,67`, `100`; trang thiếu text hoặc hỏng kích hoạt `NOT_EVALUATED` đúng cấp độ, còn vùng ảnh không đọc được cục bộ chỉ bật **Cảnh báo độ phủ** kèm danh sách trang; PyMuPDF dựng ảnh trang + SVG bbox overlay và ảnh crop khớp chính xác trên `original_v1`, `normalized_memory_v1` và các trang xoay `90/180/270°`.
6. **Toán học Trọng số, Cố định & Độ nhạy:** Entropy theo lát cắt năm không làm biến dạng phương sai nhóm 4–5 năm; **CRITIC (`x/3`)** bất biến giữa hai cột `[0×5, 1×5]` và `[2×5, 3×5]` (tỷ số `1,00`); bộ kiểm tra AHP từ chối ma trận có `CR >= 0,10` và bật cảnh báo không đồng thuận khi chuyên gia đánh giá đối nghịch (`5` và `1/5`); dùng lại `weights.json` đã chốt khi thêm báo cáo mới không làm dịch điểm báo cáo cũ.
7. **Thừa kế quyết định, Độc lập & Tác vụ:** Khóa lạc quan trả `409` khi ghi đè; nhập lại `review_decisions.jsonl` không nhân đôi sự kiện và kế thừa đúng cả Mức 1 (khớp `ocr_receipt_sha256`) lẫn Mức 2 (`pdf_sha256` giống, `ocr_receipt_sha256` mới, `bbox IoU >= 0,5`); Gói chấm độc lập rời không chứa gợi ý máy/BM25/từ khóa DTI ở bất kỳ tệp hay API nào; hủy job OCR GPU ở Mốc 5 giải phóng hoàn toàn cây tiến trình con và `gpu_lease`.

**Điểm bắt đầu triển khai:** Bắt đầu ngay **Mốc 0** bằng việc tạo workspace `dti_platform/` tách biệt bên cạnh `OCR_pdf`, khóa `uv.lock`, đồng thời xác minh và bổ sung nguồn 3–5 PDF giàu DTI cùng bảng phân ngành ICB/VSIC cho 228 mã trước khi bước vào Mốc 1.
