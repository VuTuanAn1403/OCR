# Biên bản nghiệm thu GĐ1 · Đọc đúng hồ sơ và phục hồi an toàn

**Ngày 21/12/2026 · Đã nghiệm thu GĐ1 trong phạm vi ứng dụng hiện tại và kho tổng hợp ngoại tuyến.** Người dùng phê duyệt hoàn tất biên bản và nghiệm thu. Dừng tại GĐ1. Chưa cho phép migration dữ liệu thật, chuyển kho, phát hành hoặc triển khai GĐ2.

## 1. Quyết định nghiệm thu

Biên bản tổng hợp các đợt từ kiểm toán GĐ1.0 đến bản cuối của công cụ tạo kho ứng viên. Các kết luận tạm dừng trong tài liệu từng đợt mô tả thời điểm đó. [Lộ trình](07_REFACTOR_ROADMAP.md) và [ma trận kiểm thử](08_TEST_AND_ROLLBACK_PLAN.md) là căn cứ phân định phạm vi.

| Nội dung | Kết quả và bằng chứng |
|---|---|
| GĐ1.0–1.1 · Đối soát | Từ [phát hiện F1, F2](../FIRST_TEAM_OPERATION.md), đã có [đối soát từng lượt và thử trong RAM](PHASE_1_1_RECONCILIATION.md). Phân biệt lượt đóng, lượt đủ điều kiện kiểm tiếp và lượt phải chặn. |
| T01 · Chọn đúng hồ sơ | [GĐ1.2](PHASE_1_2_F2.md) và [điều hướng](../../tests/e2e/navigation.spec.cjs) kiểm liên kết sai, ID hợp lệ ở lượt khác, từ chối truy cập, đổi người và A → B → A. Dashboard v1 trả danh sách đầy đủ. Chưa có phép thử ID nằm ngoài trang của API phân trang. Giữ điều kiện này khi thay hợp đồng danh sách. |
| T02a–b · Công bố và phục hồi | [GĐ1.3](PHASE_1_3_PUBLICATION.md) kiểm gián đoạn, mở lại hai lần và chặn dữ liệu không khớp giữa SQLite, manifest, hồ sơ và bản xuất. [Các ca phục hồi](../../backend/api/tests/test_publication.py) và [kiểm bản xuất](../../backend/api/tests/test_publication_exports.py) thuộc bộ backend cuối. |
| T03 · Quyền ghi và lịch sử | [GĐ1.4](PHASE_1_4_SQLITE.md) kiểm chủ kho và gián đoạn khởi tạo 001. [Kiểm thử sao lưu](../../backend/api/tests/test_backup.py) và [kiểm thử kho ứng viên](../../backend/api/tests/test_closures.py) kiểm nguồn bất biến, phục hồi vào hai đích, giữ lịch sử và chạy lại không thêm dấu trùng. |
| T07 · Phần quyền đọc của GĐ1 | [Kiểm soát người xem](../../backend/api/tests/test_client_access.py), [sửa P1](PHASE_1_5_P1.md) và [E2E cuối GĐ1.5](PHASE_1_5_E2E.md) kiểm SHA lặp, giới hạn dữ liệu chấm mù, ZIP, phân công, exposure và đọc đồng thời. Nháp, tự lưu và phát lại lệnh tương lai nằm ngoài đợt này. |
| Công cụ ngoại tuyến | [prepare-closures](../../backend/api/src/report_app/closures.py) và [CLI](../../backend/api/src/report_app/cli.py) chỉ tạo đích mới từ snapshot có SHA-256 manifest được chỉ định. Đã xác minh trên kho tổng hợp. Không có bước tự chuyển cấu hình dịch vụ. |

**Giới hạn quyết định.** Nghiệm thu áp dụng cho chức năng đang có trên schema 001. Không coi kịch bản phân trang chưa có, thử trên kho thật, kiểm mất điện, ổ mạng, cách ly mọi CLI ngoài giao thức khóa hay CI từ xa là đã đạt. Không có kết luận mới về OCR, GPU hoặc độ chính xác mô hình. Không dùng kết quả phần mềm để tự công nhận lượt lịch sử nào.

## 2. Bản kiểm tra và kết quả cuối

