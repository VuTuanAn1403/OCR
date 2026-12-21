# Nghiệm thu kỹ thuật dự án OCR V8 và DTI_AR · CPU V3.1 QA1.1

**21/12/2026 · Chốt QA1.1 và đóng băng chức năng V3.1.** Không mở lại đợt rà soát toàn bộ. Lỗi nhỏ chuyển sang [V3.2](V3_2_BACKLOG.md). M.4 giữ nguyên `staged`, `activated=false`, chưa chuyển dịch vụ.

Gói chốt là `.tmp/qa1-review/DTI-CPU-V31-QA1.1.zip`. SHA-256 đã đối chiếu với sổ QA1.1 là `58efdba4fa86a7b5ae2e9ab00d82cb9bfb64823f8822d852d94f7d3c0a09957f`. Quyết định chốt của chủ dự án giữ nguyên phạm vi xác nhận độc lập bên dưới.

**Bản CPU hiện hành là QA1.1.** Reviewer độc lập yêu cầu sửa QA1 và sau đó duyệt các sửa đổi QA1.1 trong phạm vi hồi quy đã kiểm. Chưa có phê duyệt độc lập toàn bộ V3.1 hoặc dữ liệu thật. M.4 giữ nguyên staged, activated=false. [Biên bản đối chiếu độc lập](QA1_INDEPENDENT_V31.md).

## Hồ sơ QA1 trước sửa

**Chốt nghiệm thu kỹ thuật GĐ0–GĐ4 trên kho tổng hợp cho bản QA1.** Đã cập nhật frontend/dist, đo lại T15 và kiểm trực tiếp 4/4 tab trên Chrome. M.3 đã diễn tập trên bản sao. M.4 giữ nguyên `staged`, `activated=false`. Quyết định này không cấp phép chuyển dịch vụ.

## Phiên bản bàn giao

- Kiểm trên Windows với bản cài `C:/kk_2/CPU V31 T15 QA1`. Cả 445 tệp khớp gói `DTI-CPU-V31-T15-QA1.zip`. SHA-256 `c82dce2c3310f2e16943b2012022d1b57a7d2615f190a790c26f4aebf8636333`.
- Từ frontend chạy `npm.cmd run build -- --outDir ../.tmp/qa1-final/dist-next`. TypeScript và Vite đạt. Đã chuyển thư mục cũ sang `.tmp/qa1-final/dist-before`, đặt bản mới vào `frontend/dist` và kiểm lại SHA-256 của 28 tệp. Tất cả khớp bản production đã đạt 10 ca Chrome. Mốc mã nguồn 3499975915e5bd2c7b7524f6546f927cdbee4fc9 cùng thay đổi cục bộ.
- Bằng chứng lần chốt tại `.tmp/qa1-final`. Biên bản các giai đoạn nằm trong docs/architecture. Tài liệu lịch sử bên dưới phản ánh bản tương ứng ở thời điểm kiểm.

## Tổng hợp toàn dự án

| Mốc | Kết quả và căn cứ |
|---|---|
| GĐ0–1 | Có môi trường mẫu, đối soát, kiểm công bố, khóa chủ kho và phục hồi SQLite. Xem PHASE_0_BASELINE.md và PHASE_1_COMPLETION.md. |
| GĐ2 | Đã triển khai quyền xem, quản lý nháp, duyệt đơn và nhóm, biên nhận, tác vụ OCR và DTI. Kiểm lại luồng duyệt đơn trên QA1. Xem PHASE_2.md. |
| GĐ3 | Đã kết nối giao diện MP, đối chiếu nguồn và xuất dữ liệu theo phiên bản. Kết quả Chrome QA1 ở dưới. Xem PHASE_3.md. |
| GĐ4 | Đã cài CPU và bộ đọc V8, xác minh toàn vẹn, trang cố định và phân quyền sau khởi động lại. Xem PHASE_4.md và nhật ký QA1. |
| Rà độc lập | Lượt trước sửa đạt 126 ca backend, 2 ca unit giao diện và 10 ca Chrome. Sau sửa, 11/11 ca catalog đạt. Reviewer xác nhận lỗi định dạng JSON đã được sửa theo diff và nhật ký. |
| M.3–4 | Một lượt 10 hồ sơ trên bản sao. Đã chuẩn bị đích. Chưa có xác nhận độc lập cho dữ liệu vận hành. Xem M3_PREFLIGHT.md và M4_CUTOVER.md. |

