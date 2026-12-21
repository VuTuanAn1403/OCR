# M.3 · Kế hoạch diễn tập migration trên bản sao dữ liệu thật

Ngày 21/12/2026 · Sau [nghiệm thu GĐ1](PHASE_1_COMPLETION.md) · Kế thừa [phương án hoàn tác](MIGRATION_PLAN.md)

**Quyết định hiện tại — chỉ phê duyệt lập kế hoạch. Chưa đủ điều kiện chạy M.3.** Chưa nhận hoặc mở bản sao dữ liệu thật. Không lấy snapshot từ kho vận hành, không đổi cấu hình dịch vụ, không triển khai GĐ2. Mọi thao tác trong quy trình dưới đây là dự kiến cho một lần diễn tập được duyệt riêng.

## 1. Mục tiêu và giới hạn

Chứng minh có thể bổ sung đúng các dấu `closed_runs.id` đã được chủ dữ liệu xác nhận trên **một kho ứng viên mới**, giữ nguyên mọi lịch sử khác, chạy lại không thêm dòng và khôi phục được trạng thái trước diễn tập. Chỉ áp dụng schema SQLite 001. Không nâng schema, tạo lại hồ sơ, sửa PDF, thay ZIP, chạy OCR, chấm lại hoặc phát hành.

Đầu vào duy nhất là một snapshot `dti-backup-1` đã được cấp phép, tách biệt với kho đang dùng. M.3 không bao gồm khâu truy cập kho vận hành để tạo snapshot. Nếu chưa có snapshot phù hợp, ghi rõ thiếu đầu vào và dừng. Không dùng bản chép riêng tệp SQLite đang mở. Không lấy chính manifest đi kèm làm bằng chứng duy nhất về nguồn gốc.

Kết quả được phép là **đạt trên bản sao**, **không có lượt cần bổ sung**, **chưa đánh giá đủ** hoặc **dừng vì sai lệch**. Kể cả khi đạt, không chuyển kho, không cho phép ghi nghiệp vụ và không tự mở M.4.

## 2. Những gì đã kiểm tra khi lập kế hoạch

Kiểm tra tĩnh, không gọi CLI ứng dụng. Nền `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9` có thay đổi chưa commit. Đối chiếu lại dấu vết GĐ1, gồm tệp mới. Danh sách hash cục bộ nằm tại `.tmp/m3-plan-7d96/sha256.json`, tiền tố SHA-256 của danh sách là `42725986ec3c`.

| Hạng mục | Kết quả và giới hạn |
|---|---|
| [CLI](../../backend/api/src/report_app/cli.py) và [tạo ứng viên](../../backend/api/src/report_app/closures.py) | Khớp bản nghiệm thu `b6d19f0a3784` và `5e6f6f01afec`. Bản khác so với kế hoạch cũ là CLI đã thêm `prepare-closures`. Lệnh yêu cầu snapshot, hash manifest, đích mới và từng ID. Không tự chuyển cấu hình. |
| [Sao lưu và phục hồi](../../backend/api/src/report_app/backup.py) | `b5ddea64dd0c`. Kiểm bố cục, hash, DB, job, liên kết tệp và ZIP. Từ chối đích lồng trong kho hoặc đã tồn tại. `external_references` là số tham chiếu ngoài, không chứng minh các nguồn ấy đã được bảo toàn. |
| [Schema](../../backend/api/migrations/001_init.sql) và [thử trong RAM](../../backend/api/src/report_app/reconciliation/trial.py) | `e1fe32c3574b` và `294875dc8207`. So schema chính xác, kiểm giao dịch, lịch sử, rollback và hai lần áp dụng trên SQLite trong bộ nhớ. Cần RAM cho bản DB và phần xử lý kèm theo. |
| [Đối soát](../../backend/api/src/report_app/reconciliation/__init__.py) và [kiểm hồ sơ](../../backend/api/src/report_app/reconciliation/records.py) | Đối soát dùng kết nối chỉ đọc ngoại tuyến. Lượt đã đóng có lỗi hoặc từng hủy có thể hợp lệ trong sao lưu nhưng bị chặn khi kiểm như ứng viên mới. Phân loại theo mục 4 trước khi chạy. |
| Môi trường tham chiếu | Windows, Python 3.11.16, SQLite 3.53.1, có tệp chạy `report-app` trong môi trường ảo. Ổ workspace còn khoảng 23,6 GiB lúc kiểm tra. Chưa biết dung lượng snapshot, RAM khả dụng, ổ riêng hoặc thời gian phục hồi thực tế. Không coi workspace là nơi lưu dữ liệu thật. |
| Kiểm thử đã có | GĐ1 đạt 278 kiểm thử backend và 17 E2E trên kho tổng hợp. Đã phục hồi và hoàn tác mẫu 4 hồ sơ. Kết quả này không xác định thời gian hay dung lượng M.3. |