Nền Git `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Trước khi lập biên bản, `git status --short` có 42 tệp tracked đã đổi (+2498/−1187), 38 mục mới, staged rỗng. Chỉ HEAD chưa đủ tái tạo bản chạy. Không stage, commit hoặc push. Lưu ý cảnh báo khoảng trắng tại hai spec dashboard và tabs đã ghi trong [kế hoạch](MIGRATION_PLAN.md).

Reviewer độc lập cũ kết luận **APPROVE cho công cụ tạo kho ứng viên ngoại tuyến**. Reviewer kiểm ba tệp và hai log, không chạy lại hay kiểm riêng `rehearsal.json`. Lead đối chiếu lại các bằng chứng sau trong lượt nghiệm thu, không chạy lại ứng dụng hoặc mở SQLite. Không tạo ID mới.

| Tệp | Tiền tố SHA-256 đã khớp |
|---|---|
| `backend/api/src/report_app/closures.py` | `5e6f6f01afec` |
| `backend/api/src/report_app/cli.py` | `b6d19f0a3784` |
| `backend/api/tests/test_closures.py` | `370359ac7058` |

Hai lỗi ở dữ liệu thử đã được sửa trước khi chạy. Lượt thứ hai dùng kết quả phân tích hoàn tất thay cho lượt hủy. PDF nằm trong kho tổng hợp được ghi đường dẫn tương đối nên số tham chiếu ngoài dự kiến bằng 0.

Bằng chứng chạy cục bộ Windows nằm trong `.tmp/gd1-finish-7d96/`. Mỗi lệnh kiểm thử dưới đây đã kết thúc với mã 0.

| Nhóm | Kết quả | Bằng chứng |
|---|---|---|
| Ruff check và format --check | Đạt, 66 tệp đúng định dạng | Đầu ra phiên kiểm backend |
| Pytest riêng `api/tests/test_closures.py` | 10 đạt trong 5,43 giây | `focus.log` · `ed255318bdb9` |
| Pytest toàn backend, `-p no:cacheprovider -x -q --tb=short` | 278 đạt trong 93,36 giây, một cảnh báo Starlette về httpx. Đã gồm 10 ca trên. | `backend.log` · `30a5ff3ec63b` |
| `npm.cmd test -- --max-failures=1` | 17/17 đạt trong 48,8 giây, bỏ qua 0 | `all.log` · `bd666d7e8dd0` |
| Diễn tập độc lập với kho vận hành | Nguồn giữ nguyên, lịch sử được bảo toàn, hoàn tác khớp | `rehearsal.json` · `b00f94f56fce` |

## 3. Diễn tập, điều kiện dừng và hoàn tác

Kho tổng hợp có 17 tệp trong bản sao lưu, 2 PDF, 2 lượt, 4 hồ sơ, 4 quyết định, 2 phân công mù, 1 phân xử và 0 tham chiếu ngoài. Lượt `first` thiếu dấu đóng, `second` đã đóng. Khi thử trong RAM, số dấu thêm lần đầu và khi lặp lại lần lượt là 1/0 và 0/0. Cả hai đều xác minh được rollback. Kho ứng viên chỉ thêm dấu cho `first`, không còn lượt chờ. Bản sao lưu và nguồn giữ nguyên từng tệp, đích hoàn tác khớp bản phục hồi ban đầu.

| Sao lưu | Xác minh | Phục hồi | Tạo ứng viên | Hoàn tác |
|---:|---:|---:|---:|---:|
| 0,1325 s | 0,0369 s | 0,1184 s | 0,1862 s | 0,1167 s |

Mẫu lớn nhất sau các bước là 1 003 828 byte. Chưa đo đỉnh tức thời hay quy mô vận hành. Không lấy các thời gian này làm cam kết thời gian phục hồi kho thật.

[Kế hoạch migration và hoàn tác](MIGRATION_PLAN.md) vẫn áp dụng cho các điều kiện trước khi chuyển kho. So với mốc lập kế hoạch, đã có công cụ tạo bản ứng viên độc lập. Chưa phê duyệt chạy trên dữ liệu thật. Cần kiểm riêng căn cứ từng lượt, quyền theo SHA, nguồn ngoài và tệp mồ côi, khóa mọi đường ghi kể cả GET có tác dụng ghi, dung lượng, sao lưu cùng mốc, phục hồi thử, chặn truy cập trực tiếp từ bản cũ và cửa sổ hoàn tác.

Nếu có sai lệch, giữ nguyên nguồn và cách ly bản ứng viên. Sau khi chuyển kho chỉ quay về nguồn đã xác minh khi chứng minh không phát sinh ghi mới. Nếu đã có ghi hoặc chưa rõ, dừng ghi, bảo toàn cả hai kho và đối soát từng sự kiện. Không ghi đè lịch sử hoặc tự hạ schema.

## 4. Đối soát phần tăng token

**Kết luận.** Trong 62 389 input chưa cache tăng giữa phản hồi 45 và 52, riêng lần đầu gọi lại reviewer chiếm 56 390, tương đương 90,38%. Cả hai phản hồi reviewer chiếm 60 666 (97,24%). Lead dùng 1 723. Kiểm thử độc lập không phát sinh thêm phản hồi trong khoảng này.

| Phần tăng từ phản hồi 46 đến 52 | Lượt | Input | Đã cache | Chưa cache | Output |
|---|---:|---:|---:|---:|---:|
| Lead | 5 | 522 222 | 520 499 | 1 723 | 592 |
| Reviewer, lần đầu trở lại | 1 | 73 157 | 16 767 | 56 390 | 186 |
| Reviewer, lần tiếp theo | 1 | 76 074 | 71 798 | 4 276 | 237 |
| **Tổng tăng** | **7** | **671 453** | **609 064** | **62 389** | **1 015** |

Reviewer dùng lại đúng thread, cùng phiên và cùng model. Lúc 15 giờ 42 phút 51 giây UTC+7 tỷ lệ cache là 99,71% (72 213/72 425). Sau khoảng cách 39 phút 17,657 giây giữa hai phản hồi, tổng input chỉ tăng 732 nhưng số đã cache giảm 55 446, còn 22,92%. Phản hồi kế tiếp đạt 94,38%. Lần quay lại đầu của Lead cũng có 48 023 token chưa cache sau khoảng cách 24 phút 44,317 giây. Phần này đã nằm trong 93 586 trước review.

**Nguyên nhân đo được là mức tái sử dụng cache giảm mạnh khi tiếp tục ngữ cảnh dài.** Không có ID reviewer mới. Không thấy sự kiện nén ngữ cảnh reviewer trong khoảng đối chiếu. Log không cho biết cơ chế phía máy chủ làm giảm cache. Không thể khẳng định hết hạn sau một số phút cố định hay quy nguyên nhân cho việc đọc diff.

**Vì sao vượt trần.** Trước review chỉ còn 26 414 input chưa cache. Riêng phản hồi đầu reviewer đã vượt phần còn lại 29 976. Lead đã đánh giá thấp chi phí nạp lại ngữ cảnh khi giới hạn phần đọc mới. Lần sau, nếu không thể bảo đảm cache, dùng quy mô input gần nhất của người được gọi cộng phần kiểm và bàn giao để dự phòng. Nếu không đủ, dừng trước khi gọi và báo khoản thiếu. Đây là khuyến nghị, không thay chính sách hoặc điều chỉnh sổ cũ.

## 5. Sổ chi phí và phạm vi thống kê

Tính theo [audit_agent_usage.py](../../backend/scripts/audit_agent_usage.py) cho ba log hiện có. Lọc thời gian UTC từ `2026-12-21T09:14:48.041Z` đến trước `2026-12-21T09:24:54.961Z`, ghép đúng thread, khử trùng theo cặp thread và phản hồi. Không cộng bộ đếm tích lũy, không cộng riêng reasoning. Đối chiếu lại bằng cách trừ các bản ghi của nhiệm vụ bổ sung khỏi tập bản ghi từ mốc đầu. Hai cách cho cùng 53 phản hồi.

| Mốc sổ hoàn thiện GĐ1 | Input chưa cache | Output |
|---|---:|---:|
| 45 phản hồi trước review | 93 586 | 10 574 |
| 52 phản hồi tại STOP | 155 975 | 11 589 |
| Trả lời cuối sau mốc STOP | +495 | +715 |
| **Chốt sổ 53 phản hồi** | **156 470** | **12 304** |

Sổ critical vẫn giữ trần 120 000/35 000. Chênh lệch tại STOP là 35 975 input chưa cache. Tính cả trả lời cuối là **36 470 vượt trần**. Không dùng ngân sách bổ sung bù ngược. Cơ cấu cuối sổ gồm Lead 82 333/9 354, kiểm thử 13 471/2 527 và reviewer 60 666/423.

| Phạm vi đã ghi nhận trước lượt nghiệm thu | Input chưa cache | Output |
|---|---:|---:|
| Bốn sổ GĐ1.5 theo [bảng chi phí](MIGRATION_PLAN.md) | 694 179 | 106 307 |
| Lập kế hoạch, đủ 16 phản hồi | 24 374 | 8 721 |
| Hoàn thiện GĐ1, đủ 53 phản hồi | 156 470 | 12 304 |
| **Tổng sáu sổ chuyển tiếp** | **875 023** | **127 332** |

Đây là tổng các sổ chuyển tiếp từ GĐ1.5, không đại diện cho chi phí từ đầu GĐ1. AI.5 (sổ cục bộ) ghi riêng GĐ1.4 là 183 722/37 690. Không giả định chi phí bằng 0 cho các đợt thiếu số liệu. Giữ nguyên sổ gốc và các ngoại lệ đã ghi.

Ngân sách bổ sung lần này chỉ dùng cho hồ sơ nghiệm thu và đối soát token. Người dùng không ấn định con số, Lead chọn mức standard 40 000/10 000 theo [chính sách](../ai/TEAM_POLICY.md), không mở thêm ID. Sổ riêng `.tmp/gd1-accept-7d96.json` bắt đầu tại 09:24:54.961 UTC ngày 21/12/2026. Bằng chứng đã bỏ ID và nội dung hội thoại nằm ở `.tmp/gd1-accept-7d96/usage-evidence.json`, SHA-256 bắt đầu `169e05552b92`. Mọi chi phí của lượt này được tính riêng.
