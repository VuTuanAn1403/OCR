# Kế hoạch V2 · Tích hợp OCR PDF và đánh giá chuyển đổi số từ báo cáo thường niên

**Trạng thái** · Tài liệu thiết kế. Cấu trúc, lệnh và API bên dưới là đích triển khai. Chưa có ứng dụng DTI chạy được trong checkout này.

**Mục tiêu sản phẩm** · Người dùng chọn PDF mới hoặc kết quả OCR cũ, xem 86 từ khóa, tra cứu dẫn chứng, duyệt 18 chỉ báo và xuất điểm DTI_AR theo doanh nghiệp và năm. Một trang web cục bộ quản lý toàn bộ quy trình. Backend bao gồm hệ thống OCR V8, bộ đếm từ khóa, bộ phân tích DTI và API. Frontend là cổng thao tác của người dùng.

[Phương pháp tính và kiểm tra độ nhạy](PHUONG_PHAP_DTI_AR.md) · [Đối chiếu 18 chỉ báo với 25 nhóm](DOI_CHIEU_18_25.md) · [Ma trận CSV](MA_TRAN_18x25.csv)

## 1. Kiến trúc tổng thể

**OCR V8 là một phân hệ của Backend.** Backend tiếp nhận yêu cầu của Frontend qua API, quản lý tác vụ, chạy OCR hoặc xác minh kết quả cũ, tính DTI, lưu quyết định và tạo báo cáo. Dữ liệu là nơi lưu kết quả. Các tiến trình OCR chạy riêng để sử dụng GPU và giải phóng tài nguyên sau mỗi pha.

```mermaid
flowchart TB
    subgraph FE["FRONTEND · Giao diện người dùng"]
        direction LR
        U["Tài liệu và tiến độ OCR"]
        V["PDF, từ khóa và 18 chỉ báo"]
        W["Duyệt, so sánh và xuất báo cáo"]
    end
    subgraph BE["BACKEND · Xử lý nghiệp vụ"]
        API["API nội bộ"]
        JOB["Điều phối tác vụ"]
        subgraph OCR["backend/ocr · Hệ thống OCR V8"]
            direction LR
            A["Nhận PDF và OCR GPU"] --> B["Docling và cấu trúc"]
            B --> C["Xuất Markdown và JSON"]
            C --> D["Đếm 86 từ khóa và xác nhận kết quả"]
            Z["Xác minh nguồn OCR đã có"]
        end
        subgraph DTI["backend/dti · Phân tích chuyển đổi số"]
            direction LR
            E["Tìm dẫn chứng"] --> F["Chấm 18 chỉ báo"]
            F --> G["6 trụ cột và DTI_AR"]
        end
        R["Duyệt, lịch sử, trọng số và xuất file"]
        API --> JOB
        JOB -->|PDF mới| A
        JOB -->|Kết quả cũ| Z
        D -->|Bật thêm DTI| Z
        Z -->|Toàn văn, nguồn và gợi ý từ khóa| E
        G --> R
        API <--> R
    end
    subgraph DATA["DỮ LIỆU · Lưu trữ"]
        P[("PDF, kết quả OCR và biên nhận")]
        S[("SQLite DTI, phiên bản trọng số và bản xuất")]
    end
    U <--> API
    V <--> API
    W <--> API
    P --> A
    D --> P
    P --> Z
    R <--> S
```

**Ba luồng người dùng** cùng đi qua Backend.

| Chế độ | Đường đi | Điều kiện kết thúc |
|---|---|---|
| Chỉ OCR | API → điều phối → OCR V8 → đếm từ khóa | Kết quả OCR và Excel từ khóa được xác minh và ghi nhận như hiện tại. |
| OCR và chấm DTI | Chạy xong OCR, đóng tác vụ GPU, xác minh nguồn rồi chuyển sang DTI | Lưu riêng kết quả từng bước. Nếu DTI lỗi, chỉ chạy lại DTI. |
| Phân tích báo cáo đã OCR | API → xác minh kết quả cũ trong phân hệ OCR → DTI | CPU đọc nguồn, không khởi động OCR hay Docling. |

## 2. Cấu trúc thư mục sau khi tích hợp

Hai khối sản phẩm nằm ngang hàng tại gốc. **Toàn bộ mã OCR nằm trong `backend/ocr/`**, gồm cả mã nhận dạng, cấu trúc, từ khóa, báo cáo và công cụ chạy. Cây sau mô tả trạng thái đích, lược các tệp phụ.