## 3. Điều kiện bắt buộc trước khi nhận dữ liệu

Tất cả điều kiện dưới đây **chưa được xác nhận cho bản sao thật**. Người điều phối ghi người chịu trách nhiệm và bằng chứng tại mục 7. Thiếu một điều kiện thì chưa chạy.

| Người chịu trách nhiệm | Điều kiện đạt |
|---|---|
| Chủ dữ liệu | Duyệt riêng mục đích, mốc chụp, phạm vi dữ liệu, người được đọc và ghi bản thử, hạn lưu, cách xử lý sau thử, giờ kết thúc và thời gian khôi phục tối đa. Mục tiêu mất dữ liệu bằng 0 so với mốc chụp. |
| Người bàn giao | Có mã snapshot, nguồn tạo, phiên bản, bằng chứng DB và tệp cùng mốc, kho nguồn đã ngừng ghi an toàn lúc chụp, số lượng đối chứng và SHA-256 đầy đủ của `manifest.json` chuyển qua kênh tin cậy riêng. |
| Vận hành | Máy thử ngoại tuyến, ổ cục bộ được bảo vệ, chỉ cấp quyền cần thiết. Không gắn kho thật, không có ổ chia sẻ hoặc thư mục đồng bộ, không tự chạy dịch vụ, job hay CLI cũ. Snapshot gốc chỉ đọc. Vùng ghi và vùng tạm nằm ngoài repo và ngoài `backend/data`. Tách tài khoản vận hành khỏi người đối chiếu. |
| Người thực hiện | Đối chiếu hash gói thực thi và mã đã duyệt, đúng Python, SQLite và hợp đồng `dti-1.5`. Chạy thử lệnh, kiểm đường dẫn, quyền tạo tệp, khóa và đổi tên không ghi đè trên dữ liệu giả trước. Xác nhận đường dẫn tuyệt đối không chồng lấn, không link, junction, hard link hay đường dẫn quay về kho thật. |
| Người kiểm độc lập | Xác nhận bằng chứng nguồn, danh sách ứng viên, căn cứ hoàn thành và quyền hiển thị sau đóng theo từng SHA. Chốt trước cách kiểm lịch sử, phương án dừng và ngân sách còn lại. Không chuyển hồ sơ, tên người chấm, đường dẫn thật hoặc log thô cho mô hình hay lên Git. |

**Dung lượng.** Đặt S là dung lượng cần cấp phát cho một cây kho đã giải nén, D là dung lượng DB. Nếu giữ đồng thời các bản ở mục 4, ngoài snapshot đầu vào cần chỗ cho năm cây gồm B, C, S1, C2 và R. Dự toán theo từng ổ với tổng dung lượng năm cây, phần tăng của DB, manifest, tệp tạm SQLite và WAL, nhật ký, dung lượng cách ly khi lỗi cùng dự phòng. Tính thêm snapshot đầu vào nếu chưa có trên ổ. Vùng staging của từng lệnh được đổi tên tại chỗ, đo cả đỉnh trong khi chạy. Đề xuất dự phòng ít nhất 20% trên ước tính đã tính vùng tạm, điều chỉnh theo số đo trước khi duyệt. Không coi `5 × S` là bảo đảm đủ chỗ. Nếu chưa ước lượng được D, dung lượng đỉnh, giới hạn RAM hoặc thời gian phục hồi thì dừng ở bước chuẩn bị.

