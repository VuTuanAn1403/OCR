# PROJECT CLEANUP REPORT — OCR PDF

Ngày 05/12/2026, Asia/Bangkok. Audit toàn cây `C:/kk_2`; thay đổi an toàn trong checkout `OCR_pdf`. Worktree v8 và thư mục bài báo chỉ đọc. Không commit/push, không thay thuật toán, model, GT, input hoặc kết quả nghiên cứu.

**Nghiệm thu phạm vi dọn an toàn và kiểm thử được ghi dưới đây. Không tuyên bố PASS chất lượng OCR hoặc performance toàn dự án.** Benchmark được runner phân loại `EXPLORATORY_DIRTY_WORKTREE`, `acceptance_status = NOT_EVALUATED`.

## 1. Phạm vi, checkpoint và bằng chứng

- Checkout chính: nhánh `codex/publish-v8-20261120`, HEAD `e8c3c81772f02d2989292d50acee6e86be7e3700`; có thay đổi chưa commit từ trước.
- Worktree `OCR_pdf_wt_v8int`: nhánh `v8-integration-keyword-pending`, HEAD `3d44756`; không sửa. `BaiBao/` được giữ nguyên.
- Ba script bị xóa và bảy gói worker được gỡ ngày 04/12 đã có trong working tree trước phiên; không tính là kết quả của audit này.
- Backup trước sửa gồm file đang có trong Git và file untracked không bị ignore, patch binary working/staged và manifest SHA-256. Không chụp lại toàn bộ dữ liệu/venv hàng chục GB vì audit không sửa chúng; file cache được xóa có ZIP riêng.
- Checkpoint: [mã hiện tại](../_project_audit_20261205/OCR_pdf-checkpoint.zip), [manifest hash](../_project_audit_20261205/OCR_pdf-checkpoint-manifest.json), [patch trước phiên](../_project_audit_20261205/OCR_pdf-working-before.patch), [worktree](../_project_audit_20261205/OCR_pdf_wt_v8int-checkpoint.zip).
- Bằng chứng đầy đủ ở `C:/kk_2/_project_audit_20261205`; folder này nằm ngoài ba cây được đo trong bảng dung lượng. Kho bằng chứng riêng khoảng **621 MB** (backup và fixture kiểm thử), nên tổng workspace tăng dung lượng do audit dù checkout OCR giảm khoảng 1 MB. Đây là chi phí giữ bản khôi phục/bằng chứng; không gọi đó là dung lượng đĩa đã thu hồi.

## 2. Kiểm tra mã nguồn, cấu trúc và phụ thuộc module

- Quét 764 file Python / 966 file văn bản trong vùng mã, test, benchmark, cấu hình, notebook, CI và tài liệu hoạt động; không có lỗi cú pháp AST. Worktree v8: 701 file Python, không có lỗi cú pháp.
- Ghi 5276 cạnh/tham chiếu import và 183 điểm gọi động. Xét import tương đối, `import_module`, `__import__`, `getattr`, module map, entry point, cấu hình và launcher trước khi phân loại.
- Không thấy cặp nội dung Python trùng hoàn toàn trong phạm vi mã hoạt động đã quét. Giữa hai worktree có 377 đường dẫn cùng nội dung, 578 đường dẫn khác nội dung; đây là hai nhánh cần giữ, không phải thư mục rác.
- Giữ `src/ocr`, `run_ocr.py`, `run_batch.py`: alias/CLI tương thích. Luồng sản phẩm: launcher → `src.ocr.cli.unified` → `ocr_pipeline.cli.main`; worker chữ/Docling tách môi trường.
- Tám file ít tham chiếu và 41 ký hiệu chỉ có một lần xuất hiện từ vựng là heuristic. Các class test, decorator Pydantic, API công khai và CLI không thể bị xóa theo kết quả này. Không xóa file `.py` hoặc hàm/class trong phiên.
- Đồ thị đầy đủ: [module map có trọng số](../_project_audit_20261205/DEPENDENCY_MAP.md), [AST, import động, ứng viên](../_project_audit_20261205/source-audit.json), [package trực tiếp/bắc cầu](../_project_audit_20261205/dependency-graph.json).

Một số cạnh module thực tế từ AST (đồ thị đầy đủ ở artifact trên):

| Module | Phụ thuộc | Tham chiếu |
| --- | --- | ---: |
| `ocr_artifacts` | `ocr_artifacts` | 4 |
| `ocr_contracts` | `ocr_contracts` | 41 |
| `ocr_document` | `ocr_artifacts` | 11 |
| `ocr_document` | `ocr_contracts` | 79 |
| `ocr_document` | `ocr_document` | 169 |
| `ocr_document` | `ocr_runtime` | 18 |
| `ocr_document` | `ocr_text` | 6 |
| `ocr_keywords` | `ocr_artifacts` | 10 |
| `ocr_keywords` | `ocr_contracts` | 9 |
| `ocr_keywords` | `ocr_keywords` | 32 |
| `ocr_layout` | `ocr_contracts` | 20 |
| `ocr_layout` | `ocr_layout` | 9 |
| `ocr_layout` | `ocr_pdf_io` | 6 |
| `ocr_layout` | `ocr_runtime` | 2 |
| `ocr_pdf_io` | `ocr_contracts` | 4 |
| `ocr_pdf_io` | `ocr_pdf_io` | 4 |
| `ocr_pdf_io` | `ocr_text` | 7 |
| `ocr_pipeline` | `ocr_artifacts` | 62 |