```text
OCR_pdf/
├── backend/
│   ├── ocr/                              # Dự án OCR V8 nguyên khối, có gốc riêng
│   │   ├── src/
│   │   │   ├── ocr_pipeline/             # Điều phối OCR và kiểm tra kết quả
│   │   │   ├── ocr_pdf_io/               # Đọc, dựng PDF và hệ tọa độ
│   │   │   ├── ocr_recognition/          # Nhận dạng chữ
│   │   │   ├── ocr_layout/               # Bố cục trang
│   │   │   ├── ocr_structure/            # Docling và bảng
│   │   │   ├── ocr_document/             # Ghép trang, Markdown, JSON
│   │   │   ├── ocr_text/                 # Chữ, dấu và bảo toàn số
│   │   │   ├── ocr_keywords/             # Đếm 86 từ khóa và biến thể
│   │   │   ├── ocr_reporting/            # Excel và công bố kết quả OCR
│   │   │   ├── ocr_workers/              # Tiến trình CPU và GPU của OCR
│   │   │   ├── ocr_runtime/              # Cấu hình, tiến trình, định danh mã
│   │   │   ├── ocr_contracts/
│   │   │   ├── ocr_artifacts/
│   │   │   └── ocr/                      # Lớp tương thích cũ
│   │   ├── config/                       # Profile và từ điển OCR
│   │   ├── requirements/                 # Khai báo và khóa thư viện OCR theo hệ điều hành
│   │   │   ├── v62/                      # Hai môi trường GPU độc lập
│   │   │   │   ├── text-gpu.in           # Pha A · nhận dạng chữ và bố cục
│   │   │   │   ├── windows-text-gpu.lock
│   │   │   │   ├── linux-text-gpu.lock
│   │   │   │   ├── docling-gpu.in        # Pha B · phân tích cấu trúc
│   │   │   │   ├── windows-docling-gpu.lock
│   │   │   │   └── linux-docling-gpu.lock
│   │   │   └── v63/                      # Điều phối và xử lý trên CPU
│   │   │       ├── cpu-app.in
│   │   │       ├── cpu-app.constraints.txt
│   │   │       ├── windows-cpu-app.lock
│   │   │       └── linux-cpu-app.lock
│   │   ├── .venv/                        # Python 3.11 · điều phối OCR và xuất dữ liệu
│   │   ├── .venv-v62/                    # Thư mục chứa hai môi trường Python 3.11
│   │   │   ├── text/                     # Worker GPU pha A
│   │   │   └── docling/                  # Worker GPU pha B
│   │   ├── models/
│   │   │   └── v62/runtime-models.json   # Phiên bản và SHA-256 của mô hình OCR
│   │   ├── assets/
│   │   ├── scripts/                      # Gồm docling_structure_worker.py
│   │   ├── benchmark/
│   │   ├── tests/
│   │   ├── run_ocr.py
│   │   ├── run_batch.py
│   │   ├── setup.py
│   │   ├── pyproject.toml                # Gói OCR và các nhóm phụ thuộc, gồm app
│   │   └── README.md
│   │
│   ├── dti/                              # Tính điểm và phân tích thuần CPU
│   │   ├── src/dti_engine/
│   │   │   ├── contracts/                # Nguồn, dẫn chứng, điểm, phiên bản
│   │   │   ├── retrieval/                # BM25 và tìm gần đúng có kiểm soát
│   │   │   ├── evidence/                 # Cửa sổ ngữ cảnh, lọc nhiễu, truy nguồn
│   │   │   ├── scoring/                  # Luật riêng cho 18 chỉ báo
│   │   │   └── weighting/                # AHP, Entropy, điểm trụ và DTI_AR
│   │   ├── config/                       # Chỉ báo, ánh xạ từ khóa, luật, AHP mẫu
│   │   ├── tests/
│   │   ├── pyproject.toml                # Phụ thuộc trực tiếp của dti_engine
│   │   └── README.md
│   │
│   ├── api/                              # FastAPI và các ca sử dụng chung cho web, CLI
│   │   ├── src/report_app/
│   │   │   ├── main.py
│   │   │   ├── cli.py
│   │   │   ├── routes/v1/                # documents, jobs, assessments, reviews, weights
│   │   │   ├── schemas/                  # Dữ liệu gửi, nhận và lỗi
│   │   │   ├── services/                 # Quản lý tài liệu, duyệt, so sánh, xuất
│   │   │   ├── jobs/                     # Hàng đợi nền và quản lý vòng đời tác vụ
│   │   │   ├── adapters/                 # Gọi OCR qua tiến trình riêng, gọi dti_engine
│   │   │   ├── persistence/              # SQLite, giao dịch, lịch sử
│   │   │   ├── exports/                  # Excel, JSON, JSONL
│   │   │   └── core/                     # Cấu hình, phiên người dùng, log
│   │   ├── bridge/                       # Đọc nguồn, cắt ảnh bằng môi trường OCR CPU
│   │   ├── migrations/
│   │   ├── tests/{unit,integration,contract}/
│   │   ├── pyproject.toml                # Thư viện API và gói dti_engine nội bộ
│   │   └── README.md
│   ├── pyproject.toml                    # Workspace uv gồm api và dti
│   ├── uv.lock                           # Khóa phiên bản dùng chung cho API và DTI
│   ├── .python-version                   # Python 3.11 cho workspace
│   ├── .venv/                            # Môi trường CPU dùng chung cho API và DTI
│   ├── .env.example                      # Mẫu cấu hình đường dẫn OCR, dữ liệu và cổng API
│   ├── .env                              # Giá trị thực trên máy, không đưa lên Git
│   └── README.md
│
├── frontend/                             # Ứng dụng React + TypeScript
│   ├── src/
│   │   ├── app/                          # Khởi tạo ứng dụng, router, layout
│   │   ├── pages/                        # Ghép các tính năng thành màn hình
│   │   ├── features/
│   │   │   ├── dashboard/                # Tiến độ và thống kê
│   │   │   ├── documents/                # PDF, metadata, lịch sử OCR
│   │   │   ├── jobs/                     # Chạy, theo dõi, thử lại tác vụ
│   │   │   ├── keywords/                 # 86 từ khóa và ngữ cảnh
│   │   │   ├── assessment/               # 6 trụ cột, 18 chỉ báo, dẫn chứng
│   │   │   ├── reviews/                  # Duyệt có gợi ý và chấm độc lập
│   │   │   ├── comparison/               # So sánh doanh nghiệp và năm
│   │   │   ├── weights/                  # Tập tham chiếu, độ nhạy, chốt phiên bản
│   │   │   └── exports/                  # Tạo và tải bản xuất theo phiên bản
│   │   ├── shared/
│   │   │   ├── api/                      # Client và kiểu dữ liệu sinh từ OpenAPI
│   │   │   ├── ui/                       # Bảng, biểu mẫu, trạng thái trống và lỗi
│   │   │   ├── pdf-viewer/               # PDF.js, chuyển trang, tô vùng bằng chứng
│   │   │   ├── charts/                   # ECharts
│   │   │   └── lib/                      # Định dạng, tiện ích dùng chung
│   │   ├── assets/
│   │   └── main.tsx
│   ├── public/
│   ├── tests/{unit,component}/
│   ├── package.json                      # Thư viện, công cụ phát triển và lệnh npm
│   ├── package-lock.json                 # Khóa phiên bản thư viện Frontend
│   ├── .nvmrc                            # Phiên bản Node.js dùng cho phát triển và CI
│   ├── node_modules/                     # Thư viện npm đã cài tại máy
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── .env.example                      # Mẫu cấu hình công khai, gồm đường dẫn API
│   ├── .env.local                        # Cấu hình Frontend tại máy
│   └── README.md
│
├── contracts/                            # Hợp đồng giao tiếp Backend ↔ Frontend
│   ├── openapi/v1.json                   # Sinh từ Backend
│   ├── schemas/                          # Phiên bản dữ liệu trao đổi và quyết định
│   └── examples/                         # Mẫu nhỏ, không chứa báo cáo thật
├── tests/e2e/                            # Kiểm thử toàn sản phẩm
├── scripts/                              # Khởi động và đóng gói toàn sản phẩm
├── docs/development/dti/                 # Kế hoạch, phương pháp, bảng đối chiếu
├── .github/workflows/                    # CI theo phân hệ và kiểm tra hợp đồng
├── var/                                  # Dữ liệu mới trên máy, loại khỏi Git
│   ├── inputs/                           # PDF đầu vào
│   ├── ocr/runs/                         # Kết quả OCR đã xác minh
│   └── dti/
│       ├── db/dti.sqlite                 # Quyết định chung cho nhiều đợt
│       ├── runs/<run_id>/                # Nguồn, cấu hình và điểm đề xuất
│       ├── weights/<version>/            # Trọng số và báo cáo độ nhạy
│       ├── exports/<run_id>/<revision>/  # Bản xuất bất biến
│       ├── cache/                        # Ảnh dựng khi xem
│       └── logs/
└── README.md                             # Cài đặt và vận hành sản phẩm
```