## T15 trên bản QA1

Hai vòng độc lập theo backend/scripts/phase4_baseline.py, nạp API và lõi DTI từ môi trường QA1. Mỗi trang có 10 hồ sơ. Giá trị mỗi vòng sau mở kho là trung vị ba lần đọc. Số đo tính bằng ms.

| Hồ sơ | Mở kho lần đầu, vòng 1 / 2 | Trang nóng, vòng 1 / 2 | Sau ghi lượt xem, vòng 1 / 2 | Byte trang |
|---:|---:|---:|---:|---:|
| 10 | 249,321 / 189,258 | 9,082 / 8,662 | 12,510 / 9,728 | 36387 |
| 100 | 885,082 / 601,859 | 10,292 / 9,893 | 9,116 / 10,874 | 36394 |
| 1000 | 6789,332 / 4713,750 | 8,706 / 10,735 | 9,245 / 7,753 | 36396 |

Cả sáu phép đo trang nóng đều trả 31 dòng qua 7 SELECT. Kế hoạch truy vấn không quét bảng reviews. Ở 1.000 hồ sơ, cả hai vòng đều dưới mốc GĐ4 10,988 ms. Chi phí kiểm tra khi mở kho hoặc khi thay đổi tệp vẫn phụ thuộc dung lượng kho.

## Kiểm trực tiếp trên Chrome 159.0.8154.108

Dùng máy chủ QA1 tại 127.0.0.1 cổng 8074, kho tạm 12 hồ sơ. Ở 1.440 × 960 px, đã kiểm các thao tác sau. Ở 390 × 844 px, mở đủ bốn tab, xác nhận nội dung chính và không tràn ngang toàn trang.

| Tab | Kết quả |
|---|---|
| Tổng quan | Đổi BBB → AAA, tải lại đúng công ty, lọc 18 chỉ báo theo trụ IN còn 3, mở vùng dẫn chứng IN2 trang 24. |
| Kiểm định | Có 18 chỉ báo, 7 dòng bảng 3.5 và 12 hồ sơ. Mở khác biệt OCR với PDF, kiểm 9 dẫn chứng và đọc JSON. Không có nhãn độc lập, MAE để trống. |
| Phân đoạn | Mở bộ đếm 86 từ khóa, lọc TECH_SYS, IN2, trang 24, tìm “he thong ERP” và thấy ERP được đánh dấu. |
| Khung điểm | Có 18 dòng, tải được mẫu AHP, nút chốt bị khóa khi thiếu điều kiện. |

Ví dụ ERP của T15 dùng nguồn PDF mẫu AAA trang 24. Máy đề xuất IN2 2/3. Người duyệt thử lưu nháp, tải lại và xác nhận một sự kiện. Lý do duyệt hiện trong lịch sử, JSON và hai trang Indicators_18, Review_History của tệp Excel 6 trang tính. Cả hai lượt Chrome không ghi nhận lỗi JavaScript, console hay HTTP từ 400.

## Giới hạn

Đây là kết luận kỹ thuật dựa trên kiểm tra trực tiếp QA1 và biên bản các mốc trước. Chưa có chữ ký độc lập cho toàn dự án hoặc đánh giá khả năng diễn giải của người nghe. Không chạy lại toàn ma trận T01–T15, GPU hay máy trắng ở lượt này. Chưa công bố độ chính xác OCR, điểm DTI nghiên cứu hoặc chất lượng trên kho thật.

## Biên bản các mốc trước

