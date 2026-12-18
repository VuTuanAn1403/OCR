# Tổng quan công nghệ dự án OCR PDF

Cập nhật ngày 23/11/2026, múi giờ Asia/Bangkok. Phiên bản pipeline **8.0.0**, mã tham chiếu `e8c3c81772f02d2989292d50acee6e86be7e3700`.

OCR PDF chuyển PDF báo cáo tài chính và báo cáo doanh nghiệp tiếng Việt thành văn bản, tài liệu có cấu trúc và báo cáo đếm từ khóa. Hệ thống kết hợp model nhận dạng chữ, model phân tích bố cục, Docling và thuật toán hình học để xử lý nội dung, đồng thời lưu bằng chứng nguồn phục vụ rà soát. Giao diện vận hành chính là dòng lệnh và notebook Kaggle.

Cấu hình sản phẩm duy nhất là [`config/profiles.yaml`](config/profiles.yaml), profile `unified_gpu_full_ocr`. Model hiện hành được nhận dạng bằng đường dẫn, revision và SHA-256 trong [model registry](models/v62/runtime-models.json). Các tên thư mục `v62`/`v63` của môi trường và lock được giữ để tương thích, không biểu thị phiên bản pipeline đang chạy.

## 1. Kiến trúc và luồng xử lý

Hệ thống có một supervisor trên CPU và hai pha model GPU chạy trong các tiến trình riêng. Hai pha chạy nối tiếp trên từng tài liệu; scheduler xác minh cây tiến trình của pha trước đã thoát rồi mới chuyển bước. Cách tổ chức này tách dependency và vòng đời model giữa nhận dạng chữ với phân tích cấu trúc.

```mermaid
flowchart TD
    A[PDF gốc và cấu hình đã khóa] --> B[CPU: kiểm input, model và runtime]
    B --> C[GPU pha A: phát hiện chữ, VietOCR và layout]
    C --> D[Xác minh cây tiến trình A đã thoát]
    D --> E[GPU pha B: bridge OCR và Docling]
    E --> F[Xác minh cây tiến trình B đã thoát]
    F --> G[CPU: ghép tài liệu, xuất Markdown và JSON]
    G --> H[Kiểm extraction và OCR receipt]
    H --> I[CPU: hoàn tất keyword và Excel từng tài liệu]
    I --> J[SQLite prepare, ghi và đọc kiểm ma trận]
    J --> K[Acknowledge rồi xử lý PDF tiếp theo]
```

OCR mới bắt buộc có NVIDIA CUDA và xử lý đủ mọi trang, kể cả PDF có sẵn lớp chữ. Khi thiếu GPU, hệ thống báo lỗi. CPU có thể phân tích lại từ khóa trên extraction đã được xác minh mà không cần chạy OCR lại.

Điểm vào chuẩn là `ocr_pipeline.cli.main`. Hai launcher [`run_ocr.py`](run_ocr.py) và [`run_batch.py`](run_batch.py) đi qua alias `src.ocr.cli.unified` tới điểm vào này. Mã sản phẩm nằm trong `src/ocr_*`; `src/ocr` giữ vai trò tương thích legacy.

Nguồn triển khai: [CLI và điều phối](src/ocr_pipeline/README.md), [worker](src/ocr_workers/README.md), [factory model](src/ocr_workers/page_engines.py).

## 2. Ngôn ngữ, thư viện và môi trường

Python **3.11** là phiên bản vận hành cho supervisor và worker. Metadata của package khai báo khoảng hỗ trợ `>=3.10,<3.13`; triển khai chuẩn của dự án sử dụng Python 3.11 và các lock riêng cho từng runtime.

