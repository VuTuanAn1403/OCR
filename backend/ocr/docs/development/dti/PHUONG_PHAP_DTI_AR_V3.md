# Phương pháp tính DTI_AR và kiểm tra độ nhạy (Bản V3)

[Trở về kế hoạch V3](KE_HOACH_TICH_HOP_DTI_V3.md) · [Đối chiếu 18 chỉ báo với Phụ lục II V3](DOI_CHIEU_18_25_V3.md) · [Bản V2 lịch sử](PHUONG_PHAP_DTI_AR.md)

**Trạng thái** · Đặc tả phương pháp luận cập nhật sau phản biện V2. Toàn bộ ví dụ số đã được kiểm tính lại trực tiếp bằng Python trên `.venv` của `OCR_pdf`. Chưa có tập nhãn độc lập, phiếu khảo sát AHP đã xác nhận hoặc bộ trọng số nghiên cứu đã chốt.

## 1. Đại lượng cần đo

Mỗi quan sát là một báo cáo thường niên của một doanh nghiệp trong một năm. Điểm phản ánh **mức độ có dẫn chứng về chuyển đổi số được công bố trong báo cáo đó** (`DTI_AR`). Điểm thấp có thể phản ánh mức độ công bố thông tin hoặc chất lượng nhận dạng OCR, không tự đồng nghĩa năng lực vận hành thực tế bằng không.

Giữ 6 trụ cột, mỗi trụ cột gồm 3 chỉ báo (`INDICATORS_18`). Với điểm nguyên `S_i` thuộc `{0, 1, 2, 3}`, trọng số thành phần `a_i` (AHP) và `e_i` (khách quan) không âm có tổng bằng 1:

```text
w_i         = 0,5 × a_i + 0,5 × e_i
đóng_góp_i  = 100 × w_i × S_i / 3
DTI_AR      = tổng đóng_góp_i của 18 chỉ báo
điểm_trụ_j  = tổng đóng_góp_i thuộc trụ j / tổng w_i thuộc trụ j
```

Chỉ làm tròn đến 2 chữ số thập phân khi hiển thị. Điểm từng trụ nằm trong khoảng 0–100; tổng có trọng số của 6 trụ khớp `DTI_AR` trước khi làm tròn.

**Quy tắc bảo toàn thiếu dữ liệu:** Tách biệt điểm đề xuất của máy, điểm chuyên gia duyệt và bản chép tay của người duyệt (khi người duyệt đọc từ ảnh PDF lúc OCR nhận dạng sai). Chỉ tính `DTI_AR` khi một bộ có đủ 18 giá trị hợp lệ, và chỉ tính điểm trụ khi trụ đó đủ 3 giá trị hợp lệ. Các bản ghi có `NOT_EVALUATED` hiển thị số chỉ báo hợp lệ kèm lý do thiếu; **tuyệt đối không** chèn điểm máy vào ô duyệt còn trống, không thay ô thiếu bằng 0 và không chia lại trọng số cho phần có dữ liệu.

## 2. Tập tham chiếu và xử lý bảng dữ liệu mất cân bằng (Unbalanced Panel)