## 3. Kiểm tra thư viện và môi trường

| Môi trường | Package | `uv pip check` | Có bản mới trên index |
| --- | ---: | --- | ---: |
| `.venv` | 78 | exit 0 | 34 |
| `.venv-v62/text` | 84 | exit 0 | 42 |
| `.venv-v62/docling` | 83 | exit 0 | 42 |
| `.venv-v8-vintern` | 43 | exit 0 | 22 |
| `.venv-v8-ppstructure` | 117 | exit 0 | 44 |
| `.venv-v8-extgt-eval` | 89 | exit 0 | 29 |

**Thư viện gỡ/đổi phiên bản trong phiên: không có.** Kiểm chứng sau dọn xác nhận mọi tên/phiên bản trong sáu môi trường không đổi. Bản mới trên index là thông tin kiểm kê, không phải khuyến nghị nâng cấp hoặc bằng chứng phiên bản hiện hành không dùng được.

- Python đang dùng: 3.11.16. GPU RTX 2050 4 GiB, driver 592.00. Worker chữ: Torch 2.12.1+cu126 / torchvision 0.27.1+cu126, NumPy 1.26.4, ONNX Runtime GPU 1.23.2, OpenCV thực tế 4.11.0, VietOCR 0.3.13, Transformers 5.19.0. Docling: Torch cùng build, NumPy 2.4.6, OpenCV 5.0.0, docling-slim 2.137.0; hai runtime tách biệt nên khác NumPy không phải xung đột trong cùng process.
- Torch/torchvision/import và CUDA tensor đã chạy trong các môi trường có Torch; Vintern dùng Torch 2.5.1+cu121 cũng qua probe CUDA. Pipeline sản phẩm đã chạy inference thật cả hai pha GPU trước/sau.
- PPStructure cài cả `paddlepaddle==3.2.2` và `paddlepaddle-gpu==3.3.1`; probe thực tế load **Paddle 3.2.2, compiled_cuda=False, device=cpu**. Không được xem đây là runtime GPU đã kiểm chứng. Giữ `REVIEW_REQUIRED`.
- `.venv` và worker chữ cùng có OpenCV GUI/headless. Evaluator EXT-GT có GUI 4.11.0.86 và headless 4.9.0.80; probe load cv2 4.11.0. `pip check` không kiểm được việc hai wheel ghi cùng file. `imgaug` và `albumentations` là consumer bắc cầu nên không được gỡ một gói chỉ vì không có import theo tên distribution.
- Worker chữ và Docling khớp hoàn toàn pin của lock Windows. `.venv` không phải cài đặt CPU app sạch: pydantic 2.14.0 so lock 2.13.5, pydantic-core 2.50.0 so 2.46.5, typing-inspection 0.4.5 so 0.4.4; thêm nhóm dev/legacy. Ghi drift, không hạ cấp runtime đang hoạt động hoặc sửa lock để che drift.
- Kiểm chín lock/snapshot requirements có sẵn; mọi hash file giữ nguyên. `pyproject.toml` được xuống dòng nhóm test/research; comment requirements chỉ rõ vai trò supervisor/worker và lock. Cây TOML sau parse và mọi dòng requirements không phải comment giữ nguyên so checkpoint. Không sinh lock mới hay giải lại hàng loạt.
- Bản ghim cũ của setuptools còn phục vụ `pkg_resources` qua VietOCR/gdown. Cảnh báo deprecation và RuntimeWarning VietOCR được giữ trong log; không vá package/vendor trong phiên.
- Artifact: [metadata trước](../_project_audit_20261205/environment-before.json), [sau/lock không đổi](../_project_audit_20261205/environment-after-comparison.json), [manifest/pin drift](../_project_audit_20261205/manifest-audit.json), [bản mới trên index](../_project_audit_20261205/outdated-audit.json), [runtime probes](../_project_audit_20261205/runtime-probes.json), [chứng minh chuẩn hóa](../_project_audit_20261205/manifest-normalization-proof.json).

