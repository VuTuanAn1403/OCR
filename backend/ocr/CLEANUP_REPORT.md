# Dọn dẹp OCR_pdf ngày 17/12/2026

## Kết quả thực hiện A và B

Theo phê duyệt A và B cùng yêu cầu bổ sung dọn bớt `scratch/`, đã xóa **7.833 tệp cache và 1.191 thư mục rỗng**, tổng **330.593.988 byte (315,28 MiB)**. Số liệu tính một lần cho mỗi đường dẫn gốc. Đây là tổng dung lượng logic của các tệp đã xóa. Bản sao phục hồi, báo cáo và đầu ra kiểm thử mới cũng sử dụng dung lượng.

| Phạm vi | Tệp | Byte | Thư mục rỗng | Lý do |
| --- | ---: | ---: | ---: | --- |
| A1, bytecode trong `src/`, `tests/`, `scripts/` | 252 | 2.430.983 | 30 | Mã nguồn còn nguyên, Python có thể tạo lại cache. |
| A2, `.pytest_cache/` | 4 | 41.250 | 3 | Metadata do pytest tạo, gồm danh sách ID kiểm thử. |
| `scratch/tools/formula-v7/{python,reference-python}/Lib/site-packages/` | 7.533 | 165.118.353 | 789 | Chỉ xóa `.cpython-311.pyc` trong `__pycache__` có magic, kích thước và thời gian nguồn khớp. Giữ thư viện và mã nguồn. |
| `scratch/dev_sessions/20261105-formula-renderer-parity/pip-cache/http-v2/` | 44 | 163.003.402 | 90 | 22 bản tải có SHA-256 khớp khóa của môi trường tham chiếu, từng gói đã cài đúng phiên bản. Xóa kèm 22 tệp metadata HTTP tương ứng. Tải lại có thể cần mạng. |
| `scratch/runs/*/tmp/torchinductor_ASUS/` | 0 | 0 | 279 | Chỉ xóa thư mục cache trình biên dịch đã rỗng trong các lượt có `FINISHED`, mã thoát 0 và thời điểm kết thúc. |
| **Riêng scratch** | **7.577** | **328.121.755** | **1.158** | **312,92 MiB** |

Các bảng chi tiết nằm trong [thư mục kiểm kê cục bộ](../_project_audit_20261217) bên cạnh kho mã. Mỗi bản ghi xóa có đường dẫn, lý do, số byte và mã băm nếu là tệp.

**Dung lượng ròng của `scratch/` giảm 146,61 MiB**. [Kiểm kê lại](../_project_audit_20261217/scratch_net.json) không có lỗi, ghi nhận từ 50.774.679.044 xuống 50.620.949.947 byte. Lần pytest mới tạo 174.392.658 byte (166,31 MiB), được giữ cùng JUnit và nhật ký. Dù dung lượng giảm, số tệp trong `scratch/` tăng từ 1.037.940 lên 1.052.156 vì lượt thử mới tạo 21.793 tệp.

Chỉ số trên không bao gồm hồ sơ kiểm kê ngoài dự án. Để giảm chi phí lưu bằng chứng, đã nén NTFS tại chỗ [154 tệp của phiên kiểm kê](../_project_audit_20261217/compression.csv) và [504 tệp tạm của lượt pytest mới](../_project_audit_20261217/compression_test_output.csv). Đã kiểm lại SHA-256 cả 658 tệp. Kích thước lưu trữ của hai nhóm giảm lần lượt 152,60 và 86,58 MiB. Phần nén không làm thay đổi kích thước logic và không cộng vào số byte đã xóa.

- Nhóm A có [bảng sao lưu](../_project_audit_20261217/A_Backup.csv), [bản phục hồi](../_project_audit_20261217/restore_A), [nhật ký dọn](../_project_audit_20261217/A_Apply.csv), [khôi phục tạm để đo đảo chiều](../_project_audit_20261217/A_RestoreForPair.csv) và [nhật ký trả về trạng thái đã dọn](../_project_audit_20261217/A_FinishPair.csv). Giữ nguyên cả 20 tệp loại trừ.
- Phần `scratch/` có [danh sách và mã băm nguồn](../_project_audit_20261217/B_scratch_plan.csv), [danh sách thư mục](../_project_audit_20261217/B_scratch_dirs.csv) và [nhật ký xóa](../_project_audit_20261217/B_scratch_deleted.csv). Chỉ xóa cache sinh lại được, không sao lưu các bản tải pip. Đã kiểm tra lại 7.533 tệp nguồn và tệp khóa. Không xóa tệp mã, tài liệu dự án, mô hình, cấu hình, bộ dữ liệu, log, gói đã cài hoặc kết quả benchmark.

### Rà soát sâu nhóm B

- [225 cây pytest cũ](../_project_audit_20261217/B_test_trees.csv) vẫn được giữ. Trong 73 lượt thành công, 26 lượt có tham chiếu, 2 lượt chứa liên kết không được đi theo, 45 lượt còn lại chưa thấy tham chiếu trực tiếp trong phạm vi quét. Có [69 nhóm tệp mẫu trùng mã băm từ 64 KiB](../_project_audit_20261217/B_fixture_duplicates.csv). Một bản sao vẫn có thể cần thiết để tái lập từng lượt.
- Trong [10.270 log từ danh sách chính](../_project_audit_20261217/B_log_groups.csv), 2.860 tệp trống và [537 nhóm log khác rỗng trùng SHA-256](../_project_audit_20261217/B_log_duplicates.csv). Không gộp hoặc xóa log. Phần kiểm tra mã băm này không gồm 7.796 log trong các cây hạn chế quyền truy cập ở lượt quét đầu.
- [Cache của bộ điều phối](../_project_audit_20261217/B_caches.csv) có 731 bản ghi hoàn tất, 12 thất bại và 6 còn trạng thái chạy. Giữ cache từng pha, hồ sơ GPU và 1.271 [hồ sơ ONNX cũ](../_project_audit_20261217/B_older_probes.csv) nhận diện được. Kiểm kê riêng `scratch/` ngoài `runs/` bỏ qua [4 kho Git lồng](../_project_audit_20261217/scratch_nested_git.csv), [5 liên kết](../_project_audit_20261217/scratch_skipped.csv) và [45 cây bị chặn khi quét lại](../_project_audit_20261217/scratch_errors.csv). Các cây này đã có thống kê bổ sung ở lượt kiểm kê đầu và nằm ngoài phạm vi xóa.

### Đối chứng GPU nhóm A

Đã tạo đúng một [PDF mẫu cố định](../_project_audit_20261217/ab/input.json) từ GEG 16–17, SMC 58, EVF 57 và COM 85. Chạy 6 lần trên RTX 2050, profile `unified_gpu_full_ocr`, mỗi lần dùng `OCR_CACHE_DIR` và thư mục xuất mới. Thứ tự chạy là trước 1, trước 2, sau 1, sau 2, sau 3, trước 3. Lượt cuối khôi phục tạm đúng 256 tệp cache ban đầu. Sau đó đã dọn lại theo mã băm đã duyệt. Phép đo này thực hiện trước khi dọn cache công cụ trong `scratch/`.

| Chỉ số trên 5 trang | Trước | Sau |
| --- | ---: | ---: |
| CLI từng lượt (giây) | 213,85 · 189,00 · 188,31 | 224,31 · 189,75 · 190,90 |
| CLI trung bình | 197,05 giây | 201,65 giây |
| Trung vị CLI | 189,00 giây | 190,90 giây |
| Pha A trung bình | 121,96 giây | 120,41 giây |
| Pha B trung bình | 34,24 giây | 39,04 giây |
| Thời gian Docling trang đầu trung bình | 25,17 giây | 29,28 giây |

**Chưa xác nhận tốc độ không giảm.** [Thời gian CLI trung bình](../_project_audit_20261217/ab/times.csv) tăng 4,60 giây (+2,34%). Riêng thời gian Docling trang đầu tăng trung bình 4,11 giây. Thời gian này dao động 18,77–49,58 giây. Các trang Docling tiếp theo đều dưới 2,38 giây. Số lượt và thứ tự chạy chưa đủ để quy nguyên nhân cho việc dọn cache. Không ngoại suy tốc độ mẫu ghép cho cả 1.172 trang.

[Đối chiếu từng trang](../_project_audit_20261217/ab/parity.csv) và [tổng hợp](../_project_audit_20261217/ab/comparison.json) khớp qua cả 6 lượt, với 394 khối xuất, 627 khối bằng chứng, 686 số, 17 bảng và 769 ô mỗi lượt. Đã so chữ và dấu, confidence, phiếu OCR, thứ tự đọc, bố cục, liên kết bảng, cảnh báo, Markdown, Excel theo giá trị ô, ảnh và HTML. Bỏ qua thời gian, đường dẫn và ID thay đổi theo lượt. Xác thực riêng mã băm báo cáo từ khóa trong Excel. Mỗi lượt có 0 lỗi, 526 cảnh báo và trạng thái `NEEDS_REVIEW`. Mẫu không có công thức và không khớp từ điển mặc định. [Phép đếm CPU bổ sung](../_project_audit_20261217/check_keywords/compared.csv) khớp 247 lần xuất hiện của 9 cụm tiếng Việt trên cả 6 bản. Không sửa từ điển mặc định.

### Kiểm tra sau khi dọn

[Build độc lập](../_project_audit_20261217/packaging/result.json) bằng `setup.py sdist` và `setup.py bdist_wheel` đạt. Đã so byte 438 tệp trong wheel và 442 tệp trong sdist, kiểm 11 tài nguyên và 5 điểm vào. [Đối chiếu sau dọn](../_project_audit_20261217/post_verify.json) xác nhận định danh nguồn và ba pha khớp mốc, 17 tệp bằng chứng và kiểm thử giữ nguyên. Danh sách gói và phiên bản của ba môi trường vận hành không thay đổi.