Đọc tệp [Danh_muc_500_ban_ghi.csv](file:///C:/kk_2/BaiBao/Kiem_tra_2000_20261204/Danh_muc_500_ban_ghi.csv) bằng mã hóa `utf-8-sig` (bắt buộc xử lý UTF-8 BOM ở tên cột `company_code`). Danh mục gồm đúng **500 bản ghi** mã–năm khác nhau từ 2020 đến 2024 (**mỗi năm có đúng 100 doanh nghiệp duy nhất**, không trùng doanh nghiệp trong cùng năm) và **228 mã doanh nghiệp** duy nhất; thiếu cột ngành.

| Số năm xuất hiện | Số mã doanh nghiệp | Số bản ghi | Tác động nếu lấy trung bình theo DN |
|---:|---:|---:|---|
| 1 | 73 | 73 | Giữ nguyên phương sai `{0, 1, 2, 3}` lớn nhất |
| 2 | 70 | 140 | Phương sai co lại theo cỡ năm |
| 3 | 54 | 162 | Phương sai co lại tiếp |
| 4 | 30 | 120 | Bị làm phẳng rõ rệt |
| 5 | 1 | 5 | Bị làm phẳng mạnh nhất (~1/5) |
| **Tổng** | **228** | **500** | **73 mã 1 năm chi phối bất cân xứng độ phân kỳ** |

**Tại sao V3 thay thế mặc định "trung bình theo doanh nghiệp" của V2:** Phương án trung bình theo doanh nghiệp (`x_gi`) dù ngăn các mã xuất hiện nhiều năm lặp lại trọng số mẫu, nhưng trên dữ liệu bảng mất cân bằng (unbalanced panel) nó tạo hai sai lệch mới: (1) phương sai cột bị co không đều giữa nhóm 73 mã 1 năm và nhóm 31 mã 4–5 năm; (2) một doanh nghiệp chỉ có mặt năm 2020 bị đặt ngang hàng với một doanh nghiệp chỉ có mặt năm 2024, làm phương pháp khách quan trộn lẫn **chênh lệch giữa các doanh nghiệp** với **xu hướng số hóa theo thời gian 2020→2024**.

**Phương án mặc định V3 (Ước lượng cắt ngang theo từng năm, rồi lấy trung bình):**
1. Lọc tập tham chiếu chỉ giữ các bản ghi đã duyệt đủ 18 chỉ báo, cùng `rubric_version`, đủ nguồn OCR xác minh; khử trùng theo `pdf_sha256` (nếu một cặp mã–năm có nhiều PDF, người quản lý chọn bản chính và ghi lý do; chặn chốt khi còn xung đột).
2. Với từng năm `t` đạt ngưỡng cỡ mẫu hợp lệ tối thiểu trong giao thức nghiên cứu (trong bộ 500 bản ghi, mỗi lát cắt năm `t` chứa các doanh nghiệp độc lập theo năm): tính riêng vector trọng số khách quan `e^(t)` từ ma trận điểm nguyên `{0, 1, 2, 3}` của năm `t`.
3. Tổng hợp qua tập năm `T` được chọn bằng trung bình đều (hoặc trung bình có trọng số theo số doanh nghiệp hợp lệ `n_t` của từng năm, ghi rõ trong giao thức) rồi chuẩn hóa tổng bằng 1:

```text
e_i = (tổng theo t trong T của w_năm_t × e_i^(t)) / chuẩn hóa tổng bằng 1
```

Khi tính điểm `DTI_AR` cho từng báo cáo vẫn dùng điểm nguyên `S_i` của chính báo cáo đó. Trong báo cáo độ nhạy bắt buộc đối chiếu phương án mặc định V3 này với ba biến thể: (a) một năm gốc duy nhất (ví dụ 2024), (b) trung bình theo doanh nghiệp (phương án V2), và (c) gộp tất cả quan sát (`pooled`).

**Tách tập đánh giá độc lập:** Tách theo mã doanh nghiệp trước khi chọn tập tham chiếu, giữ toàn bộ các năm của cùng một doanh nghiệp trong cùng một tập (`train/reference` hoặc `blind test`). Nếu nghiên cứu theo hướng dự báo theo thời gian, chỉ chốt trọng số từ dữ liệu của các năm trước kỳ dự báo.

## 3. Trọng số khách quan trên thang `0–3`: Entropy, thiên lệch mức trung bình và CRITIC

### 3.1. Phân tích định lượng hạn chế của Entropy gốc và Entropy dịch trục `c = 1`

Dự án mẫu (`weighting_reliability.py`) tính Shannon Entropy trên tỷ trọng `p_gi = (S_gi + 10⁻⁴) / tổng_g (S_gi + 10⁻⁴)` kèm làm trơn `+ 0,005`. Khi cột thưa (nhiều điểm 0), tỷ trọng dồn vào một vài doanh nghiệp khiến độ phân kỳ vọt gần `1,00` dù độ biến thiên thực rất thấp.

Phương án thử nghiệm V2 đề xuất dịch trục `y_gi = S_gi + c` với `c = 1` (`p_gi = y_gi / tổng_g y_gi`, `H_i = −tổng_g(p_gi × ln p_gi) / ln m`, `d_i = max(0, 1 − H_i)`, `e_i = d_i / tổng_k d_k`, bỏ hằng số `0,005`). Tuy nhiên, phép phân tích giải tích và kiểm tính Python trên V3 chỉ ra một hạn chế cốt lõi còn tồn tại:

- Vì dùng tỷ trọng `p_gi`, độ phân kỳ Shannon Entropy xấp xỉ `Var(y) / (2 × ȳ² × ln m)`. Nghĩa là công thức đo **độ phân tán tương đối so với giá trị trung bình**, không bất biến trước phép tịnh tiến.
- Với dịch trục `c = 1`: một chỉ báo phân hóa ở mức thấp (`0–1`) có trung bình `ȳ = 1,5`, trong khi một chỉ báo phân hóa giống hệt ở mức trưởng thành (`2–3`) có trung bình `ȳ = 3,5`. Do `(3,5 / 1,5)² = 5,44`, chỉ báo ở mức `2–3` bị giảm trọng số gần **5,5 lần** dù độ lệch chuẩn bằng nhau hoàn toàn (`0,5270`). Ngoài ra, cột chỉ có 1 điểm `3` hiếm (`[3, 0×9]`) vẫn nhận độ phân kỳ cao gấp **`5,74` lần** cột phân hóa đủ mức `1–3` (`[1,1,2,2,2,2,3,3,3,3]`).

### 3.2. Bảng ví dụ số có thể kiểm lại trực tiếp

Năm cột giả lập cỡ mẫu `m = 10` (mọi số bên dưới đã kiểm chứng chính xác bằng Python dùng `ln` tự nhiên và độ lệch chuẩn mẫu `ddof=1`):

- `A_rare1    = [1, 0, 0, 0, 0, 0, 0, 0, 0, 0]` (`mean = 0,10`, `SD = 0,3162`)
- `A_rare3    = [3, 0, 0, 0, 0, 0, 0, 0, 0, 0]` (`mean = 0,30`, `SD = 0,9487`)
- `B_gradual  = [1, 1, 2, 2, 2, 2, 3, 3, 3, 3]` (`mean = 2,20`, `SD = 0,7888`)
- `C_low_0_1  = [0, 0, 0, 0, 0, 1, 1, 1, 1, 1]` (`mean = 0,50`, `SD = 0,5270`)
- `D_high_2_3 = [2, 2, 2, 2, 2, 3, 3, 3, 3, 3]` (`mean = 2,50`, `SD = 0,5270`)

| Cột kiểm thử (`m = 10`) | `d_orig` (mẫu + `10⁻⁴` + `0,005`) | `d(c = 1)` (bỏ `0,005`) | `d(c = 2)` (bỏ `0,005`) | `SD(x/3)` (nền tảng CRITIC) |
|---|---:|---:|---:|---:|
| `A_rare1` (`mean = 0,10`) | 1,001013 | 0,013340 | 0,003967 | 0,105409 |
| `A_rare3` (`mean = 0,30`) | 1,003527 | 0,071306 | 0,025811 | 0,316228 |
| `B_gradual` (`mean = 2,20`) | 0,032288 | 0,012429 | 0,007110 | 0,262937 |
| `C_low_0_1` (`mean = 0,50`) | 0,305587 | 0,024595 | 0,008745 | 0,175682 |
| `D_high_2_3` (`mean = 2,50`) | 0,013744 | 0,004447 | 0,002686 | 0,175682 |

Các tỷ số đối chiếu chính xác trước khi trộn với AHP:
- **Kiểm tra thiên lệch mức trung bình (`C_low_0_1 / D_high_2_3`, cùng phương sai `0,25`):** công thức mẫu = **`22,23` lần**; Entropy dịch `c = 1` = **`5,53` lần** (tỷ số này giữ nguyên `5,53` ngay cả khi mở rộng lên `m = 228`: `0,010431 / 0,001886`); chuẩn hóa biên cố định `SD(x/3)` = **`1,00` lần**.
- **Kiểm tra cột hiếm điểm `1` (`A_rare1 / B_gradual`):** công thức mẫu = **`31,00` lần**; dịch `c = 1` = **`1,07` lần**; `SD(x/3)` = **`0,40` lần**.
- **Kiểm tra cột hiếm điểm `3` (`A_rare3 / B_gradual`):** dịch `c = 1` = **`5,74` lần**; `SD(x/3)` = **`1,20` lần**.

### 3.3. Bổ sung phương pháp CRITIC trên thang chuẩn hóa cố định `0–3`

Để khắc phục triệt để thiên lệch `5,53` lần theo mức trung bình của Entropy và đồng thời xử lý tương quan đồng tuyến giữa các chỉ báo đi cùng nhau (như nhóm dữ liệu `DA1–DA2–DA3` hoặc `IN2–OP1`), V3 đưa **CRITIC** (*Criteria Importance Through Intercriteria Correlation*, Diakoulaki et al., 1995) cùng phương pháp độ lệch chuẩn **SD** làm ứng viên đối trọng chính thức trong phân hệ `dti_engine/weighting`:

```text
Bước 1 · Chuẩn hóa theo biên cố định thang 0–3:  z_gi = x_gi / 3   (thuộc [0, 1])
Bước 2 · Độ lệch chuẩn từng chỉ báo:              σ_i  = SD_sample(z_·i)
Bước 3 · Hệ số xung đột giữa cặp chỉ báo hoạt động (σ_i > 0, σ_j > 0):
         r_ij = PearsonCorr(z_·i, z_·j)
         C_i  = σ_i × tổng_{j có σ_j > 0} (1 − r_ij)    (nếu σ_i = 0 thì C_i = 0)
Bước 4 · Trọng số khách quan CRITIC:
         e_i^CRITIC = C_i / tổng_{k=1..18} C_k
```

**Lưu ý khi chọn phương pháp công bố:** `SD(x/3)` và `CRITIC(x/3)` dùng chung biên cố định `[0, 3]` nên **bất biến hoàn toàn trước phép tịnh tiến** (không bao giờ phạt các chỉ báo trưởng thành ở mức `2–3` như Entropy), đồng thời CRITIC giảm trọng số tương đối nếu hai chỉ báo cung cấp thông tin trùng lặp cao (`r_ij → 1`). Tuy nhiên, để giữ nghiêm kỷ luật khoa học, nhóm nghiên cứu **phải tiền đăng ký (pre-register) việc chọn công thức chính** (`Entropy dịch c = 1` hay `CRITIC(x/3)` hay `SD(x/3)`) trong giao thức nghiên cứu dựa trên lý luận đo lường và độ ổn định trên tập pilot, **không chọn biến thể vì điểm số thuận lợi hơn trên tập kiểm định cuối**. Nếu tất cả cột đều hằng hoặc tổng thông tin `<= 10⁻¹²`, sử dụng `e_i = 1/18` tạm và chặn chốt trọng số nghiên cứu.

## 4. AHP, kiểm tra đồng thuận liên chuyên gia, độ nhạy và chốt phiên bản

**Đầu vào và kiểm tra phiếu AHP:** Mỗi phiếu nhập dạng JSON gồm mã chuyên gia ẩn danh, nguồn khảo sát, ngày, thứ tự mã và **7 ma trận so sánh cặp** (một ma trận `6 × 6` cho 6 trụ cột và sáu ma trận `3 × 3` cho từng trụ cột). Xác minh đủ mã, giá trị hữu hạn dương, đường chéo bằng `1`, tính nghịch đảo `a_ji = 1/a_ij` trong sai số `10⁻⁶`. Lưu nguyên bản gốc, không âm thầm sửa phiếu lỗi. Ma trận mẫu trong dự án AI cũ chỉ dùng cho trạng thái minh họa và luôn gắn nguồn `DEMO`.

**Cách tính và chuẩn chỉ số ngẫu nhiên (Saaty, 1980):** Giữ quy tắc chuẩn hóa theo tổng cột và lấy trung bình dòng như `compute_ahp_weights`, loại bỏ làm tròn trung gian. Tính `λ_max` bằng trung bình của `(Aw)_i / w_i`, `CI = max(0, (λ_max − n)/(n − 1))`, `CR = CI / RI` với **`RI = 0,58` (`n = 3`)** và **`RI = 1,24` (`n = 6`)** theo chuẩn Saaty (1980). Phiếu có `CR >= 0,10` bị trả về rà soát trước khi hợp nhất.

**Bổ sung bắt buộc ở V3 · Kiểm tra đồng thuận liên chuyên gia (Inter-Expert Consensus):**
Chỉ kiểm tra `CR < 0,10` cho từng phiếu và ma trận trung bình nhân nhóm (AIJ) là **chưa đủ**, vì hai chuyên gia chấm trái ngược hoàn toàn (`a_ij = 5` và `a_ij = 1/5`) khi lấy trung bình nhân sẽ ra `1`, tạo ra một ma trận nhóm có `CR` rất thấp dù thực tế bất đồng tối đa. Trước khi cho phép chốt trạng thái nghiên cứu với `K >= 2` chuyên gia, hệ thống tính và hiển thị bắt buộc:
- **Kendall's `W`** trên vector trọng số/thứ hạng ưu tiên giữa `K` chuyên gia (mục tiêu đồng thuận rõ ràng trước khi gộp, báo cảnh báo nếu `W` thấp hơn ngưỡng giao thức).
- **Độ phân tán từng cặp so sánh:** Tỷ số `max_k(a_ij^(k)) / min_k(a_ij^(k))` hoặc chỉ số đồng thuận Goepel trên các ô trọng yếu; gắn cờ các ô có chuyên gia đánh giá ngược chiều nhau (`min < 1 < max` với biên độ lớn) để vòng thảo luận chuyên gia/Delphi xử lý trước khi hợp nhất.

Sau khi đạt cả `CR < 0,10` trên 7 ma trận nhóm và kiểm tra đồng thuận, nhân trọng số trụ cột với trọng số cục bộ trong từng trụ và chuẩn hóa lại để thu `a_i`.

### Ba trạng thái trọng số tách biệt

| Trạng thái | Điều kiện và phạm vi sử dụng |
|---|---|
| `PROVISIONAL` | Dùng AHP mẫu (`DEMO`) kết hợp phân phối đều `e_i = 1/18`. Bắt buộc gắn nhãn **"Điểm tạm"** trên Web và toàn bộ bản xuất. |
| `FROZEN_PILOT` | Có ít nhất 2 doanh nghiệp hợp lệ đã duyệt đủ 18 chỉ báo có biến thiên giữa các quan sát, đóng băng phiên bản và nguồn. Cho phép dùng AHP mẫu (có ghi rõ nguồn `DEMO`). Chỉ dùng thử nghiệm quy trình, không công bố làm kết quả nghiên cứu chính thức. |
| `FROZEN_RESEARCH` | Chỉ kích hoạt khi: (1) có giao thức nghiên cứu đã xác nhận (mẫu, năm, ngành, số DN tối thiểu toàn tập và theo ngành, phương pháp khách quan đã tiền đăng ký); (2) mẫu thực tế đạt ngưỡng đăng ký; (3) bộ phiếu AHP có nguồn thật đạt cả `CR < 0,10` và kiểm tra đồng thuận liên chuyên gia; (4) báo cáo độ nhạy đầy đủ đã được lập và xác nhận. |

Ngành chưa có nguồn xác minh giữ nhãn `UNKNOWN`, tuyệt đối không suy đoán theo tên doanh nghiệp.

### Báo cáo độ nhạy bắt buộc trước khi chốt `FROZEN_RESEARCH`

Giữ cố định tập báo cáo kiểm thử và thang điểm, lập bảng so sánh toàn diện qua hai chiều:
- **Chiều 1 · Công thức trọng số khách quan và kết hợp:** (1) Entropy gốc dự án mẫu (`+ 10⁻⁴ + 0,005`), (2) Entropy dịch `0,5`, (3) Entropy dịch `1,0`, (4) Entropy dịch `2,0`, (5) **`CRITIC (x/3)`**, (6) **`SD (x/3)`**, (7) AHP thuần (`a_i`), và (8) Trọng số đều (`1/18`).
- **Chiều 2 · Chiến lược tổng hợp bảng nhiều năm và ổn định mẫu:** (1) Mặc định V3 cắt ngang theo từng năm rồi lấy trung bình, (2) chỉ năm gốc (ví dụ 2024), (3) trung bình theo DN (V2), (4) gộp toàn bộ quan sát (`pooled`), và (5) kiểm tra ổn định rút lần lượt từng doanh nghiệp (`leave-one-firm-out`) và từng năm (`leave-one-year-out`).

Báo cáo xuất cho mỗi biến thể: số doanh nghiệp/năm đóng góp, tỷ lệ ô 0, trọng số lớn nhất `max(w_i)`, độ lệch tuyệt đối trung vị và lớn nhất của `DTI_AR`, số lần đổi thứ hạng, và tương quan hạng **Spearman `ρ` có xử lý đồng hạng**. Nếu thứ hạng hằng hoặc thiếu giao tập, ghi rõ không xác định thay vì thay bằng số giả định.

**Tái lập và cố định:** Mọi bộ trọng số chốt đều lưu `weights.json` bất biến chứa: phiên bản trọng số, trạng thái (`FROZEN_PILOT` / `FROZEN_RESEARCH`), danh sách `pdf_sha256` và `decision_revision` của tập tham chiếu, hàm băm các phiếu AHP, kết quả `CR` và `Kendall's W`, biến thể khách quan (`formula_id`, tham số), 18 giá trị `a_i`, `e_i`, `w_i`, `rubric_version`, người chốt và thời điểm chốt. Dùng cùng `weights.json` qua các năm; thêm doanh nghiệp mới hoặc sửa điểm sau khi chốt không tự tính lại trọng số đã phát hành.

## 5. Kiểm soát chất lượng khoa học

- **Duyệt có gợi ý (`assisted review`):** Phục vụ vận hành và xây tập tham chiếu đã duyệt. Mọi bản ghi luôn lưu rõ người duyệt đã nhìn thấy gợi ý và điểm máy (`saw_machine_hints = true`). Không bao giờ dùng nhãn từ luồng này làm tập kiểm định độc lập để tự đo độ chính xác thuật toán.
- **Chấm độc lập qua Gói chấm mù rời (`Standalone Blind Package`):** Phục vụ đo độ tin cậy người chấm và tạo tập nhãn vàng (`blind ground truth`). Hai chuyên gia chấm độc lập trên hai gói rời không chứa bất kỳ gợi ý máy, điểm đề xuất, xếp hạng BM25, danh sách 86 từ khóa mở rộng hay ý kiến của người còn lại (chỉ có PDF/ảnh trang đã xác minh hash và tìm kiếm literal/regex tự gõ). Người nào từng duyệt có gợi ý trên báo cáo `X` không được chấm mù chính báo cáo `X`. Tính đồng thuận liên người chấm trước khi phân xử bằng **Cohen's kappa trọng số bậc hai (Quadratic Weighted Kappa)** và ma trận nhầm lẫn `0–3`. Sau phân xử, dùng tập nhãn chuẩn đã chốt để đo riêng:
  - **Tìm dẫn chứng:** Tỷ lệ chỉ báo có bằng chứng chuẩn nằm trong Top-5 kết quả trả về — tính khớp chặt ở cấp `(tài liệu, chỉ báo, trang, đoạn hoặc mã ô được xác nhận)`, không tính đạt nếu chỉ trùng số trang.
  - **Chấm điểm (`0–3`):** Ma trận nhầm lẫn, MAE và Cohen's kappa trọng số bậc hai giữa máy và nhãn đã phân xử, tách riêng **lỗi do thiếu đoạn**, **lỗi do luật chấm** (bằng cách chạy lại hàm chấm trên đúng đoạn chuẩn), và **lỗi OCR trên con số/ký tự dẫn chứng**. Báo cáo tách theo từng ngành và từng năm, giữ nguyên số mẫu thiếu và `NOT_EVALUATED`.
- **Tiêu chuẩn thử nghiệm AI (Mốc 5):** Bất kỳ thử nghiệm PhoBERT, tìm kiếm ngữ nghĩa hay LLM nào đều phải chạy trên cùng tập nhãn mù đã khóa, cùng phiên bản nguồn OCR và `weights.json`, đo đầy đủ thời gian, RAM/VRAM và chi phí, và chỉ được xem xét thay bộ quy tắc CPU khi vượt ngưỡng mục tiêu đã đăng ký trước. Tuyệt đối không kế thừa các hằng số tin cậy hay số đo giả lập trong `weighting_reliability.py` của dự án AI cũ.