Các ký hiệu `{…}` chỉ các thư mục đồng cấp. Cây trên thể hiện đường dẫn mặc định khi cài mới. Dữ liệu và môi trường cũ được giữ ở đường dẫn hiện hữu trong giai đoạn chuyển đổi. Thư mục `var/` là mặc định cho lượt mới do ứng dụng quản lý.

### 2.1. Quản lý thư viện và môi trường theo phân hệ

Hệ thống có **4 môi trường Python** và **1 bộ thư viện Node.js**. Ba môi trường Python thuộc OCR V8. API và DTI khai báo thư viện riêng, cùng dùng môi trường thứ tư. Các đường dẫn trong bảng tính từ gốc sản phẩm.

| Phân hệ | Nơi khai báo và khóa phiên bản | Nơi cài tại máy | Thư viện và công việc chính |
|---|---|---|---|
| OCR · điều phối CPU | `backend/ocr/pyproject.toml` nhóm `app` và `backend/ocr/requirements/v63/` | `backend/ocr/.venv/` | PyMuPDF, Pydantic, PyYAML, psutil, OpenPyXL. Điều phối, đọc nguồn, dựng ảnh, đếm từ khóa và xuất Excel. |
| OCR · GPU pha A | `backend/ocr/requirements/v62/text-gpu.in` và lock `text-gpu` | `backend/ocr/.venv-v62/text/` | PyTorch, VietOCR, ONNX Runtime GPU, OpenCV và NumPy. |
| OCR · GPU pha B | `backend/ocr/requirements/v62/docling-gpu.in` và lock `docling-gpu` | `backend/ocr/.venv-v62/docling/` | Docling Slim, PyTorch, OpenCV và NumPy. |
| DTI · phân tích CPU | `backend/dti/pyproject.toml` và `backend/uv.lock` | `backend/.venv/` | Tìm dẫn chứng, BM25, chấm chỉ báo, AHP và Entropy. Khai báo các gói mà bộ phân tích sử dụng trực tiếp tại đây. |
| API · dịch vụ và CLI | `backend/api/pyproject.toml` và `backend/uv.lock` | `backend/.venv/` | FastAPI, Uvicorn, Pydantic, OpenPyXL, gói nội bộ `dti_engine` và `sqlite3` của Python. |
| Frontend · web | `frontend/package.json` và `frontend/package-lock.json` | `frontend/node_modules/` | React, PDF.js và ECharts. TypeScript, Vite và Tailwind CSS thuộc nhóm công cụ phát triển. |

**Cài đặt và cập nhật**

- **OCR** giữ các tệp `.in`, ràng buộc CPU và lock theo từng hệ điều hành của V8. Chọn đúng lock Windows hoặc Linux cho từng môi trường. Dùng `backend/ocr/scripts/setup_v62.py` cho hai worker. Pha A và B đang yêu cầu các phiên bản NumPy và OpenCV khác nhau. Cầu nối `backend/api/bridge/` chạy bằng Python CPU của OCR.
- **API và DTI** dùng `uv` từ thư mục `backend/`, chỉ đưa `api` và `dti` vào workspace. Khi thêm thư viện, sửa khai báo của phân hệ sử dụng, cập nhật `uv.lock` và kiểm thử cả hai. Khi dựng môi trường từ bản đã khóa, chạy `uv sync --locked --all-packages`. OCR được gọi qua tiến trình riêng.
- **Frontend** dùng `npm` từ thư mục `frontend/`. Chốt phiên bản Node.js trong `.nvmrc` sau khi kiểm tra tương thích với bộ công cụ. Dùng `npm ci` để cài theo lock. Chỉ đưa cấu hình công khai vào biến mà Vite gửi tới trình duyệt.
- **Quản lý Git** lưu tệp khai báo, lock, tệp chỉ định phiên bản, `.env.example` và danh mục mô hình. Loại `.venv/`, `.venv-v62/`, `node_modules/`, `.env`, `.env.local`, tệp trọng số mô hình tải về và dữ liệu chạy khỏi Git. Tệp `.env` chứa cấu hình, còn thư mục `.venv/` chứa Python và các gói đã cài.