**Bảo mật.** Cô lập cả thư mục tạm, lịch sử terminal, kết quả JSON và log lỗi. Lưu danh sách ID, hash đầy đủ và bằng chứng chi tiết trong vùng hạn chế quyền. Chỉ đưa số đếm, mã đối chiếu nội bộ đã ẩn danh, phiên bản, thời gian và kết luận vào báo cáo chia sẻ. Không gửi dữ liệu ra ngoài. Không tự xóa bản sao sau diễn tập.

## 4. Trình tự diễn tập đề xuất

Ký hiệu `S0` là snapshot đầu vào bất biến, `B` là kho đối chứng khôi phục từ S0, `C` là kho ứng viên, `S1` là snapshot của C, `C2` là bản kiểm chạy lại và `R` là kho hoàn tác mới từ S0. Mỗi đích phải chưa tồn tại, có thư mục cha hợp lệ và tách biệt. `H0` và `H1` là SHA-256 đầy đủ của từng manifest. Không dùng tiền tố hash làm tham số.

### A. Kiểm chứng đầu vào và lập đường cơ sở

1. So hash manifest với H0 từ người bàn giao trước khi đọc nội dung. Kiểm lại sau mỗi bước chính. Chạy `verify-backup` trên S0 rồi `restore` sang B. Cả hai phải trả mã 0, `status=ok` và khớp `files`, `counts`, `pending_runs`, `external_references`. Đối chiếu cây B và hash từng tệp với `S0/store`.
2. Dùng kết nối ngoại tuyến chỉ đọc, không mở ứng dụng. Kiểm schema 001, `integrity_check=ok`, `foreign_key_check` rỗng, không còn job RUNNING/QUEUED, WAL/SHM/journal hoặc công bố dang dở. Kiểm cả dấu khóa và tiến trình đang giữ khóa. Không xóa tệp phụ để vượt kiểm tra.
3. Ghi tập ID, dấu đóng, thứ tự và nội dung sự kiện, revision, lịch sử duyệt, exposure theo SHA, phân công, ZIP, phiếu, phân xử, trọng số, bản xuất và hash nguồn. Kiểm liên kết theo cả hai chiều. Thiếu JSON, sai SHA, ZIP mồ côi hoặc nguồn ngoài chưa được xác minh đều chặn. Không mở đường dẫn ngoài để tự tìm tệp.
4. Định nghĩa P là tập lượt chưa có dấu đóng. So P với `pending_runs`. Giữ nguyên các lượt đã đóng, kể cả lượt hủy hợp lệ đã có lỗi được lưu. Kiểm nhóm này bằng inventory, manifest và lịch sử. Không xóa dấu để thử lại. Chọn một lượt đã đóng hoàn chỉnh làm đối chứng nếu có.
5. Chạy `reconcile --dry-run` cho từng phần tử P. Chỉ lượt `eligible` có `issues=[]`, đầy đủ hồ sơ, căn cứ hoàn thành và quyền truy cập mới được đề xuất. Lượt hủy chưa có dấu, `blocked`, lỗi đọc hoặc trạng thái không giải thích được thì dừng và báo. Nếu P rỗng, ghi 0 thay đổi, bỏ bước tạo ứng viên, vẫn phục hồi R và kiểm hoàn tác. Không tự chọn ID thay thế.

### B. Kiểm trong RAM và tạo ứng viên

