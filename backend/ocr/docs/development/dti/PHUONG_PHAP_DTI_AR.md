# Phương pháp tính DTI_AR và kiểm tra độ nhạy

[Trở về kế hoạch V2](KE_HOACH_TICH_HOP_DTI_V2.md) · [Đối chiếu 18 chỉ báo với Phụ lục II](DOI_CHIEU_18_25.md)

**Trạng thái** · Đặc tả đề xuất cho nghiên cứu. Đã tính lại ví dụ số và kiểm tra dữ liệu đầu vào. Chưa có nhãn độc lập, phiếu AHP đã xác nhận hoặc bộ trọng số nghiên cứu đã chốt.

## 1. Đại lượng cần đo

Mỗi quan sát là một báo cáo của một doanh nghiệp trong một năm. Điểm phản ánh mức độ có dẫn chứng về chuyển đổi số được công bố trong báo cáo đó. Điểm thấp có thể do chất lượng OCR hoặc mức công bố thông tin. Không suy diễn mức độ triển khai thực tế chỉ từ việc thiếu dẫn chứng.

Giữ 6 trụ cột, mỗi trụ cột 3 chỉ báo. Với điểm nguyên `S_i` từ 0 tới 3, trọng số cuối `w_i` không âm và tổng 18 trọng số bằng 1, tính

```text
w_i         = 0,5 × a_i + 0,5 × e_i
đóng_góp_i  = 100 × w_i × S_i / 3
DTI_AR      = tổng đóng_góp_i của 18 chỉ báo
điểm_trụ_j  = tổng đóng_góp_i thuộc trụ j / tổng w_i thuộc trụ j
```

Chỉ làm tròn đến 2 chữ số khi hiển thị. Điểm trụ trong khoảng 0–100. Cộng 6 điểm trụ sau khi nhân với trọng số tương ứng phải khớp điểm tổng trước làm tròn. Khi sửa IN2 từ 1 thành 2, nếu trọng số của nó bằng 6%, tổng tăng đúng 2 điểm.

Tính riêng điểm máy và điểm duyệt. Chỉ tính tổng cho một bộ đủ 18 giá trị hợp lệ, chỉ tính điểm trụ khi đủ 3 giá trị. Hiện số chỉ báo đã duyệt và lý do thiếu ở các bộ còn lại. Không chèn điểm máy vào ô duyệt trống, thay ô thiếu bằng 0 hay chia lại trọng số cho các ô có dữ liệu. Nếu người duyệt xác nhận được dẫn chứng từ PDF khi OCR đọc sai, ghi bản chép của người duyệt tách khỏi văn bản OCR.

## 2. Tập tham chiếu và dữ liệu nhiều năm

Đọc trực tiếp `BaiBao/Kiem_tra_2000_20261204/Danh_muc_500_ban_ghi.csv` dưới dạng UTF-8 chấp nhận BOM. Có 500 cặp mã–năm khác nhau. Mỗi năm từ 2020 đến 2024 có 100 dòng, tổng cộng 228 mã. Đây là danh mục, chưa xác minh đủ 500 PDF. CSV thiếu ngành. Dùng mã đã chuẩn hóa khoảng trắng và chữ hoa, đối chiếu trường hợp doanh nghiệp đổi mã trước khi gộp.

| Số năm có mặt | Số mã | Số bản ghi |
|---:|---:|---:|
| 1 | 73 | 73 |
| 2 | 70 | 140 |
| 3 | 54 | 162 |
| 4 | 30 | 120 |
| 5 | 1 | 5 |
| **Tổng** | **228** | **500** |

**Mặc định đề xuất cho phân tích hồi cứu.** Người dùng chọn và lưu danh sách tham chiếu. Chỉ lấy bản ghi đã duyệt đủ 18 chỉ báo, cùng phiên bản thang chấm và có đủ nguồn. Khử trùng PDF bằng SHA-256. Nếu một mã–năm có nhiều PDF khác nhau, người quản lý chọn một bản chính và ghi lý do. Chặn chốt khi có xung đột chưa xử lý. Hiển thị danh sách bị loại, nguyên nhân, phân bố ngành và năm trước khi xác nhận.