### 2.2. Trách nhiệm của từng phân hệ

| Thành phần | Quyền sở hữu | Ranh giới |
|---|---|---|
| `backend/ocr` | PDF, OCR, Docling, từ khóa và kiểm tra nguồn | Giữ điểm vào `ocr_pipeline.cli.main`. Worker OCR không nhập DTI hay API web. |
| `backend/dti` | Dẫn chứng, thang chấm, AHP–Entropy và DTI_AR | Nhận dữ liệu có định danh, không phụ thuộc HTTP, trình duyệt, SQLite hoặc GPU. |
| `backend/api` | Điều phối, API, CLI, lưu quyết định và xuất dữ liệu | Hai giao diện CLI và HTTP dùng cùng dịch vụ. Chạy OCR qua tiến trình riêng. |
| `frontend` | Màn hình, thao tác, xem PDF và biểu đồ | Gọi API. Backend kiểm tra và tính lại mọi điểm lưu chính thức. |
| `contracts` | Đặc tả OpenAPI, schema trao đổi, ví dụ | Backend sinh đặc tả, Frontend sinh client. CI kiểm tra tương thích với bản v1. |

## 3. Di chuyển OCR V8 vào Backend

**Thứ tự chuyển đổi** giữ nguyên khả năng kiểm tra kết quả cũ. Đây là một hạng mục riêng, cần hoàn tất trước khi thay thuật toán.

1. **Chốt mốc trước di chuyển.** Ghi nhận Git, tệp chưa commit, `extraction_fingerprint()`, các mã băm theo pha, cấu hình, môi trường, đường dẫn mô hình và một lượt kiểm tra mẫu. Đợi các batch đang chạy kết thúc. Thực hiện thao tác di chuyển trên nhánh tích hợp riêng, không dọn tệp chưa theo dõi hoặc sửa dữ liệu nghiên cứu.
2. **Di chuyển nguyên gốc dự án OCR.** Đưa mã nguồn và các phụ thuộc tương đối của OCR vào `backend/ocr/` cùng cấu hình, script, tài nguyên, registry, bộ test và bộ đóng gói. Giữ `pyproject.toml`, `config/profiles.yaml` và `src/ocr_runtime/paths.py` cùng gốc. Chuyển CI OCR sang thư mục làm việc này. Kiểm tra đường dẫn trong các lệnh benchmark, bộ đóng gói và tài liệu. Không duy trì hai bản mã OCR.
3. **Tách môi trường.** API và thư viện DTI dùng Python 3.11 với môi trường riêng trong `backend/`. Khai báo chính xác hai thành viên workspace là `api` và `dti`. OCR duy trì môi trường supervisor CPU và hai môi trường worker GPU độc lập theo lock gốc. Không di chuyển thẳng các thư mục môi trường ảo. Xác minh đường dẫn hoặc dựng lại từ lock ở vị trí mới, kiểm tra cài đặt editable không còn trỏ về bản mã cũ. Không cài thư viện web vào môi trường OCR.
4. **Giữ tương thích.** Trong giai đoạn chuyển, hai lệnh cũ từ gốc có thể dùng tệp chuyển tiếp mỏng tới `backend/ocr/run_ocr.py` và `backend/ocr/run_batch.py`. Chuyển đường dẫn tương đối về đúng nơi người gọi đã chỉ định, giữ mặc định cũ, đối số và mã thoát. Phần xử lý chỉ tồn tại trong Backend. Đường dẫn chương trình trong giao diện mới luôn đi qua bộ điều phối.
5. **Đối soát.** Bộ băm hiện tại dùng tên tương đối tính từ gốc OCR và byte tệp. Đổi vị trí nguyên khối có thể giữ nguyên mã băm mã nguồn khi tập tệp, thứ tự và nội dung khớp. So sánh trước/sau, kiểm cả script Docling, các pha, cài đặt từ wheel và giới hạn import. Mô hình, font, lock hoặc đường dẫn Python đổi vẫn có thể làm đổi định danh chạy. Khi đó dùng output mới cho OCR mới, không ép resume bằng cách sửa biên nhận hoặc bỏ kiểm tra. Mọi thay đổi riêng của API, DTI và Frontend phải giữ nguyên mã băm OCR.
6. **Chuyển sử dụng và hoàn tác.** Chỉ chuyển mặc định sau khi chạy thử một PDF mới, một batch, chế độ đọc lại và kiểm 10 nguồn cũ. Nếu lệch, quay lại bản phát hành và cấu hình đường dẫn trước chuyển đổi. Giữ riêng đầu ra mới để đối soát. Không tự di chuyển các thư mục cũ mà `source.json` đã trỏ đến.

Căn cứ hiện tại gồm `src/ocr_runtime/{paths,fingerprint}.py`, `src/ocr_pipeline/{backend,analysis_run,review_packet}.py`, `tests/unit/test_analysis_run.py` và `tests/unit/test_import_contracts.py`. Sau di chuyển, các đường dẫn này đều tính từ `backend/ocr/`.

## 4. Hợp đồng giữa OCR và DTI

### Đọc nguồn và quản lý tác vụ