1. Thử `--trial` trên B theo từng ID đã kiểm, tuần tự. Kỳ vọng `first_inserted=1` cho ứng viên, 0 cho đối chứng đã đóng hoàn chỉnh, `second_inserted=0`, `preserved=true` và `rollback_verified=true`. Kiểm hash B trước và sau. Nếu không có đối chứng phù hợp, ghi rõ và kiểm chạy lại trên C2.
2. Chủ dữ liệu và người kiểm độc lập chốt tập A được phép xử lý, gắn với H0 và hash bản mã. A phải là tập con của P, không có ID trùng. Không tự coi toàn bộ P đã được duyệt. Nếu P khác rỗng nhưng A rỗng, dừng ở trạng thái chưa được phép tạo ứng viên.
3. Gọi `prepare-closures` từ S0 sang C, không dùng B hoặc S0 làm đích. Công cụ kiểm snapshot, lấy khóa trên bản tạm, ghi trong một giao dịch, kiểm lại sau commit rồi công bố đích mới. So `inserted = |A|`, `pending_runs = P trừ A` và tập dấu đóng mới bằng chính xác tập cũ hợp A. Đối chiếu lại độc lập, không chỉ dựa vào mã thoát.
4. Kiểm các bảng ngoài `closed_runs` không đổi theo dữ liệu logic, thứ tự, khóa và nội dung. Đối chiếu hash tệp nghiệp vụ, schema, khóa ngoại, lịch sử và quyền xem. Không yêu cầu hash SQLite của C giống B sau khi đã thêm dấu. Ghi hash DB của C, chỉ loại trừ tệp khóa đã biết khi so cây tệp.
5. Sau khi C đã dừng, sao lưu **chỉ C** thành S1. Đối chiếu và niêm phong H1, xác minh S1, chạy lại đúng A từ S1 sang C2. Phải thêm 0 dòng, giữ cùng dấu đóng và lịch sử như C. Chạy lại từ S0 sẽ tạo lại lần đầu, không chứng minh tính lặp an toàn.
6. Thực hiện hoàn tác theo mục 6 kể cả khi kết quả đúng. Đo thời gian bằng đồng hồ đơn điệu, dung lượng trống và RAM trước, trong và sau từng bước. Đo cả thời gian phục hồi và xác minh lại, không dùng số đo kho giả thay thế.

## 5. Mẫu lệnh để đối chiếu khi được phép

Đây là cú pháp mô tả, chưa chạy. Thay ký hiệu trong môi trường biệt lập đã phê duyệt. Lặp `--run-id` cho từng ID của A ở cả hai lần tạo ứng viên. Không dùng ký hiệu A làm ID chung. Không chạy tuần tự một cách tự động khi chưa kiểm kết quả từng bước.

~~~text
report-app --client-contract dti-1.5 verify-backup --snapshot <S0>
report-app --client-contract dti-1.5 restore --snapshot <S0> --destination <B>
report-app reconcile --data-root <B> --run-id <ID> --dry-run
report-app reconcile --data-root <B> --run-id <ID> --trial
report-app --client-contract dti-1.5 prepare-closures --snapshot <S0> --manifest-sha256 <H0> --destination <C> --run-id <ID>
report-app --client-contract dti-1.5 backup --data-root <C> --destination <S1>
report-app --client-contract dti-1.5 verify-backup --snapshot <S1>
report-app --client-contract dti-1.5 prepare-closures --snapshot <S1> --manifest-sha256 <H1> --destination <C2> --run-id <ID>
report-app --client-contract dti-1.5 restore --snapshot <S0> --destination <R>
~~~

## 6. Dừng và hoàn tác

**Có lỗi thì dừng ngay và báo người phụ trách trước thao tác tiếp theo.** Ghi bước, giờ UTC, mã lỗi đã lọc, trạng thái đích và hash đối chứng. Không tự chạy lại, không gỡ khóa, ghi đè hoặc xóa vùng tạm.