Với từng doanh nghiệp g và từng chỉ báo i, lấy trung bình các điểm đã duyệt trong các năm được chọn, gọi là `x_gi`. Mỗi doanh nghiệp đóng một hàng vào ma trận Entropy. Không làm tròn trung bình và chỉ dùng trung bình khi ước lượng trọng số. Khi chấm DTI_AR vẫn dùng điểm nguyên của từng báo cáo. Cách này cân bằng đóng góp theo doanh nghiệp, song làm giảm dao động giữa các năm. Đối chiếu với phương án chỉ dùng năm 2024 và phương án gộp tất cả quan sát trong báo cáo độ nhạy.

Tập dùng để đánh giá độc lập tách theo doanh nghiệp trước khi chọn tập tham chiếu. Giữ mọi năm của cùng doanh nghiệp trong một tập. Với nghiên cứu dự báo theo thời gian, chốt trọng số từ dữ liệu có trước kỳ cần dự báo. Không dùng bộ tham chiếu hồi cứu có chứa dữ liệu tương lai để kết luận khả năng dự báo.

## 3. Entropy khi nhiều chỉ báo bằng 0

Phương pháp mẫu dùng tỷ trọng điểm của từng báo cáo trong một cột. Vì thế một cột chỉ có một điểm khác 0 có thể nhận trọng số cao do điểm dồn vào một đơn vị. Đây là hệ quả của cách đo mức tập trung, không phải lỗi số học. Nó có thể không phù hợp với mục tiêu ưu tiên các chỉ báo phân biệt được nhiều mức trưởng thành.

**Đề xuất thử nghiệm V2** dùng dịch trục `c = 1` cho từng cột khi tính Entropy. Giữ nguyên điểm dùng chấm doanh nghiệp. Với `m` doanh nghiệp khác nhau trong tập tham chiếu và `m ≥ 2`, tính

```text
y_gi = x_gi + c
p_gi = y_gi / tổng_g y_gi
H_i  = −tổng_g (p_gi × ln(p_gi)) / ln(m)
d_i  = max(0, 1 − H_i)
e_i  = d_i / tổng_k d_k
```

Cột hằng có `d_i = 0`, vẫn nhận phần trọng số AHP. Không thêm hằng số 0,005 vào phương án V2. Nếu có dưới 2 doanh nghiệp, toàn ma trận hằng hoặc tổng độ phân kỳ ≤ 10⁻¹², dùng `e_i = 1/18` để xem tạm và chặn chốt Entropy nghiên cứu. Khi chưa có bộ đã chốt hoặc người dùng chưa chọn bộ đã chốt, giao diện xem tạm cũng dùng 1/18 cho phần Entropy. Tách riêng màn hình thử các bộ trọng số.

### Ví dụ có thể tính lại

Hai cột giả lập là A = [1,0,0,0,0,0,0,0,0,0] và B = [1,1,2,2,2,2,3,3,3,3]. Số dưới đây tính bằng log tự nhiên, so sánh trong cùng một ma trận, trước khi trộn với AHP.

| Cách tính | Độ phân kỳ dùng cho A | Độ phân kỳ dùng cho B | Tỷ số A/B |
|---|---:|---:|---:|
| Mẫu, cộng 0,0001 trước chuẩn hóa và 0,005 sau khi tính độ phân kỳ | 1,001013 | 0,032288 | 31,00 |
| Dịch 0,5, bỏ 0,005 | 0,040099 | 0,017696 | 2,27 |
| **Dịch 1, bỏ 0,005** | **0,013340** | **0,012429** | **1,07** |
| Dịch 2, bỏ 0,005 | 0,003967 | 0,007110 | 0,56 |

