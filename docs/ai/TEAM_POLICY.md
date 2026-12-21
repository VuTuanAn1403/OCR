# Điều phối một nhiệm vụ

[Quy tắc repo](../../AGENTS.md) · [Trạng thái](PROJECT_STATE.md) · [Sổ và mẫu giao việc](TASK_HANDOFF.md)

## Trước khi giao

1. Lead chốt một mục tiêu, tiêu chí đạt, mức ngân sách và danh sách việc dự kiến. Đọc trạng thái ngắn, kiểm HEAD, diff và tệp mới trong phạm vi. Dùng lại kết quả nếu khớp cả đầu vào, bản mã, môi trường và lệnh. Khi lệch, đánh dấu STALE và kiểm lại phần bị ảnh hưởng. Không chuyển nguyên lịch sử chat hay toàn bộ log.
2. Làm trực tiếp việc đơn giản. Nếu cần ủy quyền, chọn một chủ cho mỗi câu hỏi và đầu ra. So cả nội dung, thư mục, tệp sinh và tài nguyên chung. Cấm hai người cùng ghi, kể cả Lead. Độc lập kiểm thử và kiểm chứng của reviewer là hai đầu ra riêng. Giữ sáu chuyên môn. Thiếu suất thì Lead nhận phần triển khai hoặc hoãn phần chưa thể kiểm.
3. Chỉ Lead tạo, tuần tự kiểm trước **từng lần** rồi ghi ID ngay. Mỗi agent dùng `fork_turns="none"` và phiếu ngắn. Nếu không tách được ngữ cảnh, dừng giao. Tối đa 4 ID con cộng dồn, gồm cả lỗi, thay người và đã đóng. Phiên mới, tiếp tục, reset 5 giờ hay đổi tên không xóa sổ. Tối đa 3 người làm trước review, ưu tiên 1–2. Tuân thủ trần thấp hơn của runtime kể cả khi tính cả Lead.
4. Cùng việc dùng lại ID qua follow-up. Không tạo bản sao để chờ, thăm dò hay chạy lại cùng phép thử. Khi sửa sau review, trả đúng chủ tệp, kiểm hồi quy và giao lại cùng reviewer. Reviewer chỉ đọc, tự kiểm diff, tệp mới, phản ví dụ và bằng chứng trên bản cuối. Không giao triển khai sau khi đã mở review. Thiếu test hoặc review bắt buộc giữ NOT_EVALUATED, lỗi chặn giữ REQUEST_CHANGES.

## Chọn mức trước khi bắt đầu

| Mức | Ví dụ | Input chưa cache | Output | Tối đa ID con |
|---|---|---:|---:|---:|
| small | Tra cứu, tài liệu hẹp | 15 000 | 4 000 | 1 |
| standard | Sửa cục bộ, Lead viết, test và review riêng | 40 000 | 10 000 | 2 |
| complex | Nhiều module hoặc hợp đồng | 80 000 | 20 000 | 3 |
| critical | An toàn dữ liệu, quyền ghi, cơ chế kiểm soát cả đội | 120 000 | 35 000 | 4 |

Luôn giữ suất cuối cho review. Thay đổi mã cần test độc lập thì chọn tối thiểu standard.
Chọn suy luận low cho tra cứu cơ học nếu model hỗ trợ, medium cho triển khai và test thường, high cho dữ liệu, đồng thời, benchmark, review và quyết định khó đảo ngược. Không đổi cấu hình cá nhân. Nếu runtime không cho chọn, báo mức thật khi có bằng chứng.

## Ngân sách và điểm dừng

Đo trước mỗi lần giao, trước thao tác tốn kém, khi đổi pha và trước bàn giao. Lấy số lớn hơn giữa % input chưa cache và % output. Output đã gồm reasoning. Theo dõi riêng % cửa sổ tài khoản 300 phút hiện tại, dùng ngưỡng nghiêm hơn. Không quy đổi token ra hạn mức. Giữ 20% cho review và 15% cho xác minh, bàn giao.

| Ngưỡng đạt | Hành động |
|---|---|
| 50% | WATCH, thu hẹp đầu ra và xem lại dự toán |
| 65% tài khoản | PLANNED_ONLY, cảnh báo, chỉ việc đã ghi kế hoạch |
| 65% token hoặc 75% tài khoản | REVIEW_ONLY, chỉ mở reviewer còn thiếu |
| 85% | HANDOFF, không mở thêm, lưu phần còn thiếu |
| 95% | STOP, dừng an toàn, chỉ ghi nhận trạng thái |

