# Nghiệm thu GĐ1.5 và kế hoạch migration DTI

> Cập nhật sau GĐ4. Đã có công cụ chuẩn bị dấu đóng trên bản sao và [quy trình tạo đích M.4](M4_CUTOVER.md). Xem [trạng thái diễn tập](M3_PREFLIGHT.md) trước khi thao tác. Các nhận định về công cụ bên dưới thuộc mốc lập kế hoạch.


> Cập nhật sau [nghiệm thu GĐ1](PHASE_1_COMPLETION.md). Công cụ tạo kho ứng viên ngoại tuyến đã được kiểm trên dữ liệu tổng hợp. [Kế hoạch M.3](M3_REHEARSAL_PLAN.md) nêu điều kiện diễn tập trên bản sao dữ liệu thật. Các giới hạn và dự toán M.1 dưới đây thuộc thời điểm lập kế hoạch ban đầu.

Ngày 21/12/2026 · Người dùng đã nghiệm thu GĐ1.5. **Dừng trước migration.** Chưa cho phép ghi kho vận hành, diễn tập trên dữ liệu thật, chuyển kho hay phát hành.

## 1. Phạm vi đã nghiệm thu

[Review ban đầu](PHASE_1_5_FINAL_REVIEW.md) → [sửa P1](PHASE_1_5_P1.md) → [E2E và review cuối](PHASE_1_5_E2E.md). Ghi nhận phê duyệt của người dùng đối với GĐ1.5. Cùng reviewer độc lập đã rà các bản sửa P1, đọc lặp và ca tabs. Reviewer chưa rà kế hoạch này hoặc một công cụ ghi migration.

**VERIFIED trên bằng chứng cục bộ.** Đã đọc lại các log trong `.tmp/gd15-e2e-7d96/` và đối chiếu SHA-256 với biên bản. Không chạy lại ứng dụng trong lượt lập kế hoạch.

| Phép kiểm đã chạy trước đó | Bằng chứng | Kết quả |
|---|---|---|
| Pytest toàn backend | `full.log` | 268 đạt, một cảnh báo Starlette |
| Playwright tabs và blind, ba lượt trên cùng kho tổng hợp | `tabs3.log` | 6/6, không bỏ qua |
| Toàn bộ E2E | `tabs-final3.log` | 17/17, không bỏ qua |