Tài liệu nhà phát hành xác nhận các biến thể OpenCV dùng chung `cv2` và khuyên chọn một biến thể trong mỗi môi trường; xử lý phải kiểm cả consumer bắc cầu trong venv riêng. [OpenCV trên PyPI](https://pypi.org/project/opencv-python/). CUDA/cuDNN major phải phù hợp với build ONNX Runtime và PyTorch; probe/inference thực tế bổ sung bằng chứng cho runtime đang dùng. [ONNX Runtime CUDA EP](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html).

## 4. Dọn dẹp thực hiện và kiểm tra theo nhóm

| Nhóm | Thay đổi | Kiểm chứng |
| --- | --- | --- |
| 1 | Test BHN: dùng `historical_profiles()` thay việc đọc `balanced` từ config sản phẩm | Test thật sau sửa: 1 passed, giữ nguyên assertion |
| 2 | Xóa bytecode/cache theo allowlist, trước mỗi xóa lưu ZIP và SHA-256 | 38 passed contracts/import/packaging |
| 3 | Chuẩn hóa trình bày manifest; cập nhật bản đồ/tài liệu ngữ cảnh | TOML/requirements giữ nguyên ngữ nghĩa; registry/link/budget không lỗi; full regression sau dọn bên dưới |
| 4 | Dọn cache sinh lại từ benchmark, cùng allowlist và ZIP | 74 passed gồm contracts/import/packaging/knowledge map |

Đã xóa **167 đường dẫn cache duy nhất**. Nhóm 2 xóa 167 file có sẵn, 1.717.351 byte; benchmark sinh lại 167 file cùng đường dẫn và nhóm 4 đã dọn. Tổng 334 lượt xóa / 3,434,702 byte là số lượt thao tác, không phải dung lượng thu hồi ròng hoặc số file gốc khác nhau. Không xóa log, scratch, dataset, model, scientific artifact, giấy phép hay source `.py`.

Mỗi đường dẫn xóa nằm trong `src/`, `scripts/`, `tests/`, `benchmark/` và là bytecode không theo dõi Git trong `__pycache__`. Loại trừ vendor, venv, cache model và cache pha OCR. Kiểm đường dẫn resolve nằm trong checkout trước khi xóa; chỉ dọn thư mục con rỗng phát sinh từ allowlist.
Danh mục/hash/ZIP: [nhóm 2](../_project_audit_20261205/group2-deletions.json), [ZIP nhóm 2](../_project_audit_20261205/group2-deleted-cache.zip), [nhóm 4](../_project_audit_20261205/group4-deletions.json), [ZIP nhóm 4](../_project_audit_20261205/group4-deleted-cache.zip). Danh sách toàn bộ đường dẫn ở phụ lục cuối báo cáo.

## 5. Kiểm thử trước và sau

| Lượt thực chạy | Passed | Failed/Error | Skipped | Exit | Giây theo JUnit |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Baseline unit/scientific/legacy](../_project_audit_20261205/tests/before/run.json) | 2899 | 0 | 1 | 0 | 813.33 |
| [Baseline integration/golden](../_project_audit_20261205/tests/integration-before/run.json) | 5 | 1 | 2 | 1 | 51.72 |
| [Lượt sửa BHN thiếu import (đã sửa)](../_project_audit_20261205/tests/group1-bhn/run.json) | 0 | 1 | 0 | 1 | 20.89 |
| [BHN sau bổ sung import/helper](../_project_audit_20261205/tests/group1-bhn-corrected/run.json) | 1 | 0 | 0 | 0 | 225.86 |
| [Sau nhóm cache 2](../_project_audit_20261205/tests/group2-cache/run.json) | 38 | 0 | 0 | 0 | 24.96 |
| [Unit/scientific/legacy sau dọn](../_project_audit_20261205/tests/after/run.json) | 2899 | 0 | 1 | 0 | 540.03 |
| [Integration/golden còn lại sau dọn](../_project_audit_20261205/tests/integration-after/run.json) | 5 | 0 | 2 | 0 | 38.47 |
| [Sau nhóm cache 4](../_project_audit_20261205/tests/group4-final-cache/run.json) | 74 | 0 | 0 | 0 | 37.48 |

Baseline BHN lỗi `KeyError: balanced` vì profile đã rời config sản phẩm. Lượt sửa đầu của audit thiếu import helper và gây `NameError`; đã bổ sung, chạy lại thật đạt 1 test trong 225,86 giây. Không giảm assertion hoặc thêm profile lịch sử vào sản phẩm. Hai skip integration/golden do thiếu input/prediction CLW; một skip bộ hồi quy được ghi cụ thể trong JUnit. Không tính skip là PASS.

Lệnh hồi quy dùng cùng interpreter và phạm vi trước/sau:

```powershell
.venv/Scripts/python.exe -B scripts/run_pytest_scratch.py --runs-root C:/kk_2/_project_audit_20261205/tests --run-id <moi> tests/unit tests/scientific tests/legacy_compat -q --capture=fd --tb=short
```

`scripts/check_knowledge_map.py --check` đã chạy sau đổi tài liệu và khi chốt báo cáo. Build wheel/cài wheel trong venv mới và CI Linux không chạy trong phiên này; kiểm packaging hiện có đã chạy. Không suy kết quả từ báo cáo ngày 04/12.