| Công nghệ | Vai trò trong dự án | Phiên bản khóa trên Windows |
| --- | --- | --- |
| PyTorch và torchvision | Chạy VietOCR và model Docling trên GPU | `2.12.1+cu126` / `0.27.1+cu126` |
| ONNX Runtime GPU | Suy luận detector chữ và layout pha A | `1.23.2` |
| VietOCR | Nhận dạng dòng chữ tiếng Việt | `0.3.13` |
| Docling slim | Phân tích cấu trúc bảng và công thức pha B | `2.137.0` |
| Transformers | Dependency model trong các runtime GPU | `5.19.0` |
| PyMuPDF | Kiểm tra, chuẩn hóa, render PDF và đặt/đọc lớp chữ bridge | `1.28.2` trong app và runtime text |
| NumPy và OpenCV headless | Xử lý ảnh, crop và biến đổi hình học | Text: `1.26.4` / `4.11.0.86`; Docling: `2.4.6` / `5.0.0.93` |
| Pydantic | Hợp đồng dữ liệu và kiểm schema | App: `2.13.5`; text: `2.14.0`; Docling: `2.14.1` |
| PyYAML | Đọc cấu hình pipeline | `6.0.3` |
| psutil và subprocess | Khởi chạy, giám sát và dọn cây tiến trình | psutil `7.2.2`; subprocess thuộc Python |
| openpyxl | Ghi và đọc kiểm báo cáo Excel | `3.1.5` |
| SQLite qua thư viện chuẩn Python | Lưu trạng thái batch và các revision công bố | Theo runtime Python |

Đây là phiên bản trong lock của repository, không phải kết quả kiểm package đang cài trên máy. Nguồn: [metadata và import contracts](pyproject.toml), [lock CPU app Windows](requirements/v63/windows-cpu-app.lock), [lock text Windows](requirements/v62/windows-text-gpu.lock), [lock Docling Windows](requirements/v62/windows-docling-gpu.lock).

| Môi trường | Trách nhiệm |
| --- | --- |
| `.venv` | Supervisor, CLI, keyword, Excel và SQLite trên CPU |
| `.venv-v62/text` | OCR và layout pha A; worker export dùng lại interpreter này với CUDA bị ẩn |
| `.venv-v62/docling` | Model cấu trúc pha B |

Các runtime trao đổi yêu cầu/kết quả JSON có phiên bản và tham chiếu artifact; không truyền object model hoặc trạng thái CUDA qua tiến trình. Docling không được cài vào môi trường supervisor, và hai bộ lock model không được trộn thành một môi trường. Xem [runtime](src/ocr_runtime/README.md) và [worker](src/ocr_workers/README.md).

## 3. Công nghệ nhận dạng chữ và phân tích tài liệu

### 3.1. Xử lý PDF và hình học

`ocr_pdf_io` đọc thông tin PDF, render ảnh, cắt vùng và quản lý phép đổi tọa độ giữa ảnh với trang PDF. Profile hiện hành dùng `render_dpi: 180` cho render chính; model layout có cấu hình render riêng trong registry.

PDF đầu vào được giữ nguyên. Các vùng xoay và dòng chữ có hướng được xử lý bằng khung tọa độ và phép ánh xạ về trang nguồn, giúp duy trì liên kết giữa nội dung xuất ra với vị trí quan sát được trên PDF. Nguồn: [PDF I/O](src/ocr_pdf_io/README.md), [hợp đồng khung vùng](src/ocr_contracts/region_frame.py).

### 3.2. Pha A: phát hiện và nhận dạng chữ

| Bước | Model hoặc thuật toán hiện hành | Kết quả |
| --- | --- | --- |
| Phát hiện chữ | `PP-OCRv6_medium_det`, ONNX trên CUDA | Polygon/bbox và điểm detector trên ảnh trang |
| Nhận dạng dòng | VietOCR `vgg_transformer`, PyTorch trên CUDA | Chữ nhận dạng theo dòng và thông tin nguồn |
| Phân tích layout | `PP-DocLayout_plus-L`, ONNX trên CUDA | Các vùng nội dung để hỗ trợ chia trang và dựng cấu trúc |
| Đọc lại có giới hạn | Retry dấu, token ngắn, hướng dòng và ngữ cảnh crop | Ứng viên cùng bằng chứng và quyết định giữ/áp dụng/review |

Detector và recognizer được tách riêng: detector tìm vị trí chữ, VietOCR đọc nội dung trong vùng đã phát hiện. Các bước retry dùng chính bằng chứng ảnh và quy tắc bảo toàn nguồn; ứng viên chưa đủ điều kiện được giữ để review. Confidence của model hỗ trợ lựa chọn và rà soát, không phải số đo accuracy trên bộ tài liệu độc lập.

