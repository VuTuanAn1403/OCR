# Lõi DTI_AR

[Thang điểm cho chuyên gia](../../docs/THANG_DIEM_18_V3_1.md) · [Mô tả 18 chỉ báo](config/indicators_18.yaml) · [Ánh xạ 86 từ khóa](config/keyword_mapping.yaml) · [Lọc nhiễu](config/exclusions.yaml)

Thư viện `dti_engine` dùng Python của [Backend](../README.md). API và CLI dùng chung lõi. Không cần GPU khi phân tích lại nguồn OCR đã có. Chạy thử bằng `.\.venv\Scripts\python.exe -B -X utf8 -m pytest -p no:cacheprovider dti/tests -q` tại `backend`.

## Từ báo cáo đến điểm đề xuất

1. Cầu nối CPU xác minh hồ sơ OCR, đối chiếu hash của PDF và truy về bộ trích xuất. `result.md` phục vụ đọc và kiểm tra nội dung. Để định vị trang, chữ và ô bảng, [mô-đun đọc nguồn](src/dti_engine/source/__init__.py) cần thêm `document.json`, `extraction.json` cùng thông tin xác minh.
2. Tìm ứng viên theo từng chỉ báo trong báo cáo. [Bộ tìm kiếm](src/dti_engine/retrieval/__init__.py) kết hợp BM25, cụm từ, vị trí khớp và ngữ cảnh. Số lượt khớp chỉ hỗ trợ tìm kiếm. Đoạn có từ khóa nhưng sai chủ thể hoặc sai nghĩa có thể bị loại. Đoạn đủ điều kiện vẫn có thể được tìm thấy khi bộ đếm trả 0.
3. [Quy tắc chấm](src/dti_engine/scoring/__init__.py) xét mức độ thực hiện, thời điểm và số liệu liên quan. Khi xác định xung đột, giữ dẫn chứng phản bác và yêu cầu rà soát. Mỗi mã hiển thị tối đa 5 gợi ý. Những phần không đủ căn cứ cần chuyên gia kiểm tra trên trang gốc.
4. Lưu điểm máy riêng. Chuyên gia có thể duyệt, sửa, chọn thêm nguồn hoặc ghi thiếu dữ liệu. Điểm phản ánh **mức công bố trong báo cáo thường niên**. Các điểm chưa duyệt chưa đủ để kết luận về doanh nghiệp.

## Trọng số và tính tổng

Gọi `Sᵢ` là điểm 0–3 của mã i, `wᵢ` là trọng số, tổng 18 trọng số bằng 1. [Bộ tính](src/dti_engine/weighting/__init__.py) cộng đóng góp `100 × wᵢ × Sᵢ / 3` cho đủ 18 mã cùng loại. Điểm trụ bằng tổng đóng góp của 3 mã chia tổng trọng số của trụ. Khi đủ điểm và mọi mã đều bằng 2, tổng là 66,67/100 sau khi làm tròn. Thiếu một mã thì trụ liên quan và tổng cùng loại để trống.

| Trạng thái | Trọng số sử dụng |
|---|---|
| `PROVISIONAL` | 50% [AHP mẫu](config/ahp_demo.json) và 50% chia đều. Ví dụ mỗi mức tăng ST2 đóng góp khoảng 1,90 điểm ở bộ này. |
| `FROZEN_PILOT` | 50% AHP và 50% Entropy từ tập tham chiếu do người dùng chọn sau khi duyệt. Ghi nguồn AHP `DEMO` hoặc `SURVEY` và phiên bản. Không tự khớp lại khi thêm báo cáo. |

AHP dùng một ma trận 6×6 và sáu ma trận 3×3. Kiểm tra tính đối nghịch và CR dưới 0,10. Khi có nhiều phiếu, tổng hợp từng cặp bằng trung bình nhân. Chỉ số Kendall W và các cặp có ý kiến ngược chiều giúp đọc mức đồng thuận.

Với mỗi năm đủ ít nhất hai doanh nghiệp và có biến thiên, cộng 1 vào điểm đã duyệt rồi chuẩn hóa từng cột theo tổng cột thành tỷ lệ `p`. Tính lượng thông tin `1 + Σ(p × ln p) / ln n` với `n` doanh nghiệp. Chuẩn hóa 18 giá trị, lấy trung bình đều các năm hợp lệ và chuẩn hóa lại. Nếu mọi năm đều bị loại thì không chốt. Độ lệch chuẩn, CRITIC và các biến thể Entropy dùng để xem độ nhạy.

Lượt cũ giữ nguyên phiên bản của nó. Khi so sánh qua năm, dùng cùng phiên bản và cùng thang chấm cho tập báo cáo đã duyệt. Lượt thử chưa có đủ nhãn độc lập để báo cáo độ chính xác hoặc dùng làm tập đánh giá AI.
