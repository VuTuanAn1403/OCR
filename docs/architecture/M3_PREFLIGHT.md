# M.3 · Biên bản kiểm tra trước diễn tập

## Kết quả tiếp tục ngày 21/12/2026 sau GĐ4

**Đã hoàn thành diễn tập kỹ thuật trên bản sao. Chưa có xác nhận độc lập.** Người dùng duyệt đúng lượt duy nhất chưa đóng của H0 (10 hồ sơ) trên bản sao và yêu cầu chuẩn bị [đích M.4](M4_CUTOVER.md) ở trạng thái dừng. Bước ghi bản sao được thực hiện theo chỉ dẫn này trước khi có người kiểm độc lập. Không trực tiếp kiểm kho vận hành, không chuyển dịch vụ. Các mục sau phần này ghi lại lịch sử.

### Căn cứ đóng lượt

- H0 ở vùng riêng chỉ đọc khớp danh mục bản chụp, manifest S0 và bản phục hồi B. 12.287 tệp, 3 lượt, 30 hồ sơ, 20 PDF, 2 dấu cũ, 2 bản xuất, 0 tham chiếu ngoài. Schema 001, toàn vẹn SQLite và khóa ngoại đạt.
- Lượt cần đóng có đủ 10 SHA đã đăng ký, không có lỗi, 1 bản xuất revision 0. Cả 10 SHA đã xuất hiện ở lượt đóng, 1 SHA có exposure, không có phân công chấm mù. Kiểm quyền trên kho mẫu tách biệt.
- [Đối soát bản xuất](../../backend/api/src/report_app/reconciliation/exports.py) nhận dạng định dạng cũ cho hai mã bản dựng đã xác định, chỉ ở revision 0 khi toàn bộ tài liệu cùng thiếu company_name, industry_source và provenance. Hai trường đầu phải cùng có giá trị kỳ vọng null. So trong bộ nhớ, giữ kiểm SHA, lịch sử, điểm, biên nhận và cả sáu trang Excel. Không ghi lại JSON, Excel hoặc manifest cũ.
- Dry-run đủ điều kiện, không có lỗi. Trial lượt cần đóng thêm 1 rồi 0, hai lượt đối chứng thêm 0. Cả ba giữ lịch sử, hoàn tác trong RAM và đối chiếu lại B đạt.

### Đối chiếu sau ghi

| Bước | Kết quả cục bộ |
|---|---|
| S0 và B | Đã tạo và kiểm với H0 niêm phong từ trước. Không dùng bản chụp như kho phục vụ |
| S0 sang C | Thêm đúng 1 dấu đã duyệt. Từ 2 lên 3 dấu, còn 0 lượt chờ. So thứ tự, khóa và nội dung từng dòng của 13 bảng khác đều khớp |
| S1 và H1 | Khớp danh mục dựng từ H0 với số dấu và hash DB của C. 12.286 tệp ngoài DB bất biến. Vùng H0 từ chối ghi H1. Giữ quyền cũ và niêm phong H1 riêng ngoài snapshot với quyền chỉ đọc cho người thao tác |
| S1 sang C2 | Cùng một lượt, thêm 0 dấu, hash DB khớp C, 13 bảng khác khớp B |
| S0 sang R | Khôi phục và đối chiếu R mất 365,31 giây. Tính cả đối chiếu lại nguồn là 438,92 giây. DB, tệp và dấu gốc khớp H0 |

Bằng chứng cục bộ trong vùng bảo vệ M34-c05e với steps.jsonl, S0, B, C, S1, C2 và R. Mốc Git 3499975915e5bd2c7b7524f6546f927cdbee4fc9 có thay đổi chưa commit. SHA-256 danh mục mã backend, schema và lockfile tại `.tmp/m34-build-c05e.json` là `6b1b2a8c7d9b9540e0cdeabcefb5d010cba18cd22af8fce1cc54e9b18b0ce98f`. Tập tin tạm thực hiện gọi hàm Python của CLI. Mốc RAM đầu S0 và B thiếu trong log tự động, quan sát tiến trình đạt khoảng 136 MiB. Từ C đến R ghi nhận tối đa 143 MiB. Đây là số đo tiến trình, chưa phải cam kết thời gian phục hồi vận hành.