**Chốt T15 và bốn tab MP trên bản CPU V3.1 với kho tổng hợp.** M.4 giữ nguyên `staged`, `activated=false`. Chưa ký nghiệm thu độc lập toàn hệ thống và chưa chuyển dịch vụ.

## Kiểm tra chéo CPU V3.1 · QA1

Bản QA1 được cài riêng tại `C:/kk_2/CPU V31 T15 QA1`. Bản cũ giữ nguyên. M.4 vẫn dừng. Ba tác nhân phụ kiểm tra backend, giao diện và rà mã độc lập. Reviewer đã xác nhận bản sửa theo diff và nhật ký, phạm vi kết luận chỉ gồm lỗi dưới đây.

| Phạm vi | Kết quả |
|---|---|
| Trước sửa | 126/126 ca pytest về quyền, khóa kho, đồng thời, sao lưu, khôi phục, catalog, đối soát và DTI. Một cảnh báo Starlette về httpx. |
| Giao diện | 2/2 unit và 10/10 Chrome về điều hướng và tương thích. Bản web thông thường frontend/dist cũ có JavaScript khác bản mới dựng. Chạy lại cùng 10 ca với GD0_WEB_DIST trỏ bản dựng mới, đạt 10/10, không tính trùng. Không ghi đè dist. Riêng 28 tệp giao diện CPU khớp bản dựng từ mã hiện tại. |
| Lỗi đã sửa | Trên bản cũ, thêm khoảng trắng cuối JSON báo cáo khiến hai lần tải trả về 0 rồi 12 hồ sơ. Khi byte đổi, QA1 kiểm lại toàn bộ theo quy tắc mở kho trước khi quyết định hiển thị, sau đó cập nhật chỉ mục đã xác minh. |
| Sau sửa | 11/11 ca catalog, gồm một ca mới. Trên kho mẫu của bản cài QA1, hai lần tải đều hiện 12 khi chỉ thay định dạng, 0 khi hỏng, 12 khi phục hồi. Hai người cùng tra hai trang được tách quyền trước và sau khi mở lại. Guard NTFS hoạt động. |
| Phạm vi bàn giao | Kiểm CRC và đối chiếu 445 tệp đã cài. ZIP chỉ thay publication.py và catalog.py. Các số đo tải T15, thử bốn tab và bộ kiểm tra đầy đủ hơn bên dưới thuộc mốc trước. Chưa đo lại tải hay chạy lại toàn bộ trên QA1. Không kiểm kho thật, GPU hoặc ký nghiệm thu vận hành. |

Bằng chứng nằm tại `.tmp/qa-v31`. Bản cài `lead/DTI-CPU-V31-T15-QA1.zip` có SHA-256 `c82dce2c3310f2e16943b2012022d1b57a7d2615f190a790c26f4aebf8636333`. Dùng `start.cmd` của thư mục QA1 để chạy thử.

## Phạm vi bàn giao trước QA1

Bản kiểm tra là `DTI-CPU-V31-T15.zip` có SHA-256 `5de278f668db9ed8ed26804f00df4494f91bd9d83baf9abf73a46bd25147c687`. Bản cài ở `C:/kk_2/CPU V31 T15 Clean` khớp 445 tệp. Mốc Git 3499975915e5bd2c7b7524f6546f927cdbee4fc9 kèm thay đổi cục bộ. Chạy Chrome 159.0.8154.108 qua Playwright, máy chủ thực dùng Python và giao diện của bản cài. Mỗi lượt dùng 12 hồ sơ giả lập trong kho tạm mới. Không ghi kho thật. Không phát hiện lỗi ứng dụng cần sửa trong phạm vi thử.