Với công thức mẫu, độ phân kỳ có làm trơn của cột toàn 0 tăng khoảng 200 lần khi xuất hiện một điểm 1 trong ví dụ. Trọng số sau chuẩn hóa còn phụ thuộc tổng của các cột, điểm DTI cuối còn phụ thuộc AHP. Vì vậy không thể nói điểm DTI tăng 200 lần. Phép dịch 1 cũng là một giả định về khoảng cách giữa các mức thứ bậc. Ví dụ minh họa độ nhạy, chưa xác nhận phép dịch tối ưu trên dữ liệu thực.

## 4. AHP, thử độ nhạy và chốt phiên bản

**Đầu vào AHP.** Nhập JSON theo từng phiếu, gồm mã người chấm đã ẩn danh, nguồn khảo sát, ngày, thứ tự mã và 7 ma trận so sánh cặp. Một ma trận 6 × 6 cho sáu trụ, sáu ma trận 3 × 3 cho các chỉ báo trong từng trụ. Kiểm tra đủ mã, giá trị hữu hạn dương, đường chéo bằng 1 và tính nghịch đảo trong sai số 10⁻⁶. Lưu bản gốc, ghi lỗi rõ ràng, không âm thầm sửa phiếu. Ma trận mẫu dùng cho bản minh họa và luôn hiển thị nguồn `DEMO`.

**Cách tính.** Giữ quy tắc chuẩn hóa cột và lấy trung bình dòng như hàm `compute_ahp_weights` của dự án mẫu, bỏ làm tròn trung gian. Tính λ bằng trung bình của từng phần tử (Aw)ᵢ/wᵢ, CI = max(0, (λ−n)/(n−1)), CR = CI/RI. Dùng RI = 0,58 cho n = 3 và 1,24 cho n = 6. Nếu CR ≥ 0,10, yêu cầu rà phiếu trước khi gộp. Với các phiếu hợp lệ, lấy trung bình nhân theo từng cặp, trọng số chuyên gia bằng nhau. Kiểm CR lại cho 7 ma trận nhóm. Nhân trọng số trụ với trọng số cục bộ và chuẩn hóa để thu `a_i`. CR đo tính nhất quán, không chứng minh nội dung đúng.

**Ba trạng thái tách biệt.**

| Trạng thái | Điều kiện và cách dùng |
|---|---|
| `PROVISIONAL` | Khởi động ngay bằng AHP mẫu và Entropy đều. Ghi “Điểm tạm” trên web và file xuất. |
| `FROZEN_PILOT` | Có ít nhất 2 doanh nghiệp đã duyệt, có biến thiên, có phiên bản cố định. Cho phép AHP mẫu có ghi nguồn. Dùng thử quy trình, không công bố là bộ trọng số nghiên cứu. |
| `FROZEN_RESEARCH` | Chỉ bật khi có giao thức nghiên cứu được người phụ trách xác nhận, mẫu đáp ứng các ngưỡng đã đăng ký, phiếu AHP có nguồn và đạt kiểm tra, báo cáo độ nhạy được xem và xác nhận. |

Giao thức nghiên cứu ghi rõ khung mẫu, năm, ngành, số doanh nghiệp tối thiểu tổng thể và mỗi ngành, số phiếu hợp lệ tối thiểu, tiêu chí ổn định và người phê duyệt. Để trống giao thức thì chỉ có hai trạng thái đầu. Không dùng một ngưỡng tùy ý như 2 hay 30 báo cáo để khẳng định tính đại diện. Các nhóm ngành chưa xác minh ghi `UNKNOWN`, không tự gán ngành theo tên doanh nghiệp.