## Lịch sử trước khi tiếp tục

> **Mốc tạm gác trước GĐ2.** Tạm gác theo quyết định người dùng. M.4 chưa chuyển kho. H0 đã niêm phong, 12.287 tệp của bản chụp cách ly khớp danh mục trước và sau đối chiếu. Không có S0 hợp lệ. Hai bản xuất revision 0 bị EXPORT_SUMMARY. 20/20 hồ sơ thiếu hai khóa company_name và industry_source có giá trị kỳ vọng null. Thử bổ sung cả hai trong RAM khớp 20/20, thêm riêng từng khóa khớp 0/20. Không sửa dữ liệu hoặc hạ điều kiện kiểm tra. Chi phí chốt 87.266 input chưa cache và 33.968 output trong 87 phản hồi. Phần dưới là mốc kiểm tra ban đầu.

Ngày 21/12/2026 · [Kế hoạch và phiếu quyết định](M3_REHEARSAL_PLAN.md) · [Mốc nghiệm thu GĐ1](PHASE_1_COMPLETION.md)

**DỪNG TRƯỚC KHI NHẬN DỮ LIỆU.** Người dùng đã duyệt triển khai M.3 với trần critical 120 000 input chưa cache và 35 000 output. Thiếu thông tin xác định snapshot S0 được phép sử dụng và SHA-256 H0 độc lập để đối chứng. Chưa có kết quả xác minh snapshot. Không kết luận bản sao hỏng hay không tồn tại.

## Kiểm tra đã thực hiện

- Nền Git main tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Trước ghi biên bản có 42 tệp tracked đã đổi và 38 mục mới, staged rỗng. Kế hoạch M.3 có tiền tố SHA-256 `0ced83c09fe2`. Khớp 16/16 mục trong danh sách hash `42725986ec3c` gồm mã, tài liệu và sổ liên quan.
- Môi trường tham chiếu Windows, Python 3.11.16, SQLite 3.53.1, có tệp chạy CLI. Ổ workspace còn khoảng 23,6 GiB. Chưa xác nhận ổ thử riêng, dung lượng hoặc RAM cần thiết. Không lấy workspace làm vùng lưu dữ liệu thật.
- Chỉ kiểm thông tin bàn giao trong phiên, tên các mục liên quan ở cấp gốc workspace, repo, thư mục tạm, tài liệu dự án và tên biến môi trường liên quan. Không thấy chỉ dẫn riêng cho S0 và H0. Không dò tìm trong kho vận hành hoặc các vùng dữ liệu riêng.
- Chưa mở manifest, SQLite, PDF hoặc ZIP thật. Không chạy backup, verify-backup, restore, reconcile hay prepare-closures. Chưa tạo B, C, S1, C2 hay R. Không có thay đổi dữ liệu cần hoàn tác. GĐ2 chưa triển khai.

## Điều kiện tiếp tục

1. Chủ dữ liệu cung cấp vị trí tuyệt đối được phép đọc của snapshot `dti-backup-1` đã tách khỏi kho vận hành, mã và mốc chụp, bằng chứng DB và tệp cùng mốc, số lượng đối chứng. Cung cấp vị trí đối chứng H0 đã xác nhận qua kênh độc lập. Không tự lấy hash của manifest trong S0 làm H0.
2. Xác nhận máy và thư mục ghi thử biệt lập ngoài repo, không gắn kho vận hành, quyền đọc giới hạn cho S0, quyền ghi vùng thử, người thực hiện và người kiểm độc lập, hạn lưu và xử lý dữ liệu sau thử, giờ kết thúc cùng thời gian phục hồi tối đa. Không đưa dữ liệu thật hoặc bí mật vào Git hay hội thoại.
3. Khi có bàn giao, dùng lại sổ hiện tại và kiểm lại hạn mức, hash mã, điều kiện bảo mật, dung lượng và RAM. Chỉ tiếp tục theo từng cổng trong mục 3–7 của kế hoạch. Nếu có lỗi, dừng và báo ngay. Không chuyển kho vận hành.

## Sổ chi phí