| Tình huống | Cách xử lý |
|---|---|
| Sai nguồn, thiếu quyền, đường dẫn không biệt lập hoặc H0 sai | Không tạo kho thử. Cách ly đầu vào, yêu cầu đối chứng tin cậy. Không phục hồi từ snapshot nghi bị thay đổi. |
| Ngắt trước hoặc sau commit, không chắc đích đã công bố | Dừng tiến trình thử theo quy trình, giữ nguyên mọi đích và vùng tạm. Sau khi được phép, kiểm chỉ đọc trạng thái và dấu vết. Không coi thiếu phản hồi là chưa ghi. |
| Lệch lịch sử, sai quyền, thêm dấu ngoài A, chạy lại thêm dòng, sắp hết dung lượng hoặc thời gian | Chặn dùng C và C2. Giữ bằng chứng để điều tra. Không dùng S1 làm mốc hoàn tác trước thay đổi. |
| Kết thúc bình thường hoặc được phép phục hồi sau lỗi | Xác minh lại S0 và H0. Khôi phục sang R mới. R phải khớp B và `S0/store` theo hash tệp, DB, số dòng, lịch sử, phân công và dấu đóng gốc. Không đưa R vào dịch vụ. Nếu R sai, dừng và giữ nguyên tất cả bản. |
| Có dấu hiệu kết nối nhầm kho thật hoặc phát sinh ghi ngoài vùng thử | Ngừng thao tác, cô lập phiên thử và báo chủ dữ liệu ngay. Không tự sửa hoặc phục hồi đè kho vận hành. Chuyển xử lý sự cố riêng. |

Thời điểm ngừng tạo ứng viên muộn nhất bằng giờ kết thúc đã duyệt trừ thời gian phục hồi, xác minh và dự phòng. Nếu không còn đủ thời gian, dừng trước bước ghi. Hoàn tác M.3 chỉ xảy ra trong vùng thử. Không có chuyển dịch vụ để đảo ngược.

## 7. Phiếu quyết định và bằng chứng cần bàn giao

| Mục cần ghi khi chạy | Trạng thái hiện tại |
|---|---|
| Mã đợt, người duyệt dữ liệu, người thực hiện, người kiểm độc lập, thời hạn lưu | Chưa chốt |
| Snapshot S0, H0 đối chứng, giờ chụp, phiên bản, xác nhận cách ly và quyền | Chưa nhận |
| S, D, dung lượng và RAM đỉnh, vùng tạm, dự phòng, thời gian khôi phục tối đa, giờ dừng | Chưa đo và chưa duyệt |
| P, A, số lượt giữ nguyên, số lượt bị chặn, đối chiếu từng SHA và nguồn ngoài | Chưa kiểm |
| Số dấu thêm lần đầu và lần lặp, khác biệt bảng và tệp, kết quả kiểm quyền, hash S0 cuối | Chưa chạy |
| Thời gian và kết quả R so với B, ngoại lệ, trạng thái cách ly sau thử | Chưa chạy |
| Kết luận độc lập, chữ ký người phụ trách và quyết định kết thúc | Chưa có |

Chỉ đề nghị đạt khi mọi phép kiểm áp dụng đều khớp, không có sai lệch chưa giải thích, nguồn bất biến, hoàn tác đúng hạn và có xác nhận độc lập. Kịch bản không có ứng viên chỉ chứng minh bảo toàn và phục hồi, chưa chứng minh nhánh ghi trên dữ liệu thật.

## 8. Chi phí đã dùng và ngân sách đề xuất

**Giữ nguyên sổ cũ.** Đối soát theo [công cụ đo](../../backend/scripts/audit_agent_usage.py) với mốc tách `2026-12-21T09:28:49.669Z`. Chi phí là token, output đã gồm reasoning. Không quy đổi thành tiền hoặc hạn mức tài khoản.