**Báo cáo độ nhạy bắt buộc trước khi chốt nghiên cứu.** Giữ cùng thang điểm và tập báo cáo được chấm. So sánh công thức gốc, dịch 0,5, 1, 2, AHP thuần và trọng số đều. Với mô hình chính, kiểm thêm cách chọn năm và lần lượt loại từng doanh nghiệp tham chiếu. Ghi tỷ lệ điểm 0, số doanh nghiệp đóng góp, trọng số lớn nhất, chênh lệch DTI tuyệt đối trung vị và lớn nhất, thay đổi thứ hạng và Spearman có xử lý đồng hạng. Nếu thiếu giao tập hoặc thứ hạng hằng, ghi không tính được. Không lựa công thức theo kết quả thuận lợi trên tập kiểm định.

**Tái lập.** Lưu `weights.json` bất biến theo phiên bản, bao gồm danh sách nguồn và phiên bản điểm duyệt, mã băm phiếu, cách gộp, CR, biến thể Entropy, tham số, 18 trọng số từng phần và kết hợp, phiên bản thang chấm, thời điểm và người chốt. Ghi mã băm nội dung trong hồ sơ lượt chạy. Khi thay đổi điểm tham chiếu, đánh dấu cần xem lại và tạo phiên bản mới nếu người dùng chọn tính lại. Không cập nhật ngầm điểm cũ. So sánh hai đợt bằng cùng phiên bản thang chấm và trọng số, cùng loại điểm. Khi khác trọng số, cho phép tính lại từ vector điểm còn hợp lệ vào một bản xuất mới.

## 5. Kiểm soát chất lượng khoa học

- **Duyệt có gợi ý** phục vụ vận hành và xây tập tham chiếu đã duyệt. Ghi rõ người duyệt đã thấy gợi ý. Không lấy các quyết định này làm nhãn độc lập để tự đo độ chính xác.
- **Chấm độc lập** dùng PDF và tìm kiếm toàn văn, ẩn kết quả máy và ý kiến người khác ở cả giao diện lẫn API. Hai chuyên gia làm độc lập trước khi phân xử bất đồng. Khóa từng lượt, ghi lại người chấm, dẫn chứng và lịch sử tiếp xúc với gợi ý. Một người từng xem gợi ý của chính báo cáo đó không tạo nhãn mù cho báo cáo ấy.
- **Tìm dẫn chứng** đo tỷ lệ chỉ báo có bằng chứng chuẩn được tìm thấy trong 5 kết quả đầu. Khớp theo tài liệu, chỉ báo, trang và đoạn hoặc ô nguồn được chuyên gia xác nhận. Chỉ trùng trang chưa đủ. Ghi riêng tỷ lệ dẫn chứng khớp nguồn và sai số OCR trên số liệu được dùng.
- **Chấm điểm** báo ma trận nhầm lẫn 0–3, MAE và Cohen’s kappa trọng số bậc hai. Tách đồng thuận giữa hai người và máy so với nhãn đã phân xử. Phân biệt sai do thiếu đoạn với sai do áp quy tắc bằng cách chấm lại trên đoạn chuẩn. Báo cả độ phủ, số mẫu thiếu, tỷ lệ bỏ qua, kết quả từng ngành và năm. Chỉ số không xác định giữ trống kèm lý do.
- **So sánh AI** dùng cùng tập kiểm định đã khóa, phiên bản nguồn và trọng số. Đo riêng thời gian, bộ nhớ và chi phí. Chỉ xem xét thay bộ quy tắc khi đạt mục tiêu đăng ký trước. Không mang sang điểm tin cậy mặc định, ngưỡng kẹp kết quả hoặc bản ghi chuyên gia tạo từ điểm máy trong dự án mẫu.

Dấu vết đối chiếu mã mẫu nằm ở `backend/weighting_reliability.py`, các hàm `compute_ahp_weights`, `compute_entropy_weights_18`, `compute_combined_weights_18`, `compute_dti_ar_score`, và `backend/database.py` của dự án AI. Phương pháp V2 thay đổi cách lấy mẫu và biến đổi dữ liệu cho Entropy, nên cần ghi phiên bản riêng kể cả khi vẫn giữ tỷ lệ 50/50.
