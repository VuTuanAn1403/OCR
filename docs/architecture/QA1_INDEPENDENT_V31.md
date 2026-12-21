# Đối chiếu độc lập thiết kế V3.1 · QA1 và QA1.1

**Bản CPU hiện hành là QA1.1.** Reviewer độc lập yêu cầu sửa QA1 và sau đó duyệt các sửa đổi QA1.1 trong phạm vi hồi quy đã kiểm. Chưa có phê duyệt độc lập toàn bộ V3.1 hoặc dữ liệu thật. M.4 giữ nguyên staged, activated=false.

## Quyết định và phạm vi

Agent độc lập `qa_review` chỉ đọc, đã rà bản cài QA1, mã, tài liệu và nhật ký. Lead tái hiện, sửa, chạy kiểm thử và đóng gói. Cùng reviewer đối chiếu lại diff và bằng chứng, không trực tiếp chạy ứng dụng. Đây là bản tổng hợp của Lead.

- **QA1 · REQUEST_CHANGES**. Khoản chi xây nhà máy làm ST2 tăng sai từ 1 lên 3. Khoản giải ngân cho nhà máy làm tăng từ 1 lên 2. Lead cũng tái hiện việc bỏ qua bằng chứng trong câu OCR dài hơn 1.600 ký tự.
- **QA1.1 · APPROVE trong phạm vi sửa lỗi CPU**. Tách khoản chi cho mục đích khác, giữ trường hợp giải ngân cho dự án số, đọc câu OCR dài và kiểm khoảng cách giữa từ chỉ hoạt động và chủ đề theo thứ tự xuất hiện. Luật vẫn dựa vào mẫu ngôn ngữ, chưa chứng minh mọi cách viết nhiều dự án trong một câu.
- Chỉ một tệp trong gói 445 tệp thay đổi so với QA1, `backend/dti/src/dti_engine/scoring/__init__.py`. Giữ mã thang ST2 V2, thay mã băm triển khai. Hồ sơ cũ giữ nguyên kết quả đã lưu. Muốn áp dụng quy tắc mới cần phân tích lại trên lượt mới. Không tự chuyển quyết định cũ khi khác mã quy tắc hoặc điểm máy.

## Ma trận đối chiếu

| Thiết kế | Căn cứ và giới hạn |
|---|---|
| §1 · điểm và trọng số | Đã đóng lỗi ST2 trên mẫu. weighting/totals và panel kiểm điều kiện 3/18 điểm, tách điểm máy và duyệt, phối hợp AHP và Entropy. Không công bố độ chính xác. |
| §2.1 · chức năng | Duyệt phần CPU có bằng chứng trên QA1 với 4 tab, lịch sử và xuất. QA1.1 kiểm lại riêng luồng ST2. |
| §2.2–2.4 · gói, môi trường và cấu hình | Duyệt gói Windows CPU và cách tách kho thử. Đã kiểm hai môi trường, tệp khóa, hash và kho mẫu. Chưa kiểm máy trắng hoặc mọi cấu hình ghi đè. |
| §2.5 · vận hành độc lập | Có biên bản tích hợp và M.3 trên bản sao. Chưa nghiệm thu toàn bộ mô hình, GPU, kho thật và chuyển dịch vụ. |
| §3 · dữ liệu | Đã rà bridge, kiểm hash, nối khối, truy hồi, WAL, duyệt và xuất. Lỗi ST2 đã đóng. Chưa xác nhận mọi biến thể hợp đồng. |
| §3.1 · chạy lại | Duyệt cơ chế CPU đã rà. Bộ test_flow kiểm nhập lặp, mã nguồn, cấu hình, biên nhận, điểm máy và tìm tác vụ ngoài danh sách gần nhất. |
| §4 · mốc 0–1 | Đã đối chiếu cấu hình và tính đồng nhất gói. Không kiểm lại 10 nguồn lưu trữ 1.172 trang trên QA1.1. |
| §4 · mốc 2–3 | Hồi quy DTI, dịch vụ xuất, Chrome và ERP/ST2 có bằng chứng. Không dùng kiểm thử dịch vụ để khẳng định đã kiểm riêng lệnh CLI xuất. |
| §4 · mốc 4–5 | Có ca API về trọng số, chấm độc lập, xung đột và hủy. Chưa xác nhận toàn bộ quy trình nghiên cứu, nhãn thật hoặc chuỗi nhận dạng GPU mới. |

## Kiểm chứng trên bản sửa

- Trước sửa có 4 ca phân biệt khoản chi và 2 ca câu dài thất bại. Sau sửa, chạy `python -B -X utf8 -m pytest -p no:cacheprovider -q backend/dti/tests backend/api/tests/test_flow.py --tb=short` với Python dự án. Đạt 78/78, một cảnh báo Starlette về httpx. Có 11 ca mới. Ruff đạt trên hai tệp thay đổi.
- Kho tạm tạo từ nguồn mô phỏng đã thay câu đầu vào. Điểm ST2 của AAA, BBB, CCC, DDD và EEE lần lượt là 1, 1, 2, 3, 3. Chrome xác nhận một quyết định ST2 cho AAA, đọc lại nháp, lịch sử và tải cả JSON và Excel. Điểm máy và duyệt cùng bằng 1. Lý do xuất hiện ở Indicators_18 và Review_History trong Excel 6 trang.
- Thư mục cài mới `C:/kk_2/CPU V31 T15 QA1.1`. Gói `.tmp/qa1-review/DTI-CPU-V31-QA1.1.zip`. SHA-256 `58efdba4fa86a7b5ae2e9ab00d82cb9bfb64823f8822d852d94f7d3c0a09957f`. Cả 445 tệp khớp ZIP. Không ghi đè QA1, không thay frontend/dist, không đo lại T15 trong lượt này. Bằng chứng trước sửa và sau sửa tách riêng trong `.tmp/qa1-review`.