Giữ nguyên toàn bộ sổ cũ. Sổ lập kế hoạch M.3 chốt đủ 8 phản hồi ở 13 358 input chưa cache và 9 497 output. Tám sổ chuyển tiếp từ GĐ1.5 đến trước lần kiểm tra này cộng 908 934/146 726. Không cộng lại mốc tạm và không trừ chi phí cũ vào trần M.3.

Sổ thực hiện `.tmp/m3-exec-7d96.json` bắt đầu từ `2026-12-21T09:32:07.121Z`. Không mở ID mới. Mốc ban đầu trước khi ghi biên bản có 4 phản hồi, 3 526 input chưa cache và 1 264 output. Đo lại từ cùng mốc khi tiếp tục để tính cả phần kết thúc. Chưa chi cho diễn tập dữ liệu thật.

## Cập nhật sau phê duyệt kiểm tra và chuẩn bị S0

Ngày 21/12/2026, người dùng đã cho phép kiểm tra bản sao lưu hiện có, tạo S0 an toàn nếu thiếu, xác lập H0 độc lập và chuẩn bị vùng cách ly. **Dừng trước sao chép ở bước kiểm tra nguồn và dung lượng.** Không thay đổi trần, không mở ID mới. Không thực hiện migration hoặc GĐ2.

- Cấu hình DTI trỏ đến `backend/data` và `database/dti.sqlite` mặc định. Trong thư mục backups đã kiểm có một bản lưu cũ gồm SQLite, WAL, SHM và tệp cấu hình riêng. Không có cặp manifest.json và store của định dạng dti-backup-1. Không dùng nó làm S0 hoặc trích xuất cấu hình riêng. Chưa xác định được bản S0 hợp lệ trong các vị trí đã kiểm.
- [Hàm kiểm tra thư mục](../../backend/api/src/report_app/backup.py) loại trừ kho mặc định ngay cả khi làm nguồn. Kiểm kê toàn cây cũng chặn tệp `.env` trong bản lưu cũ. Không chạy trực tiếp backup vào kho này, không sửa chốt bảo vệ hoặc di chuyển tệp cũ. Muốn tạo S0 phải có cách chụp ngoại tuyến đúng mốc, được kiểm soát, không mang cấu hình riêng sang bản sao.
- Không thấy tiến trình ứng dụng DTI trong kiểm tra chọn lọc hoặc tệp WAL, SHM, journal cạnh DB DTI tại mốc kiểm. Đây không phải bằng chứng đã khóa mọi đường ghi. Ngoài backups, phát hiện 21 cặp tệp phụ ở nhánh OCR, gồm 21 WAL dung lượng 0 và 21 SHM khác rỗng. Mỗi cặp có tệp chính tương ứng. Chưa xác minh chúng đang mở hay còn lại sau khi đóng. Không suy ra hỏng dữ liệu, không xóa, không checkpoint và không mở cơ sở dữ liệu để thử.
- Dung lượng logic ngoài backups là 4 736 968 162 byte, khoảng 4,41 GiB. Ổ cục bộ cố định duy nhất quan sát được còn khoảng 23,62 GiB. Theo bố trí giữ chung S0, B, C, S1, C2, R trong [kế hoạch](M3_REHEARSAL_PLAN.md), ước tính sáu cây cùng cỡ cần khoảng 26,47 GiB, hoặc 31,76 GiB với dự phòng 20%, chưa tính các chi phí tạm và sai khác cấp phát. Đây là ước tính cho cả đợt, không phải dung lượng tối thiểu của riêng S0.
- Chưa tạo S0, chưa có H0, chưa thiết lập vùng cách ly. Chưa có dữ liệu phải hoàn tác. Lần tiếp tục cần xác nhận tình trạng dừng đồng bộ của cả nguồn DTI và các DB OCR liên quan, phương thức chụp được phép, đích bảo vệ có đủ chỗ và nơi nhận H0 độc lập. Nếu S0 được giao sẵn, kiểm H0 với nguồn đối chứng riêng. Không coi hash tự tính từ manifest chưa rõ nguồn là bằng chứng độc lập.
- Giữ nguyên sổ `.tmp/m3-exec-7d96.json` từ 09:32:07.121 UTC. Mốc trước ghi cập nhật 13 phản hồi, 12 362 input chưa cache, 6 390 output. Các số này cộng dồn cả lượt kiểm tra đầu tiên.