## 6. Benchmark OCR trước/sau

Một PDF tổng hợp cố định dựng bằng fixture có sẵn, 1 trang có chữ Việt và bảng. GT `SYNTHETIC_BY_CONSTRUCTION`, 122 ký tự/26 token theo giao thức strict; ba lượt là ba lần xử lý cùng một trang, không phải ba mẫu độc lập. Cùng SHA PDF, GT, profile, phần cứng, mã và model; output mới, không `--resume`, không tái dùng trang/stage. Không sửa dữ liệu benchmark/GT lịch sử.

- SHA-256 PDF: `f8575eac3b179f443c7bb0c0b2323e57928ba6baee305b7eb7bb1eb5a57e4fe2`.
- OCR identity trước/sau: `fe5249be898b56a495301d5db4893afe41bb3498e9baee4859fed9e239705d37`.
- Cấu hình: `config/profiles.yaml`, `unified_gpu_full_ocr`; CUDA; assets PNG, output compact.

| Chỉ số trên mẫu tổng hợp | Trước | Sau | Nhận xét |
| --- | ---: | ---: | --- |
| Accuracy (trang khớp tuyệt đối; CER=0 và WER=0) | 0/1 (0%) | 0/1 (0%) | Mẫu còn lỗi có sẵn; không suy accuracy corpus |
| CER final Markdown, visible_strict_v1 | 0.524590 | 0.524590 | Không tăng |
| WER final Markdown, visible_strict_v1 | 0.192308 | 0.192308 | Không tăng |
| p50 thời gian process tài liệu (s) | 168.699 | 88.215 | Chẩn đoán, không quy kết tăng tốc |
| Trung bình thời gian process (s) | 156.8937 | 99.1207 | 3 repeats |
| p95 thời gian process (s) | 211.9098 | 124.2447 | Mẫu nhỏ |
| Peak RAM RSS cây process (MiB) | 2259.4 | 2297.9 | Sampling của runner |
| Peak VRAM toàn thiết bị (MiB) | 1699 | 1695 | Không phải VRAM riêng từng process |
| Tài liệu hoàn thành | 3/3 | 3/3 | Inference thật |

CER/WER strict của final Markdown bao gồm độ nhạy với khoảng trắng/biểu diễn bảng và thứ tự đọc. Điểm page-output riêng và chế độ reading-normalized có trong perf.json; không thay giao thức để chọn số đẹp hơn. GT độc lập/representative holdout, confidence interval và nghiệm thu công bố khoa học chưa được chạy.

Ngưỡng hồi quy mẫu: không tăng CER/WER; latency >10% là cảnh báo chẩn đoán theo runner đang có. Kết quả so sánh: cùng phần cứng/cấu hình/workload, danh sách regression rỗng. RAM tăng khoảng 1,7%, VRAM giảm 4 MiB. Không có suy giảm mẫu buộc rollback. Thời gian có tải nền, regression test và khác warm-up; không xem mức giảm p50 là tác động nhân quả của việc xóa cache. Ngưỡng chất lượng/performance tổng quát cần Owner phê duyệt trong giao thức riêng.

Artifact: [input/GT identity](../_project_audit_20261205/benchmark-input.json), [perf trước](../_project_audit_20261205/benchmark-before/perf.json), [perf sau](../_project_audit_20261205/benchmark-after/perf.json), [so sánh](../_project_audit_20261205/benchmark-comparison.json).

Lệnh benchmark:

```powershell
.venv/Scripts/python.exe -B benchmark/perf/run_perf.py --pdf C:/kk_2/_project_audit_20261205/benchmark-input/runtime-smoke.pdf --ground-truth C:/kk_2/_project_audit_20261205/benchmark-input/gt --repeat 3 --output <thu_muc_moi>
```

## 7. Dung lượng trước/sau và bảo toàn

Đo tổng kích thước file logic, byte; có tính `.git`, venv, data, output và scratch; không cộng lặp folder audit bên ngoài, không đi theo symlink/junction. Đây không phải allocated disk space/free-space. Cây lớn không thể là snapshot nguyên tử; lần đo sau được cập nhật metadata các tài liệu audit đã chốt sau khi quét.

| Cây thư mục | File trước | File sau | Byte trước | Byte sau | Chênh byte |
| --- | ---: | ---: | ---: | ---: | ---: |
| `OCR_pdf` | 2,874,888 | 2,874,749 | 82,395,010,514 | 82,393,982,736 | -1,027,778 |
| `OCR_pdf_wt_v8int` | 22,744 | 22,744 | 268,310,550 | 268,310,550 | +0 |
| `BaiBao` | 34 | 34 | 6,823,933 | 6,823,933 | +0 |

