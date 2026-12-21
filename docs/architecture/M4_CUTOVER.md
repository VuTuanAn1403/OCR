# M.4 · Chuyển kho schema 001

## Bàn giao ngày 21/12/2026

**Đã chuẩn bị M4-staged, chưa kích hoạt dịch vụ.** Theo quyết định của người dùng, chỉ ghi trên bản sao sau khi duyệt lượt duy nhất. Chưa có xác nhận độc lập. Kho mới tách khỏi S0, B, C, S1, C2 và R. Đối chiếu hai hash niêm phong, tạo bản sao mới và chạy lại trong 553,08 giây. Kết quả staged, activated=false, approved=1, replay_inserted=0. DB đích khớp C theo SHA-256, lịch sử và 13 bảng ngoài closed_runs khớp B. Đỉnh RAM ghi nhận của tiến trình 144 MiB. Ổ còn khoảng 10,57 GiB khi công bố. Giữ nguyên các bản đối chứng.

[Diễn tập M.3](M3_PREFLIGHT.md) lưu kết quả kiểm H0, H1 và hoàn tác. Bằng chứng riêng trong steps.jsonl tại thư mục M34-c05e. Các ca chọn lọc ở backend gồm test_legacy_summary, các tình huống conflicting_export, stage_cutover, khóa chủ kho, chặn CLI cũ, kiểm quyền SHA lặp và biên nhận chấm mù. 17 ca khác nhau đạt sau khi sửa cách mở kho thử trong một fixture. Ruff và git diff --check với cr-at-eol đạt trong phạm vi đã kiểm. Không chạy toàn bộ hồi quy, không thử tải trên kho vận hành.

Không dùng đích này làm mặc định. H0 đại diện mốc chụp đã duyệt. Trước khi đưa vào sử dụng cần đối chứng lại nguồn tại thời điểm dừng, người kiểm độc lập, cửa sổ bảo trì và phê duyệt mở dịch vụ.

## Phạm vi

Chỉ áp dụng cho dấu đóng đã duyệt sau [M.3](M3_REHEARSAL_PLAN.md). Tách tạo đích khỏi việc đổi cấu hình dịch vụ. Không dùng quy trình này để nâng sang schema nháp GĐ2, nhập lô OCR, sửa dữ liệu hoặc cấp lại bản xuất.

## Hồ sơ trước chuyển

1. Giữ nguồn cũ, S0 và H0 bất biến. Người kiểm độc lập đối chiếu mốc nguồn, bản mã, tập A, quyền theo SHA, bằng chứng hoàn tất và đường phục hồi R. Cần đối chiếu cả các PDF xuất hiện trong nhiều lượt.
2. Chỉ dùng S1/H1 đã niêm phong sau khi chuẩn bị C từ S0. Chạy lại cùng tập A từ S1 sang C2 phải thêm 0 dòng. Bản thân hai manifest đi cùng snapshot chưa phải đối chứng tin cậy. Lấy hai hash đầy đủ từ bên giữ đối chứng.
3. Trước khi chuyển, chặn tác vụ hẹn giờ, đồng bộ, truy cập trực tiếp, CLI và API cũ, GET có ghi exposure, worker và luồng ghi mới. Chốt người giữ khóa, người kiểm, hạn dừng, dung lượng và thời gian phục hồi. Đối chiếu **lại** kho đã dừng với H0 theo danh mục đã phê duyệt. Nếu đã phát sinh ghi, hủy chuyển và lập mốc mới. Không dùng bản diễn tập thay cho dữ liệu hiện hành.

## Tạo đích dừng

Từ backend với môi trường đã khóa phiên bản. Dùng đường dẫn tuyệt đối, thư mục cha được bảo vệ và đích mới chưa tồn tại. Dùng một cờ --run-id cho mỗi lượt đã được xác nhận.

```powershell
.\.venv\Scripts\python.exe -B -X utf8 -m report_app.cli --client-contract dti-1.5 stage-cutover --baseline $S0 --baseline-sha256 $H0 --snapshot $S1 --manifest-sha256 $H1 --destination $Target --run-id $ApprovedRun
```

[stage_cutover](../../backend/api/src/report_app/cutover.py) chặn sai hash, snapshot lồng nhau, schema khác 001, còn tham chiếu ngoài, ZIP mồ côi, tập ID trùng hoặc chưa giải quyết hết lượt tồn. Đối chiếu toàn bộ dấu đã đóng, nội dung và thứ tự các bảng còn lại, danh mục và hash tệp ngoài DB. Tạo bản tạm, giữ khóa khi chạy lại, kiểm cả hai nguồn trước công bố nguyên tử sang đích mới. Mã thoát 0 cần đi kèm status=staged, activated=false, replay_inserted=0 và số approved khớp phiếu. Chặn mã thoát khác 0. Giữ nhật ký đã lọc và không ghi đè đích cũ.

## Chuyển dịch vụ và hoàn tác

- Ghi nhận hash bản chạy, H0, H1, DB đích và cấu hình hiện tại trong vùng bảo vệ. Tách tài khoản vận hành và người kiểm. Xác nhận T03 và T14a–b trên bản dùng một lần. Không mở server để kiểm tra bản còn niêm phong.
- Sau duyệt chuyển, khóa nguồn cũ và kiểm mọi đường dẫn cấu hình, cả các biến ghi đè trong môi trường và .env. DB, tệp xuất, PDF và kết quả phải cùng một đích. Chỉ chuyển một backend tương thích 001. Kiểm danh sách trung tính khi quyền ghi vẫn đóng. Chỉ cho phép nhận ghi sau xác nhận độc lập, bảo đảm tab cũ không tự gửi lại lệnh.
- Trước ghi mới, nếu chứng minh được chưa có thay đổi nghiệp vụ, dừng toàn bộ tiến trình và quay về cấu hình cũ đã đối chứng hoặc một bản phục hồi mới từ S0. Nếu đã nhận ghi hoặc chưa rõ, khóa cả hai kho, bảo toàn mọi bản và biên nhận. Chỉ phục hồi sau đối soát từng sự kiện và duyệt riêng, tránh mất quyết định.