Nền Git `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Trước ghi tài liệu có 42 tệp tracked đã đổi (+2481/−1187), 36 mục mới theo `git status --short`, staged rỗng. `git diff --cached --check` đạt. `git diff --check` còn báo khoảng trắng tại dashboard.spec.cjs và tabs.spec.cjs. Cần đóng gói đủ tệp mới và xác định bản chạy bằng hash, chỉ HEAD chưa đủ.

Dấu vết cục bộ ở `.tmp/gd15-migration-plan-7d96/sha256.json`. Các tiền tố đã đối chiếu gồm backup.py `b5ddea64dd0c`, blind/__init__.py `bcacade29b4d`, blind/archive.py `dd325a7ab68d`, test_backup.py `f5caa031a003`, access.py `d9042535a2d3`, services/__init__.py `68225f2000cf`, test_client_access.py `8290034bf601` và tabs.spec.cjs `98a4f4104b30`. Bằng chứng không bao gồm CI từ xa, độ chính xác OCR hay trạng thái dữ liệu vận hành.

## 2. Quyết định và điều kiện an toàn

Theo [lộ trình GĐ1](07_REFACTOR_ROADMAP.md) và [R03](04_DATABASE_DESIGN.md), phạm vi đề xuất là xử lý lượt lịch sử thiếu dấu `closed_runs.id` trên [schema 001](../../backend/api/migrations/001_init.sql) (`e1fe32c3574b`). Phải xác nhận nhu cầu bằng kiểm kê. Nếu không có lượt thiếu dấu, kết thúc với 0 thay đổi. Không suy ra cần nâng schema, di chuyển DB OCR, tạo lại JSON, cấp lại ZIP hay tính lại điểm.

| Điều kiện | Kiểm tra tại thời điểm nghiệm thu | Điều kiện để đi tiếp |
|---|---|---|
| Phiên bản và quyền ghi | [Khởi tạo](../../backend/api/src/report_app/persistence/__init__.py) có thể bật WAL và chạy SQL 001. [CLI](../../backend/api/src/report_app/cli.py) có kiểm hợp đồng `dti-1.5`. | Khóa phiên bản, xác nhận chỉ một chủ kho. Chặn trực tiếp CLI cũ, API ghi, GET ghi exposure, worker, job, lịch chạy và công cụ đồng bộ. Kiểm quyền hệ tệp riêng, không dựa vào chuỗi phiên bản. |
| Dạng dữ liệu | [is_supported](../../backend/api/src/report_app/reconciliation/trial.py) so toàn bộ schema với 001. [Kiểm kê](../../backend/api/src/report_app/backup.py) kiểm toàn vẹn và khóa ngoại. | Chưa kiểm kho thật. Dừng nếu schema lạ, integrity_check khác ok, có lỗi khóa ngoại, job RUNNING/QUEUED, WAL/SHM/journal còn lại hoặc công bố dang dở. Không xóa tệp phụ để vượt kiểm tra. |
| Sao lưu và phục hồi | [Test trên kho giả](../../backend/api/tests/test_backup.py) bao gồm phục hồi biệt lập, nguồn bận, bản sao bị sửa, phân công mất liên kết và ZIP sai. | Phải có bản sao cùng mốc DB và tệp, kiểm lại độc lập, phục hồi thành công vào đích mới. Xác nhận dung lượng cho các bản đồng thời, vùng tạm và dự phòng trước sao lưu. |
| Dữ liệu ngoài kho | `external_references` đếm tham chiếu ngoài, không bảo đảm đã sao lưu nội dung đích. Có thể còn ZIP chưa đăng ký nếu dừng giữa đổi tên và commit. | Kiểm kê riêng nguồn ngoài, quyền đọc và hash. Không theo đường dẫn lạ. Đối chiếu hai chiều tệp và đăng ký. Cách ly sai lệch để điều tra, không tự xóa hoặc nối lại. |
| Đối soát và ghi | [reconcile](../../backend/api/src/report_app/reconciliation/__init__.py) chỉ đọc ngoại tuyến. [rehearse](../../backend/api/src/report_app/reconciliation/trial.py) chỉ thử trong RAM. | **Chặn ghi thật.** Chưa có lệnh CLI áp dụng dấu đóng bền vững đã kiểm duyệt. Không dùng init, serve, SQL thủ công hoặc sửa bản sao lưu để thay thế. |
| Vận hành | Chưa xác định đích, người giữ khóa, dung lượng, khoảng dừng, thời gian khôi phục hoặc quyền truy cập kho thực. | Chủ dữ liệu chốt danh mục, nơi lưu được bảo vệ, người thao tác và người kiểm độc lập, giờ dừng, hạn chuyển sang hoàn tác và thời gian phục hồi tối đa. Không chấp nhận mất quyết định đã ghi nhận. |

## 3. Trình tự đề xuất sau khi được phê duyệt riêng

**Bước kế tiếp chỉ diễn tập ngoại tuyến.** Các mẫu sau mô tả giao diện CLI đã kiểm tra tĩnh, chưa chạy. Bắt đầu với kho tổng hợp 001 đã dừng. Chỉ dùng bản sao thật khi có ủy quyền cụ thể. Các đích mới phải chưa tồn tại, tách nhau, không lồng vào kho, ngoài `backend/data`, thư mục cha hợp lệ, không liên kết chuyển hướng. Không dùng đường dẫn mặc định.

~~~text
report-app --client-contract dti-1.5 backup --data-root <nguồn-đã-dừng> --destination <snapshot-mới>
report-app --client-contract dti-1.5 verify-backup --snapshot <snapshot>
report-app --client-contract dti-1.5 restore --snapshot <snapshot> --destination <kho-thử-mới>
report-app reconcile --data-root <kho-thử> --run-id <id> --dry-run
report-app reconcile --data-root <kho-thử> --run-id <id> --trial
~~~

1. **Chốt mốc.** Người vận hành kiểm đủ điều kiện ở mục 2. Lưu mã bản chạy, giờ UTC, người thực hiện, trạng thái chủ kho, số lượng, tập ID, revision, thứ tự sự kiện và hash nội dung. Giữ riêng hash manifest đã xác nhận ngoài snapshot. Khóa quyền sửa bản gốc. Không đưa raw log hoặc hồ sơ riêng vào Git.
2. **Chứng minh khả năng phục hồi.** So mã thoát 0 và `status=ok` của ba lệnh đầu, đối chiếu `files`, `counts`, `pending_runs` và `external_references`. Đối chiếu lại DB, cây tệp và hash bằng manifest. So phân công, liên kết báo cáo, SHA, ZIP, phiếu, phân xử, exposure, trọng số, xuất tệp, job và biên nhận nếu có. Kiểm cả dữ liệu thiếu JSON, ZIP tráo, nguồn bận và đích đã có trên fixture âm riêng. Sai lệch nào chưa giải thích được đều dừng.
3. **Phân loại toàn bộ lượt** trên kho thử đã phục hồi. `closed` giữ nguyên. `blocked`, lỗi đọc, mã thoát khác 0 hoặc `issues` khác rỗng thì dừng, lưu nguyên chứng cứ. `eligible` chỉ là ứng viên. So tập ứng viên với `pending_runs`, yêu cầu căn cứ hoàn tất từng lượt, kể cả lượt hủy. Phải kiểm quyền hiển thị theo SHA trước khi cho lượt xuất hiện trở lại.
4. **Thử trong RAM.** Kỳ vọng `first_inserted=1` cho ứng viên, bằng 0 cho đối chứng đã đóng. `second_inserted=0`, `preserved=true` và `rollback_verified=true`. Hash nguồn và bản phục hồi phải không đổi. Đo thời gian phục hồi và dung lượng đỉnh, so với cửa sổ bảo trì. Báo cáo từng lượt, không gộp lỗi vào tổng đạt.
5. **Trước bất kỳ lần ghi nào**, cần một thay đổi được duyệt riêng cho công cụ áp dụng. Ràng buộc danh sách ID được duyệt với hash nguồn và bản chạy. Lấy cả khóa thư mục và DB, kiểm lại điều kiện ngay trước ghi, bảo đảm giao dịch nguyên tử cho tập đã duyệt, chạy lại an toàn và có chứng cứ kết quả. Kiểm thử ngắt trước/sau commit, hai chủ kho, nguồn đổi sau khi duyệt và phát lại trên bản sao dùng một lần. Reviewer độc lập phải xác nhận công cụ và bằng chứng. Xin phép riêng trước khi ghi hay chuyển kho.
6. **Tiêu chí chuyển kho về sau.** Giữ nguồn cũ nguyên vẹn, dùng bản ứng viên riêng và vẫn khóa ghi nghiệp vụ. Chỉ chấp nhận tập dấu mới bằng chính xác tập đã duyệt, không mất dấu cũ, mọi bảng nghiệp vụ và tệp nội dung bất biến, toàn vẹn và khóa ngoại đạt, chạy lại thêm 0 dòng. So hash vật lý trước/sau các bước chỉ đọc, so dữ liệu logic khi DB đã đổi. Kiểm T03, T14a–b theo [kế hoạch kiểm thử](08_TEST_AND_ROLLBACK_PLAN.md), gồm client cũ, phân quyền và chấm mù. Kiểm thử có tác dụng ghi trên bản thử khác. Chỉ chuyển cấu hình khi đã xác nhận đường quay về và có người duyệt mở ghi.

## 4. Hoàn tác và tiêu chí dừng

- **Trước chuyển kho** hoặc khi không chắc commit đã xảy ra, giữ khóa ghi, cô lập bản ứng viên, lưu log và hash. Đọc lại trạng thái thay vì chạy lại mù. Xác minh nguồn cũ so với mốc đã chốt. Không sửa, xóa hoặc phục hồi đè.
- **Đã chuyển, chưa nhận ghi mới** và chứng minh được không có thay đổi nghiệp vụ, dừng toàn bộ kết nối. Trỏ backend tương thích về nguồn cũ còn nguyên hoặc bản phục hồi mới đã xác minh từ snapshot. Kiểm lại quyền, tập ID, lịch sử, tệp và khóa trước khi mở. Không chạy CLI cũ trực tiếp. Nếu không có đường đọc an toàn, tiếp tục dừng dịch vụ.
- **Đã có ghi mới hoặc chưa chứng minh được trạng thái**, dừng ghi ngay, bảo toàn cả hai kho, tệp phát sinh, nhật ký và biên nhận. Không đổi về snapshot cũ làm mất lịch sử. Đối soát chênh lệch từng sự kiện trên bản sao, kiểm chống ghi trùng và xin duyệt phương án phục hồi riêng. Chỉ mở khi không mất lịch sử và có xác nhận độc lập.
- Dừng ngay khi thiếu chứng cứ, lệch hash, phát hiện lộ dữ liệu chấm mù, khóa không độc quyền hoặc thời gian còn lại không đủ cho phục hồi đã đo. Ghi thời điểm dừng, người quyết định, vị trí bản sao được kiểm soát, thời điểm kiểm lại và kết quả.

## 5. Chi phí giữ nguyên và đề xuất bước kế tiếp

Đơn vị là token. Sổ E2E chốt trước `2026-12-21T08:46:34.532Z`, dùng cùng hàm audit, cùng hai log rồi trừ đúng phần Lead của nhiệm vụ lập kế hoạch bắt đầu từ mốc này. Reviewer không hoạt động trong lượt lập kế hoạch. Giữ cả mốc bàn giao 67 726/17 311 và phần kết thúc 600/562, không cộng mốc bàn giao hai lần.

| Sổ đã dùng | Input chưa cache | Output |
|---|---:|---:|
| GĐ1.5 ban đầu | 252 017 | 43 655 |
| Sửa sau review và tiếp tục | 269 642 | 21 397 |
| Review cuối và P1 | 104 194 | 23 382 |
| E2E gồm sửa tabs, đủ 71 phản hồi | 68 326 | 17 873 |
| **Cộng bốn sổ trước lập kế hoạch** | **694 179** | **106 307** |

Không sửa sổ cũ, không xóa phần vượt trần. Lượt nghiệm thu và soạn tài liệu theo dõi riêng bằng `.tmp/gd15-migration-plan-7d96.json`, Lead dùng mức standard làm mốc kiểm soát nội bộ, không mở ID mới. Trước ghi tài liệu lúc 15 giờ 49 phút 19 giây UTC+7 đã dùng 22 129 input chưa cache, 5 771 output. Tài khoản 5 giờ 75%, REVIEW_ONLY.

**Đề xuất chưa cấp** cho một đợt diễn tập an toàn dữ liệu biệt lập, mức critical theo [chính sách](../ai/TEAM_POLICY.md). Không gộp triển khai công cụ ghi, chạy trên kho thật hoặc chuyển kho. Trần 120 000 input chưa cache và 35 000 output, gồm cả khởi tạo, cache lạnh và review. Đề xuất Lead, một người kiểm thử độc lập và tái sử dụng reviewer nếu còn khả dụng. Tối đa một ID mới theo đề xuất, chỉ sau khi được phép và kiểm ngân sách.

| Phần việc | Input chưa cache | Output |
|---|---:|---:|
| Chốt bản chạy, kiểm điều kiện và kiểm kê fixture | 18 000 | 5 000 |
| Diễn tập, ca lỗi, đo phục hồi và đối soát | 42 000 | 12 000 |
| Review độc lập | 24 000 | 7 000 |
| Xác minh và bàn giao | 18 000 | 5 250 |
| Dự phòng đến trần, không mặc định sử dụng | 18 000 | 5 750 |
| **Trần đề xuất** | **120 000** | **35 000** |

Kiểm lại cửa sổ tài khoản và sổ trước khi khởi động, mỗi lần giao và mỗi lần đổi pha. Phải đủ điều kiện cho cả đợt diễn tập. Mốc 65% token hoặc 75% tài khoản giới hạn review, 85% bàn giao, 95% dừng. Dự kiến bắt đầu review ở khoảng 50% trần. Đặt mục tiêu hoàn tất trước 85%, bắt đầu bàn giao sớm nếu chi phí tăng. Không tự chuyển phần dư sang lần ghi thật. Đầu ra cần có báo cáo từng lượt, thời gian và dung lượng đo được, bằng chứng phục hồi, kết quả review và quyết định dừng hoặc đề nghị bước kế tiếp.