| Kiểm chứng | Kết quả |
| --- | --- |
| [Hồi quy Windows](scratch/runs/20261217-221448-2848aa85/run.json) và [nhật ký](scratch/runs/20261217-221448-2848aa85/logs/pytest.log) | 3.202 đạt, 0 lỗi, 1 ca symlink chỉ chạy trên Linux bị bỏ qua, 19 cảnh báo, 567,21 giây. Bao gồm unit, scientific, legacy compatibility và tích hợp Docling đồng bộ. |
| [Smoke GPU sau khi dọn scratch](../_project_audit_20261217/final_smoke/batch_audit.json) | 1 trang tổng hợp tiếng Việt có bảng, `SUCCEEDED`, GPU PASS, đủ trang, 0 lỗi, 5 cảnh báo, `NEEDS_REVIEW`. |
| Git và kiến trúc | So với ảnh chụp đầu phiên, thay đổi duy nhất trong danh mục tệp Git là `CLEANUP_REPORT.md`. Không thay đổi `src/`, `config/`, dependency, CLI hoặc worker. |
| Bản đồ kiến thức | 0 lỗi, 0 cảnh báo, còn 1 mục đã cũ từ trước phiên do mốc xác minh `dcd70cd` khác HEAD. |

Chưa chạy lại toàn bộ 10 PDF sau dọn. Mức khớp đầu ra chỉ được xác nhận trên mẫu nêu trên. Độ chính xác theo nhãn độc lập vẫn là `NOT_EVALUATED`.

---

# Hồ sơ đề xuất trước khi dọn ngày 17/12/2026

Phần này ghi lại hiện trạng trước khi người dùng duyệt A và B. Các kế hoạch và số đếm bên dưới phản ánh thời điểm kiểm kê ban đầu. Kết quả thực hiện nằm ở đầu báo cáo. Phần lịch sử từ 06/11 ghi một đợt dọn khác.

## Đề xuất duyệt theo nhóm

| Nhóm | Danh mục | Số tệp | Byte | Lý do |
| --- | --- | ---: | ---: | --- |
| A1 | `__pycache__/*.pyc` trong `src` (229), `tests` (22), `scripts` (1) | 252 | 2.430.983 | Bytecode Python 3.11 sinh lại được. Có tệp nguồn tương ứng do Git quản lý và sạch. 248 tệp khớp thời gian và kích thước nguồn, 4 tệp có dấu thời gian hoặc kích thước cũ. |
| A2 | `.pytest_cache/.gitignore`, `CACHEDIR.TAG`, `README.md`, `v/cache/nodeids` dưới cùng thư mục cache | 4 | 41.250 | Metadata tự sinh của pytest, gồm danh sách 357 ID kiểm thử. Xóa sẽ mất danh sách ID đã lưu. Trình chạy chuẩn tắt cache này. |
| **Tổng** | **Chỉ các đường dẫn đã liệt kê** | **256** | **2.472.233** | **2,36 MiB theo kích thước tệp. Dung lượng thực thu hồi chưa đo.** |

Danh sách duyệt [từng tệp, SHA-256 và nguồn](../_project_audit_20261217/candidates.csv) và [33 thư mục có thể rỗng sau khi dọn](../_project_audit_20261217/conditional_dirs.csv) nằm ở thư mục kiểm kê cục bộ ngoài kho. SHA-256 của `candidates.csv` là `c82b24c264ffcd21c5ab8a390f6ea4e44325a8769dab80e47780b784c3b84633`. Chỉ xem xét 30 thư mục A1 và 3 thư mục A2 nếu thực sự rỗng sau khi xóa các tệp được duyệt. Không xóa đệ quy.

Tất cả 256 tệp đều được Git bỏ qua, có một liên kết cứng mỗi tệp và nằm trong gốc dự án. Trước khi thực hiện phải đối chiếu lại Git, đường dẫn thực, liên kết, nội dung và trạng thái tiến trình. Bỏ qua mọi mục thay đổi sau kiểm kê. Không mở rộng phạm vi theo tên thư mục hoặc phần mở rộng.

## Mốc đối chứng trước khi dọn