Checkout chính trước dọn gồm `scratch/` 40.891.772.035 byte, models 6.855.373.358 byte, output 4.734.598.098 byte và GT_RESULTS 3.920.227.468 byte. Không xem toàn bộ các vùng này là rác. Byte xóa cache khác chênh ròng vì có tài liệu mới và artifact pha OCR sinh trong kiểm thử.

- Hai lần quét không có lỗi truy cập. [Tóm tắt trước](../_project_audit_20261205/inventory-before-summary.json), [tóm tắt sau](../_project_audit_20261205/inventory-after-summary.json); danh mục từng file được nén lossless `.csv.gz`, có kiểm SHA-256 round-trip.
- Đối chiếu mọi đường dẫn/kích thước/mtime trong vùng bảo vệ: [kết quả](../_project_audit_20261205/protected-tree-verification.json). Đây là chứng cứ metadata toàn cây, không giả nhận đã hash byte của toàn bộ 82 GB.
- Hash nội dung của 3.637 file có sẵn ở checkout chính ngoài allowlist sửa và 958 file worktree v8 được đối chiếu checkpoint, không có thay đổi bất ngờ. Model/config được pipeline nhận dạng trong mọi lượt benchmark; OCR identity và các model lock không đổi.
- Giữ nguyên input, GT, datasets, weights, output, bài báo/Word/PDF/Excel, báo cáo thí nghiệm, scratch/history, tài liệu khoa học, vendor và mọi giấy phép. Backup phục hồi chỉ cần cho file audit sửa/xóa; không dùng Git reset để ghi đè công việc có sẵn.

## 8. Tài liệu quản lý dự án

| File | Thay đổi |
| --- | --- |
| `AGENTS.md` | Thêm đường dẫn audit và quy tắc REVIEW_REQUIRED |
| `docs/development/PROJECT_MAP.md` | 7.814 → 4.680 byte ở lần rút gọn đầu; chọn module/caller/test và nguồn trạng thái; có cập nhật câu trạng thái BHN cuối phiên |
| `docs/development/KNOWLEDGE_MAP.md` | Tạo mới vì chưa có; route tới registry/module/bằng chứng, không sao chép trạng thái khoa học |
| `docs/development/PROJECT_STATE.md` | Tạo mới vì chưa có; ghi phạm vi kiểm chứng, drift và giới hạn |
| `docs/development/DECISIONS.md` | Tạo mới vì chưa có; ghi quyết định dọn an toàn, không thay Q15–Q19 |
| `docs/development/HANDOFF.md` | Thêm bàn giao audit/rollback, giữ lịch sử và dữ liệu người dùng có sẵn |

Tài liệu thường đọc khi tiếp quản được rút gọn theo đường dẫn tra cứu; báo cáo và đồ thị chi tiết đọc theo nhu cầu. Kiểm ngân sách/link/registry thực chạy đạt. Chỉ báo kích thước là byte, chưa đo token. Không đổi trạng thái chất lượng trong registry v8.

## 9. File cần giữ và REVIEW_REQUIRED

| Vùng/file | Quyết định và lý do |
| --- | --- |
| `src/ocr`, launcher, alias/module map | Giữ vì API tương thích/caller động và test hợp đồng |
| `OCR_pdf_wt_v8int` | Giữ vì nhánh nghiên cứu riêng, không phải bản sao dư thừa |
| `models`, `inputs`, `GT_RESULTS`, `benchmark`, `output` | Giữ weights, GT/dataset, nguồn và output nghiên cứu |
| `scratch`, `tmp`, `reports`, `research`, `research_notes`, `Doi_Chieu`, `BaiBao`, `cai tien v2` | Giữ lịch sử; mục trông như tạm vẫn cần xác minh riêng |
| `.cache`, các `.venv*` | Không dọn blanket; có model/job cache và môi trường tái lập |
| Vendor, LICENSE, attribution, tài liệu khoa học | Giữ nguyên |

Tám script cần xác minh thêm, chưa xóa:

| Đường dẫn | Lý do giữ / REVIEW_REQUIRED |
| --- | --- |
| `scripts/analyze_page_spreads.py` | CLI khảo sát corpus 1-UP/2-UP; giữ lịch sử kiểm định orientation. |
| `scripts/export_structured_document.py` | CLI xuất DOCX/XLSX độc lập; thiếu caller không chứng minh không dùng. |
| `scripts/inject_docling_fault.py` | Công cụ fault injection V8-120; chỉ chạy khi có chủ đích, không thực thi trong audit. |
| `scripts/record_docling_models.py` | Công cụ ghi provenance/hash model; không xóa lịch sử nguồn model. |
| `scripts/report_accuracy_batch.py` | Báo cáo artifact lịch sử; cần Owner xác nhận còn giao thức nào dùng. |
| `scripts/smoke_v62_gpu.py` | Tên CLI tương thích chuyển tiếp sang smoke_unified. |
| `scripts/validate_accuracy_manifest.py` | Kiểm manifest/GT lịch sử; không xóa công cụ tái lập bằng chứng. |
| `scripts/migration/move_modules.py` | Công cụ migration một lần; giữ để xem lịch sử, không tự chạy lại. |