| Hạng mục | Kết quả | Căn cứ |
|---|---|---|
| GĐ0–1 · nền tảng, công bố và phục hồi | Có mốc nền và nghiệm thu GĐ1 trên kho ngoại tuyến. Kiểm tra toàn vẹn catalog đạt 10/10. | PHASE_0_BASELINE.md, PHASE_1_COMPLETION.md, final.log |
| GĐ2 · duyệt và tác vụ | Đã chốt triển khai. Xác minh lại luồng duyệt đơn ERP. Kiểm thử nhóm, xung đột, quyền và phục hồi tác vụ dựa trên biên bản trước. | PHASE_2.md, erp.log |
| GĐ3 · API, giao diện và xuất | Đã chốt triển khai. Đã kiểm bốn tab, nguồn, lịch sử và tải tệp trên bản cài. | PHASE_3.md, chrome.log |
| GĐ4 · CPU và hiệu năng | Cài mới bằng cache trống trên Windows có sẵn uv và Python. Bộ đọc V8 khởi động. Bản sao lưu và phục hồi đã kiểm ở lượt cài. T15 đạt trong phạm vi đo. | PHASE_4.md, installed.log, load2.json, load3.json |
| V3.1 · OCR và DTI | Có biên bản tích hợp OCR. Lõi DTI đạt 49/49 ở lần sửa ST2. Điểm thí điểm, chưa có căn cứ công bố độ chính xác hay trọng số nghiên cứu. | SOURCE_AUDIT.md, ../KIEM_THU_V3_1.md, ../TICH_HOP_OCR_V8.md |
| M.3 và M.4 | M.3 đã diễn tập một lượt 10 hồ sơ trên bản sao. Đích M.4 chưa kích hoạt. Chưa có xác nhận độc lập cho dữ liệu. | M3_PREFLIGHT.md, M4_CUTOVER.md |

## Kết quả trực tiếp trên Chrome

| Tab | Thao tác và kết quả ở 1.440 × 960 px |
|---|---|
| 1. Tổng quan | Chọn người duyệt, đổi BBB → AAA, tải lại giữ đúng AAA. Hiện 6 trụ và 18 chỉ báo, lọc IN còn 3. Mở đúng ảnh và vùng trang 24 của IN2. |
| 2. Phân tích và kiểm định | Hiện 18 chỉ báo, 7 dòng bảng 3.5 và 12 hồ sơ. Mở khác biệt OCR và PDF, đối chiếu 9 dẫn chứng. JSON kiểm định có 0 nhãn chuẩn, MAE để trống. |
| 3. Phân đoạn và từ khóa | Mở bộ đếm 86 từ khóa. Kết hợp bộ lọc TECH_SYS, IN2, trang 24 và tìm không dấu “he thong ERP” thấy thực thể ERP được đánh dấu. |
| 4. Khung điểm và trọng số | Hiện 18 hàng, tải được mẫu AHP dạng JSON. Khóa nút chốt khi chưa đủ tham chiếu. Không tạo bộ trọng số mới. |

Ở 390 × 844 px đã mở từng tab, kiểm vùng dữ liệu chính và không tràn ngang toàn trang. Thanh tab cuộn ngang. Hai lượt đạt không ghi nhận lỗi JavaScript, console error hay HTTP từ 400. Lần thử ghi ban đầu ở cổng tạm bị từ chối 403. Kiểm lại đúng cổng 8074 thành công. Không tắt kiểm nguồn.

## T15 · phân biệt nguồn, điểm máy, quyết định và bản xuất

Với AAA năm 2020, ảnh PDF mẫu trang 24 cho thấy ERP đã vận hành. Máy đề xuất IN2 2/3. Người duyệt thử QA-V31 lưu nháp, tải lại rồi xác nhận một sự kiện. Lịch sử và JSON giữ lý do. Excel có 6 trang tính, lý do có ở Indicators_18 và Review_History. Chưa đo khả năng diễn giải của người nghe độc lập.

Ở 1.000 hồ sơ, hai vòng đo trang 10 hồ sơ đạt 9,451 và 10,389 ms sau mở kho, 7 SELECT và 31 dòng. Mở lần đầu mất 5,24–6,17 giây. Đã đối chiếu mã băm 8 tệp Python với mốc đo. Xem chi tiết ở phần dưới.