| Đợt | Input chưa cache | Output |
|---|---:|---:|
| Sáu sổ chuyển tiếp từ GĐ1.5 trước nghiệm thu GĐ1 | 875 023 | 127 332 |
| Nghiệm thu GĐ1, đủ 15 phản hồi | 20 553 | 9 897 |
| **Bảy sổ trước lập kế hoạch M.3** | **895 576** | **137 229** |

Mốc nghiệm thu đã báo trước trả lời cuối là 19 529/8 416. Phần kết thúc 1 024/1 481 đã nằm trong 20 553/9 897. Không cộng lại các mốc trung gian. Các số này không bao gồm GĐ1.4 và các đợt trước đó. Không thay đổi phần vượt trần đã ghi trong [biên bản GĐ1](PHASE_1_COMPLETION.md).

Lập kế hoạch M.3 theo dõi riêng tại `.tmp/m3-plan-7d96.json`, Lead áp dụng mức standard 40 000/10 000 làm mốc nội bộ và không mở ID. Mốc trước ghi biên bản lúc 16 giờ 31 phút UTC+7 ghi nhận 10 899/5 972. Chi phí lập kế hoạch không trừ vào đề xuất diễn tập.

### Đề xuất cho một lượt diễn tập M.3, chưa cấp

Theo [chính sách](../ai/TEAM_POLICY.md), đề xuất mức **critical 120 000 input chưa cache và 35 000 output**. Đây là trần chung gồm cả khởi tạo, cache lạnh, xử lý kết quả và review. Không dùng để sửa ứng dụng, tạo bản sao từ kho vận hành, chạy M.4 hay GĐ2.

| Phần việc | Input chưa cache | Output |
|---|---:|---:|
| Kiểm điều kiện, nguồn, bản chạy và cô lập | 16 000 | 4 500 |
| Kiểm kê, đối soát và chốt danh sách | 16 000 | 4 500 |
| Tạo ứng viên, chạy lại, hoàn tác, đo và kiểm độc lập trên máy thử | 16 000 | 5 000 |
| Review độc lập bằng báo cáo đã ẩn danh | 36 000 | 9 000 |
| Xác minh và bàn giao | 18 000 | 5 250 |
| Dự phòng đến trần | 18 000 | 6 750 |
| **Tổng** | **120 000** | **35 000** |

**Điều kiện khả thi của ngân sách.** Chỉ dùng các số tổng hợp đã được phép chia sẻ. Đề xuất chủ dữ liệu bố trí người kiểm độc lập trên máy cô lập. Không mặc định cấp ID mới. Nếu sử dụng reviewer Codex, phải kiểm lại sổ, hạn mức và chi phí nạp ngữ cảnh trước khi gọi. Reviewer GĐ1 từng dùng 60 666 input chưa cache trong hai phản hồi, vượt phần review 36 000 của phương án này. Với ngữ cảnh cũ khoảng 76 000 input, không giả định cache sẽ còn. Nếu không đủ dư địa, không gọi lại theo dự toán này. Dùng người kiểm độc lập đã được chỉ định hoặc báo thiếu nguồn lực và dừng. Không tự nâng trần, chia sổ hay bỏ review.

Đo cả lần gọi đầu của Lead. Kiểm sau mỗi bước và trước mọi tác vụ tốn kém. Với token, lấy tỷ lệ lớn hơn giữa input chưa cache và output. Dự kiến vào review ở 40% và bắt đầu bàn giao trước 85%. Từ 65% token hoặc 75% cửa sổ tài khoản chỉ dành cho review theo chính sách. Từ 65% tài khoản chỉ làm việc đã ghi kế hoạch. Từ 85% bàn giao, 95% dừng. Không sử dụng dự phòng để tiếp tục ghi khi đã đến ngưỡng dừng. Ngân sách token không thay cho kiểm tra dung lượng, thời gian, quyền hoặc phê duyệt dữ liệu.