Có 55 bản ghi REVIEW_REQUIRED (8 file, 41 ký hiệu heuristic và 6 vùng/môi trường): [danh sách](../_project_audit_20261205/REVIEW_REQUIRED.json). Các ký hiệu test/decorator có thể là false positive; không diễn giải thành code chết đã xác nhận.

Rủi ro còn lại: namespace OpenCV/Paddle chồng lấn; PPStructure hiện chạy CPU; drift supervisor so lock CPU; package mới chưa được thử nâng; warnings upstream; baseline khoa học cũ không chứng minh quality của identity hiện tại; chưa chạy Linux/wheel isolation hay holdout đại diện. Owner cần chốt những thay đổi chạm thuật toán, model, dữ liệu và kết quả nghiên cứu trước khi thực hiện. Ưu tiên đề xuất dựng môi trường riêng, giữ nguyên runtime lịch sử rồi benchmark có GT/threshold đã duyệt.

## 10. Rollback

Không cần rollback vì chất lượng mẫu không tăng lỗi và kiểm thử sau dọn đạt. Nếu cần trở lại đúng working tree trước phiên, dùng script có kiểm hash, mặc định chỉ dry-run:

```powershell
C:/kk_2/OCR_pdf/.venv/Scripts/python.exe -B C:/kk_2/_project_audit_20261205/rollback_cleanup.py
# Sau khi xem danh sách, khôi phục riêng file phiên này đã sửa/tạo:
C:/kk_2/OCR_pdf/.venv/Scripts/python.exe -B C:/kk_2/_project_audit_20261205/rollback_cleanup.py --apply
# Có thể thêm --restore-caches nếu cần bytecode/cache gốc; cache không bắt buộc để chạy.
```

Script từ chối nếu nội dung file đã được Owner sửa thêm, kiểm hash bản gốc từ checkpoint rồi mới khôi phục. Nó chỉ ghi các file trong allowlist audit, không chạy `git reset --hard`, `git clean`, không checkout đè các thay đổi trước phiên, không xóa dữ liệu/nghiên cứu. Cache ZIP riêng phục hồi đúng bytes đã lưu. Giữ checkpoint/manifest/JUnit/perf và báo cáo này ngoài checkout nếu thực hiện rollback.

## Phụ lục — toàn bộ đường dẫn cache đã xóa

Mỗi hàng là một đường dẫn duy nhất. Lý do chung: bytecode sinh lại được, không theo dõi Git; source tương ứng vẫn tồn tại, không thuộc vendor/data/model. Hash đầy đủ và kích thước từng lượt nằm trong deletion JSON/ZIP.

