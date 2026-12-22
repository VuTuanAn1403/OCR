# OCR V8 trong OCR_DTI_PLATFORM

Biên bản ngày 18/12/2026 trên Windows, GPU NVIDIA GeForce RTX 2050. [Mở ứng dụng](http://127.0.0.1:8000) · [Hướng dẫn](../README.md) · [Thiết kế](THIET_KE_HE_THONG_V3_1.md) · [Bốn tab MP](KIEM_TRA_4_TAB_MP.md)

> **Cập nhật 22/12/2026.** Tiếp tục nghiên cứu trong [backend/ocr](../backend/ocr). Đường dẫn `C:/kk_2/OCR_pdf` đã được bỏ. Lịch sử Git và dữ liệu riêng nằm trong `C:/kk_2/OCR_archive/repo`. Các gói lưu nghiên cứu ở `C:/kk_2/OCR_archive/packs`. Xem [bàn giao OCR](../backend/ocr/docs/development/HANDOFF.md) và hướng dẫn cục bộ `C:/kk_2/OCR_archive/PHUC_HOI.md`. Các mục bên dưới ghi lại hiện trạng ngày 18/12.

## Bản chạy trên máy

Mở [start.cmd](../start.cmd) từ thư mục gốc. API, giao diện MP, trích xuất OCR V8.0.0, đếm từ khóa và DTI đều lấy tài nguyên trong `OCR_DTI_PLATFORM`. `OCR_pdf` được giữ làm dự phòng. Các tác vụ thông thường không cần `update`, `BaiBao` hay `Downloads/gt nhan`. Thông tin cũ trong log, biên nhận, bản xuất và bản sao trước chuyển đổi giữ nguyên để đối chiếu lịch sử.

| Thành phần | Nơi vận hành |
|---|---|
| API và DTI trên CPU | `backend/.venv`, [uv.lock](../backend/uv.lock) |
| Điều phối OCR, xác minh, PDF, từ khóa và Excel | `backend/ocr/.venv`, [khóa CPU](../backend/ocr/requirements/v63/windows-cpu-app.lock) |
| Nhận dạng pha A | `backend/ocr/.venv-v62/text`, [khóa GPU](../backend/ocr/requirements/v62/windows-text-gpu.lock) |
| Cấu trúc Docling pha B | `backend/ocr/.venv-v62/docling`, [khóa GPU](../backend/ocr/requirements/v62/windows-docling-gpu.lock) |
| Tài nguyên nhận dạng | [Danh mục model](../backend/ocr/models/v62/runtime-models.json), [profile](../backend/ocr/config/profiles.yaml) và [từ khóa](../backend/ocr/config/keywords.txt) |
| Giao diện web | [Nguồn MP](../frontend/src/mp/original), `frontend/dist` và [khóa npm](../frontend/package-lock.json) |
| Kiểm thử tương thích tùy chọn | `backend/ocr/.venv-tests`, PyTorch CPU, RapidOCR và thư viện kiểm thử. Ứng dụng không dùng môi trường này. |

Bộ điều phối khởi chạy qua [cấu hình tiến trình con](../backend/api/src/report_app/core/__init__.py), [cầu nối](../backend/bridge/ocr_cpu_worker.py) và [bộ quản lý tác vụ](../backend/api/src/report_app/jobs/__init__.py). Không ghép thư viện của API với GPU. Hai môi trường GPU được tạo mới và nhận bản sao các thư viện cục bộ đúng phiên bản. Trình thông dịch và đường dẫn nhập mã trỏ vào bản tích hợp. Đã kiểm tra 10 phiên bản CPU, 84 phiên bản nhận dạng, 83 phiên bản Docling và SHA-256 của cả 35 tệp trong danh mục model. Cả hai worker thực thi được tensor CUDA. [Báo cáo preflight](../.tmp/preflight-independent.json) và [kết quả kiểm tra hai môi trường](../backend/ocr/.venv-v62/installation.json).

## Nguồn đã bảo toàn

Chụp cây tệp đang làm việc tại `ac679628b8c2dd34e6a2d41a5399d447c5c5191d`, kể cả mã chưa commit. Định danh trích xuất `0ada8700d6ff5f1a` giữ nguyên. Kiểm tra từng tệp chép sang bằng SHA-256 và kiểm tra bản đích có tệp vật lý riêng. [Các tổng kiểm tra lúc nhập](../.tmp/ocr-independent-checksums.json) được ghi trước khi cập nhật tài liệu và tiện ích kiểm thử.

| Nhóm đã sao chép | Số tệp | Đích |
|---|---:|---|
| Mã, cấu hình, tài nguyên, CLI, tài liệu, kiểm thử, đóng gói, benchmark, nghiên cứu | 4.624 | `backend/ocr` |
| Toàn bộ thư mục model, kể cả các mô hình thử nghiệm có sẵn | 4.241 | `backend/ocr/models` |
| Hai bộ PDF gồm 10 tệp mỗi bộ | 20 | `backend/data/inputs/ocr_v8` và `backend/data/inputs/r2b` |
| Danh mục 500 bản ghi | 1 | `backend/data/reference/catalog.csv` |
| Kho kết quả đã đăng ký từ `scratch/r2b/output` | 12.177 | `backend/data/ocr/imports/r2b` |

Kho nhập có hai lượt `r2B01` và `r2B02` của cùng nhóm 10 doanh nghiệp và dữ liệu thử kỹ thuật. `r2B02` cung cấp nguồn cho ba lượt DTI ban đầu. Dùng `r2b02_v31_final` để xem kết quả gần nhất của nhóm. Các PDF và kết quả mới qua API được ghi vào `backend/data/inputs` và `backend/data/ocr/runs`. Mỗi lượt có đầu ra riêng, tránh tiếp tục chạy vào lô nhập.

Đã sao lưu [SQLite và cấu hình cũ](../backend/data/backups/before-v8-331e6af3ead943ee89921503ee91289b) trước khi ghi. [Công cụ chuyển liên kết](../backend/scripts/localize_archive.py) xác minh mã băm, từ điển, biên nhận, bản dựng PDF và số trang. Trong một giao dịch, công cụ thay ba trường `original`, `source`, `extraction` bằng đường dẫn tính từ `DATA_ROOT` và dựng lại chỉ mục PDF. Đối chiếu sau chuyển đổi cho thấy 30 hồ sơ giữ nguyên các trường khác, đủ nguồn PDF. Số quyết định duyệt, bộ trọng số đã chốt và phiếu độc lập trong dữ liệu vận hành đều bằng 0. Không chạy lại công cụ chuyển đổi trên cơ sở dữ liệu đã phát sinh thêm lượt mới.

Không nhập thư mục quản lý phiên bản `.git`, bản cài cũ, cache, dữ liệu tạm khác, môi trường nghiên cứu Vintern, PP-Structure và đánh giá GT. Những môi trường thử nghiệm này tách khỏi cấu hình nhận dạng sản phẩm `unified_gpu_full_ocr`. Mã nghiên cứu và model hiện có đã được sao chép. Các tác vụ nghiên cứu chuyên biệt có thể cần bộ dữ liệu, môi trường và dịch vụ riêng.

## Nghiệm thu

- **Tách nguồn**. Trong kiểm thử phát lại, bộ giám sát Python chặn mở tệp dưới bốn thư mục ngoài nêu trên cho tiến trình ứng dụng, xác minh và dựng trang. [Nhật ký giám sát](../.tmp/v8qa/guard.log) không có lần truy cập bị chặn. [Kịch bản](../.tmp/v8qa/replay.py) chấm lại trên CPU từ nguồn nội bộ và tạo [bản xuất thử](../.tmp/standalone-db3d83c82d894eee81dddad41eb39956/exports/independent/0/export_manifest.json). Khớp 180/180 điểm cùng lý do, dẫn chứng, số trang, 66 lượt từ khóa và biên nhận của 10 báo cáo, 1.172 trang. Kết quả chứng minh khả năng lặp lại. Kiểm tra độ chính xác vẫn cần dữ liệu chuẩn.
- **Nhận dạng mới**. Thử GPU trên tệp giả lập một trang và một lô gồm hai PDF hợp lệ cùng một tệp hỏng chủ ý. Cả ba PDF hợp lệ có bằng chứng chạy CUDA và phát hành kết quả. Tệp hỏng nhận `FAILED_DOCUMENT` riêng. Trên hai PDF hợp lệ trong lô, ST2 đạt 1 và IN2 đạt 2. Tài liệu nhận dạng vẫn cần người kiểm tra. [Kiểm tra PDF đơn](../.tmp/gpu-smoke/audit-standalone01.json) · [Kiểm tra theo lô](../.tmp/gpu-smoke/audit-standalonebatch01.json). Không chạy GPU lại toàn bộ 1.172 trang.
- **Ứng dụng**. Cổng 8000 trả HTTP 200, tài nguyên web trùng bản dựng, 37 đường dẫn OpenAPI khớp hợp đồng. Kiểm tra danh sách 20 PDF, GEG trang 24, ảnh, nội dung OCR, 86 từ khóa, mẫu AHP và ST2. Các kiểm thử có thao tác duyệt và chốt phiên bản chỉ thực hiện trên bản sao. [Backend](../.tmp/platform-v31-utf8.log) · [Frontend](../.tmp/units-v31-verified.log) · [Chrome](../.tmp/e2e-v31-verified.log).
- **Kiểm thử OCR riêng**. Từ phiên bản Git nêu trên, khôi phục vào bản tích hợp các biểu mẫu nháp và bảng phân loại lỗi bị thiếu trong cây làm việc. Các biểu mẫu vẫn là dữ liệu thử. Lưu ba cấu hình ablation ở `backend/ocr/benchmark/baselines` và cập nhật [tiện ích tạo lô](../backend/ocr/scripts/build_kaggle_benchmark_shards.py) để không cần thư mục tạm cũ.

### Kết quả kiểm thử và giới hạn

| Nhóm | Kết quả |
|---|---|
| Backend tích hợp | 75/75 đạt. Ruff kiểm lỗi và định dạng 39 tệp. Starlette có cảnh báo về httpx trong TestClient. |
| Giao diện | Build thành công. 2/2 kiểm thử định dạng và 6/6 kịch bản Chrome đạt. Các ca phân tích lại và phân xử dùng `standalone01` từ lần chạy GPU mới. |
| OCR V8 | **3.205 ca đạt, 0 lỗi, 1 ca cần Linux**. [Kết quả gộp theo tên ca](../backend/ocr/scratch/v8-regression-final.json). |

### Hai lỗi của bản tích hợp đã xử lý

[Lần tái hiện](../backend/ocr/scratch/runs/20261218-124720-1da1d09d/evidence/junit.xml) ghi nhận hai lỗi. Cả hai đều liên quan đến cách kiểm tra mã nguồn khi chuyển ra khỏi kho Git của OCR. Xem [tài liệu bản độc lập](../backend/ocr/docs/development/BAN_DOC_LAP.md).

1. `test_real_checkout_map_has_no_errors` thiếu sổ trạng thái và các tệp được dẫn chiếu. Đã khôi phục bộ tài liệu đúng phiên bản, sửa liên kết và kích thước tài liệu bàn giao, đối chiếu 75 tệp dẫn chứng với mốc `dcd70cd`. [Kiểm tra bản đồ](../backend/ocr/scratch/map-verified.json) ghi 0 lỗi, 0 cảnh báo và trạng thái `STALE` vì 7 tệp đã thay đổi. Cần rà soát 7 tệp này trước khi xác nhận mốc mới. Chế độ `--require-fresh` vẫn từ chối trạng thái này.
2. `test_model_config_checkout_bytes_match_registry_with_linux_git_settings` cần byte cấu hình tại Git HEAD. [Bộ đọc nguồn](../backend/ocr/scripts/source_snapshot.py) xác minh SHA-256 của gói tham chiếu, dùng Git tạm với quy tắc của bản tích hợp và `core.autocrlf=false`. Cả bốn YML VietOCR đều khớp byte, kiểu xuống dòng và hash. Hoạt động này chỉ dùng lúc kiểm thử. Không cần kho Git lồng hay đường dẫn về `OCR_pdf`.

Ba [ca bảo vệ mới](../backend/ocr/tests/unit/test_source_snapshot.py) kiểm tra gói hỏng và phiên bản sai, quy tắc xuống dòng, tệp thay đổi và chế độ kiểm tra nghiêm ngặt. [Lần kiểm lại sau cập nhật bàn giao](../backend/ocr/scratch/runs/20261218-130219-418405e1/evidence/junit.xml) đạt 40/40 ca, đã nằm trong bộ hồi quy.

- [Hồi quy bằng môi trường CPU](../backend/ocr/scratch/runs/20261218-125023-53a71d29/evidence/junit.xml) chạy unit, scientific, legacy_compat và Docling sync. Kết quả 3.194 đạt, 12 bỏ qua, 13 cảnh báo. [Nhật ký](../.tmp/v8-independent-regression.log).
- [Chạy riêng 11 ca CUDA](../backend/ocr/scratch/standalone-cuda.xml) trên RTX 2050 đạt 11/11, 6 cảnh báo. [Nhật ký GPU](../.tmp/v8-regression-cuda.log). Đối chiếu từng cặp `classname` và `name` trong hai tệp JUnit xác nhận đúng 11 ca đã bỏ qua khi dùng CPU.
- Ca còn lại `test_real_linux_venv_package_is_lost_only_when_python_symlink_is_resolved` kiểm tra liên kết tượng trưng của trình thông dịch trên Linux. Ca này tự bỏ qua trên Windows.

### Kiểm tra lại theo thiết kế V3.1

[Đối chiếu CLI](../.tmp/acceptance-v31/replay-comparison.json) trong kho riêng xác nhận khớp 180/180 điểm, lý do, dẫn chứng, biên nhận, từ khóa và chữ OCR của 10 báo cáo với lượt `r2b02_v31_final`. Đã đọc lại 6 trang tính, 180 dòng chỉ báo, 196 dòng dẫn chứng và kiểm tra mã băm của ba tệp trong [manifest](../.tmp/acceptance-v31/exports/acceptance/0/export_manifest.json). SMC có 8 lượt khớp từ khóa, trang 48 không tạo dẫn chứng. [Kiểm tra máy chủ](../.tmp/acceptance-v31/http-checks.json) xác nhận bản dựng, OpenAPI, GEG trang 24, dữ liệu vận hành, ST2 và phản hồi 404 cho mã tác vụ không tồn tại.

## Cách kiểm tra lại và chuyển máy

Tại gốc sản phẩm, chạy lệnh chỉ kiểm tra môi trường và nguồn đã liên kết.

```powershell
.\backend\.venv\Scripts\python.exe -B -X utf8 backend\scripts\check_runtime.py
```

Hồi quy OCR trên Windows có thể chạy lại từ `backend/ocr`. Môi trường `.venv-tests` đã có trên máy tích hợp. Khi cần cài riêng trên máy mới, dùng ba dòng đầu. Dòng cuối chạy kiểm thử trong thư mục tạm mới.

```powershell
uv venv --python 3.11 --relocatable .venv-tests
uv pip install --python .venv-tests\Scripts\python.exe --torch-backend cpu -c requirements/v63/windows-cpu-app.lock -e ".[app,test,legacy]" "torch==2.12.1+cpu" "torchvision==0.27.1+cpu" "pillow==10.2.0"
uv pip check --python .venv-tests\Scripts\python.exe
.\.venv-tests\Scripts\python.exe -B -X utf8 scripts/run_pytest_scratch.py tests/unit tests/scientific tests/legacy_compat tests/integration/test_docling_sync_backend.py -q --capture=fd --tb=short
```

Để chạy riêng các ca cần CUDA trên máy có GPU, giữ nguyên môi trường VietOCR, chạy tại `backend/ocr`. Lệnh chỉ thêm thư viện pytest của môi trường thử vào cuối đường dẫn nhập trong tiến trình này. Dùng tệp JUnit riêng cho từng lần.

```powershell
@'
import os, sys
os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
from pathlib import Path
from uuid import uuid4
root = Path.cwd()
sys.path.extend([str(root/"src"), str(root/".venv-tests/Lib/site-packages")])
import torch, pytest
assert Path(torch.__file__).resolve().is_relative_to(root/".venv-v62/text")
assert torch.cuda.is_available()
target = "scratch/cuda-" + uuid4().hex + ".xml"
print(torch.cuda.get_device_name(), target)
raise SystemExit(pytest.main([
    "tests/unit/recognition/test_context_execution.py",
    "tests/unit/recognition/test_vietocr_decoder.py",
    "tests/unit/recognition/test_vietocr_runtime.py",
    "-k", "test_tied_token_replaces_speculative_choice or test_cuda_full_prefix_replay or test_split_replay_real_cuda or test_cuda_token_choice_matches",
    "-p", "no:cacheprovider", "-q", "--capture=fd", "--tb=short", "--junitxml=" + target
]))
'@ | .\.venv-v62\text\Scripts\python.exe -B -X utf8 -
```

Trên máy khác, dừng các tác vụ trước khi sao lưu. Mang theo thư mục dự án gồm mã, lock, `backend/ocr/models`, `backend/data` và cấu hình. Bỏ qua môi trường ảo, cache, `node_modules`, `.tmp` và `backend/ocr/scratch`. Cài Python 3.11, uv, Node 22 và driver NVIDIA tương thích CUDA. [setup.cmd](../setup.cmd) dựng môi trường và giao diện trên Windows, có thể cần tải các gói. [start.cmd](../start.cmd) khởi động ứng dụng. Chưa chạy thử cài đặt trên máy thứ hai. Thư mục `.tmp` chỉ chứa chứng cứ và dữ liệu kiểm thử cục bộ.

Nếu cần quay lại trạng thái trước lần chuyển, dừng ứng dụng, sao lưu riêng trạng thái hiện tại và dùng SQLite cùng `.env` từ cùng một bản sao trước chuyển. Khôi phục vào một bản riêng của hệ thống trước khi chuyển đổi để tránh làm mất quyết định mới. Không ghép SQLite với tệp WAL hoặc SHM khác phiên bản.