Phạm vi chốt không bao gồm thử lại toàn bộ T01–T15, máy Windows trắng, GPU thật, chất lượng OCR trên nhãn độc lập hay việc đưa kho mới vào vận hành. Bằng chứng cục bộ ở `.tmp/tabs-v31` và `.tmp/t15-v31`. Các mốc trước dưới đây giữ nguyên để đối chiếu.


## CPU V3.1 · T15 và cài mới trên Windows

Gói hiện hành `.tmp/t15-v31/DTI-CPU-V31-T15.zip` thay các ZIP trước. Trên NTFS, trang 10/1.000 hồ sơ sau mở kho đạt 9,451 và 10,389 ms. Đã cài CPU và bộ đọc V8 ở `C:/kk_2/CPU V31 T15 Clean`. M.4 tiếp tục dừng. Chưa có review độc lập bản này. Chi tiết ở docs/architecture/ACCEPTANCE.md.

### Kết quả hai vòng cùng mã

backend/scripts/phase4_baseline.py, kho tổng hợp độc lập mỗi cỡ. Mỗi ô là vòng 1 / vòng 2. Trang nóng lấy trung vị ba lần. Kiểm điều hướng, focus, số hàng và kế hoạch truy vấn.

| Hồ sơ | Mở lần đầu (ms) | Trang nóng (ms) | Trang sau ghi lần xem (ms) | SELECT / dòng trang nóng |
|---:|---:|---:|---:|---:|
| 10 | 128,342 / 208,415 | 11,451 / 8,663 | 8,563 / 7,425 | 7 / 31 |
| 100 | 602,735 / 836,682 | 8,982 / 10,676 | 7,816 / 10,938 | 7 / 31 |
| 1000 | 5242,078 / 6172,495 | 9,451 / 10,389 | 8,845 / 9,524 | 7 / 31 |

Mốc T02b trước tối ưu là 321,116 ms ở 1.000 hồ sơ. Cả hai vòng đều dưới mốc cũ 10,988 ms của GĐ4. Số đo trên máy này, một dòng dẫn chứng giả mỗi hồ sơ. Lần đầu và lần kiểm lại sau thay đổi vẫn tốn chi phí theo kho.

Catalog.transaction giữ một kết nối tuần tự. Chỉ ghi exposure từ kết nối này. Commit từ kết nối khác đổi data_version, buộc kiểm lại. ntfs_watch.py theo dõi tên trong thư mục và dùng oplock mức 2 trước khi đọc tệp. Khi có tín hiệu, kiểm lại dữ liệu trước khi dùng tiếp. Không dựa vào mtime. Nếu thiếu hỗ trợ hoặc vượt 32.768 tệp theo dõi, quay về đọc và kiểm tệp. Mỗi tệp theo dõi dùng một handle tệp và một handle sự kiện. Windows có thể chặn ghi đè bằng replace trong lúc mở kho.

10/10 ca test_catalog_integrity.py đạt. Ruff và định dạng đạt trên 8 tệp. Cài setup-reader.cmd với cache uv trống, Python 3.11.16, hai môi trường mới. Kiểm 445 tệp, 10 phiên bản thư viện bộ đọc, khởi động ứng dụng qua TestClient, đổi dẫn chứng ngoài trang, PDF, nháp, khởi động lại, xác nhận, xuất, sao lưu và phục hồi. Máy Windows hiện có sẵn uv và Python. Chưa thử máy trắng, trình duyệt, GPU hoặc kho thật trong lượt này.

Bằng chứng ở .tmp/t15-v31 gồm load2.json, load3.json, final.log, install.log, check_install.py, installed.log, before và after.json. SHA-256 ZIP `5de278f668db9ed8ed26804f00df4494f91bd9d83baf9abf73a46bd25147c687`.

## Lịch sử trước tối ưu T15

## Tổng hợp V3.1 sau sửa ST2