Nguồn: [registry model](models/v62/runtime-models.json), [`ONNXTextDetector`](src/ocr_recognition/text_detector.py), [`VietnameseSeq2SeqEngine`](src/ocr_recognition/vietnamese_seq2seq_engine.py), [module nhận dạng](src/ocr_recognition/README.md).

### 3.3. Pha B: Docling trên bridge OCR

Bridge `raster-plus-gpu-text-v1` kết hợp ảnh trang với lớp chữ lấy từ kết quả GPU pha A. Docling phân tích cấu trúc trên bridge này. Profile đặt `docling.ocr: false`, vì vậy nguồn chữ vẫn là OCR pha A.

- **Heron** cung cấp layout cho Docling pha B, trong khi pha A dùng PP-DocLayout_plus-L.
- **TableFormer** dựng cấu trúc bảng; profile hiện hành chọn `table_mode: fast` và bật đối sánh ô.
- **CodeFormulaV2** xử lý công thức; profile bật `formulas` và giới hạn sinh ở 256 token.

Client đối soát vị trí chữ, nguồn và hình học khi ánh xạ bảng/công thức về trang. Với vùng xoay, hệ thống có thể dựng cấu trúc trong khung thẳng rồi ánh xạ ngược. Khi Docling lỗi, fallback giữ chữ pha A và yêu cầu review. Bảng heuristic được ghi đúng nguồn thuật toán của nó.

Nguồn: [bridge và client cấu trúc](src/ocr_structure/README.md), [`build_converter`](src/ocr_workers/docling_server.py), [cấu hình chuẩn](config/profiles.yaml).

### 3.4. Tái dựng bảng, thứ tự đọc và hậu xử lý

Ngoài model, dự án có thuật toán tái dựng bảng tài chính không viền bằng hình học: gom mép phải cột số, xác định cột chữ/header, dựng ô gộp và nhãn nhiều dòng. Mỗi nguồn OCR phải được ánh xạ nhất quán vào ô; lưới và numeric guard phải thỏa điều kiện trước khi nhận kết quả. Engine này được ghi là `deterministic_geometry`, confidence chưa hiệu chuẩn giữ `null` và kết quả cần review.

`ocr_document` ghép các trang, giải thứ tự đọc theo vùng/cột, xử lý header/footer, cây mục và phép chiếu bảng qua trang. `ocr_text` chuẩn hóa Unicode và bảo vệ số, dấu âm, tỷ lệ, đơn vị hoặc mã theo hợp đồng. Kiểm tra tài chính chỉ phát cảnh báo; không tự sửa số để làm kết quả có vẻ hợp lệ.

Nguồn: [thuật toán bảng tài chính](src/ocr_structure/financial_tables/README.md), [ghép và xuất tài liệu](src/ocr_document/README.md), [numeric guard và xử lý chữ](src/ocr_text/README.md).

## 4. Tổ chức module

| Nhóm module | Trách nhiệm chính |
| --- | --- |
| `ocr_pipeline` | CLI, điều phối tài liệu/batch, analysis, SQLite và công bố kết quả |
| `ocr_workers` | Điểm vào từng pha, factory engine và Docling server |
| `ocr_runtime` | Cấu hình, model registry, dependency lock, fingerprint, GPU lease và cây tiến trình |
| `ocr_contracts` | Schema chung cho trang, vùng, chữ, bảng, công thức, quality và keyword |
| `ocr_artifacts` | Hash, digest và ghi file nguyên tử |
| `ocr_pdf_io` | Đọc/render PDF, crop và đổi tọa độ |
| `ocr_recognition` / `ocr_layout` | Nhận dạng chữ / suy luận bố cục pha A |
| `ocr_structure` | Bridge, Docling client và tái dựng cấu trúc |
| `ocr_document` / `ocr_text` | Ghép/export tài liệu / chuẩn hóa và bảo toàn chữ, số |
| `ocr_keywords` / `ocr_reporting` | Đếm từ khóa / tạo và đọc kiểm workbook |