- Nhánh `codex/publish-v8-20261120`, HEAD `ac679628b8c2dd34e6a2d41a5399d447c5c5191d`. [Ảnh chụp Git](../_project_audit_20261217/git_start.csv) có 1.076 tệp trong chỉ mục và 2.642 tệp chưa theo dõi. Năm tệp đã sửa là `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `docs/development/HANDOFF.md` và `docs/development/PROJECT_MAP.md`. Ba tệp trong `scripts/` đã bị xóa từ trước gồm `prepare_v62_models.py`, `report_v42_batch.py` và `run_accuracy_manifest.py`. Giữ nguyên toàn bộ thay đổi có sẵn.
- Đã tính lại định danh trên 332 tệp. Extraction `0ada8700d6ff5f1a`, text `ce8319b1798248de`, structure `497a66e4119de230`, export `9308df3419546c40` và SHA-256 của `config/profiles.yaml` khớp [FINAL.json](docs/performance/p1r2_20261217/FINAL.json). Đã kiểm tra [13 tệp bằng chứng và 4 tệp kiểm thử](../_project_audit_20261217/baseline_hashes.csv) theo mã băm đã lưu.
- Đã đọc lại [PAGE_PARITY.csv](docs/performance/p1r2_20261217/PAGE_PARITY.csv). Mỗi cặp A02/B01 và A03/B02 có 1.172 khóa trang riêng, toàn bộ `ok=True`, cột `diff` trống, 50.821 số, 1.351 bảng, 49.173 ô. [Mốc P1 vòng 2](benchmark/evidence/p1r2_20261217.md) đo trung bình 17.179,32 giây, 14,66 giây/trang. Đây là kết quả đã lưu trước phiên. Nhãn AI, `quality = NOT_EVALUATED`.
- Chưa chạy lại pytest, build hay OCR trong phiên rà soát. Chưa kết luận về tốc độ hoặc mức khớp sau dọn. `scripts/check_knowledge_map.py --check` báo 0 lỗi, 0 cảnh báo và 1 mục cũ do `verified_head=dcd70cd` khác HEAD. Giữ nguyên registry.

## Phạm vi kiểm kê và phần cần giữ

Kiểm kê tại `C:\kk_2\OCR_pdf` ngoài `.git`, gồm metadata của môi trường ảo. Ghi nhận **1.279.773 tệp, 400.734 thư mục, 104.385.716.188 byte** theo kích thước logic, khoảng 97,22 GiB. Không đi theo 7 điểm liên kết. Đã kiểm bổ sung cả 298 cây bị từ chối truy cập ban đầu, còn 0 lỗi liệt kê. [Thống kê gốc](../_project_audit_20261217/directories.csv) cần cộng [phần bổ sung](../_project_audit_20261217/restricted.csv). Số liệu là ảnh chụp trong quá trình quét, chưa loại trừ dung lượng dùng chung qua liên kết cứng.

| Phân loại | Phát hiện và quyết định |
| --- | --- |
| Giữ kiến trúc | Giữ domain, application, infrastructure, CLI, GPU workers và đường tương thích `src/ocr`. [Bản đồ](config/module_map.json) có 98 mục di chuyển. `setup.py` đóng gói cả alias, tài nguyên và worker. Thay đổi Python trong `src/` ảnh hưởng định danh. |
| Giữ dữ liệu và bằng chứng | Không xóa `benchmark/`, `GT_RESULTS/`, `inputs/`, `models/`, `config/`, `output/`, hồ sơ nghiên cứu, tài liệu, giấy phép, cấu hình GPU, log và các môi trường ảo. Giữ mọi mục `REVIEW_REQUIRED` của [đợt trước](PROJECT_CLEANUP_REPORT.md). |
| Cache và đóng gói | `.cache/` có kết quả từng pha, dữ liệu Docling, trạng thái GPU và bộ đệm cài đặt. Không thấy `build/` hoặc `dist/` ở gốc. Sáu tệp `src/ocr_pdf.egg-info/` có thể phục vụ cài đặt editable. Giữ 126 wheel trong `scratch/` quan sát ở lượt quét chính. |
| Log và thư mục rỗng | 18.066 tệp có tên dạng log theo bộ lọc, 15.108 thư mục rỗng. 14.019 thư mục rỗng nằm trong các cây quét bổ sung ở `scratch`. Có thư mục làm mốc cho fixture, kết quả benchmark và đường xuất. Không xóa hàng loạt các mục này. |
| Cần xác minh dữ liệu tạm | [225 cây pytest bị chặn ở lượt đầu trong scratch/runs](../_project_audit_20261217/test_trees.csv) chiếm 4.835.347.191 byte. 73 lượt ghi thành công, 145 lượt có mã thoát khác 0, 5 lượt còn ghi RUNNING và 2 lượt thiếu căn cứ. Trạng thái ghi lại chưa xác nhận tiến trình còn chạy. Giữ toàn bộ dữ liệu kiểm thử, log và JUnit. |
| Cần xác minh bytecode | [20 mục loại khỏi đề xuất](../_project_audit_20261217/excluded_bytecode.csv) gồm 8 tệp VietOCR và 11 tệp kiểm thử thiếu nguồn tương ứng, cùng 1 tệp liên quan script chưa được Git theo dõi. |
| Tên giống bản sao hoặc tệp tạm | [Danh mục theo tên](../_project_audit_20261217/special.csv) có `research_notes/~WRL0003.tmp`, hai tệp `.tmp` thuộc mẫu công thức đóng băng và các bản `.orig` trong TinyTeX. Có khả năng phục hồi tài liệu hoặc phụ thuộc bộ công cụ. Giữ để xác minh. |

Trong lượt quét chính đã so kích thước rồi băm các tệp cùng kích thước thuộc 24.955 tài liệu khác rỗng có đuôi Markdown, RST, DOCX, ODT hoặc AsciiDoc, trừ môi trường ảo và `.cache`. Có [5.392 nhóm trùng byte](../_project_audit_20261217/duplicate_docs.csv). Không có cặp nào mà cả hai cùng nằm ngoài `scratch`, `output`, `GT_RESULTS`, `models` và `research`. Ví dụ `docs/performance/text_fidelity_20261214/HDC_REVIEW/QUALITY_SUMMARY.md` trùng hai bản trong hồ sơ chạy. Giữ để truy vết. Chưa so ngữ nghĩa, PDF hoặc nội dung 298 cây quét bổ sung.

## Mã nguồn, thử nghiệm và phụ thuộc

Đã phân tích AST của 865 tệp Python, không có lỗi cú pháp. Phạm vi gồm 331 tệp `src`, 121 script, 283 test, 96 tệp benchmark, 18 tệp nghiên cứu, 13 tệp trong `reports` và `tmp`, 3 tệp gốc. Không thực thi mã từ tệp khi lập danh mục. Không xem bản sao trong môi trường ảo, fixture, mô hình hay đầu ra lịch sử là mã ứng dụng.

- [44 tệp chưa thấy tên module trong tệp Python khác](../_project_audit_20261217/module_review.csv), gồm 36 tệp có nhánh chạy trực tiếp. `src/ocr/runtime/v63_document_worker.py` chuyển tiếp sang `ocr_pipeline.document_owner` cả khi import và chạy bằng `-m`. `scripts/smoke_test.py` là lệnh tương thích. Các script lab Pha A chưa commit được bảo vệ.
- Đã thống kê 4.280 hàm cấp module, 511 phương thức và 214 lớp cấp module. [24 ký hiệu cần xem xét](../_project_audit_20261217/symbol_review.csv) gồm 2 lớp, 8 hàm, 14 phương thức. Bộ lọc tìm tên chỉ xuất hiện một lần trong mã đã quét, loại tên kiểm thử, điểm vào thông dụng và phương thức đặc biệt. Có thể bỏ sót tên trùng nhau hoặc lời gọi động.
- Ví dụ còn sử dụng gồm `SynchronousBridgeBackend.iter_pages` được Docling gọi tại `docling/backend/pdf_backend.py:187` và các hàm kiểm tra, tuần tự hóa của Pydantic. Các mục cần xác minh thêm gồm `DocumentProcessingResult`, `LogicalSubPage`, `available_profiles`, `diacritic_suspicion_occurrences` và `HeuristicLayoutClassifier._parse_detections`. Nhánh ONNX hiện gọi `self.adapter.decode` trong `src/ocr_layout/dla_engine.py`. Giữ nguyên API và hành vi dự phòng.
- [29 tên khai báo trực tiếp](../_project_audit_20261217/direct_dependencies.csv) trong pyproject, requirements và tệp đầu vào khóa. Năm tên chưa thấy import trực tiếp gồm `requests`, `tqdm`, `wheel`, `import-linter` và `ocr-pdf`. Hai gói đầu còn có trong chuỗi phụ thuộc GPU qua `gdown`. Ba tên còn lại phục vụ build, lệnh `lint-imports` và các nhóm cài đặt của chính dự án. `scikit-image` dùng tên import `skimage` trong bộ chấm công thức. Chưa xác nhận gói nào có thể gỡ.
- Chạy `uv --offline --no-cache pip check --python <python.exe>` đạt trên supervisor (78 gói), text (84) và Docling (83). [Đối chiếu metadata với khóa Windows](../_project_audit_20261217/windows_locks.csv) khớp 84/84 và 83/83 ở hai worker. Supervisor có `pydantic` 2.14.0 so với 2.13.5, `pydantic-core` 2.50.0 so với 2.46.5 và `typing-inspection` 0.4.5 so với 0.4.4. Giữ nguyên để tránh thay đổi mốc. Cả hai gói OpenCV thường và headless cùng có trong khóa text. [Metadata các môi trường](../_project_audit_20261217/installed.csv) chưa xác nhận khả năng thực thi CUDA.

## Quy trình sau phê duyệt

1. Đối chiếu lại danh mục đã duyệt, Git, dung lượng trống, định danh và tiến trình. Lấy mốc OCR trước khi xóa với đầu vào cố định, thư mục mới và cấu hình GPU hiện hành. Giữ các tệp đã duyệt trong bản sao phục hồi ngoài dự án.
2. Chỉ dọn các mục đã duyệt còn khớp. Ghi lại từng đường dẫn, lý do, số byte, mục bỏ qua và kết quả kiểm tra lại Git. Giữ tệp mới phát sinh ngoài danh mục.
3. Chạy các bộ unit, scientific, legacy compatibility và tích hợp Docling bằng `scripts/run_pytest_scratch.py`. Build sdist và wheel ngoài cây làm việc. Kiểm tra hợp đồng import, tài nguyên đóng gói và mã băm.
4. Chạy lại cùng mẫu OCR với output mới và `scripts/audit_batch_outputs.py --validate`. So văn bản, dấu, confidence, số liệu, bố cục, thứ tự đọc, ô bảng, liên kết, cảnh báo, Markdown và từ khóa. Đo lặp thời gian cùng điều kiện, báo riêng sai khác và phạm vi kiểm chứng. Không suy kết quả trên cả 1.172 trang từ smoke test.

---

# Báo cáo dọn dẹp project

Ngày 06/11/2026, Asia/Bangkok. HEAD ban đầu/cuối phiên: `4852f53837d235ea8ffcb100d322882c07e294ea`; không commit/push.

## Kết quả

- Đã xóa **789 file sinh tự động**, tổng **6,291,651 byte** (xấp xỉ 6,00 MiB), cùng 89 thư mục đã rỗng. Đây là kích thước file đã bỏ, không phải dung lượng đĩa thu hồi ròng; phiên còn tạo log, manifest và gói kiểm chứng.
- Gồm 301 bản sao trong `build/lib`, 483 bytecode trong `__pycache__`, 5 metadata pytest. Không xóa source, test source, cấu hình hoặc tài liệu nghiên cứu.
- Đã so hash của cả **815 file Git quản lý**: không có thay đổi byte trước khi viết tài liệu kết phiên. Cuối phiên chỉ `docs/development/HANDOFF.md` được cập nhật có chủ đích; `CLEANUP_REPORT.md` được tạo mới.
- Thay đổi có sẵn của người dùng tại `tests/unit/recognition/test_fallback_numeric_guard.py` được giữ nguyên, SHA-256 `20cd4a488f6a19620a7b03f237d94dacd6d51dec0a3296963077035c4438e020`. [Patch lưu riêng](scratch/dev_sessions/20261106-project-cleanup/user-changes.patch).
- Kiểm thử cuối: **2245 passed, 1 skipped, 7 warnings in 495.89s (0:08:15)**. Cả 16 hợp đồng import đạt; sdist/wheel build thành công, 407 file trong wheel khớp byte với nguồn và tài nguyên hiện tại.

## Phạm vi và cách xác minh

1. Đọc AGENTS/HANDOFF/PROJECT_MAP, kiểm Git và lưu [snapshot đầu](scratch/dev_sessions/20261106-project-cleanup/start.json). HANDOFF lúc đầu ghi `ad39fcd`, còn HEAD thực tế là `4852f53`; không dùng kết luận cũ làm kết quả phiên này.
2. Quét metadata **208.199 file truy cập được** ngoài `.git` và bốn môi trường Python; không đọc toàn bộ payload PDF, dataset, model hay log vào hội thoại. Kiểm tiếp bằng quyền phù hợp **393 thư mục scratch** bị chặn ban đầu, thêm **1,163,640 file**, không còn lỗi kiểm kê trong lượt bổ sung. Năm file `.pytest_cache` được đọc riêng trước khi xóa. Các môi trường Python và Git được giữ nguyên, không quét/dọn nội bộ. Inventory được nén gzip không mất byte: [lượt đầu](scratch/dev_sessions/20261106-project-cleanup/all-files.json.gz), [lượt bổ sung](scratch/dev_sessions/20261106-project-cleanup/restricted-inventory.json.gz).
3. Kiểm tham chiếu đường dẫn chuẩn hóa trong **1.031 file text**: toàn bộ text được Git quản lý và text local trong docs/research/audit/tmp có kích thước tối đa 5 MB. Đọc `setup.py`, `MANIFEST.in`, `pyproject.toml`, CI, Docker và các caller liên quan; kiểm cả cơ chế import, package discovery và pytest discovery. Không kết luận file vô dụng chỉ vì không tìm thấy chuỗi tên.
4. Mỗi file xóa có path, kích thước, SHA-256, lý do, tham chiếu và nguồn tái tạo trong [plan.json](scratch/dev_sessions/20261106-project-cleanup/plan.json), và journal thực thi [deletions.jsonl](scratch/dev_sessions/20261106-project-cleanup/deletions.jsonl). Không có tham chiếu đường dẫn trực tiếp từ code/CI/docs hiện hành tới các file này. Các nhắc `__pycache__`/`.pytest_cache` chỉ là quy tắc bỏ qua, kiểm thử runner hoặc inventory lịch sử, đã kiểm thủ công.
5. Trước xóa kiểm lại HEAD, hash cả 815 file, hash từng ứng viên, nguồn gốc và cây đường dẫn tuyệt đối trong workspace; từ chối symlink/reparse point, file Git quản lý hoặc Python job khác đang hoạt động. Chỉ unlink từng file trong allowlist; thư mục chỉ xóa bằng `rmdir` khi rỗng, không xóa đệ quy hàng loạt.

Giới hạn: kiểm tham chiếu không bao phủ ngữ nghĩa nội dung nhị phân Word/PowerPoint/PDF, toàn bộ output/checkpoint và các hệ thống ngoài checkout. Những vùng đó được giữ nguyên. Không có test hoặc tài liệu cũ nào được chứng minh an toàn để bỏ; không suy việc thiếu tham chiếu thành hết giá trị nghiên cứu.

## File đã xóa và lý do

### Bản sao build: 301 file

Đều là output `setuptools.build_py` có nguồn tương ứng đang được Git quản lý, theo `setup.py`/`BuildRuntimeResources`: 173 file giống nguồn hiện tại, 128 bản sao cũ khác byte. Nguồn thật không bị sửa. Bản nén nguyên byte của cả 301 file được giữ để đối chiếu lịch sử: [removed-build-snapshot.zip](scratch/dev_sessions/20261106-project-cleanup/removed-build-snapshot.zip), SHA-256 `6bca26206dd69bfc5d923c5804671762fb054bfb1be540403b6651f3a4d95797`. Wheel mới được dựng từ sdist trên bản sao checkout trong scratch, không tái dùng thư mục build cũ.

<details>
<summary>Danh sách đủ 301 file build đã xóa</summary>

- `build/lib/benchmark/accuracy_first.py`
- `build/lib/benchmark/evaluate.py`
- `build/lib/benchmark/__init__.py`
- `build/lib/benchmark/perf/run_perf.py`
- `build/lib/benchmark/perf/__init__.py`
- `build/lib/benchmark/scientific_evaluation/ablation_runner.py`
- `build/lib/benchmark/scientific_evaluation/cluster_statistics.py`
- `build/lib/benchmark/scientific_evaluation/coco_layout.py`
- `build/lib/benchmark/scientific_evaluation/dla_metric.py`
- `build/lib/benchmark/scientific_evaluation/environment_profiler.py`
- `build/lib/benchmark/scientific_evaluation/evaluation_protocol.py`
- `build/lib/benchmark/scientific_evaluation/latex_generator.py`
- `build/lib/benchmark/scientific_evaluation/markdown_evaluator.py`
- `build/lib/benchmark/scientific_evaluation/matrix_runner.py`
- `build/lib/benchmark/scientific_evaluation/matrix_statistics.py`
- `build/lib/benchmark/scientific_evaluation/numeric_metric.py`
- `build/lib/benchmark/scientific_evaluation/ocr_metric.py`
- `build/lib/benchmark/scientific_evaluation/reading_order_metric.py`
- `build/lib/benchmark/scientific_evaluation/reading_order_v6_2.py`
- `build/lib/benchmark/scientific_evaluation/scan_table_experiment.py`
- `build/lib/benchmark/scientific_evaluation/spatial_matching.py`
- `build/lib/benchmark/scientific_evaluation/teds_metric.py`
- `build/lib/benchmark/scientific_evaluation/__init__.py`
- `build/lib/ocr_artifacts/atomic_io.py`
- `build/lib/ocr_artifacts/completion.py`
- `build/lib/ocr_artifacts/digest.py`
- `build/lib/ocr_artifacts/hashing.py`
- `build/lib/ocr_artifacts/__init__.py`
- `build/lib/ocr_contracts/accuracy.py`
- `build/lib/ocr_contracts/confidence.py`
- `build/lib/ocr_contracts/diagram.py`
- `build/lib/ocr_contracts/document.py`
- `build/lib/ocr_contracts/evidence_block.py`
- `build/lib/ocr_contracts/formula.py`
- `build/lib/ocr_contracts/geometry.py`
- `build/lib/ocr_contracts/keyword.py`
- `build/lib/ocr_contracts/page.py`
- `build/lib/ocr_contracts/page_type.py`
- `build/lib/ocr_contracts/processing.py`
- `build/lib/ocr_contracts/protocol.py`
- `build/lib/ocr_contracts/quality.py`
- `build/lib/ocr_contracts/region.py`
- `build/lib/ocr_contracts/schema.py`
- `build/lib/ocr_contracts/subpage.py`
- `build/lib/ocr_contracts/table.py`
- `build/lib/ocr_contracts/text_block.py`
- `build/lib/ocr_contracts/__init__.py`
- `build/lib/ocr_document/contract_schema.py`
- `build/lib/ocr_document/document_contracts.py`
- `build/lib/ocr_document/document_furniture.py`
- `build/lib/ocr_document/export.py`
- `build/lib/ocr_document/figures.py`
- `build/lib/ocr_document/financial_checks.py`
- `build/lib/ocr_document/ids.py`
- `build/lib/ocr_document/json_exporter.py`
- `build/lib/ocr_document/legacy_furniture.py`
- `build/lib/ocr_document/manifest_exporter.py`
- `build/lib/ocr_document/markdown_exporter.py`
- `build/lib/ocr_document/output_contract.py`
- `build/lib/ocr_document/page_assembly.py`
- `build/lib/ocr_document/page_association.py`
- `build/lib/ocr_document/reading_order.py`
- `build/lib/ocr_document/reading_order_graph.py`
- `build/lib/ocr_document/region_tree.py`
- `build/lib/ocr_document/resolve_document_furniture.py`
- `build/lib/ocr_document/resolve_document_layout.py`
- `build/lib/ocr_document/result_reader.py`
- `build/lib/ocr_document/section_tree.py`
- `build/lib/ocr_document/source_identity.py`
- `build/lib/ocr_document/validation.py`
- `build/lib/ocr_document/xy_cut.py`
- `build/lib/ocr_document/__init__.py`
- `build/lib/ocr_keywords/contract.py`
- `build/lib/ocr_keywords/counter.py`
- `build/lib/ocr_keywords/validation.py`
- `build/lib/ocr_keywords/__init__.py`
- `build/lib/ocr_layout/dla_engine.py`
- `build/lib/ocr_layout/model_adapters.py`
- `build/lib/ocr_layout/page_content_analyzer.py`
- `build/lib/ocr_layout/steps.py`
- `build/lib/ocr_layout/torch_layout.py`
- `build/lib/ocr_layout/__init__.py`
- `build/lib/ocr_pdf_io/coordinate_transform.py`
- `build/lib/ocr_pdf_io/native_text_extractor.py`
- `build/lib/ocr_pdf_io/pdf_inspector.py`
- `build/lib/ocr_pdf_io/pdf_renderer.py`
- `build/lib/ocr_pdf_io/region_cropper.py`
- `build/lib/ocr_pdf_io/scan_image.py`
- `build/lib/ocr_pdf_io/__init__.py`
- `build/lib/ocr_pipeline/analysis_run.py`
- `build/lib/ocr_pipeline/artifact_validation.py`
- `build/lib/ocr_pipeline/backend.py`
- `build/lib/ocr_pipeline/batch.py`
- `build/lib/ocr_pipeline/batch_store.py`
- `build/lib/ocr_pipeline/cli.py`
- `build/lib/ocr_pipeline/completion.py`
- `build/lib/ocr_pipeline/document.py`
- `build/lib/ocr_pipeline/document_owner.py`
- `build/lib/ocr_pipeline/keyword_finalization.py`
- `build/lib/ocr_pipeline/keyword_validation.py`
- `build/lib/ocr_pipeline/publication.py`
- `build/lib/ocr_pipeline/recount.py`
- `build/lib/ocr_pipeline/scheduler.py`
- `build/lib/ocr_pipeline/__init__.py`
- `build/lib/ocr_recognition/blocks.py`
- `build/lib/ocr_recognition/candidate_scorer.py`
- `build/lib/ocr_recognition/fallback_engine.py`
- `build/lib/ocr_recognition/hallucination.py`
- `build/lib/ocr_recognition/inference.py`
- `build/lib/ocr_recognition/native_quality.py`
- `build/lib/ocr_recognition/ocr_layer_agreement.py`
- `build/lib/ocr_recognition/ocr_quality.py`
- `build/lib/ocr_recognition/orientation.py`
- `build/lib/ocr_recognition/primary_engine.py`
- `build/lib/ocr_recognition/rapidocr_engine.py`
- `build/lib/ocr_recognition/route_page.py`
- `build/lib/ocr_recognition/routing_policy.py`
- `build/lib/ocr_recognition/text_detector.py`
- `build/lib/ocr_recognition/vietnamese_quality.py`
- `build/lib/ocr_recognition/vietnamese_seq2seq_engine.py`
- `build/lib/ocr_recognition/__init__.py`
- `build/lib/ocr_reporting/document_workbook.py`
- `build/lib/ocr_reporting/validation.py`
- `build/lib/ocr_reporting/workbooks.py`
- `build/lib/ocr_reporting/__init__.py`
- `build/lib/ocr_runtime/backend_probe.py`
- `build/lib/ocr_runtime/config.py`
- `build/lib/ocr_runtime/dependency_lock.py`
- `build/lib/ocr_runtime/device.py`
- `build/lib/ocr_runtime/diagnose.py`
- `build/lib/ocr_runtime/fingerprint.py`
- `build/lib/ocr_runtime/gpu_lease.py`
- `build/lib/ocr_runtime/models.py`
- `build/lib/ocr_runtime/model_registry.py`
- `build/lib/ocr_runtime/paths.py`
- `build/lib/ocr_runtime/preflight.py`
- `build/lib/ocr_runtime/process_tree.py`
- `build/lib/ocr_runtime/structured_logging.py`
- `build/lib/ocr_runtime/torch_placement.py`
- `build/lib/ocr_runtime/__init__.py`
- `build/lib/ocr_runtime/resources/docling_structure_worker.py`
- `build/lib/ocr_runtime/resources/keywords.txt`
- `build/lib/ocr_runtime/resources/profiles-v63.yaml`
- `build/lib/ocr_runtime/resources/profiles.yaml`
- `build/lib/ocr_runtime/resources/fonts/NotoSans-Regular.ttf`
- `build/lib/ocr_runtime/resources/fonts/OFL.txt`
- `build/lib/ocr_runtime/resources/hardware/colab_gpu.yaml`
- `build/lib/ocr_runtime/resources/hardware/cpu_local.yaml`
- `build/lib/ocr_structure/diagram_builder.py`
- `build/lib/ocr_structure/docling_client.py`
- `build/lib/ocr_structure/document_layout_engine.py`
- `build/lib/ocr_structure/enrichment.py`
- `build/lib/ocr_structure/hidden_text_layer.py`
- `build/lib/ocr_structure/ocr_bridge.py`
- `build/lib/ocr_structure/__init__.py`
- `build/lib/ocr_text/numeric_guard.py`
- `build/lib/ocr_text/text_cleaner.py`
- `build/lib/ocr_text/unicode_normalizer.py`
- `build/lib/ocr_text/__init__.py`
- `build/lib/ocr_workers/docling_server.py`
- `build/lib/ocr_workers/page_engines.py`
- `build/lib/ocr_workers/phases.py`
- `build/lib/ocr_workers/phase_export.py`
- `build/lib/ocr_workers/phase_structure.py`
- `build/lib/ocr_workers/phase_text.py`
- `build/lib/ocr_workers/stage_io.py`
- `build/lib/ocr_workers/text_page.py`
- `build/lib/ocr_workers/__init__.py`
- `build/lib/src/ocr/__init__.py`
- `build/lib/src/ocr/application/analysis_run.py`
- `build/lib/src/ocr/application/convert_document.py`
- `build/lib/src/ocr/application/count_keywords.py`
- `build/lib/src/ocr/application/document_export.py`
- `build/lib/src/ocr/application/export_document.py`
- `build/lib/src/ocr/application/keyword_finalization.py`
- `build/lib/src/ocr/application/process_batch.py`
- `build/lib/src/ocr/application/process_document.py`
- `build/lib/src/ocr/application/process_page.py`
- `build/lib/src/ocr/application/publish_keyword_matrix.py`
- `build/lib/src/ocr/application/recount_document.py`
- `build/lib/src/ocr/application/reocr_region.py`
- `build/lib/src/ocr/application/resolve_document_furniture.py`
- `build/lib/src/ocr/application/resolve_document_layout.py`
- `build/lib/src/ocr/application/route_page.py`
- `build/lib/src/ocr/application/__init__.py`
- `build/lib/src/ocr/cli/batch_runner.py`
- `build/lib/src/ocr/cli/collect.py`
- `build/lib/src/ocr/cli/gpu_runner.py`
- `build/lib/src/ocr/cli/run_ocr.py`
- `build/lib/src/ocr/cli/unified.py`
- `build/lib/src/ocr/cli/__init__.py`
- `build/lib/src/ocr/collect/catalog.py`
- `build/lib/src/ocr/collect/__init__.py`
- `build/lib/src/ocr/domain/__init__.py`
- `build/lib/src/ocr/domain/models/accuracy.py`
- `build/lib/src/ocr/domain/models/confidence.py`
- `build/lib/src/ocr/domain/models/diagram.py`
- `build/lib/src/ocr/domain/models/document.py`
- `build/lib/src/ocr/domain/models/evidence_block.py`
- `build/lib/src/ocr/domain/models/formula.py`
- `build/lib/src/ocr/domain/models/keyword.py`
- `build/lib/src/ocr/domain/models/page.py`
- `build/lib/src/ocr/domain/models/processing.py`
- `build/lib/src/ocr/domain/models/quality.py`
- `build/lib/src/ocr/domain/models/region.py`
- `build/lib/src/ocr/domain/models/schema.py`
- `build/lib/src/ocr/domain/models/subpage.py`
- `build/lib/src/ocr/domain/models/table.py`
- `build/lib/src/ocr/domain/models/text_block.py`
- `build/lib/src/ocr/domain/models/__init__.py`
- `build/lib/src/ocr/domain/routing/page_type.py`
- `build/lib/src/ocr/domain/routing/routing_policy.py`
- `build/lib/src/ocr/domain/routing/__init__.py`
- `build/lib/src/ocr/infrastructure/__init__.py`
- `build/lib/src/ocr/infrastructure/cache/artifact_cache.py`
- `build/lib/src/ocr/infrastructure/cache/__init__.py`
- `build/lib/src/ocr/infrastructure/export/artifact_validator.py`
- `build/lib/src/ocr/infrastructure/export/completion.py`
- `build/lib/src/ocr/infrastructure/export/contract_schema.py`
- `build/lib/src/ocr/infrastructure/export/document_contracts.py`
- `build/lib/src/ocr/infrastructure/export/document_validation.py`
- `build/lib/src/ocr/infrastructure/export/json_exporter.py`
- `build/lib/src/ocr/infrastructure/export/keyword_exporter.py`
- `build/lib/src/ocr/infrastructure/export/keyword_v63.py`
- `build/lib/src/ocr/infrastructure/export/keyword_validator.py`
- `build/lib/src/ocr/infrastructure/export/manifest_exporter.py`
- `build/lib/src/ocr/infrastructure/export/markdown_exporter.py`
- `build/lib/src/ocr/infrastructure/export/output_contract.py`
- `build/lib/src/ocr/infrastructure/export/result_reader.py`
- `build/lib/src/ocr/infrastructure/export/__init__.py`
- `build/lib/src/ocr/infrastructure/layout/diagram_builder.py`
- `build/lib/src/ocr/infrastructure/layout/dla_engine.py`
- `build/lib/src/ocr/infrastructure/layout/docling_structure.py`
- `build/lib/src/ocr/infrastructure/layout/document_layout_engine.py`
- `build/lib/src/ocr/infrastructure/layout/model_adapters.py`
- `build/lib/src/ocr/infrastructure/layout/page_content_analyzer.py`
- `build/lib/src/ocr/infrastructure/layout/region_tree.py`
- `build/lib/src/ocr/infrastructure/layout/torch_layout.py`
- `build/lib/src/ocr/infrastructure/layout/__init__.py`
- `build/lib/src/ocr/infrastructure/ocr/candidate_scorer.py`
- `build/lib/src/ocr/infrastructure/ocr/fallback_engine.py`
- `build/lib/src/ocr/infrastructure/ocr/primary_engine.py`
- `build/lib/src/ocr/infrastructure/ocr/rapidocr_engine.py`
- `build/lib/src/ocr/infrastructure/ocr/text_detector.py`
- `build/lib/src/ocr/infrastructure/ocr/vietnamese_seq2seq_engine.py`
- `build/lib/src/ocr/infrastructure/ocr/__init__.py`
- `build/lib/src/ocr/infrastructure/pdf/coordinate_transform.py`
- `build/lib/src/ocr/infrastructure/pdf/native_text_extractor.py`
- `build/lib/src/ocr/infrastructure/pdf/ocr_bridge.py`
- `build/lib/src/ocr/infrastructure/pdf/pdf_inspector.py`
- `build/lib/src/ocr/infrastructure/pdf/pdf_renderer.py`
- `build/lib/src/ocr/infrastructure/pdf/region_cropper.py`
- `build/lib/src/ocr/infrastructure/pdf/scan_image.py`
- `build/lib/src/ocr/infrastructure/pdf/__init__.py`
- `build/lib/src/ocr/infrastructure/postprocessing/document_furniture.py`
- `build/lib/src/ocr/infrastructure/postprocessing/keyword_contract.py`
- `build/lib/src/ocr/infrastructure/postprocessing/keyword_counter.py`
- `build/lib/src/ocr/infrastructure/postprocessing/legacy_furniture.py`
- `build/lib/src/ocr/infrastructure/postprocessing/numeric_guard.py`
- `build/lib/src/ocr/infrastructure/postprocessing/page_association.py`
- `build/lib/src/ocr/infrastructure/postprocessing/reading_order.py`
- `build/lib/src/ocr/infrastructure/postprocessing/reading_order_graph.py`
- `build/lib/src/ocr/infrastructure/postprocessing/text_cleaner.py`
- `build/lib/src/ocr/infrastructure/postprocessing/unicode_normalizer.py`
- `build/lib/src/ocr/infrastructure/postprocessing/xy_cut.py`
- `build/lib/src/ocr/infrastructure/postprocessing/__init__.py`
- `build/lib/src/ocr/infrastructure/quality/native_quality.py`
- `build/lib/src/ocr/infrastructure/quality/ocr_layer_agreement.py`
- `build/lib/src/ocr/infrastructure/quality/ocr_quality.py`
- `build/lib/src/ocr/infrastructure/quality/vietnamese_quality.py`
- `build/lib/src/ocr/infrastructure/quality/__init__.py`
- `build/lib/src/ocr/infrastructure/state/batch_store.py`
- `build/lib/src/ocr/infrastructure/state/__init__.py`
- `build/lib/src/ocr/infrastructure/structure/figures.py`
- `build/lib/src/ocr/infrastructure/structure/ids.py`
- `build/lib/src/ocr/infrastructure/structure/section_tree.py`
- `build/lib/src/ocr/infrastructure/structure/source_identity.py`
- `build/lib/src/ocr/infrastructure/structure/__init__.py`
- `build/lib/src/ocr/infrastructure/table/financial_checks.py`
- `build/lib/src/ocr/infrastructure/table/hidden_text_layer.py`
- `build/lib/src/ocr/infrastructure/table/__init__.py`
- `build/lib/src/ocr/resources/__init__.py`
- `build/lib/src/ocr/runtime/atomic_io.py`
- `build/lib/src/ocr/runtime/backend_probe.py`
- `build/lib/src/ocr/runtime/config.py`
- `build/lib/src/ocr/runtime/dependency_lock.py`
- `build/lib/src/ocr/runtime/device.py`
- `build/lib/src/ocr/runtime/document_pool.py`
- `build/lib/src/ocr/runtime/fingerprint.py`
- `build/lib/src/ocr/runtime/gpu_phase_worker.py`
- `build/lib/src/ocr/runtime/gpu_scheduler.py`
- `build/lib/src/ocr/runtime/hardware.py`
- `build/lib/src/ocr/runtime/models.py`
- `build/lib/src/ocr/runtime/paths.py`
- `build/lib/src/ocr/runtime/process_tree.py`
- `build/lib/src/ocr/runtime/run_manifest.py`
- `build/lib/src/ocr/runtime/structured_logging.py`
- `build/lib/src/ocr/runtime/torch_placement.py`
- `build/lib/src/ocr/runtime/v63_backend.py`
- `build/lib/src/ocr/runtime/v63_document_worker.py`
- `build/lib/src/ocr/runtime/__init__.py`

</details>

### Bytecode: 483 file

Cả 483 đều có file `.py` tương ứng đang được Git quản lý. Đã kiểm từng header, cache tag và hash nguồn: 293 cache CPython 3.11 (kiểm thêm code object), 190 cache CPython 3.14 không dùng bởi supervisor 3.11. Pytest bytecode cũng chỉ là cache của test source còn giữ. Import dùng lại source; chạy kiểm thử với `-B`/`PYTHONDONTWRITEBYTECODE=1`.

<details>
<summary>Danh sách đủ 483 file bytecode đã xóa</summary>

- `benchmark/baselines/legacy_cli/__pycache__/batch_runner.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/ablation_runner.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/coco_layout.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/diacritic_acceptance.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/dla_metric.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/environment_profiler.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/evaluation_protocol.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/latex_generator.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/markdown_evaluator.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/numeric_metric.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/ocr_metric.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/reading_order_metric.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/spatial_matching.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/teds_metric.cpython-311.pyc`
- `benchmark/scientific_evaluation/__pycache__/__init__.cpython-311.pyc`
- `benchmark/__pycache__/evaluate.cpython-311.pyc`
- `benchmark/__pycache__/__init__.cpython-311.pyc`
- `scripts/__pycache__/audit_batch_outputs.cpython-311.pyc`
- `scripts/__pycache__/run_gpu_pipeline.cpython-311.pyc`
- `scripts/__pycache__/run_gpu_pipeline.cpython-314.pyc`
- `scripts/__pycache__/run_scientific_benchmark.cpython-311.pyc`
- `src/ocr/application/__pycache__/analysis_run.cpython-311.pyc`
- `src/ocr/application/__pycache__/convert_document.cpython-311.pyc`
- `src/ocr/application/__pycache__/count_keywords.cpython-311.pyc`
- `src/ocr/application/__pycache__/document_export.cpython-311.pyc`
- `src/ocr/application/__pycache__/document_export.cpython-314.pyc`
- `src/ocr/application/__pycache__/export_document.cpython-311.pyc`
- `src/ocr/application/__pycache__/export_document.cpython-314.pyc`
- `src/ocr/application/__pycache__/process_batch.cpython-311.pyc`
- `src/ocr/application/__pycache__/process_batch.cpython-314.pyc`
- `src/ocr/application/__pycache__/process_document.cpython-311.pyc`
- `src/ocr/application/__pycache__/process_document.cpython-314.pyc`
- `src/ocr/application/__pycache__/process_page.cpython-311.pyc`
- `src/ocr/application/__pycache__/process_page.cpython-314.pyc`
- `src/ocr/application/__pycache__/reocr_region.cpython-311.pyc`
- `src/ocr/application/__pycache__/reocr_region.cpython-314.pyc`
- `src/ocr/application/__pycache__/resolve_document_layout.cpython-311.pyc`
- `src/ocr/application/__pycache__/route_page.cpython-311.pyc`
- `src/ocr/application/__pycache__/route_page.cpython-314.pyc`
- `src/ocr/application/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/application/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/cli/__pycache__/run_ocr.cpython-311.pyc`
- `src/ocr/cli/__pycache__/unified.cpython-311.pyc`
- `src/ocr/cli/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/accuracy.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/document.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/document.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/evidence_block.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/evidence_block.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/keyword.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/page.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/page.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/processing.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/processing.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/quality.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/quality.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/region.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/region.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/schema.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/schema.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/text_block.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/text_block.cpython-314.pyc`
- `src/ocr/domain/models/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/domain/models/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/domain/routing/__pycache__/page_type.cpython-311.pyc`
- `src/ocr/domain/routing/__pycache__/page_type.cpython-314.pyc`
- `src/ocr/domain/routing/__pycache__/routing_policy.cpython-311.pyc`
- `src/ocr/domain/routing/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/domain/routing/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/domain/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/domain/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/cache/__pycache__/artifact_cache.cpython-311.pyc`
- `src/ocr/infrastructure/cache/__pycache__/artifact_cache.cpython-314.pyc`
- `src/ocr/infrastructure/cache/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/cache/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/export/__pycache__/artifact_validator.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/completion.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/completion.cpython-314.pyc`
- `src/ocr/infrastructure/export/__pycache__/json_exporter.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/keyword_exporter.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/keyword_v63.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/keyword_v63.cpython-314.pyc`
- `src/ocr/infrastructure/export/__pycache__/manifest_exporter.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/manifest_exporter.cpython-314.pyc`
- `src/ocr/infrastructure/export/__pycache__/markdown_exporter.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/markdown_exporter.cpython-314.pyc`
- `src/ocr/infrastructure/export/__pycache__/output_contract.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/result_reader.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/export/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/layout/__pycache__/diagram_builder.cpython-311.pyc`
- `src/ocr/infrastructure/layout/__pycache__/dla_engine.cpython-311.pyc`
- `src/ocr/infrastructure/layout/__pycache__/dla_engine.cpython-314.pyc`
- `src/ocr/infrastructure/layout/__pycache__/docling_structure.cpython-311.pyc`
- `src/ocr/infrastructure/layout/__pycache__/docling_structure.cpython-314.pyc`
- `src/ocr/infrastructure/layout/__pycache__/document_layout_engine.cpython-311.pyc`
- `src/ocr/infrastructure/layout/__pycache__/document_layout_engine.cpython-314.pyc`
- `src/ocr/infrastructure/layout/__pycache__/page_content_analyzer.cpython-311.pyc`
- `src/ocr/infrastructure/layout/__pycache__/page_content_analyzer.cpython-314.pyc`
- `src/ocr/infrastructure/layout/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/layout/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/fallback_engine.cpython-311.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/fallback_engine.cpython-314.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/rapidocr_engine.cpython-311.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/rapidocr_engine.cpython-314.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/vietnamese_seq2seq_engine.cpython-311.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/vietnamese_seq2seq_engine.cpython-314.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/ocr/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/native_text_extractor.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/native_text_extractor.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/ocr_bridge.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/ocr_bridge.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/pdf_inspector.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/pdf_inspector.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/pdf_renderer.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/pdf_renderer.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/region_cropper.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/region_cropper.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/scan_image.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/scan_image.cpython-314.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/pdf/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/document_furniture.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/keyword_contract.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/keyword_contract.cpython-314.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/keyword_counter.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/reading_order.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/reading_order.cpython-314.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/text_cleaner.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/text_cleaner.cpython-314.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/unicode_normalizer.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/unicode_normalizer.cpython-314.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/xy_cut.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/xy_cut.cpython-314.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/postprocessing/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/quality/__pycache__/ocr_layer_agreement.cpython-311.pyc`
- `src/ocr/infrastructure/quality/__pycache__/ocr_layer_agreement.cpython-314.pyc`
- `src/ocr/infrastructure/quality/__pycache__/ocr_quality.cpython-311.pyc`
- `src/ocr/infrastructure/quality/__pycache__/ocr_quality.cpython-314.pyc`
- `src/ocr/infrastructure/quality/__pycache__/vietnamese_quality.cpython-311.pyc`
- `src/ocr/infrastructure/quality/__pycache__/vietnamese_quality.cpython-314.pyc`
- `src/ocr/infrastructure/quality/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/quality/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/infrastructure/structure/__pycache__/source_identity.cpython-311.pyc`
- `src/ocr/infrastructure/structure/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/infrastructure/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/atomic_io.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/atomic_io.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/config.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/config.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/device.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/document_pool.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/fingerprint.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/fingerprint.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/gpu_phase_worker.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/gpu_scheduler.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/gpu_scheduler.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/hardware.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/models.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/models.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/paths.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/paths.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/process_tree.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/run_manifest.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/structured_logging.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/structured_logging.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/v63_backend.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/v63_backend.cpython-314.pyc`
- `src/ocr/runtime/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/runtime/__pycache__/__init__.cpython-314.pyc`
- `src/ocr/__pycache__/__init__.cpython-311.pyc`
- `src/ocr/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_artifacts/__pycache__/atomic_io.cpython-311.pyc`
- `src/ocr_artifacts/__pycache__/atomic_io.cpython-314.pyc`
- `src/ocr_artifacts/__pycache__/completion.cpython-311.pyc`
- `src/ocr_artifacts/__pycache__/completion.cpython-314.pyc`
- `src/ocr_artifacts/__pycache__/digest.cpython-311.pyc`
- `src/ocr_artifacts/__pycache__/digest.cpython-314.pyc`
- `src/ocr_artifacts/__pycache__/hashing.cpython-311.pyc`
- `src/ocr_artifacts/__pycache__/hashing.cpython-314.pyc`
- `src/ocr_artifacts/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_artifacts/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/accuracy.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/confidence.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/confidence.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/diagram.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/diagram.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/document.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/document.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/evidence_block.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/evidence_block.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/formula.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/formula.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/geometry.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/geometry.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/keyword.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/keyword.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/page.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/page.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/page_type.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/page_type.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/processing.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/processing.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/protocol.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/protocol.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/quality.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/quality.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/region.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/region.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/schema.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/schema.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/table.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/table.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/text_block.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/text_block.cpython-314.pyc`
- `src/ocr_contracts/__pycache__/text_detection.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_contracts/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_document/__pycache__/auto_table_stitch.cpython-311.pyc`
- `src/ocr_document/__pycache__/column_continuity.cpython-311.pyc`
- `src/ocr_document/__pycache__/contract_schema.cpython-311.pyc`
- `src/ocr_document/__pycache__/contract_schema.cpython-314.pyc`
- `src/ocr_document/__pycache__/document_contracts.cpython-311.pyc`
- `src/ocr_document/__pycache__/document_contracts.cpython-314.pyc`
- `src/ocr_document/__pycache__/document_furniture.cpython-311.pyc`
- `src/ocr_document/__pycache__/document_furniture.cpython-314.pyc`
- `src/ocr_document/__pycache__/export.cpython-311.pyc`
- `src/ocr_document/__pycache__/export.cpython-314.pyc`
- `src/ocr_document/__pycache__/figures.cpython-311.pyc`
- `src/ocr_document/__pycache__/figures.cpython-314.pyc`
- `src/ocr_document/__pycache__/financial_checks.cpython-311.pyc`
- `src/ocr_document/__pycache__/financial_checks.cpython-314.pyc`
- `src/ocr_document/__pycache__/ids.cpython-311.pyc`
- `src/ocr_document/__pycache__/ids.cpython-314.pyc`
- `src/ocr_document/__pycache__/id_patterns.cpython-311.pyc`
- `src/ocr_document/__pycache__/id_patterns.cpython-314.pyc`
- `src/ocr_document/__pycache__/json_exporter.cpython-311.pyc`
- `src/ocr_document/__pycache__/json_exporter.cpython-314.pyc`
- `src/ocr_document/__pycache__/manifest_exporter.cpython-311.pyc`
- `src/ocr_document/__pycache__/manifest_exporter.cpython-314.pyc`
- `src/ocr_document/__pycache__/markdown_exporter.cpython-311.pyc`
- `src/ocr_document/__pycache__/markdown_exporter.cpython-314.pyc`
- `src/ocr_document/__pycache__/output_contract.cpython-311.pyc`
- `src/ocr_document/__pycache__/output_contract.cpython-314.pyc`
- `src/ocr_document/__pycache__/page_assembly.cpython-311.pyc`
- `src/ocr_document/__pycache__/page_assembly.cpython-314.pyc`
- `src/ocr_document/__pycache__/page_association.cpython-311.pyc`
- `src/ocr_document/__pycache__/page_association.cpython-314.pyc`
- `src/ocr_document/__pycache__/plain_text_exporter.cpython-311.pyc`
- `src/ocr_document/__pycache__/pull_quote.cpython-311.pyc`
- `src/ocr_document/__pycache__/reading_order.cpython-311.pyc`
- `src/ocr_document/__pycache__/reading_order.cpython-314.pyc`
- `src/ocr_document/__pycache__/reading_order_graph.cpython-311.pyc`
- `src/ocr_document/__pycache__/region_tree.cpython-311.pyc`
- `src/ocr_document/__pycache__/resolve_document_furniture.cpython-311.pyc`
- `src/ocr_document/__pycache__/resolve_document_furniture.cpython-314.pyc`
- `src/ocr_document/__pycache__/resolve_document_layout.cpython-311.pyc`
- `src/ocr_document/__pycache__/result_reader.cpython-311.pyc`
- `src/ocr_document/__pycache__/result_reader.cpython-314.pyc`
- `src/ocr_document/__pycache__/section_tree.cpython-311.pyc`
- `src/ocr_document/__pycache__/section_tree.cpython-314.pyc`
- `src/ocr_document/__pycache__/source_identity.cpython-311.pyc`
- `src/ocr_document/__pycache__/source_identity.cpython-314.pyc`
- `src/ocr_document/__pycache__/table_hierarchy.cpython-311.pyc`
- `src/ocr_document/__pycache__/table_stitch.cpython-311.pyc`
- `src/ocr_document/__pycache__/validation.cpython-311.pyc`
- `src/ocr_document/__pycache__/validation.cpython-314.pyc`
- `src/ocr_document/__pycache__/xy_cut.cpython-311.pyc`
- `src/ocr_document/__pycache__/xy_cut.cpython-314.pyc`
- `src/ocr_document/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_document/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_keywords/__pycache__/alias_map.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/citations.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/contract.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/contract.cpython-314.pyc`
- `src/ocr_keywords/__pycache__/counter.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/counter.cpython-314.pyc`
- `src/ocr_keywords/__pycache__/global_rules.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/tiered.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/validation.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/validation.cpython-314.pyc`
- `src/ocr_keywords/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_keywords/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_layout/__pycache__/dla_engine.cpython-311.pyc`
- `src/ocr_layout/__pycache__/dla_engine.cpython-314.pyc`
- `src/ocr_layout/__pycache__/model_adapters.cpython-311.pyc`
- `src/ocr_layout/__pycache__/model_adapters.cpython-314.pyc`
- `src/ocr_layout/__pycache__/page_content_analyzer.cpython-311.pyc`
- `src/ocr_layout/__pycache__/page_content_analyzer.cpython-314.pyc`
- `src/ocr_layout/__pycache__/steps.cpython-311.pyc`
- `src/ocr_layout/__pycache__/steps.cpython-314.pyc`
- `src/ocr_layout/__pycache__/torch_layout.cpython-311.pyc`
- `src/ocr_layout/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_layout/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/coordinate_transform.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/coordinate_transform.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/document_view.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/document_view.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/native_text_extractor.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/native_text_extractor.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/pdf_inspector.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/pdf_inspector.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/pdf_renderer.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/pdf_renderer.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/region_cropper.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/region_cropper.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/scan_image.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/scan_image.cpython-314.pyc`
- `src/ocr_pdf_io/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_pdf_io/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/alias_finalization.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/analysis_run.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/artifact_validation.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/artifact_validation.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/backend.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/backend.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/batch.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/batch.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/batch_store.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/batch_store.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/cli.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/cli.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/completion.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/completion.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/document.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/document.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/document_owner.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/keyword_finalization.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/keyword_finalization.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/keyword_validation.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/keyword_validation.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/publication.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/publication.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/review_packet.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/scheduler.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/scheduler.cpython-314.pyc`
- `src/ocr_pipeline/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_pipeline/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/blocks.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/blocks.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/candidate_scorer.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/candidate_scorer.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/detection_evidence.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/diacritic_retry.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/fallback_engine.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/fallback_engine.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/hallucination.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/hallucination.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/inference.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/inference.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/native_quality.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/native_quality.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/ocr_layer_agreement.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/ocr_layer_agreement.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/ocr_quality.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/ocr_quality.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/orientation.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/orientation.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/primary_engine.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/primary_engine.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/rapidocr_engine.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/rapidocr_engine.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/route_page.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/route_page.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/routing_policy.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/routing_policy.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/short_token_retry.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/text_detector.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/vietnamese_quality.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/vietnamese_quality.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/vietnamese_seq2seq_engine.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/vietnamese_seq2seq_engine.cpython-314.pyc`
- `src/ocr_recognition/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_recognition/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_reporting/__pycache__/document_workbook.cpython-311.pyc`
- `src/ocr_reporting/__pycache__/document_workbook.cpython-314.pyc`
- `src/ocr_reporting/__pycache__/tiered_workbooks.cpython-311.pyc`
- `src/ocr_reporting/__pycache__/validation.cpython-311.pyc`
- `src/ocr_reporting/__pycache__/validation.cpython-314.pyc`
- `src/ocr_reporting/__pycache__/workbooks.cpython-311.pyc`
- `src/ocr_reporting/__pycache__/workbooks.cpython-314.pyc`
- `src/ocr_reporting/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_reporting/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/backend_probe.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/config.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/config.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/dependency_lock.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/device.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/device.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/diagnose.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/fingerprint.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/fingerprint.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/gpu_lease.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/gpu_lease.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/models.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/models.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/model_registry.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/model_registry.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/paths.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/paths.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/pipeline_policy.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/preflight.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/process_tree.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/process_tree.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/structured_logging.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/structured_logging.cpython-314.pyc`
- `src/ocr_runtime/__pycache__/torch_placement.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/version.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_runtime/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_structure/__pycache__/diagram_builder.cpython-311.pyc`
- `src/ocr_structure/__pycache__/docling_client.cpython-311.pyc`
- `src/ocr_structure/__pycache__/docling_client.cpython-314.pyc`
- `src/ocr_structure/__pycache__/document_layout_engine.cpython-311.pyc`
- `src/ocr_structure/__pycache__/document_layout_engine.cpython-314.pyc`
- `src/ocr_structure/__pycache__/enrichment.cpython-311.pyc`
- `src/ocr_structure/__pycache__/enrichment.cpython-314.pyc`
- `src/ocr_structure/__pycache__/ocr_bridge.cpython-311.pyc`
- `src/ocr_structure/__pycache__/ocr_bridge.cpython-314.pyc`
- `src/ocr_structure/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_structure/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_text/__pycache__/numeric_guard.cpython-311.pyc`
- `src/ocr_text/__pycache__/numeric_guard.cpython-314.pyc`
- `src/ocr_text/__pycache__/text_cleaner.cpython-311.pyc`
- `src/ocr_text/__pycache__/text_cleaner.cpython-314.pyc`
- `src/ocr_text/__pycache__/unicode_normalizer.cpython-311.pyc`
- `src/ocr_text/__pycache__/unicode_normalizer.cpython-314.pyc`
- `src/ocr_text/__pycache__/vietnamese_diacritics.cpython-311.pyc`
- `src/ocr_text/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_text/__pycache__/__init__.cpython-314.pyc`
- `src/ocr_workers/__pycache__/docling_server.cpython-311.pyc`
- `src/ocr_workers/__pycache__/page_engines.cpython-311.pyc`
- `src/ocr_workers/__pycache__/page_engines.cpython-314.pyc`
- `src/ocr_workers/__pycache__/phases.cpython-311.pyc`
- `src/ocr_workers/__pycache__/phases.cpython-314.pyc`
- `src/ocr_workers/__pycache__/phase_export.cpython-311.pyc`
- `src/ocr_workers/__pycache__/phase_structure.cpython-311.pyc`
- `src/ocr_workers/__pycache__/phase_structure.cpython-314.pyc`
- `src/ocr_workers/__pycache__/phase_text.cpython-311.pyc`
- `src/ocr_workers/__pycache__/stage_io.cpython-311.pyc`
- `src/ocr_workers/__pycache__/stage_io.cpython-314.pyc`
- `src/ocr_workers/__pycache__/text_page.cpython-311.pyc`
- `src/ocr_workers/__pycache__/__init__.cpython-311.pyc`
- `src/ocr_workers/__pycache__/__init__.cpython-314.pyc`
- `tests/integration/__pycache__/test_keyword_counter_e2e.cpython-311-pytest-9.1.1.pyc`
- `tests/legacy_compat/__pycache__/test_legacy_smoke.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/document/__pycache__/test_auto_table_stitch.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/document/__pycache__/test_plain_text_exporter.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/keywords/__pycache__/test_alias_integrity.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/keywords/__pycache__/test_alias_map.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/keywords/__pycache__/test_global_alias_rules.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/keywords/__pycache__/test_keywords_package.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/keywords/__pycache__/test_keyword_citations.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/pdf_io/__pycache__/test_document_view.cpython-314-pytest-9.1.1.pyc`
- `tests/unit/recognition/__pycache__/test_fallback_numeric_guard.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/recognition/__pycache__/test_short_token_retry.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/runtime/__pycache__/test_config_and_paths.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/runtime/__pycache__/test_packaging.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/runtime/__pycache__/test_process_tree_cleanup.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/runtime/__pycache__/test_runtime_package.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/structure/__pycache__/test_bridge_frozen_sources.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/structure/__pycache__/test_oriented_ocr_bridge.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/text/__pycache__/test_digital_term_review.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/text/__pycache__/test_financial_numeric_guard.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/text/__pycache__/test_short_token_suspicions.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/text/__pycache__/test_text_package.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/text/__pycache__/test_vietnamese_diacritics.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/document_test_helpers.cpython-311.pyc`
- `tests/unit/__pycache__/document_test_helpers.cpython-314.pyc`
- `tests/unit/__pycache__/process_test_helpers.cpython-311.pyc`
- `tests/unit/__pycache__/process_test_helpers.cpython-314.pyc`
- `tests/unit/__pycache__/test_analysis_run.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_global_alias_publication.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_kaggle_global_alias.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_kaggle_notebook.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_kaggle_v63_notebook.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_report_remediation.cpython-314-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_v63_pipeline.cpython-311-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_v63_pipeline.cpython-314-pytest-9.1.1.pyc`
- `tests/unit/__pycache__/test_v63_worker_acceptance.cpython-314-pytest-9.1.1.pyc`

</details>

### Metadata pytest: 5 file

Đã đọc nội dung, kiểm marker cache/JSON đúng cấu trúc; đây là danh sách node và trạng thái chạy lại của pytest, không phải log/JUnit, GT hoặc bằng chứng thực nghiệm.

- `.pytest_cache/.gitignore`
- `.pytest_cache/CACHEDIR.TAG`
- `.pytest_cache/README.md`
- `.pytest_cache/v/cache/lastfailed`
- `.pytest_cache/v/cache/nodeids`

Danh sách 89 thư mục rỗng đã bỏ nằm trong [deletion-summary.json](scratch/dev_sessions/20261106-project-cleanup/deletion-summary.json).

## File và vùng giữ lại

- **Toàn bộ test source** (186 file được Git quản lý trong `tests/`, gồm helper): pytest tự tìm test dù không có caller gọi tên file. Không có nhóm file test >100 byte trùng SHA-256; không xác lập được trùng lặp ngữ nghĩa hoặc hết giá trị regression. Giữ `tests/legacy_compat/test_legacy_smoke.py` vì CI vẫn chạy; giữ test V5, scientific, benchmark, integration và golden. Golden/model/GPU không được dùng để tuyên bố quality trong phiên này.
- **GT và nghiên cứu V4.3/V5**: giữ toàn bộ `benchmark/ground_truth`, `ground_truth_tools`, `research_v1`, `evidence`, `results`, `baselines`, evaluator, `Cai Tien`, `Test case`, `research_notes`, `Doi_Chieu`, `reports` và lịch sử scratch. Các kiểm định V5 còn tham chiếu protocol V5; tên phiên bản cũ không đủ căn cứ xóa.
- **Hai log thực nghiệm** `benchmark/evidence/20261015_continuation/scan_table_initial.log` và `scan_table_replay.log`: có kết quả trang/bảng/round-trip và được inventory lịch sử nhắc tới; giữ nguyên.
- **Cache pipeline và PDF**: giữ toàn bộ `.cache`, gồm `v63-stages`, `v62-jobs`, `docling-structure`, GPU leases và `.cache/CTS_Baocaothuongnien_2025.pdf.bak`, `.cache/TCT_Baocaothuongnien_2018.pdf.bak`. Không coi checkpoint, receipt, file lock hay bản PDF là rác vì nằm trong cache/đuôi `.bak`.
- **Đầu vào/kết quả/model**: giữ `inputs`, `output`, `models`, `Noi dung nghien cuu.pdf` và tất cả môi trường `.venv*`; không đổi receipt/hash, lock, weight hoặc model đang hoạt động.
- **Cấu hình/dependency**: giữ nguyên `config`, requirements, pyproject, MANIFEST, Docker và CI. Hai lock `requirements/v63/linux-cpu-app.lock` và `windows-cpu-app.lock` giống byte nhưng có hợp đồng nền tảng riêng và được test/CI tham chiếu. `src/ocr_pdf.egg-info` được giữ vì đang phục vụ editable installation.
- **Notebook cũ** `kaggle/ocr_pdf_v63_kaggle.ipynb`: là trang chuyển hướng, được `tests/unit/test_unified_pipeline.py` và baseline notebook tham chiếu; giữ.
- **Tài liệu/đầu ra local**: giữ ba Word `docs/Tai_lieu_thiet_ke_va_van_hanh_OCR_PDF_V6_3.docx`, `Tai_lieu_thiet_ke_va_van_hanh_OCR_PDF_HOP_NHAT.docx`, `Tai_lieu_OCR_PDF_HOP_NHAT_CHI_TIET.docx`; toàn bộ `docs/illustrations`, `docs/presentations` và `tmp`. Chưa chứng minh có bản thay thế đầy đủ hoặc không còn giá trị; `scripts/build_word_keyword_process_doc.py` còn dùng `tmp/word_keyword_report`.

## Kiểm chứng đã thực chạy

- **Trước xóa**: `scripts/run_pytest_scratch.py --run-id 20261106-project-cleanup-baseline-elevated tests/unit/test_import_contracts.py tests/unit/runtime/test_packaging.py tests/unit/test_run_pytest_scratch.py -q --capture=fd --tb=short`: exit 0, **23 passed**. [run.json](scratch/runs/20261106-project-cleanup-baseline-elevated/run.json).
- **Sau xóa**: `scripts/run_pytest_scratch.py --run-id 20261106-project-cleanup-regression tests/unit tests/scientific tests/legacy_compat tests/integration/test_keyword_counter_e2e.py -q --capture=fd --tb=short`: exit 0; **2245 passed, 1 skipped, 7 warnings in 495.89s (0:08:15)**. Một test venv symlink dành riêng Linux CI được skip trên Windows. [Log](scratch/runs/20261106-project-cleanup-regression/logs/pytest.log), [JUnit](scratch/runs/20261106-project-cleanup-regression/evidence/junit.xml), [identity/lệnh](scratch/runs/20261106-project-cleanup-regression/run.json).
- **Import**: `.venv/Scripts/lint-imports.exe --no-cache`: exit 0, **16 kept, 0 broken**, 525 file/2.385 dependency. [Log](scratch/dev_sessions/20261106-project-cleanup/build-elevated/lint-imports.log). Các legacy import và tình huống vi phạm ranh giới được bộ test kiểm thêm.
- **Cú pháp**: `compile(..., dont_inherit=True)` trên **587 file Python** được Git quản lý, không tạo `.pyc`: đạt.
- **Build**: `.venv/Scripts/python.exe -B scratch/dev_sessions/20261106-project-cleanup/verify_build.py build-elevated`: exit 0. Dùng `setuptools.build_meta.build_sdist()` rồi `build_wheel()` từ sdist giải nén trong scratch, không cài thêm dependency. Setuptools 69.5.1, wheel 0.48.0. [Chi tiết argv/exit/hash](scratch/dev_sessions/20261106-project-cleanup/build-elevated/build-verification.json).
- **Wheel**: kiểm byte của 407 file với nguồn, không có bytecode/egg-info lọt vào gói; 16 module import từ chính wheel giải nén, kiểm tài nguyên/rules/dictionary, keyword probe và CLI `--help`: đạt. [Mapping](scratch/dev_sessions/20261106-project-cleanup/build-elevated/wheel-file-mapping.json), [import probe](scratch/dev_sessions/20261106-project-cleanup/build-elevated/wheel-import-probe.log), [CLI](scratch/dev_sessions/20261106-project-cleanup/build-elevated/wheel-cli-help.log). Không cài wheel vào môi trường đang dùng, không phát hành gói.
- **Bảo toàn**: [hash inventory](scratch/dev_sessions/20261106-project-cleanup/inventory.json), [đối chiếu sau xóa trước sửa tài liệu](scratch/dev_sessions/20261106-project-cleanup/preservation-before-report.json), [đối chiếu cuối](scratch/dev_sessions/20261106-project-cleanup/final-preservation.json), [snapshot cuối](scratch/dev_sessions/20261106-project-cleanup/end.json).

Lượt baseline ban đầu và lượt build ban đầu exit 1 do Windows sandbox chặn thư mục tạm mode-0700; không phải lỗi thuật toán do dọn dẹp. Giữ [baseline lỗi](scratch/runs/20261106-project-cleanup-baseline/logs/pytest.log) và [build lỗi](scratch/dev_sessions/20261106-project-cleanup/build-sdist.log), chạy lại ở thư mục mới với quyền phù hợp; không sửa ACL. Không phải sửa source/test/dependency để kiểm tra đạt.

Các bản sao source/build/site tạm do chính phiên kiểm chứng tạo được bỏ sau khi đối chiếu, có [manifest từng file](scratch/dev_sessions/20261106-project-cleanup/transient-verification-files.json.gz) và [kết quả nén/dọn phụ trợ](scratch/dev_sessions/20261106-project-cleanup/evidence-compaction.json). Giữ wheel, sdist, log, mapping và build snapshot; không thêm các bản sao kiểm chứng vào cây source. Đây là dọn sản phẩm tạm của phiên, tách khỏi 789 file có trước phiên nêu trên.

`git diff --check` toàn working tree còn báo dòng trắng EOF có sẵn trong test numeric guard của người dùng; giữ nguyên theo yêu cầu, không tự sửa whitespace. Phép kiểm chỉ phần HANDOFF của phiên đạt. [Kết quả lệnh](scratch/dev_sessions/20261106-project-cleanup/diff-check.json).

**Chưa đánh giá**: OCR/GPU thật, Docker image build, toàn bộ model-integration/golden và accuracy theo GT độc lập không chạy trong phiên dọn dẹp. Wheel là kiểm đóng gói CPU; không thay thế kiểm GPU hoặc ma trận cài đặt CI trên nhiều hệ điều hành. Kết quả thực nghiệm cũ được giữ, không đo lại; quality **NOT_EVALUATED**. Bằng chứng trong scratch bị Git ignore, cần lưu kèm khi bàn giao máy khác.