- Backend gọi tiến trình OCR bằng danh sách đối số, với thư mục làm việc và Python của OCR. Tác vụ có mã riêng, một hàng đợi GPU, trạng thái từng bước và lỗi từng tài liệu. Chờ tiến trình kết thúc, xác nhận báo cáo batch và trạng thái công bố từng tài liệu trước khi chuyển cho DTI. Nếu batch có lỗi cục bộ, xử lý tài liệu thành công đã kiểm được, giữ hàng lỗi. Nếu công bố bị ngắt thì chờ phục hồi và xác minh lại.
- Dùng `discover_sources` và `verify_source` qua cầu nối CPU cho cả lượt mới và cũ. Nếu nguồn là lượt đếm lại, truy về extraction gốc và kiểm lại mã băm. Giữ `result.md` để đối chiếu bộ đếm, `document.json` để đọc mục, đoạn, bảng, `extraction.json` để đối chiếu nguyên văn, trang, mã khối, ô và tọa độ. Tệp Markdown đơn lẻ thiếu nguồn xác minh không đủ để chốt điểm.
- Dùng dẫn chứng trong `keyword_counts.json` và các biến thể đã chấp nhận của `keyword_two_tier.json` để gợi ý. Giữ riêng mục đang chờ. Không thay chính sách `literal_v1`, biên nhận, Excel hay SQLite OCR. Nếu không tìm thấy từ khóa trong 86 cụm vẫn tìm toàn văn cho cả 18 chỉ báo.
- Lấy mã và năm từ danh mục đã đối chiếu. Khi thiếu có thể đề xuất từ tên tệp, yêu cầu xác nhận nếu mâu thuẫn. Chấp nhận cả giai đoạn 2020–2024, bỏ giới hạn năm của dự án mẫu. Không mặc định ngành ngân hàng. Lưu riêng bảng ngành có nguồn và phiên bản, dùng từ khóa chung khi chưa biết ngành. Xác định thời gian so với năm báo cáo, không theo ngày chạy máy.
- Ghi mã nguồn PDF, biên nhận, bản ngữ liệu, mã thuật toán, cấu hình và phiên bản thang điểm theo từng lượt. `resume` chỉ tái dùng công việc khớp đầy đủ định danh. Nếu đầu vào thay đổi, tạo lượt mới. Tiến trình DTI lỗi không thay trạng thái hoàn tất của OCR.

### Tìm dẫn chứng và chấm 18 chỉ báo trên CPU

1. Lập chỉ mục theo mục, đoạn và dòng bảng. Với đoạn ngắn, lấy đoạn trước và sau cùng mục, mở rộng dần tới khoảng 150 từ, tối đa 300 từ cho mỗi cửa sổ. Chỉ nối qua trang khi có dấu nối tiếp cùng luồng. Tránh ghép cột báo, tiêu đề, bảng hoặc chủ thể khác nhau. Với bảng, giữ tiêu đề cột, chỉ tiêu, đơn vị, năm và mã ô. Giữ ánh xạ từng phần về nguyên văn.
2. Tìm theo cụm từ và BM25 trên văn bản có dấu. Tạo thêm chỉ mục bỏ dấu, chuẩn hóa đ/d, chỉ dùng làm gợi ý cho cụm từ hai âm tiết trở lên có kiểm tra ngữ cảnh. Với AI, BI và mã ngắn, yêu cầu ranh giới từ và ngữ cảnh công nghệ. Không sửa OCR để phù hợp với câu truy vấn.
3. Nhận diện thuyết minh kế toán, khấu hao, số hợp đồng, mục lục và nội dung lặp. Loại phát hiện thiếu quan hệ với hoạt động số, vẫn giữ khoản đầu tư công nghệ được thuyết minh cụ thể. Không chấm chỉ dựa vào “đổi mới”, tên hội đồng quản trị, chữ “phần mềm” hoặc một con số đứng gần từ khóa.
4. Gộp các cửa sổ trùng nguồn. Xếp hạng theo khớp cụm, ngữ cảnh và BM25, ưu tiên nguyên văn có dấu, phân xử đồng hạng theo trang và mã khối. Giữ tối đa 5 dẫn chứng riêng biệt cho mỗi chỉ báo, cho phép chuyên gia tìm thêm và bổ sung vị trí nguồn. Mọi điểm dương cần trích dẫn, lý do, mã điều kiện chấm và đường về trang gốc.
5. Chọn mức cao nhất có đủ bằng chứng cho đúng chủ thể, kỳ và hoạt động. Không cộng điểm theo số lần khớp. Nếu có thông tin phủ định hoặc mâu thuẫn thực sự về cùng hệ thống và cùng kỳ, giữ hai nguồn và chuyển duyệt. Một dự án đang hoạt động và kế hoạch nâng cấp có thể cùng đúng.

| Mức | Hệ thống và vận hành, ví dụ IN2 | Chiến lược ST1 | Ngân sách ST2 |
|---:|---|---|---|
| 0 | Chưa thấy dẫn chứng hợp lệ | Chưa thấy chiến lược số | Chưa thấy đầu tư số phù hợp |
| 1 | Dự kiến triển khai ERP tại 20 đơn vị | Định hướng chung | Chủ trương ưu tiên nguồn lực |
| 2 | ERP đã vận hành | Lộ trình chính thức đã phê duyệt, có giai đoạn và mục tiêu | Danh mục dự án đã được phê duyệt và triển khai giải ngân |
| 3 | Triển khai đồng bộ, có số liệu phạm vi hoặc kết quả gắn trực tiếp | KPI định lượng và đánh giá kết quả thực hiện | Nêu rõ khoản, kỳ và quy mô ngân sách được phê duyệt hoặc thực chi cho chuyển đổi số |

Bảng là ví dụ. Cấu hình lưu đủ điều kiện 0–3 riêng cho từng mã trong `INDICATORS_18`. Các chỉ báo khác cũng có tiêu chí riêng. Mục tiêu tương lai, năm, mã hợp đồng, số trang hoặc tổng nguyên giá kế toán không tự nâng điểm. Điều kiện ST2 phải phân biệt dự toán chưa duyệt, ngân sách được giao và thực chi.