Ranh giới import được khai báo trong [pyproject.toml](pyproject.toml) và kiểm bằng [test import contracts](tests/unit/test_import_contracts.py). Supervisor không import stack model GPU; worker không import keyword, reporting hoặc pipeline publication. Các package nhẹ như contracts, artifacts, text, keywords và reporting được kiểm riêng với dependency tối thiểu.

## 5. Phân tích từ khóa và báo cáo

Keyword được đếm trên **`result.md` đã xuất**, không đếm từ file TXT hay trực tiếp từ ảnh. Từ điển mặc định v1 hiện có 86 cụm theo revision `2026-11-06`.

| Luồng | Cách xử lý |
| --- | --- |
| Literal v1 | Unicode NFC + `casefold`, đếm chuỗi con không chồng lấn trong từng keyword; giữ phân biệt dấu và khoảng trắng |
| Tier 2 | Ghi riêng các alias được rule hoặc quyết định occurrence chấp nhận |
| Pending | Giữ ứng viên chưa đủ điều kiện cùng ngữ cảnh và vị trí đã xác định để duyệt |

Ví dụ, `CHUYỂN ĐỔI SỐ` và `chuyển đổi số` khớp cùng literal. Biến thể thiếu dấu hoặc khác khoảng trắng cần đáp ứng luồng alias; không tự trở thành literal. Mỗi keyword được đếm độc lập, nên một cụm vẫn có thể khớp trong một cụm dài hơn.

Rules chung nằm trong [`config/alias_rules.json`](config/alias_rules.json). Quyết định duyệt theo occurrence ràng buộc với hash nguồn và offset; thay từ điển/rules/quyết định có thể tạo analysis CPU mới trên extraction đã xác minh. Báo cáo lưu trích dẫn và trang khi xác định được; ô tài liệu lỗi hoặc chưa đánh giá giữ trống/null thay vì ghi số 0.

openpyxl xuất workbook từng tài liệu và ma trận batch. SQLite lưu trạng thái và revision bằng WAL với `synchronous=FULL`. Publication đi theo thứ tự prepare → ghi file → đọc kiểm → acknowledge để phục hồi nhất quán khi gián đoạn.

Nguồn: [keyword](src/ocr_keywords/README.md), [reporting](src/ocr_reporting/README.md), [`BatchStore`](src/ocr_pipeline/batch_store.py), [publication](src/ocr_pipeline/publication.py).

## 6. Đầu ra, bằng chứng nguồn và khả năng chạy lại

| Nhóm đầu ra | Artifact tiêu biểu | Mục đích |
| --- | --- | --- |
| Văn bản | `result.md`, `result.txt` | Đọc, tra cứu và phân tích từ khóa từ Markdown |
| Dữ liệu cấu trúc | `result.json`, `pages/`, `extraction.json`, `structure.json`, `document.json` | Lưu kết quả trang, bảng, công thức và tài liệu |
| Chất lượng và kiểm hợp đồng | `manifest.json`, `quality.json`, `validation.json` | Nhận dạng lượt xử lý, cảnh báo và kết quả kiểm |
| Keyword từng tài liệu | `keyword_counts.json`, `keyword_two_tier.json`, `count_keywords.xlsx` | Số đếm, alias, pending và trích dẫn |
| Công bố batch | `batch_state.sqlite`, `MA_TRAN_DEM_TU_KHOA_<N>_FILES.xlsx`, `new_suspicions_queue.json` | Trạng thái tổng hợp, ma trận và hàng chờ |
| Receipt và hoàn tất | `ocr_receipt.json`, `keyword_receipt.json`, `COMPLETED.json` | Ràng buộc identity và hash artifact |

Nội dung giữ `text_raw`, source ID, bbox, placement và provenance để có thể truy ngược tới bằng chứng gốc. SHA-256 và ghi file nguyên tử hỗ trợ kiểm toàn vẹn; receipt/`COMPLETED.json` xác nhận hợp đồng và chuỗi artifact, không xác nhận nội dung OCR đã đúng tuyệt đối.

OCR identity bao gồm mọi file `src/**/*.py` và `scripts/docling_structure_worker.py`, cùng các yếu tố input/config/model/runtime được nhận dạng. Stage cache chỉ được tái dùng khi hash hợp lệ và có bằng chứng cây tiến trình đã thoát. Thay identity phải dùng output mới; không sửa receipt của batch cũ để ép resume.