Bản CPU hiện hành `.tmp/accept-c05e/v31/DTI-CPU-V31.zip` thay bản T02b bên dưới. SHA-256 `16ac3b61b466dfbc628d2bc8eca009edcd73a2cf52d11beeb1256aa3b0057999`. CRC và năm tệp mã thay đổi khớp. Chưa thử cài sạch. M.4 giữ nguyên staged. Chưa nghiệm thu độc lập bản cuối.

Đã đọc toàn bộ [thiết kế](../THIET_KE_HE_THONG_V3_1.md), kiểm liên kết, rà mã theo chức năng và dùng lại biên bản cho phần không chạy lại.

| Mục | Kết quả rà và bằng chứng |
|---|---|
| 1 | dti_engine/scoring từng cho 3 khi danh mục được duyệt chưa giải ngân nhưng câu sau có doanh thu 5 tỷ. Đã tách câu và vế tài chính khi xét ST2. Có thể bỏ sót khi thông tin hợp lệ nằm ở hai câu. Không đổi điểm đã lưu. weighting/totals kiểm đủ 3 và 18, panel và sensitivity tách tính trọng số và độ nhạy. |
| 2.1 | CLI có ocr, analyze, pipeline. Web có overview, reliability, segments, rubric và các màn hình duyệt, xuất, trọng số. Xem [bốn tab](../KIEM_TRA_4_TAB_MP.md). |
| 2.2–2.5 | Cấu trúc chức năng theo kế hoạch A. API quản lý kho, bridge gọi OCR riêng. Môi trường, lock, chuyển đường dẫn và đối soát nguồn theo [biên bản tích hợp](../TICH_HOP_OCR_V8.md). ZIP CPU không bao gồm môi trường GPU. |
| 3 | Bridge gọi discover_sources và verify_source. source nối block_ids, retrieval xếp hạng BM25. API có WAL, row_version, 409, chấm mù và phân xử. services/weights.compare chỉ lấy đủ 18 điểm duyệt cùng thang và áp cùng trọng số. Xuất và nhập lại xem R12. |
| 3.1 | jobs, services/jobs, publication, reconciliation và exports phụ trách hủy, công bố, đối soát và nhập lại. Chưa xác minh lại toàn bộ chuỗi hash OCR và tái dùng sự kiện trên bản cuối. |
| 4 | [Biên bản mốc 0–5](../KIEM_THU_V3_1.md) ghi kết quả môi trường, 10 nguồn cũ, tính điểm, MP, thí điểm trọng số và GPU. Lần này chạy riêng backend/dti/tests/test_engine.py đạt 49/49 gồm bốn ca ST2 mới, Ruff đạt. Log tại .tmp/accept-c05e/v31/engine.log. Chưa có nhãn độc lập để công bố độ chính xác hay chốt trọng số nghiên cứu. |


## Bàn giao sau sửa T02b và đo lại T15

Chưa chốt nghiệm thu toàn hệ thống. M.4 vẫn dừng. Bản CPU mới ở `.tmp/accept-c05e/DTI-CPU-V8-T02b.zip`. Xem báo cáo tổng hợp trong docs/architecture/ACCEPTANCE.md.

| Phạm vi | Kết quả và giới hạn |
|---|---|
| GĐ0–1 | Có kho mẫu, kiểm quyền, khóa chủ kho, kiểm công bố, SQLite và phục hồi. Xem [đối chiếu R01–R13](SOURCE_AUDIT.md) để tra mã và bằng chứng từng chức năng. |
| GĐ2 | Có nháp, biên nhận, xử lý xung đột, duyệt lô và thử lại. Lần rà trước ghi nhận 13 ca backend và 3 ca Chrome trên các luồng đã chọn. |
| GĐ3 | Có điều hướng theo hồ sơ và tác vụ, xuất có kiểm phiên bản và nhập lại theo sự kiện. |
| GĐ4 | Đã đóng gói kèm bộ đọc CPU, kiểm CRC và so nội dung bốn tệp backend sửa với mã nguồn. Chưa cài thử gói mới trên máy sạch. SHA-256 của ZIP là `cac9e421ec539c94ad63f850446193248fcdc4319e5624435cd0b7078aa0b394`. |
| [M.3](M3_PREFLIGHT.md) và [M.4](M4_CUTOVER.md) | Diễn tập một lượt 10 hồ sơ trên bản sao. Đích staged, activated=false. Chưa có xác nhận độc lập cho dữ liệu. |

