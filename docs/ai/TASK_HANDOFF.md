# Mẫu sổ nhiệm vụ

**21/12/2026 · Chốt QA1.1 và đóng băng chức năng V3.1.** Không mở lại đợt rà soát toàn bộ. Lỗi nhỏ chuyển sang [V3.2](../architecture/V3_2_BACKLOG.md). M.4 giữ nguyên `staged`, `activated=false`, chưa chuyển dịch vụ.

**Bản CPU hiện hành là QA1.1.** Reviewer độc lập yêu cầu sửa QA1 và sau đó duyệt các sửa đổi QA1.1 trong phạm vi hồi quy đã kiểm. Chưa có phê duyệt độc lập toàn bộ V3.1 hoặc dữ liệu thật. M.4 giữ nguyên staged, activated=false. [Biên bản đối chiếu độc lập](../architecture/QA1_INDEPENDENT_V31.md).

## Phiếu giao gọn

> [Vai trò, ID nếu đã có, mức suy luận] · [mục tiêu, tiêu chí, đầu ra]
> [Repo, HEAD, dấu vết diff/tệp mới, hướng dẫn, nguồn đọc, phạm vi ghi, phụ thuộc]
> [Lệnh, môi trường, trần input/output, điểm dừng, điều cấm] · Không tạo agent. Xung đột báo Lead.
> Trả vị trí lỗi, cách tái hiện, kết quả, phần thiếu và bước tiếp. Ưu tiên dưới 300 từ, không lược lỗi chặn.

### Khi đã có tài liệu kiểm chứng

Dùng một dòng nếu tài liệu ổn định đã chứa tiêu chí, bản mã, phạm vi, lệnh kiểm và đầu ra. Ghi rõ quyền và trần ngay trong phiếu. Ví dụ cho review độc lập, thay các trường trong ngoặc.

> Review độc lập, chỉ đọc [repo/tệp# mục, dấu vết]. Không tạo agent. Dừng ở [input chưa cache/output] hoặc khi sai bản, báo Lead.

Lead vẫn ghi sổ và kiểm ALLOW trước từng lần mở. Không tạo tệp trung gian chỉ để rút ngắn phiếu. Nếu tài liệu thiếu thông tin, bổ sung phần thiếu ngay trong phiếu. Agent đọc hướng dẫn bắt buộc và đúng mục cùng lượt khi có thể, tự kiểm diff kể cả tệp mới. Giữ nguyên quyền, báo lỗi chặn và phần chưa kiểm. Dùng lại ID khi sửa cùng việc.

Đo riêng lần gọi đầu và toàn việc. Chỉ ghi nhận cache lạnh khi cached_input_tokens đầu bằng 0. Dự trù toàn bộ input đầu và các bước sau. So sánh cùng vai trò và phạm vi, ghi rõ khác biệt về model, hướng dẫn và kiểm thử. Không xóa cache, không mở agent chỉ để đo.

### Review tài liệu điều phối

Lead chuẩn bị bản đối chiếu trước khi sửa tệp chưa được Git theo dõi. Chốt danh sách tệp cũ, tệp mới và dấu vết bản giao. Phiếu ghi gọn cả lệnh kiểm đã biết để reviewer không phải gọi riêng chỉ để tìm lệnh.

Reviewer tự kiểm trong cùng lượt khi các bước độc lập và đã biết phạm vi an toàn.

1. Đối chiếu HEAD, dấu vết và hướng dẫn bắt buộc. Đọc diff đúng phạm vi, kể cả thay đổi staged. Với tệp chưa theo dõi, so bản lưu bằng `git diff --no-index -U1` (0 giống, 1 khác, lớn hơn 1 là lỗi). Đọc đủ tệp mới. Dừng và báo Lead nếu lệch bản.
2. Với thay đổi chỉ ở tài liệu, chạy hai bộ pytest điều phối theo AGENTS.md khi đã xác minh đúng bản. Chờ kết quả trong cùng lượt công cụ nếu hỗ trợ, giữ mã thoát và số ca. Tiếp tục tiến trình còn chạy bằng ID, tránh khởi chạy lại. Đọc thêm khi bị cắt, có lỗi, thiếu ngữ cảnh hoặc cần kiểm phản ví dụ.
3. Kết luận khi đủ bằng chứng. Không giới hạn cứng số lượt, không gộp qua cổng ALLOW, quyền truy cập hoặc bước phải rà trước khi chạy. Sau sửa vẫn giao lại cùng reviewer.

Lead đo từ phản hồi đầu tới kết luận cuối, cộng mọi lần rà lại cùng nhiệm vụ. So cả số phản hồi và tổng input (gồm cache). Tách riêng lần đầu, chưa cache và output để phát hiện chi phí chuyển sang phần khác.

### Tránh mất văn bản trên PowerShell

Xuất chuỗi `(Get-Location).Path`, `(Get-FileHash -LiteralPath $File).Hash`. Không trộn đối tượng chờ định dạng bảng với văn bản trước `exit`. Giữ mã thoát từng lệnh. Với tài liệu đã kiểm phiên bản, dùng mẫu sau để xuất thẳng văn bản, kể cả khi có bảng đang chờ.

```powershell
function Write-ReviewBlock([string]$File, [int]$First=1, [int]$Last=0) {
    $lines = @(Get-Content -LiteralPath $File -Encoding utf8 -ErrorAction Stop)
    if ($Last -eq 0) { $Last = $lines.Count }
    if ($First -lt 1 -or $Last -lt $First -or $Last -gt $lines.Count) { throw 'Invalid range' }
    $body = $lines[($First-1)..($Last-1)] -join "`n"
    $tag = "$File $First-$Last/$($lines.Count) $($body.Length)"
    [Console]::Out.WriteLine("BEGIN $tag`n$body`nEND $tag")
}
```

Gọi `Write-ReviewBlock AGENTS.md` hoặc chọn đoạn như `Write-ReviewBlock AGENTS.md 1 10`. Ở phía nhận, chuẩn hóa CRLF về LF, kiểm đủ các tệp dự kiến, cặp BEGIN/END, khoảng dòng và độ dài UTF-16 của phần giữa, bỏ đúng hai LF bao ngoài. Thiếu khối hoặc sai độ dài thì chỉ lấy lại đoạn lỗi, chia nhỏ khi cần. Lệch hash phải dừng và báo Lead. Mã thoát 0 không chứng minh đầu ra đầy đủ.

Chỉ chuyển phần cần đọc vào ngữ cảnh. Tránh xuất lại bảng trạng thái toàn repo, nội dung không đổi hoặc cả đối tượng kết quả lệnh. Vẫn đọc hướng dẫn bắt buộc, tệp mới và diff đầy đủ trong phạm vi. Không bỏ qua lỗi hay thay đổi quyền để giảm token.

## Khi bàn giao

Ghi tên nhiệm vụ, việc đã định trước, trạng thái của từng ID, thay đổi so với mốc, lệnh và kết quả, artifact an toàn, thời điểm và ngân sách đã dùng, quyết định kiểm soát, kết luận reviewer, điều kiện mở lại và cách hoàn tác. Cập nhật [trạng thái](PROJECT_STATE.md) khi có thay đổi đã kiểm.