Nguồn: [hợp đồng dữ liệu](src/ocr_contracts/README.md), [artifact](src/ocr_artifacts/README.md), [`_source_entries`](src/ocr_runtime/fingerprint.py), [runtime](src/ocr_runtime/README.md).

## 7. Vận hành và kiểm thử

Các lệnh dưới đây dùng Python supervisor trên Windows và minh họa thư mục output mới:

```powershell
# One PDF
.\.venv\Scripts\python.exe run_ocr.py inputs/bao_cao.pdf --output output/technology_one_001

# One batch
.\.venv\Scripts\python.exe run_batch.py --input inputs --output output/technology_batch_001

# Resume the same identity and retry failed documents
.\.venv\Scripts\python.exe run_batch.py --input inputs --output output/technology_batch_001 --resume --retry-failed

# Analyze keywords on CPU using verified extraction
.\.venv\Scripts\python.exe run_batch.py --analysis-from output/technology_batch_001 --output output/technology_analysis_001
```

Trên Linux, supervisor dùng `.venv/bin/python` và các lock Linux tương ứng. [Notebook Kaggle](kaggle/ocr_pdf_kaggle.ipynb) gọi cùng pipeline; cần bật GPU và chuẩn bị model đúng registry. Hướng dẫn cài đặt, preflight và đóng gói nguồn nằm trong [README](README.md).

Dự án dùng pytest cho unit, scientific và legacy compatibility; import-linter kiểm ranh giới package. [GitHub Actions](.github/workflows/tests.yml) có các nhóm kiểm dependency nhẹ, CPU pipeline, import/subprocess contracts, wheel và hồi quy legacy trên Windows/Linux; các kiểm model/GPU có điều kiện chạy riêng.

Các lệnh kiểm phù hợp với từng mục đích:

```powershell
# Validate the registry and status documents
.\.venv\Scripts\python.exe scripts/check_knowledge_map.py --check

# Software regression; requires the test dependencies
.\.venv\Scripts\python.exe scripts/run_pytest_scratch.py tests/unit tests/scientific tests/legacy_compat -q --capture=fd

# Optional GPU execution check; use a new output directory
.\.venv\Scripts\python.exe scripts/smoke_unified.py --output output/technology_smoke_001
.\.venv\Scripts\python.exe scripts/audit_batch_outputs.py --output output/technology_smoke_001 --report scratch/technology_smoke_001_audit.json --validate
```

## 8. Hiện trạng năng lực và giới hạn chất lượng

Theo [registry trạng thái v8](cai%20tien%20v2/10_TRANG_THAI_V8.json), đối chiếu bằng `scripts/check_knowledge_map.py --summary` ngày 23/11/2026:

- Lộ trình kỹ thuật v8 có **38 hạng mục DONE**, **11/11 pha DONE**.
- Tầng cấu trúc bảng/công thức/bridge **L6** và năng lực tái tạo bảng **G04** vẫn ở mức **PARTIAL**.
- Các đánh giá quality trong bản đồ hiện giữ **`NOT_EVALUATED`**; cổng dấu 99,99% chưa được xác nhận đạt, phép đo holdout được registry tham chiếu có `gate_clustered=FAIL`.

Các trạng thái này mô tả riêng mức triển khai và mức nghiệm thu. Test pass, một lượt `SUCCEEDED`, confidence hoặc audit artifact không thay thế phép đo accuracy. Nghiệm thu chất lượng cần GT độc lập, nhận dạng input/config/code/model/runtime và giao thức đo có thể kiểm lại; bảng, số, dấu và thứ tự đọc có cảnh báo vẫn cần đối chiếu ảnh nguồn.

Chi tiết tra cứu và quy trình cập nhật: [bản đồ dự án](docs/development/PROJECT_MAP.md), [kiến trúc và invariant](ARCHITECTURE.md), [Ground Truth protocol](docs/quality_assurance/GROUND_TRUTH_PROTOCOL.md), [bàn giao phát triển](docs/development/HANDOFF.md). Khi cần biết model/cấu hình đang hoạt động, ưu tiên profile và registry hiện hành được liên kết ở đầu tài liệu.