### Thiết kế cập nhật cho catalog

Mỗi lần đọc kiểm lại manifest, nhật ký và nội dung các tệp báo cáo, bằng chứng. Chỉ tái sử dụng chỉ mục SQLite khi phiên theo dõi chỉ đọc cho thấy data_version còn phù hợp. Lấy mẫu phiên bản quanh lần đọc trong giao dịch để tránh dùng lại chỉ mục qua lần ghi khác. Đóng kết nối theo dõi khi đóng dịch vụ.

Đạt 5/5 ca T02b, gồm cả thay đổi SQLite sau khi mở kho. T15 trên 10, 100 và 1.000 hồ sơ trả trang 10 hồ sơ với 8 SELECT, 32 dòng. Thời gian ở 1.000 hồ sơ tăng từ 10,988 lên 321,116 ms giữa hai lần đo. Chi phí kiểm tệp vẫn tăng theo kho. Xem final-catalog.log và load.json trong thư mục bàn giao.

Reviewer đã kiểm bản sửa ban đầu và đọc mã M.3–4. Lượt kiểm tối ưu cuối hết hạn mức. Còn thiếu xác minh độc lập bản cuối theo V3.1 và T01–T15. Không dùng kết quả trước sửa để ký cho bản này.

## Mốc trước khi tiếp tục

**Chưa chốt nghiệm thu toàn hệ thống.** Một reviewer độc lập chỉ đọc đã rà các phần quyền truy cập, tác vụ, phân trang và bằng chứng trước sửa. Reviewer nêu rủi ro kiểm tệp sau khi mở kho ở T02b. Chưa kiểm sâu toàn bộ V3.1, phục hồi, M.3–4 và ma trận T01–T15. Không có xác nhận độc lập cho bản cuối. M.4 tiếp tục dừng.

Lead tái hiện trên kho tổng hợp. Sau khi thay manifest cùng kích thước, GET /api/v1/catalog với focus và scope=all vẫn trả HTTP 200. Cả demo và lab dùng đường này. Catalog.refresh hiện kiểm published_ids trong giao dịch hiện tại và dựng lại chỉ mục riêng cho từng yêu cầu. /catalog và /dashboard trung tính bỏ lượt không còn hợp lệ. ID trỏ tới lượt lỗi bị từ chối trước khi ghi exposure. Sửa trên mã nguồn, chưa cập nhật ZIP cũ.

Lệnh ở backend là `uv run --locked python -X utf8 -m pytest -q --tb=short api/tests/test_catalog_integrity.py`. Đạt 4/4 ca đổi manifest, nhật ký, JSON báo cáo và tệp bằng chứng, kiểm tra không ghi exposure và đọc lại sau phục hồi. Đã sửa fixture dùng đúng chủ kho đang mở. Bằng chứng tại .tmp/accept-c05e gồm before.json, red.log, catalog.log, plan.json và after.json. HEAD 3499975915e5bd2c7b7524f6546f927cdbee4fc9 có thay đổi ngoài HEAD.

Việc kiểm lại toàn lượt làm tăng chi phí đọc. Số đo T15 cũ chưa đại diện bản sửa. Khi tiếp tục, cùng reviewer kiểm lại T02b, phạm vi còn thiếu và đánh đổi tải. Chỉ đo tập trung phần phân trang thay đổi, kiểm bản đóng gói mới trước bàn giao. Chưa chuyển dịch vụ, chưa mở dữ liệu M.4. Không dùng ZIP trước sửa để nghiệm thu.