| File | Byte | Lý do |
| --- | ---: | --- |
| `src/ocr_artifacts/__pycache__/__init__.cpython-311.pyc` | 341 | Cache Python đã xác minh |
| `src/ocr_artifacts/__pycache__/atomic_io.cpython-311.pyc` | 4864 | Cache Python đã xác minh |
| `src/ocr_artifacts/__pycache__/completion.cpython-311.pyc` | 5656 | Cache Python đã xác minh |
| `src/ocr_artifacts/__pycache__/digest.cpython-311.pyc` | 2187 | Cache Python đã xác minh |
| `src/ocr_artifacts/__pycache__/hashing.cpython-311.pyc` | 1277 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/__init__.cpython-311.pyc` | 420 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/confidence.cpython-311.pyc` | 1984 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/diagram.cpython-311.pyc` | 4283 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/document.cpython-311.pyc` | 1562 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/evidence_block.cpython-311.pyc` | 3552 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/formula.cpython-311.pyc` | 1495 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/geometry.cpython-311.pyc` | 8987 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/keyword.cpython-311.pyc` | 2195 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/page.cpython-311.pyc` | 2293 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/page_type.cpython-311.pyc` | 720 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/processing.cpython-311.pyc` | 1658 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/protocol.cpython-311.pyc` | 2445 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/quality.cpython-311.pyc` | 4780 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/region.cpython-311.pyc` | 5928 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/region_frame.cpython-311.pyc` | 6478 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/schema.cpython-311.pyc` | 557 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/table.cpython-311.pyc` | 36243 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/text_block.cpython-311.pyc` | 5897 | Cache Python đã xác minh |
| `src/ocr_contracts/__pycache__/text_detection.cpython-311.pyc` | 9906 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/__init__.cpython-311.pyc` | 509 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/auto_table_stitch.cpython-311.pyc` | 21494 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/column_continuity.cpython-311.pyc` | 11709 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/contract_schema.cpython-311.pyc` | 61629 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/document_contracts.cpython-311.pyc` | 63327 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/document_furniture.cpython-311.pyc` | 13003 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/export.cpython-311.pyc` | 18060 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/figures.cpython-311.pyc` | 14673 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/financial_checks.cpython-311.pyc` | 43395 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/id_patterns.cpython-311.pyc` | 301 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/ids.cpython-311.pyc` | 8307 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/json_exporter.cpython-311.pyc` | 5396 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/manifest_exporter.cpython-311.pyc` | 3848 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/markdown_exporter.cpython-311.pyc` | 34321 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/output_contract.cpython-311.pyc` | 473 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/page_assembly.cpython-311.pyc` | 14345 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/page_association.cpython-311.pyc` | 31091 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/plain_text_exporter.cpython-311.pyc` | 6216 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/pull_quote.cpython-311.pyc` | 12845 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/reading_order.cpython-311.pyc` | 17253 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/reading_order_graph.cpython-311.pyc` | 6068 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/region_tree.cpython-311.pyc` | 38558 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/regional_order.cpython-311.pyc` | 6283 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/resolve_document_furniture.cpython-311.pyc` | 2203 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/resolve_document_layout.cpython-311.pyc` | 37828 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/result_reader.cpython-311.pyc` | 4556 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/section_tree.cpython-311.pyc` | 62915 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/source_identity.cpython-311.pyc` | 10671 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/table_hierarchy.cpython-311.pyc` | 8812 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/table_stitch.cpython-311.pyc` | 28372 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/validation.cpython-311.pyc` | 43512 | Cache Python đã xác minh |
| `src/ocr_document/__pycache__/xy_cut.cpython-311.pyc` | 5505 | Cache Python đã xác minh |
| `src/ocr_keywords/__pycache__/__init__.cpython-311.pyc` | 371 | Cache Python đã xác minh |
| `src/ocr_keywords/__pycache__/citations.cpython-311.pyc` | 9923 | Cache Python đã xác minh |
| `src/ocr_keywords/__pycache__/contract.cpython-311.pyc` | 13214 | Cache Python đã xác minh |
| `src/ocr_keywords/__pycache__/counter.cpython-311.pyc` | 10227 | Cache Python đã xác minh |
| `src/ocr_keywords/__pycache__/validation.cpython-311.pyc` | 3063 | Cache Python đã xác minh |
| `src/ocr_layout/__pycache__/__init__.cpython-311.pyc` | 352 | Cache Python đã xác minh |
| `src/ocr_layout/__pycache__/dla_engine.cpython-311.pyc` | 25693 | Cache Python đã xác minh |
| `src/ocr_layout/__pycache__/model_adapters.cpython-311.pyc` | 21890 | Cache Python đã xác minh |
| `src/ocr_layout/__pycache__/page_content_analyzer.cpython-311.pyc` | 32671 | Cache Python đã xác minh |
| `src/ocr_layout/__pycache__/steps.cpython-311.pyc` | 9784 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/__init__.cpython-311.pyc` | 408 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/coordinate_transform.cpython-311.pyc` | 10989 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/document_view.cpython-311.pyc` | 3650 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/native_text_extractor.cpython-311.pyc` | 5129 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/orientation_regions.cpython-311.pyc` | 10459 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/pdf_inspector.cpython-311.pyc` | 7851 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/pdf_renderer.cpython-311.pyc` | 4572 | Cache Python đã xác minh |
| `src/ocr_pdf_io/__pycache__/scan_image.cpython-311.pyc` | 13269 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/__init__.cpython-311.pyc` | 521 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/artifact_validation.cpython-311.pyc` | 1369 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/backend.cpython-311.pyc` | 23372 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/completion.cpython-311.pyc` | 2237 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/document.cpython-311.pyc` | 9456 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/document_owner.cpython-311.pyc` | 3956 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/keyword_finalization.cpython-311.pyc` | 5140 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/keyword_validation.cpython-311.pyc` | 1020 | Cache Python đã xác minh |
| `src/ocr_pipeline/__pycache__/scheduler.cpython-311.pyc` | 22050 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/__init__.cpython-311.pyc` | 475 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/blocks.cpython-311.pyc` | 8506 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/candidate_scorer.cpython-311.pyc` | 4067 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/detection_evidence.cpython-311.pyc` | 5123 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/diacritic_retry.cpython-311.pyc` | 10862 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/fallback_engine.cpython-311.pyc` | 12172 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/hallucination.cpython-311.pyc` | 8629 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/inference.cpython-311.pyc` | 2805 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/line_context.cpython-311.pyc` | 8748 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/line_orientation_policy.cpython-311.pyc` | 3263 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/long_line_context.cpython-311.pyc` | 7631 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/native_quality.cpython-311.pyc` | 6809 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/numeric_context.cpython-311.pyc` | 6892 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/observed_regions.cpython-311.pyc` | 10454 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/ocr_layer_agreement.cpython-311.pyc` | 8312 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/ocr_quality.cpython-311.pyc` | 2725 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/primary_engine.cpython-311.pyc` | 1610 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/rapidocr_engine.cpython-311.pyc` | 5880 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/reading_views.cpython-311.pyc` | 6763 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/regional_ocr.cpython-311.pyc` | 13779 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/route_page.cpython-311.pyc` | 1803 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/routing_policy.cpython-311.pyc` | 3149 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/short_token_retry.cpython-311.pyc` | 6392 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/text_detector.cpython-311.pyc` | 15648 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/vietnamese_quality.cpython-311.pyc` | 6033 | Cache Python đã xác minh |
| `src/ocr_recognition/__pycache__/vietnamese_seq2seq_engine.cpython-311.pyc` | 35409 | Cache Python đã xác minh |
| `src/ocr_reporting/__pycache__/__init__.cpython-311.pyc` | 405 | Cache Python đã xác minh |
| `src/ocr_reporting/__pycache__/document_workbook.cpython-311.pyc` | 10609 | Cache Python đã xác minh |
| `src/ocr_reporting/__pycache__/validation.cpython-311.pyc` | 795 | Cache Python đã xác minh |
| `src/ocr_reporting/__pycache__/workbooks.cpython-311.pyc` | 20132 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/__init__.cpython-311.pyc` | 570 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/backend_probe.cpython-311.pyc` | 5199 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/config.cpython-311.pyc` | 14960 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/dependency_lock.cpython-311.pyc` | 1725 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/device.cpython-311.pyc` | 1648 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/fingerprint.cpython-311.pyc` | 21000 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/gpu_lease.cpython-311.pyc` | 5536 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/model_registry.cpython-311.pyc` | 8268 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/models.cpython-311.pyc` | 7479 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/paths.cpython-311.pyc` | 11518 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/pipeline_policy.cpython-311.pyc` | 5613 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/process_tree.cpython-311.pyc` | 14157 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/structured_logging.cpython-311.pyc` | 8012 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/torch_placement.cpython-311.pyc` | 6002 | Cache Python đã xác minh |
| `src/ocr_runtime/__pycache__/version.cpython-311.pyc` | 447 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/__init__.cpython-311.pyc` | 493 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/docling_client.cpython-311.pyc` | 29384 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/document_layout_engine.cpython-311.pyc` | 12346 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/enrichment.cpython-311.pyc` | 12782 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/financial_table_reconstructor.cpython-311.pyc` | 1010 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/ocr_bridge.cpython-311.pyc` | 19469 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/region_views.cpython-311.pyc` | 9269 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/small_image_tables.cpython-311.pyc` | 11609 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/table_selection.cpython-311.pyc` | 1753 | Cache Python đã xác minh |
| `src/ocr_structure/__pycache__/text_table_alignment.cpython-311.pyc` | 11752 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/__init__.cpython-311.pyc` | 270 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/cells.cpython-311.pyc` | 8145 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/columns.cpython-311.pyc` | 13982 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/patterns.cpython-311.pyc` | 2885 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/provenance.cpython-311.pyc` | 6497 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/reconstructor.cpython-311.pyc` | 13834 | Cache Python đã xác minh |
| `src/ocr_structure/financial_tables/__pycache__/segmentation.cpython-311.pyc` | 9366 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/__init__.cpython-311.pyc` | 262 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/geometry.cpython-311.pyc` | 4037 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/image_regions.cpython-311.pyc` | 7388 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/ocr.cpython-311.pyc` | 22833 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/ocr_cells.cpython-311.pyc` | 3621 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/patterns.cpython-311.pyc` | 7069 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/row_rules.cpython-311.pyc` | 16607 | Cache Python đã xác minh |
| `src/ocr_structure/table_layout/__pycache__/vector.cpython-311.pyc` | 8453 | Cache Python đã xác minh |
| `src/ocr_text/__pycache__/__init__.cpython-311.pyc` | 389 | Cache Python đã xác minh |
| `src/ocr_text/__pycache__/numeric_guard.cpython-311.pyc` | 7859 | Cache Python đã xác minh |
| `src/ocr_text/__pycache__/text_cleaner.cpython-311.pyc` | 3773 | Cache Python đã xác minh |
| `src/ocr_text/__pycache__/unicode_normalizer.cpython-311.pyc` | 16769 | Cache Python đã xác minh |
| `src/ocr_text/__pycache__/vietnamese_diacritics.cpython-311.pyc` | 13288 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/__init__.cpython-311.pyc` | 413 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/docling_server.cpython-311.pyc` | 23224 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/page_engines.cpython-311.pyc` | 8520 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/phase_export.cpython-311.pyc` | 8432 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/phase_structure.cpython-311.pyc` | 9138 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/phase_text.cpython-311.pyc` | 6924 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/phases.cpython-311.pyc` | 5543 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/stage_io.cpython-311.pyc` | 3202 | Cache Python đã xác minh |
| `src/ocr_workers/__pycache__/text_page.cpython-311.pyc` | 20925 | Cache Python đã xác minh |