### Thiếu dữ liệu và kiểm tra bằng chứng

- **Nguồn hỏng, thiếu trang theo manifest hoặc không còn nội dung đọc được** → `NOT_EVALUATED`, điểm trống kèm lý do. Nếu chỉ một chỉ báo thiếu vùng nguồn thiết yếu hoặc có xung đột chưa xác minh thì treo riêng chỉ báo đó, không xuất tổng đã duyệt.
- **Không thấy dẫn chứng sau khi tìm trên nguồn hợp lệ** → điểm đề xuất 0, có mô tả phạm vi đã tìm. Khi có vùng không đọc được, hiển thị cảnh báo độ phủ và danh sách trang cần đối chiếu trước khi xác nhận 0. Một trang Docling dùng phương án dự phòng nhưng vẫn còn chữ OCR không làm mất toàn bộ điểm.
- **Cảnh báo OCR** → ưu tiên lỗi giao với đoạn trích, số liệu, ô bảng hoặc vùng ảnh dùng để chấm. Giữ cảnh báo mức tài liệu ở phần chi tiết. Không tự đổi mức `NEEDS_REVIEW` của OCR thành lỗi cho mọi chỉ báo. Đánh dấu kết quả chưa đánh giá chất lượng khi chưa có nhãn độc lập.

## 5. API, giao diện và dữ liệu kiểm duyệt

Backend phục vụ FastAPI qua Uvicorn trên `127.0.0.1`. Frontend dùng React, TypeScript, Vite, Tailwind, PDF.js và ECharts. Khi phát triển, Vite chuyển tiếp `/api` về Backend. Khi đóng gói, Backend phục vụ bản dựng tĩnh cùng nguồn với API. Mở trình duyệt không được tự chạy OCR.

| Màn hình Frontend | API dự kiến, tiền tố `/api/v1` | Backend xử lý |
|---|---|---|
| Tổng quan và quản lý tài liệu | `GET /dashboard`, `GET /documents`, `POST /documents/import` | Đăng ký PDF hoặc nguồn OCR trong vùng cấu hình, nhận mã, năm, ngành và trạng thái |
| Hàng đợi OCR và DTI | `POST /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/retry` | Nhận chế độ `ocr`, `ocr_dti` hoặc `dti`, trả mã tác vụ, kết quả và lỗi từng pha |
| Đọc PDF và từ khóa | `GET /documents/{id}/pages/{n}`, `GET /documents/{id}/keywords` | Kiểm tra tài liệu, trang và tọa độ, hiển thị đúng 86 từ khóa gốc |
| Chi tiết 18 chỉ báo | `GET /assessments/{id}`, `GET /evidence/{id}/crop` | Điểm từng trụ, trọng số, phần đóng góp, trích dẫn và ảnh minh chứng |
| Duyệt có gợi ý | `POST /assessments/{id}/reviews` | Xác nhận, sửa, thêm nguồn, nêu lý do và ghi lịch sử |
| Chấm độc lập | `GET /annotations/{id}`, `POST /annotations/{id}/submit` | Phục vụ văn bản, PDF, thang chấm, khóa phiếu độc lập, không trả gợi ý hay quyết định của người khác |
| Quản lý trọng số | `POST /weights/preview`, `POST /weights/freeze` | Tập tham chiếu, phiếu AHP, độ nhạy, chốt phiên bản |
| So sánh và tải xuống | `GET /comparisons`, `POST /exports`, `GET /exports/{id}` | Kiểm tra khả năng so sánh, tạo và đọc kiểm bản xuất theo phiên bản |

**Duyệt mặc định.** Danh sách 18 chỉ báo ở bên trái, văn bản và trang PDF ở bên phải. Chọn một chỉ báo mở đúng vùng nguồn, hiển thị căn cứ, số liệu và cảnh báo liên quan. Khi sửa điểm, hiển thị mức thay đổi DTI được Backend tính, lưu riêng điểm máy và điểm người duyệt. Có trạng thái chưa duyệt, đã xác nhận, đã sửa và cần làm rõ. Khi hết phiên, mở lại đúng phiên bản đã lưu.

**Chấm độc lập** là chức năng nghiên cứu bổ sung sau khi luồng duyệt mặc định ổn định. Tách quyền và dữ liệu trả về. Không để lộ gợi ý qua xếp hạng tìm kiếm, dashboard, tên ảnh, API chi tiết hoặc file xuất trong phiên chấm mù. Bản chạy cá nhân trên máy cục bộ không tự chứng minh tính độc lập của chuyên gia. Lưu mã người chấm và lịch sử xem gợi ý để xác định dữ liệu đủ điều kiện.

**Kho dữ liệu.** Một SQLite DTI dùng chung nhiều lượt trên cùng máy lưu tài liệu, nguồn OCR, tác vụ, lượt phân tích, điểm đề xuất, dẫn chứng, quyết định, phiếu chấm độc lập và phiên bản trọng số. Dùng WAL, giao dịch ngắn và khóa lạc quan bằng phiên bản bản ghi. Khi có sửa đồng thời, trả HTTP 409 để so sánh và nạp lại. Ghi nhật ký thêm mới, giữ người duyệt, thời gian, điểm trước và sau, lý do và mã nguồn.

**Dùng lại quyết định.** Xuất và nhập `review_decisions.jsonl` có mã sự kiện duy nhất. Chỉ áp dụng khi khớp SHA-256 PDF, biên nhận OCR, mã chỉ báo, phiên bản thang chấm, định danh doanh nghiệp–năm và nguồn trích dẫn còn hợp lệ. Thuật toán đổi vẫn giữ quyết định có nguồn khớp và hiển thị chênh lệch với đề xuất mới. Nếu nguồn hoặc thang chấm thay đổi, đưa vào hàng chờ đối chiếu. Không nhân đôi sự kiện đã nhập hay ghi đè quyết định xung đột.

