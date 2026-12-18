# Đối chiếu 18 chỉ báo DTI_AR với Phụ lục II của Quyết định 1567/QĐ-BKHCN (Bản V3)

[Trở về kế hoạch V3](KE_HOACH_TICH_HOP_DTI_V3.md) · [Phương pháp tính V3](PHUONG_PHAP_DTI_AR_V3.md) · [Ma trận dạng CSV](MA_TRAN_18x25.csv) · [Bản V2 lịch sử](DOI_CHIEU_18_25.md)

**Bản đề xuất để chuyên gia rà soát** · Mã phiên bản `dti-ar-crosswalk-v3-draft`. Mục đích là gợi ý nơi tra cứu, làm rõ khoảng trống cấu trúc giữa báo cáo thường niên với bộ chỉ số quốc gia và giải trình phạm vi áp dụng khi công bố học thuật. Bộ 18 chỉ báo đo thông tin chuyển đổi số **được công bố** trong báo cáo thường niên (`DTI_AR`); Phụ lục II đánh giá năng lực doanh nghiệp lớn theo bộ 6 trụ cột, 25 nhóm và 140 tiêu chí thành phần. Không quy đổi điểm `0–3` sang mức `1–5` và không dùng mật độ ô trong ma trận này làm trọng số.

**Nguồn đối chiếu.** [Bộ Khoa học và Công nghệ, Quyết định 1567/QĐ-BKHCN, ngày 30/6/2025](https://mst.gov.vn/van-ban-phap-luat/25121.htm), Điều 3 (thay thế Quyết định 2158/QĐ-BTTTT ngày 07/11/2023) và Phụ lục II, trang 1–3, 4–59. Cột trái lấy tên và mã từ `INDICATORS_18` trong [dti_schema.py](file:///C:/kk_2/update/AI_Bao_Cao_Chuyen_Doi_Gui_GVHD/AI_Bao_Cao_Chuyen_Doi/backend/dti_schema.py). Toàn bộ mã tiêu chí, số trang vật lý và ma trận CSV đã được kiểm đối chiếu chéo tự động với PDF Phụ lục II cục bộ ([7qdphu-luc-iibo-chi-so-dnl-1751506100799907342255.pdf](file:///C:/kk_2/update/Bo%20tieu%20chi/7qdphu-luc-iibo-chi-so-dnl-1751506100799907342255.pdf), SHA-256 `234c628b4ff16441c9aa4335e0d2039268cdef354a14a6894681fbe0bdb17642`) với kết quả 0 sai lệch cú pháp. Các quan hệ ngữ nghĩa dưới đây vẫn cần chuyên gia độc lập rà soát và xác nhận.

## 1. Phạm vi đối chiếu và giải trình khoảng trống học thuật (Bổ sung V3)

### Phạm vi Phụ lục II (Doanh nghiệp lớn) so với Phụ lục I (Doanh nghiệp nhỏ và vừa)

Danh mục nghiên cứu 500 bản ghi gồm 228 doanh nghiệp niêm yết trên thị trường chứng khoán Việt Nam, trong đó có những doanh nghiệp quy mô vốn/nhân sự nhỏ hoặc vừa (ví dụ một số mã trên HNX/UPCoM hoặc các công ty dịch vụ như `COM`, `CLL`, `LEC`, `SGN`) có thể thuộc đối tượng áp dụng Phụ lục I ([6-qdphu-luc-i-bo-tieu-chi-danh-gia-cds-sme-17515060933661506359671.pdf](file:///C:/kk_2/update/Bo%20tieu%20chi/6-qdphu-luc-i-bo-tieu-chi-danh-gia-cds-sme-17515060933661506359671.pdf)) nếu xét theo tiêu chí phân loại doanh nghiệp hiện hành.

Tuy nhiên, nghiên cứu chọn **Phụ lục II (Doanh nghiệp lớn)** làm chuẩn đối chiếu tham chiếu thống nhất duy nhất cho toàn bộ bộ 18 chỉ báo `DTI_AR` vì ba lý do: (1) Phụ lục II giữ nguyên cấu trúc 6 trụ cột đồng bộ với thang `DTI_AR`, đồng thời có phạm vi bao quát nhất với 25 nhóm và 140 tiêu chí thành phần; (2) áp dụng một bộ định nghĩa tham chiếu chung giúp điểm công bố giữa 228 doanh nghiệp niêm yết giữ được tính so sánh chéo nhất quán xuyên suốt các năm 2020–2024; (3) danh mục hiện tại chưa kèm dữ liệu phân loại quy mô SME theo từng năm tài chính. Phụ lục I được lưu giữ để làm bước kiểm tra ranh giới riêng nếu mở rộng phân tích phân tầng theo quy mô doanh nghiệp sau này.

### Giải thích khoảng trống cấu trúc ở 3 chỉ báo công bố phổ biến (`IN2`, `OP1`, `CU1`)

Trong bảng đối chiếu bên dưới, ba chỉ báo có tần suất xuất hiện cao trong báo cáo thường niên Việt Nam là `IN2`, `OP1` và `CU1` đều **chỉ có liên hệ một phần (`P`) và không có liên hệ gần trực tiếp (`G = —`)** với Phụ lục II:

- **`IN2` (Hệ thống phần mềm quản trị lõi ERP, CRM, Core):** Báo cáo thường niên thường công bố việc mua sắm, đưa vào vận hành hoặc số lượng chi nhánh triển khai ERP/CRM. Trong khi đó, các tiêu chí tương ứng của Phụ lục II (`3.2.4`, `3.2.6`, `3.2.7`, `3.4.4`, `4.4.8`) đánh giá sâu mức độ chuẩn hóa kiến trúc ứng dụng, khả năng kết nối API và mức độ khai thác vận hành thực chất — những thông số kỹ thuật nội bộ hiếm khi xuất hiện đầy đủ trong báo cáo công khai.
- **`OP1` (Số hóa quy trình nội bộ và văn phòng điện tử):** Phụ lục II đặt trọng tâm vào thiết kế lại và tối ưu hóa vận hành dịch vụ (`4.2.4`, `4.4.8`, `5.3.3`) trên quy mô doanh nghiệp, rộng hơn khái niệm văn phòng điện tử, ký số hay số hóa chứng từ hành chính thường gặp trong báo cáo thường niên.
- **`CU1` (Bộ máy lãnh đạo và ban chỉ đạo/khối CĐS chuyên trách):** Phụ lục II phân rã năng lực lãnh đạo và quản trị số vào nhiều nhóm (`2.6.7`, `3.1.1`, `5.1.1`, `6.1.7`) dựa trên cách điều phối chiến lược, công nghệ và dữ liệu thực tế thay vì chấm điểm riêng cho việc thành lập một đầu mối hay ban chỉ đạo.

Vì vậy, trong thảo luận kết quả nghiên cứu, `IN2`, `OP1` và `CU1` cần được diễn giải đúng vai trò là **chỉ báo đại diện công bố công khai có liên hệ một phần (`P`)**, phản ánh tín hiệu cam kết và triển khai hữu hình từ báo cáo thường niên, chứ không đồng nhất hoàn toàn với mức độ trưởng thành kiến trúc–vận hành nội bộ của Phụ lục II.

## 2. Cách đọc bảng đối chiếu

- **G** nghĩa là gần về nội dung. Một dẫn chứng phù hợp có thể hỗ trợ đối chiếu cả hai, vẫn phải đọc kỹ điều kiện chấm riêng của từng bên.
- **P** nghĩa là liên hệ một phần. Cần kiểm tra thêm đối tượng, độ phủ hoặc kết quả. Nếu cùng một nhóm có cả hai loại liên hệ với một chỉ báo, tệp [MA_TRAN_18x25.csv](MA_TRAN_18x25.csv) ghi `G+P`.
- **—** hoặc ô CSV trống nghĩa là chưa gán liên hệ trong bản nháp hiện tại. Không suy diễn bằng 0 hoặc thiếu năng lực.
- Số trang ghi trong ngoặc là số trang vật lý của PDF Phụ lục II. Ví dụ, câu *"ERP đã chạy trên 12 chi nhánh"* đủ căn cứ xét `IN2`, nhưng chưa đủ xác nhận các tiêu chí kiến trúc hoặc API trong nhóm `3.2`.

## 3. Từ 18 chỉ báo DTI_AR sang tiêu chí thành phần Phụ lục II

| Chỉ báo nghiên cứu | Gần về nội dung (G) | Liên hệ một phần (P) | Câu hỏi trọng tâm khi đọc bằng chứng |
|---|---|---|---|
| **CX1** · Kênh tương tác và bán hàng số | 1.1.6 (tr. 6), 1.2.5 (tr. 9) | 2.5.1 (tr. 20) | Giao dịch hoặc đăng ký qua kênh số có thực tế vận hành không. Liệt kê website hay danh mục sản phẩm chưa chứng minh khả năng giao dịch. |
| **CX2** · Cá nhân hóa sản phẩm, dịch vụ số | 1.1.1 (tr. 4), 1.1.2 (tr. 4) | 1.3.1 (tr. 11), 1.3.3 (tr. 12) | Cần liên kết dữ liệu khách hàng với ưu đãi hay dịch vụ cá nhân hóa. Chỉ nêu có cơ sở dữ liệu khách hàng là chưa đủ. |
| **CX3** · Chăm sóc khách hàng đa kênh (Omni-channel) | 1.2.6 (tr. 10), 1.1.7 (tr. 6) | 1.4.2 (tr. 13) | Phải có phối hợp liên thông giữa các kênh, chuyển tiếp yêu cầu hoặc chăm sóc chủ động. Đếm danh sách kênh liên hệ có thể gây nhầm. |
| **ST1** · Tầm nhìn và mục tiêu chiến lược số | 2.6.1 (tr. 21), 2.6.3 (tr. 22), 2.6.5 (tr. 23), 2.6.6 (tr. 23) | 3.2.1 (tr. 26) | Phân biệt định hướng chung, lộ trình chính thức đã phê duyệt và kết quả đối chiếu KPI. Lộ trình công nghệ chỉ là một phần chiến lược. |
| **ST2** · Kế hoạch phân bổ ngân sách/đầu tư CĐS | 2.3.1 (tr. 18), 2.3.2 (tr. 18), 2.3.3 (tr. 18) | 1.2.3 (tr. 8) | Xác định khoản dành cho CĐS, kỳ áp dụng và trạng thái phê duyệt hay thực chi. Loại trừ số dư nguyên giá phần mềm trong BCTC. |
| **ST3** · Đổi mới mô hình kinh doanh dựa trên công nghệ | 2.5.3 (tr. 21) | 2.2.1 (tr. 16), 2.2.2 (tr. 17), 4.2.5 (tr. 39) | Cần thay đổi rõ cách tạo giá trị hoặc nguồn thu dựa trên công nghệ số. Hợp tác hay tung sản phẩm thông thường chưa đủ. |
| **IN1** · Hạ tầng điện toán đám mây và mạng lõi | 3.2.5 (tr. 28), 3.5.5 (tr. 33), 3.5.7 (tr. 34) | 3.5.1 (tr. 32), 3.5.3 (tr. 33) | Xác minh phạm vi hạ tầng, tài nguyên triển khai và mức độ sử dụng. Mua sắm máy tính cá nhân đơn lẻ chưa chứng minh hạ tầng cloud. |
| **IN2** · Hệ thống phần mềm quản trị lõi (ERP, CRM, Core) | — | 3.2.4 (tr. 27), 3.2.6 (tr. 28), 3.2.7 (tr. 28), 3.4.4 (tr. 32), 4.4.8 (tr. 44) | Phụ lục II chấm kiến trúc, công cụ và mức vận hành sâu. Việc nêu có ERP/CRM/Core ở báo cáo chỉ là liên hệ `P`. |
| **IN3** · Năng lực an toàn thông tin và bảo mật mạng | 3.3.1 (tr. 29), 3.3.2 (tr. 29), 3.3.3 (tr. 30) | 6.1.4 (tr. 54), 1.4.3 (tr. 13) | Cần mô tả biện pháp kỹ thuật, tiêu chuẩn (ISO/bảo mật), phạm vi hoặc kết quả ATTT. Cam kết quyền riêng tư chung chung chưa đủ. |
| **OP1** · Số hóa quy trình nội bộ và văn phòng điện tử | — | 4.2.4 (tr. 38), 4.4.8 (tr. 44), 5.3.3 (tr. 51) | Số hóa văn phòng chỉ giao một phần với tối ưu quy trình và công cụ năng suất. Cần xác định rõ nghiệp vụ và đối tượng áp dụng. |
| **OP2** · Tự động hóa quy trình nghiệp vụ/sản xuất (RPA/IoT) | 3.5.4 (tr. 33), 3.5.9 (tr. 35) | 4.2.4 (tr. 38), 4.4.5 (tr. 42) | Chỉ gắn tự động hóa hoặc IoT với công đoạn đã triển khai. Phân biệt thiết bị có cảm biến rời rạc với dây chuyền tự động đang chạy. |
| **OP3** · Quản trị rủi ro và chuỗi cung ứng trên môi trường số | 4.1.2 (tr. 36), 4.4.3 (tr. 42) | 2.6.4 (tr. 22), 4.4.7 (tr. 43) | Chỉ lấy bằng chứng quản trị rủi ro hoặc chuỗi cung ứng khi có thành phần công nghệ số. Thuyết minh nợ xấu hoặc tồn kho đơn thuần không tính. |
| **CU1** · Bộ máy lãnh đạo và ban chỉ đạo/khối CĐS chuyên trách | — | 2.6.7 (tr. 23), 3.1.1 (tr. 24), 5.1.1 (tr. 44), 6.1.7 (tr. 55) | Cần nhiệm vụ/vai trò CĐS cụ thể của bộ máy chuyên trách; tuyệt đối không chấm chỉ vì thấy tên `Hội đồng quản trị` hay `Ban Tổng Giám đốc`. |
| **CU2** · Đào tạo kỹ năng số và văn hóa đổi mới sáng tạo | 5.2.6 (tr. 49), 5.2.7 (tr. 49) | 5.3.2 (tr. 50), 5.3.4 (tr. 51) | Xác định nội dung đào tạo kỹ năng số hoặc sáng kiến gắn công nghệ. Tách rõ số nhân sự được đào tạo số khỏi giờ đào tạo chung. |
| **CU3** · Môi trường làm việc số linh hoạt cho nhân sự | 5.1.5 (tr. 46), 5.3.3 (tr. 51) | 5.3.1 (tr. 50), 5.3.5 (tr. 51) | Đối chiếu công cụ cộng tác số, không gian làm việc số, phạm vi và tần suất dùng. Chính sách phúc lợi nhân sự chung chưa đủ. |
| **DA1** · Xây dựng kho dữ liệu tập trung (Data Warehouse/Lake) | 6.2.2 (tr. 56), 6.2.5 (tr. 57) | 3.4.2 (tr. 31), 6.2.3 (tr. 57) | Kiểm tra lưu trữ tập trung và tích hợp đa nguồn. Một cơ sở dữ liệu đơn lẻ theo phòng ban chưa chứng minh kho dữ liệu doanh nghiệp. |
| **DA2** · Chuẩn hóa quy trình quản trị và làm sạch dữ liệu | 6.1.2 (tr. 53), 6.1.3 (tr. 54), 6.2.6 (tr. 58) | 6.1.1 (tr. 53), 6.1.5 (tr. 54), 6.1.8 (tr. 55) | Cần quy trình quản trị, kiểm định, làm sạch hoặc chuẩn hóa dữ liệu. Tuyên bố bảo mật quyền riêng tư đứng riêng thuộc nhóm khác. |
| **DA3** · Ứng dụng phân tích dữ liệu lớn (Big Data/BI) và AI | 3.4.1 (tr. 30), 6.3.1 (tr. 58), 6.3.2 (tr. 59), 6.3.3 (tr. 59) | 3.4.2 (tr. 31), 6.2.7 (tr. 58) | Cần nêu rõ bài toán phân tích/AI và quyết định hay giá trị mang lại. Mua nền tảng BI chưa chứng minh sử dụng phân tích tạo giá trị. |

## 4. Từ 25 nhóm Phụ lục II về 18 chỉ báo DTI_AR

Cột số tiêu chí đếm các đề mục được đánh số trong phần B của PDF Phụ lục II. Một chỉ báo có thể xuất hiện ở cả hai cột `G` và `P` nếu trong cùng một nhóm vừa có tiêu chí gần nội dung vừa có tiêu chí chỉ liên hệ một phần.

| Nhóm | Tên nhóm trong Phụ lục II | Trang đầu | Số tiêu chí | G | P |
|---|---|---:|---:|---|---|
| 1.1 | Góc nhìn của khách hàng đối với sản phẩm, dịch vụ | 4 | 9 | CX1, CX2, CX3 | — |
| 1.2 | Quản lý trải nghiệm khách hàng | 7 | 8 | CX1, CX3 | ST2 |
| 1.3 | Thấu hiểu khách hàng | 11 | 3 | — | CX2 |
| 1.4 | Niềm tin của khách hàng | 12 | 5 | — | CX3, IN3 |
| 2.1 | Quản lý marketing và thương hiệu | 14 | 4 | — | — |
| 2.2 | Quản lý hệ sinh thái | 16 | 3 | — | ST3 |
| 2.3 | Bảo trợ tài chính | 17 | 3 | ST2 | — |
| 2.4 | Hiểu biết về thị trường | 19 | 3 | — | — |
| 2.5 | Quản lý danh mục sản phẩm, dịch vụ số | 20 | 3 | ST3 | CX1 |
| 2.6 | Quản lý chiến lược | 21 | 8 | ST1 | OP3, CU1 |
| 3.1 | Quản trị công nghệ | 24 | 5 | — | CU1 |
| 3.2 | Kiến trúc công nghệ và ứng dụng | 26 | 7 | IN1 | ST1, IN2 |
| 3.3 | An toàn thông tin mạng | 29 | 4 | IN3 | — |
| 3.4 | Ứng dụng và nền tảng | 30 | 4 | DA3 | IN2, DA1, DA3 |
| 3.5 | Kết nối và tính toán | 32 | 9 | IN1, OP2 | IN1 |
| 4.1 | Quản trị vận hành | 35 | 4 | OP3 | — |
| 4.2 | Thiết kế và đổi mới sáng tạo dịch vụ | 37 | 6 | — | ST3, OP1, OP2 |
| 4.3 | Chuyển tiếp/Triển khai dịch vụ | 39 | 4 | — | — |
| 4.4 | Vận hành dịch vụ | 41 | 8 | OP3 | IN2, OP1, OP2, OP3 |
| 5.1 | Giá trị doanh nghiệp | 44 | 6 | CU3 | CU1 |
| 5.2 | Quản lý tài năng | 47 | 8 | CU2 | — |
| 5.3 | Hỗ trợ môi trường làm việc | 50 | 8 | CU3 | OP1, CU2, CU3 |
| 6.1 | Quản trị dữ liệu | 53 | 8 | DA2 | IN3, CU1, DA2 |
| 6.2 | Kỹ thuật dữ liệu | 56 | 7 | DA1, DA2 | DA1, DA3 |
| 6.3 | Hiện thực hóa giá trị từ dữ liệu | 58 | 3 | DA3 | — |

**Ba nhóm chưa có liên hệ đủ cụ thể trong bản nháp** gồm quản lý marketing và thương hiệu (`2.1`), hiểu biết về thị trường (`2.4`) và chuyển tiếp/triển khai dịch vụ (`4.3`). Việc công bố kênh số, cá nhân hóa hay hệ thống ERP chưa đủ chứng minh năng lực của ba nhóm này; không tạo thêm chỉ báo giả định hoặc chia lại trọng số để lấp các ô trống.

**Chi tiết kỹ thuật khi kiểm đếm Phụ lục II:** Trang 53 giới thiệu mục `6.1` có 07 tiêu chí, nhưng phần đánh số thực tế đi đến `6.1.8` tại trang 55. Đếm theo mã thực tế cho tổng `8 + 7 + 3 = 18` ở trụ cột dữ liệu, khớp tổng quan trang 1; toàn Phụ lục II có `25 + 24 + 29 + 22 + 22 + 18 = 140` mã tiêu chí thành phần.

**Quy trình chuyên gia thẩm định bảng đối chiếu:** Chuyên gia đọc trực tiếp mô tả và thang 5 mức ở trang tương ứng của PDF Phụ lục II, ghi nhận `(mã chỉ báo, mã tiêu chí, loại G/P, nhận xét, người duyệt, ngày, phiên bản)`. Các ý kiến bất đồng giữ riêng cho tới khi thống nhất; thay đổi quan hệ chỉ tạo phiên bản bảng đối chiếu mới, còn thay đổi điều kiện chấm điểm bắt buộc tăng `rubric_version` và rà soát lại bộ trọng số.
