# Đối chiếu 18 chỉ báo DTI_AR với Phụ lục II của Quyết định 1567/QĐ-BKHCN

[Trở về kế hoạch V2](KE_HOACH_TICH_HOP_DTI_V2.md) · [Ma trận dạng CSV](MA_TRAN_18x25.csv)

**Bản đề xuất để chuyên gia rà soát** · Mã phiên bản `dti-ar-crosswalk-v2-draft`. Mục đích là gợi ý nơi tra cứu và làm rõ khoảng trống. Bộ 18 chỉ báo đo thông tin công bố trong báo cáo thường niên. Phụ lục II đánh giá doanh nghiệp lớn theo một cách khác, gồm 6 trụ cột, 25 nhóm và 140 tiêu chí thành phần. Không quy đổi điểm 0–3 sang mức 1–5 hoặc dùng quan hệ trong bảng làm trọng số.

**Nguồn đối chiếu.** [Bộ Khoa học và Công nghệ, Quyết định 1567/QĐ-BKHCN, ngày 30/6/2025](https://mst.gov.vn/van-ban-phap-luat/25121.htm), Điều 3 và Phụ lục II, trang 1–3, 4–59. Cột trái lấy tên và mã từ `INDICATORS_18` trong `update/AI_Bao_Cao_Chuyen_Doi_Gui_GVHD/AI_Bao_Cao_Chuyen_Doi/backend/dti_schema.py`. Hai nguồn có mục tiêu đo khác nhau. Các liên hệ dưới đây do người lập kế hoạch đề xuất, chưa có xác nhận của cơ quan ban hành hoặc chuyên gia độc lập.

## Cách đọc

- **G** nghĩa là gần về nội dung. Một dẫn chứng phù hợp có thể hỗ trợ đối chiếu cả hai, vẫn phải đọc điều kiện của từng bên.
- **P** nghĩa là liên hệ một phần. Cần kiểm tra thêm đối tượng, độ phủ hoặc kết quả. Nếu cùng một nhóm có cả hai loại liên hệ với một chỉ báo, CSV ghi `G+P`.
- **—** hoặc ô CSV trống nghĩa là chưa gán liên hệ trong bản nháp. Không suy ra điểm 0 hoặc thiếu năng lực.
- Số trang là trang vật lý của Phụ lục II. Ví dụ, “ERP đã chạy trên 12 chi nhánh” có thể giúp chấm IN2. Câu đó chưa đủ để xác nhận các tiêu chí về API hay kiến trúc trong 3.2.

## Từ chỉ báo sang tiêu chí thành phần

| Chỉ báo nghiên cứu | Gần về nội dung (G) | Liên hệ một phần (P) | Câu hỏi khi đọc bằng chứng |
|---|---|---|---|
| **CX1** · Kênh tương tác và bán hàng số | 1.1.6 (tr. 6), 1.2.5 (tr. 9) | 2.5.1 (tr. 20) | Giao dịch hoặc đăng ký qua kênh số có thật. Liệt kê địa chỉ website hoặc danh mục sản phẩm chưa chứng minh khả năng giao dịch. |
| **CX2** · Cá nhân hóa sản phẩm, dịch vụ số | 1.1.1 (tr. 4), 1.1.2 (tr. 4) | 1.3.1 (tr. 11), 1.3.3 (tr. 12) | Cần liên hệ dữ liệu khách hàng với ưu đãi hay dịch vụ cá nhân hóa. Kho dữ liệu riêng lẻ chưa đủ. |
| **CX3** · Chăm sóc khách hàng đa kênh (Omni-channel) | 1.2.6 (tr. 10), 1.1.7 (tr. 6) | 1.4.2 (tr. 13) | Phải có phối hợp giữa các kênh, chuyển tiếp yêu cầu hoặc chăm sóc chủ động. Đếm kênh liên hệ có thể gây nhầm. |
| **ST1** · Tầm nhìn và mục tiêu chiến lược số | 2.6.1 (tr. 21), 2.6.3 (tr. 22), 2.6.5 (tr. 23), 2.6.6 (tr. 23) | 3.2.1 (tr. 26) | Phân biệt tầm nhìn, lộ trình đã phê duyệt và kết quả đối chiếu KPI. Lộ trình công nghệ chỉ là một phần của chiến lược. |
| **ST2** · Kế hoạch phân bổ ngân sách/đầu tư CĐS | 2.3.1 (tr. 18), 2.3.2 (tr. 18), 2.3.3 (tr. 18) | 1.2.3 (tr. 8) | Xác định khoản dành cho chuyển đổi số, kỳ, trạng thái phê duyệt hay thực chi. Loại giá trị còn lại của phần mềm. |
| **ST3** · Đổi mới mô hình kinh doanh dựa trên công nghệ | 2.5.3 (tr. 21) | 2.2.1 (tr. 16), 2.2.2 (tr. 17), 4.2.5 (tr. 39) | Cần có thay đổi cách tạo giá trị hoặc doanh thu nhờ công nghệ. Hợp tác hay ra sản phẩm mới nói chung chưa đủ. |
| **IN1** · Hạ tầng điện toán đám mây và mạng lõi | 3.2.5 (tr. 28), 3.5.5 (tr. 33), 3.5.7 (tr. 34) | 3.5.1 (tr. 32), 3.5.3 (tr. 33) | Xác minh phạm vi hạ tầng, tài nguyên đã triển khai và mức sử dụng. Mua máy tính đơn lẻ chưa chứng minh dùng đám mây. |
| **IN2** · Hệ thống phần mềm quản trị lõi (ERP, CRM, Core) | — | 3.2.4 (tr. 27), 3.2.6 (tr. 28), 3.2.7 (tr. 28), 3.4.4 (tr. 32), 4.4.8 (tr. 44) | Phụ lục mô tả kiến trúc, công cụ và vận hành. Việc có ERP, CRM hoặc Core không tự chứng minh các năng lực đó. |
| **IN3** · Năng lực an toàn thông tin và bảo mật mạng | 3.3.1 (tr. 29), 3.3.2 (tr. 29), 3.3.3 (tr. 30) | 6.1.4 (tr. 54), 1.4.3 (tr. 13) | Cần mô tả biện pháp, phạm vi hoặc kết quả an toàn thông tin. Cam kết quyền riêng tư đơn lẻ chưa đủ. |
| **OP1** · Số hóa quy trình nội bộ và văn phòng điện tử | — | 4.2.4 (tr. 38), 4.4.8 (tr. 44), 5.3.3 (tr. 51) | Số hóa văn phòng chỉ liên hệ một phần với tối ưu quy trình và công cụ năng suất. Cần xác định nghiệp vụ và người dùng. |
| **OP2** · Tự động hóa quy trình nghiệp vụ/sản xuất (RPA/IoT) | 3.5.4 (tr. 33), 3.5.9 (tr. 35) | 4.2.4 (tr. 38), 4.4.5 (tr. 42) | Chỉ gắn tự động hóa hoặc IoT với công đoạn được triển khai. Phân biệt thiết bị có cảm biến với hệ thống đã hoạt động. |
| **OP3** · Quản trị rủi ro và chuỗi cung ứng trên môi trường số | 4.1.2 (tr. 36), 4.4.3 (tr. 42) | 2.6.4 (tr. 22), 4.4.7 (tr. 43) | Chỉ dùng bằng chứng quản trị rủi ro hoặc chuỗi cung ứng khi có thành phần số. Số dư nợ hoặc tồn kho riêng lẻ chưa đủ. |
| **CU1** · Bộ máy lãnh đạo và ban chỉ đạo/khối CĐS chuyên trách | — | 2.6.7 (tr. 23), 3.1.1 (tr. 24), 5.1.1 (tr. 44), 6.1.7 (tr. 55) | Một bộ máy chuyên trách có thể hỗ trợ nhiều nhóm. Cần nhiệm vụ chuyển đổi số cụ thể, không suy ra từ tên lãnh đạo. |
| **CU2** · Đào tạo kỹ năng số và văn hóa đổi mới sáng tạo | 5.2.6 (tr. 49), 5.2.7 (tr. 49) | 5.3.2 (tr. 50), 5.3.4 (tr. 51) | Xác định nội dung kỹ năng số hoặc hoạt động đổi mới gắn với công nghệ. Tách số người học khỏi số lượt đào tạo chung. |
| **CU3** · Môi trường làm việc số linh hoạt cho nhân sự | 5.1.5 (tr. 46), 5.3.3 (tr. 51) | 5.3.1 (tr. 50), 5.3.5 (tr. 51) | Đối chiếu công cụ cộng tác, phạm vi và mức sử dụng trong công việc. Chính sách nhân sự chung chưa đủ. |
| **DA1** · Xây dựng kho dữ liệu tập trung (Data Warehouse/Lake) | 6.2.2 (tr. 56), 6.2.5 (tr. 57) | 3.4.2 (tr. 31), 6.2.3 (tr. 57) | Kiểm tra lưu trữ và tích hợp nguồn vào kho tập trung. Cơ sở dữ liệu rời rạc chưa chứng minh có kho doanh nghiệp. |
| **DA2** · Chuẩn hóa quy trình quản trị và làm sạch dữ liệu | 6.1.2 (tr. 53), 6.1.3 (tr. 54), 6.2.6 (tr. 58) | 6.1.1 (tr. 53), 6.1.5 (tr. 54), 6.1.8 (tr. 55) | Cần quy trình quản lý, kiểm tra, làm sạch hoặc chuẩn hóa dữ liệu. Quyền riêng tư là nội dung liên quan riêng. |
| **DA3** · Ứng dụng phân tích dữ liệu lớn (Big Data/BI) và AI | 3.4.1 (tr. 30), 6.3.1 (tr. 58), 6.3.2 (tr. 59), 6.3.3 (tr. 59) | 3.4.2 (tr. 31), 6.2.7 (tr. 58) | Cần nêu ứng dụng phân tích hoặc AI và quyết định hay kết quả tạo ra. Sở hữu nền tảng chưa chứng minh hiệu quả. |

## Từ 25 nhóm về chỉ báo

Cột số lượng đếm đề mục được đánh số trong phần B của PDF. Một chỉ báo có thể xuất hiện ở hai cột nếu cùng nhóm có tiêu chí gần và tiêu chí chỉ liên hệ một phần.

| Nhóm | Tên nhóm trong phụ lục | Trang đầu | Số tiêu chí | G | P |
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

**Ba nhóm chưa có liên hệ đủ cụ thể trong bản nháp** gồm quản lý marketing và thương hiệu (2.1), hiểu biết về thị trường (2.4) và chuyển tiếp/triển khai dịch vụ (4.3). Đề cập kênh số, cá nhân hóa hay ERP chưa chứng minh năng lực của cả ba nhóm. Không tạo thêm điểm hoặc chia lại trọng số để lấp các ô trống.

**Chi tiết cần lưu khi kiểm đếm.** Trang 53 giới thiệu 6.1 có 07 tiêu chí, nhưng phần đánh số đi đến 6.1.8 tại trang 55. Đếm theo mã thực tế cho kết quả 8 + 7 + 3 = 18 ở trụ cột dữ liệu, khớp tổng quan trang 1. Toàn phụ lục có 25 + 24 + 29 + 22 + 22 + 18 = 140 mã. Bảng liên hệ chỉ chọn một số mã để tra cứu. Số nhóm có liên hệ không đo độ bao phủ của phương pháp nghiên cứu.

**Quy trình duyệt bảng.** Chuyên gia đọc cả mô tả và thang mức ở trang tương ứng, lưu mã chỉ báo, mã tiêu chí, loại liên hệ, nhận xét, người duyệt, ngày và phiên bản. Các ý kiến bất đồng giữ riêng đến khi thống nhất. Thay đổi liên hệ chỉ tạo bản đối chiếu mới. Nếu thay đổi điều kiện chấm thì tăng phiên bản thang chấm, rà lại điểm và bộ trọng số.

Nguồn PDF cục bộ nằm trong `update/Bo tieu chi/7qdphu-luc-iibo-chi-so-dnl-1751506100799907342255.pdf`. SHA-256 của bản đã đọc là `234c628b4ff16441c9aa4335e0d2039268cdef354a14a6894681fbe0bdb17642`.
