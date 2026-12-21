# GĐ1.5 · Sửa sau review, ngày 21/12/2026

**PENDING_REVIEW.** Lead đã xử lý bốn nhóm phát hiện và kiểm lại trên dữ liệu tổng hợp. Chưa có review độc lập trên bản sửa. Không kết luận APPROVE, chưa thực hiện migration, ghi kho vận hành hoặc phát hành. Tạm kết thúc tối ưu điều phối tại AI.9.

## Thay đổi cần rà lại

| Phát hiện | Xử lý | Bằng chứng cục bộ |
|---|---|---|
| Điểm tham chiếu trong trọng số | `access.public_weights` chỉ trả trường tổng hợp cần cho dashboard và chi tiết. Giữ đầy đủ bản nội bộ. Xác minh lại các kiểm tra SHA của hồ sơ tham chiếu khi xuất, cả khác run. | `test_reference_scores_stay_private_across_runs` kiểm dashboard, chi tiết, HTTP 409 khi tạo và tải bản xuất, không ghi một phần exposure và cho phép đúng người. |
| Launcher nhận nhầm backend cũ | `launch.is_ready` kiểm trực tiếp loopback, không theo chuyển hướng. Cần HTTP 200, tên ứng dụng, hợp đồng và dấu revision từ `main.py` trên OpenAPI. | `test_launcher_rejects_stale_listener_and_redirect` thử thiếu header, đúng hợp đồng nhưng thiếu revision, body sai, chuyển hướng và bản hiện tại. |
| Đích trong kho khác | `backup._guard_parent` kiểm tổ tiên của đích trước khi tạo vùng tạm và trước công bố. Chặn dấu khóa, SQLite mặc định hoặc cấu trúc snapshot. | `test_no_publication_inside_another_store` kiểm backup và restore vào đường dẫn lồng nhiều cấp, giữ nguyên kho đích. |
| ZIP chấm độc lập | `backup._check_package` đối chiếu danh sách mục, đọc kiểm CRC, kiểm cấu trúc PNG và so HTML với biểu mẫu dựng lại từ phân công, SHA, rubric và dẫn chứng bằng `blind.form_html`. | `test_reject_bad_blind_package` và `test_reject_swapped_ballot_zip_even_if_manifest_matches` chặn ZIP lỗi, rỗng, thừa, trùng, hỏng ảnh, sai CRC, tráo phiếu kể cả cập nhật manifest. |

Giới hạn cần giữ khi nghiệm thu. Header revision phân biệt phiên bản, không xác thực danh tính máy chủ. Phát hiện kho khác dựa trên dấu vết nhận biết được. Kiểm cấu trúc và CRC ảnh không chứng minh nội dung ảnh khớp PDF. Kiểm HTML nghiêm ngặt có thể từ chối gói từ phiên bản biểu mẫu khác. Không tự thay gói cũ. Khi gặp sai lệch, giữ bản gốc để đối chiếu ngoại tuyến.

## Kiểm chứng

Trên main `3499975915e5bd2c7b7524f6546f927cdbee4fc9` với cây làm việc chưa commit. Giữ các thay đổi trước đó. Có 42 tệp tracked đã đổi từ đầu, staged rỗng. Dấu vết trước và sau của 11 tệp mã và test tại `.tmp/gd15-review-7d96/review-hashes.json`, dấu vết tổng hợp 83248fa7e53c0464. Thư mục này chứa bản trước theo đường dẫn repo và nhật ký kiểm, không đưa vào Git.

- Backend dùng môi trường dự án sẵn có. Từ backend chạy `.venv/Scripts/python.exe -B -X utf8 -m pytest -p no:cacheprovider api/tests/test_client_access.py api/tests/test_backup.py -q --tb=short` đạt 41/41. Chạy toàn bộ với `-p no:cacheprovider -q -rs --tb=short --junitxml=../.tmp/gd15-review-7d96/backend-final.xml` đạt 254, lỗi 0, bỏ qua 0, exit 0. Có cảnh báo Starlette về httpx. Bao gồm kiểm hợp đồng trên thư mục tạm và hồi quy phục hồi. Ruff check và format --check với --no-cache trên api dti bridge scripts tests đều đạt, gồm sửa định dạng hai tệp trọng số.
- Frontend dùng Node 22.23.2 và dependency sẵn có. `npm.cmd run test:unit` đạt 2/2, `npm.cmd run build` đạt. `npm.cmd test` ban đầu 11/17, sau khi giữ header hợp đồng thật trong phản hồi giả lập đạt 16/17. Ca đổi người duyệt nay chờ phản hồi HTTP 200 của đúng yêu cầu cũ khi phiên đã đóng, vẫn kiểm không áp dụng dữ liệu cũ và chỉ hiện hồ sơ phiên mới. Kết quả cuối Chrome 17/17, bỏ qua 0, exit 0, xem e2e-v3.log. Không nới kiểm tra frontend.
- Không đổi schema, dependency, pipeline OCR hoặc chạy inference. Không kiểm accuracy, dữ liệu thật hay CI từ xa. `git diff --cached --check` đạt. `git diff --check` toàn repo còn khoảng trắng có sẵn tại tests/e2e/dashboard.spec.cjs và tabs.spec.cjs. Không sửa ngoài phạm vi.

## Ngân sách và bước tiếp

Giữ nguyên số cũ (sổ cục bộ) 252 017 input chưa cache, 43 655 output, 5 ID con. Người dùng phê duyệt riêng đợt sửa critical từ 06:00:39.224 UTC, 120 000 chưa cache và 35 000 output, không mở thêm ID. Dùng sổ riêng .tmp/gd15-review-7d96.json, không thay hạn mức chung. Lúc 13:13:10 UTC+7 trước ghi bàn giao, CLI ghi 75 209 chưa cache, 16 778 output, 57 phản hồi, WATCH. Không có subagent mới nên không có mẫu cache lạnh mới. Lead tự viết và chạy test. Kiểm thử và review độc lập bản sửa còn thiếu.

Bước tiếp là đối chiếu độc lập bốn nhóm trên đúng dấu vết, gồm các tệp mới và phản ví dụ, trước quyết định nghiệm thu. Để hoàn tác mã, so từng tệp với bản trước, gỡ riêng phần sửa đợt này và chạy lại kiểm thử. Không reset cây làm việc, không phục hồi đè kho vận hành.