Không nâng mức để né cảnh báo, không tách việc để reset. Khi vượt trần, bàn giao số thực, cần quyết định ngân sách mới trước khi tiếp tục. Mức 4 ID là trần cố định. Dự toán cả lần khởi tạo, kể cả với ngữ cảnh riêng. Nếu dự kiến không đủ cho kiểm chứng, dừng trước khi giao.

## Giảm chi phí mỗi lượt

- Lead gom kiểm tra Git, dấu vết tệp và dữ liệu cần đọc vào một lượt nếu độc lập. Lọc cục bộ trước khi trả kết quả. Giữ mã thoát từng lệnh, số mẫu, sai lệch và vị trí lỗi. Đọc rộng hơn khi thiếu căn cứ. Không lặp lại tài liệu còn hiệu lực trong cùng ngữ cảnh.
- Tính riêng input đầu tiên và phần chưa cache của nó. Dự trù cả trường hợp cache lạnh theo số đo cùng vai trò gần nhất, thêm chi phí đọc, làm việc và kiểm chứng. Không giả định cache sẽ trúng. Làm trực tiếp phần đơn giản, giữ test và review độc lập theo quy định.
- Gửi [phiếu ngắn](TASK_HANDOFF.md) một lần. Agent tự đọc hướng dẫn bắt buộc, lấy diff và bằng chứng cần thiết cùng lượt khi có thể. Không chuyển nguyên log hoặc bản sao hướng dẫn. Chờ kết quả thay vì hỏi tiến độ liên tục. Giữ riêng từng cổng ALLOW, mốc đo và thứ tự phụ thuộc.
- Đánh giá bằng cặp cùng phạm vi, vai trò, đầu ra và phép kiểm. Ghi lượt gọi thực, input, cache, chưa cache và output toàn đội từ task_started qua task_complete. Ghi rõ mốc nếu chưa đóng. Không suy ra token từ số byte hoặc số lệnh.

## Kiểm bằng CLI

Dùng [audit_agent_usage.py](../../backend/scripts/audit_agent_usage.py) từ root với sổ JSON riêng tư ngoài Git. Chỉ định từng rollout JSONL của đúng nhiệm vụ, một cho Lead và mỗi ID đã dùng. Có thể truyền sổ từ stdin bằng `--plan -`.

```powershell
backend\.venv\Scripts\python.exe -B -X utf8 backend/scripts/audit_agent_usage.py --plan $plan --log $leadLog --log $testLog --used-percent $used
```

Lấy `$used` từ công cụ usage limits, đúng cửa sổ 5 giờ hiện tại. Thiếu số đo thì bỏ tham số. Chỉ `ALLOW` kèm exit 0 cho phép đề xuất đã kiểm. Bỏ `next` để nhận REPORT, kể cả khi action là STOP. BLOCK trả 2. Thiếu log, sai quan hệ cha con, số liệu mâu thuẫn, không có số đo mới hoặc không kiểm được thì không mở thêm. Nếu đổi thread Lead, giữ toàn bộ sổ cũ và dừng mở rộng vì CLI chỉ kiểm một Lead. Khi đổi pha lớn ưu tiên phiên mới cho nhiệm vụ mới.

CLI chỉ đọc file được chỉ định, tính từ `since` theo timestamp có múi giờ, lọc ID của chính log, khử trùng theo thread và response, bỏ bộ đếm tích lũy. Không xuất nội dung hội thoại. Chỉ dùng log cục bộ tin cậy, không đính kèm raw log. Kiểm tra trùng đường dẫn theo chuỗi, kể cả thư mục cha, không phân giải alias, symlink hoặc tương đồng ngữ nghĩa. Lead kiểm thủ công tính đầy đủ, thời điểm, nhãn công việc, số liệu tài khoản và quyền ghi trước khi chạy. Khóa cấu hình Codex giới hạn đồng thời. Trần cộng dồn, kiểm context và ngân sách phụ thuộc Lead thực thi quy trình. CLI không chặn trực tiếp runtime, không ngắt agent đang chạy và không tự theo dõi nền.

Từ backend chạy `python -B -m pytest -p no:cacheprovider tests/test_codex_team.py tests/test_audit_agent_usage.py -q` với môi trường dự án. Khi hoàn tác chỉ khôi phục phần điều phối đã thay đổi theo bản trước, kiểm TOML và test lại. Không reset toàn bộ working tree.