**Ảnh và an toàn dữ liệu.** Kiểm hash PDF trước khi xem, dựng ảnh theo yêu cầu bằng PyMuPDF qua tiến trình CPU riêng. Dùng `processing_pdf`, kiểm kích thước, phép xoay và vị trí theo cách của `review_packet.py`. Không nhập hàm riêng `_crop`. Nếu không xác định đúng khung tọa độ, hiển thị trang có cảnh báo thay vì tô sai vị trí. PDF thiếu hoặc sai hash thì khóa ảnh và thông báo. Cache giới hạn dung lượng, khóa theo hash, trang, phép biến đổi, bbox và độ phân giải. Chỉ nhận ID nguồn đã đăng ký, kiểm đường dẫn sau phân giải, dùng phiên cục bộ và kiểm tra Origin cho yêu cầu sửa. Hiển thị OCR dưới dạng văn bản đã escape, xuất chuỗi Excel dưới dạng văn bản để ngăn diễn giải thành công thức.

**Bản xuất.** SQLite giữ trạng thái đã duyệt. Mỗi lần xuất tạo Excel, JSON, nhật ký quyết định và manifest từ cùng một giao dịch đọc có `db_revision`, mã phiên bản trọng số và thời gian. Sáu sheet gồm `DTI_Summary`, `Indicators_18`, `Pillars_6`, `Evidence`, `Weights`, `Review_History`. Đọc lại để kiểm số dòng, điểm, mã nguồn và công bố nguyên tử. Khi có chỉnh sửa mới, màn hình đánh dấu bản trước đã cũ và cho xuất phiên bản mới. Không cập nhật âm thầm file đã gửi.

### Các lệnh vận hành dự kiến

Sau khi cài ứng dụng Backend, lệnh `report-app` do `backend/api` cung cấp. Ví dụ gọi từ gốc sản phẩm. Đây là giao diện thiết kế, chưa phải lệnh đã cài.

```powershell
report-app analyze --from output/ocr_001 --run-id dti_001
report-app pipeline --input var/inputs --ocr-output var/ocr/runs/ocr_002 --dti-output var/dti/runs/dti_002
report-app serve --host 127.0.0.1
report-app analyze --from var/ocr/runs/ocr_002 --run-id dti_003 --weights var/dti/weights/v1/weights.json
report-app export --run-id dti_003
```

Tùy chọn `--dti-output` thuộc lệnh điều phối `pipeline` của Backend. Khi bỏ tùy chọn, chỉ chạy OCR. Chạy riêng `serve` để mở web. Các lệnh OCR hiện có giữ nguyên ý nghĩa. Nhánh phân tích cũ luôn ghi sang nơi khác, từ chối đầu ra trùng, chứa hoặc nằm trong nguồn.

## 6. Phương pháp, triển khai và nghiệm thu

**Giữ các quyết định đã thống nhất.** Đánh giá 6 trụ cột, 18 chỉ báo từ 0–3. Tính `DTI_AR = 100 × Σ(w_i × S_i / 3)`, với `w_i = 0,5 × AHP_i + 0,5 × Entropy_i`. Bộ chốt lấy điểm đã duyệt của tập tham chiếu do người dùng chọn. Trước khi chốt, ghi nhãn điểm tạm và dùng phân phối đều cho phần Entropy. Chốt xong thì dùng lại cùng bộ trọng số qua các năm. Bổ sung báo cáo hoặc sửa điểm không tự tính lại trọng số của lịch sử.

**Điều chỉnh để thử nghiệm.** Tập 500 bản ghi có 228 mã, số năm trên mỗi mã khác nhau. Đề xuất lấy một hàng trung bình theo từng doanh nghiệp để ước lượng Entropy, thử dịch điểm thêm 1 ở riêng bước tính tỷ trọng và đối chiếu với công thức mẫu. Với ví dụ thưa trong phản biện, tỷ số hai thành phần Entropy giảm từ 31,00 xuống 1,07. Đây là phép thử trên hai cột giả lập. Chưa chọn biến thể để công bố. Xem [công thức, điều kiện chốt, nguồn AHP và thử độ nhạy](PHUONG_PHAP_DTI_AR.md).

**Giới hạn đối chiếu.** Điều 3 của [Quyết định 1567/QĐ-BKHCN ngày 30/6/2025](https://mst.gov.vn/van-ban-phap-luat/25121.htm) thay thế Quyết định 2158/QĐ-BTTTT. Phụ lục II về doanh nghiệp lớn có 25 nhóm, 140 tiêu chí và 5 mức. DTI_AR là thước đo nghiên cứu dựa trên nội dung công bố. Không chuyển điểm sang mức xếp hạng chính thức. [Bảng đối chiếu](DOI_CHIEU_18_25.md) ghi các quan hệ đề xuất và khoảng trống cần chuyên gia rà soát.

### Lộ trình bàn giao

| Mốc | Công việc Backend | Công việc Frontend | Điều kiện qua mốc |
|---|---|---|---|
| 1 · Nền tảng | Chuyển OCR nguyên khối, tách môi trường, khai báo hợp đồng API | Tạo khung React, định tuyến và client từ hợp đồng | Mã băm OCR được đối chiếu, test import và đóng gói đạt. API và UI có thể chạy độc lập. |
| 2 · Tài liệu | Đăng ký PDF cũ/mới, điều phối OCR, đọc nguồn đã kiểm | Danh sách, tiến độ, PDF, Markdown và từ khóa | Cả ba luồng ở mục 1 hoạt động. Đọc nguồn cũ không dùng GPU. |
| 3 · DTI cơ sở | BM25, lọc nhiễu, 18 thang chấm, điểm tạm | Bảng 18 chỉ báo, radar 6 trụ, dẫn chứng | Mọi điểm dương truy về nguồn, hiển thị đúng thiếu dữ liệu và 0. |
| 4 · Duyệt | Lưu quyết định, phiên bản, tính lại và xuất | Duyệt, sửa, tìm thêm bằng chứng, tải Excel và JSON | Mở lại giữ quyết định, không mất sửa đổi đồng thời. Bản xuất khớp SQLite. |
| 5 · Nghiên cứu | Phiếu AHP, Entropy, kiểm tra độ nhạy, tập mù | Chọn tập tham chiếu, chốt bộ trọng số, so sánh và chấm độc lập | Chạy lại có thể tái tạo kết quả. Không lộ gợi ý khi chấm độc lập. |
| 6 · Mở rộng | Đánh giá truy xuất và chấm điểm trước khi thử AI | Hiển thị phiên bản và sai khác giữa các phương pháp | Báo cáo riêng lỗi OCR, lỗi tìm đoạn và lỗi chấm. Chỉ thay phương pháp sau đánh giá độc lập. |

### Bằng chứng đã kiểm khi lập kế hoạch

Mốc Git `ac67962` có thay đổi cục bộ. Mã băm phần trích xuất hiện tại là `0ada8700d6ff5f1a`. Đã chạy bằng Python supervisor ở chế độ không tạo bytecode, dùng `discover_sources` và `verify_source` trên từng thư mục `scratch/r2b/output/r2B02/run_*`, đối chiếu SHA-256 PDF gốc với hồ sơ batch. Cả 10 nguồn đều qua bước xác minh và vẫn cần duyệt. Các số dưới đây dùng `keyword_counts.json`, `document.json` và `validation.json`. Không chạy lại GPU.

| Mã | Năm | Trang | Cụm từ khóa khác nhau | Số lượt khớp | Cảnh báo OCR |
|---|---:|---:|---:|---:|---:|
| SMC | 2020 | 73 | 1 | 8 | 2.874 |
| EVF | 2020 | 84 | 5 | 7 | 1.238 |
| GEG | 2020 | 90 | 9 | 29 | 5.326 |
| COM | 2024 | 114 | 2 | 4 | 1.811 |
| CLL | 2024 | 116 | 1 | 1 | 1.899 |
| VIX | 2020 | 116 | 1 | 1 | 2.292 |
| LEC | 2020 | 119 | 1 | 3 | 1.784 |
| SGN | 2020 | 127 | 1 | 6 | 2.011 |
| ASM | 2020 | 151 | 2 | 2 | 2.781 |
| HDC | 2020 | 182 | 1 | 5 | 3.558 |

Tổng cộng 1.172 trang, 25.574 cảnh báo, 8/10 báo cáo thuộc 2020 và 8/10 chỉ có một hoặc hai cụm từ khóa khác nhau. Riêng COM có 1.261/1.886 đoạn mang cờ cần rà. Độ dài trung bình của 1.736 đoạn chữ và bảng là 32,1 từ. Trong chính lượt r2B02, trạng thái Docling ở COM trang 78 và ASM trang 9 là `success`. Ghi nhận dự phòng của đợt benchmark khác không được gán sang lượt này.

### Ca kiểm thử bắt buộc khi triển khai

- SMC 2020 trang 48 giữ 8 lượt khớp “tài chính số” trong bộ đếm. Cụm “hợp đồng thuê tài chính số” kèm mã hợp đồng không tạo điểm DTI. Không suy ra điểm toàn báo cáo chỉ từ một trang.
- Bảng khấu hao phần mềm, câu “đổi mới phong cách”, đại từ “ai” và chức danh lãnh đạo chung không tự tạo điểm. Lỗi dấu chỉ mở ứng viên tìm kiếm. Mỗi mã có các ví dụ cho 0, 1, 2, 3, phủ định, nhầm chủ thể và thiếu nguồn.
- ERP đã vận hành cộng kế hoạch nâng cấp vẫn ở mức 2 nếu thiếu kết quả đủ điều kiện mức 3. Kiểm số liệu ở hai đoạn liền kề, tiêu đề kế hoạch xen kết quả, bảng nhiều trang, trang xoay, ảnh thiếu và lỗi cùng kỳ.
- Đủ 18 điểm bằng 0, 2 hoặc 3 cho các tổng 0, 66,67 và 100. Thử một chỉ báo thiếu, trọng số sai, CR không đạt, tập tham chiếu toàn hằng, quyết định nhập lặp, sửa sau chốt và hiển thị bản xuất cũ.
- Đo truy xuất trên bộ 10 báo cáo để kiểm luồng kỹ thuật. Bổ sung 3–5 ứng viên có thể giàu dẫn chứng như FPT, MBB, MWG, TPB 2024 và PNJ 2023 sau khi xác minh PDF. Các mã này có trong danh mục, chưa xác nhận đầu ra OCR. Thử quy trình chấm độc lập trên 15–30 báo cáo đa dạng. Đây là cỡ mẫu thăm dò, không thay kiểm định đại diện.
- Triển khai theo thứ tự module → hợp đồng → kiểm thử toàn luồng. Kiểm hồi quy nguồn OCR, keyword, kiểm tra công bố Excel, giao tiếp tiến trình, lệnh cũ và một lượt GPU mới trong đầu ra riêng. Với DTI, kiểm khôi phục khi dừng tác vụ, xung đột cập nhật, chống đọc đường dẫn ngoài nguồn, nhãn mù và rò rỉ gợi ý.

**Điểm bắt đầu cho nhóm triển khai** · Thực hiện mốc 1 trên bản tích hợp tách biệt, lấy dấu vân tay trước/sau và chạy đối chiếu tương thích. Kế hoạch này chưa thay đổi đường dẫn chạy OCR hoặc tạo bất kỳ kết quả chấm DTI thực nào.
