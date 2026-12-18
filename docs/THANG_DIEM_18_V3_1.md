# Thang điểm DTI_AR V3.1 cho 18 chỉ báo

Phiên bản `dti-ar-3.1-st2-v2`. Các mô tả mức trong bảng lấy từ [cấu hình chấm](../backend/dti/config/indicators_18.yaml). Dùng khi đối chiếu tab **4. Khung 18 Chỉ báo DTI & Trọng số** với trang gốc. Đây là thang đánh giá thông tin công bố trong báo cáo thường niên.

## Cách chọn mức

1. Xác định đúng doanh nghiệp, đúng năm, phạm vi hoạt động, trạng thái thực hiện và nguồn trên trang PDF. Với bảng, đọc cả tiêu đề hàng, cột, đơn vị và kỳ. Đối chiếu đoạn trước và sau nếu câu đứng riêng chưa rõ nghĩa.
2. Chọn mức cao nhất có đủ căn cứ. Giữ nguồn, số trang và lý do cho quyết định. Ví dụ ở từng trụ là tình huống giả lập giúp phân biệt mức 2. Một câu chưa đủ mức 2 vẫn có thể đủ mức 1. Cần đọc các mô tả mức của từng mã khi quyết định.
3. Loại số hợp đồng, mục lục, chỉ dẫn tới đơn vị khác, thông tin trái kỳ và con số không gắn với hoạt động. Dự kiến, phủ định và việc đã vận hành là các trạng thái khác nhau. Khi công ty đang dùng ERP và dự định nâng cấp, đánh giá riêng tình trạng hiện hành.
4. Áp dụng cho mọi mã, chỉ xác nhận **0** sau khi tìm toàn văn và kiểm tra các vùng cảnh báo có liên quan. Nếu thiếu trang, mờ chữ, sai cột hoặc có thông tin mâu thuẫn chưa làm rõ, chọn **Thiếu dữ liệu** và lưu lý do. Để trống tổng duyệt đến khi đủ 18 điểm. Không chuyển điểm máy thành điểm duyệt chỉ vì chưa có ý kiến chuyên gia.

## CX · Trải nghiệm khách hàng

| Mã và chỉ báo | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|---|
| **CX1** · Kênh tương tác và bán hàng số | Chưa đề cập đến kênh tương tác hoặc bán hàng số trong báo cáo. | Mới dừng ở định hướng, kế hoạch phát triển kênh bán hàng trực tuyến hoặc ứng dụng số. | Đã triển khai và đưa vào vận hành ứng dụng di động, website giao dịch hoặc kênh bán hàng số. | Vận hành hiệu quả kênh bán hàng/giao dịch số với minh chứng định lượng cụ thể (số lượng người dùng, tỷ lệ % giao dịch số, doanh thu kênh số). |
| **CX2** · Cá nhân hóa sản phẩm, dịch vụ số | Chưa đề cập đến hoạt động cá nhân hóa sản phẩm, dịch vụ số. | Đề cập định hướng nghiên cứu hành vi khách hàng để cá nhân hóa dịch vụ trong tương lai. | Đã triển khai công cụ phân tích chân dung khách hàng (Customer 360/CRM) để cá nhân hóa sản phẩm, ưu đãi số. | Triển khai sâu cá nhân hóa bằng AI/Big Data kèm số liệu định lượng (tỷ lệ chuyển đổi, mức độ hài lòng CSAT/NPS, số chiến dịch cá nhân hóa). |
| **CX3** · Chăm sóc khách hàng đa kênh (Omni-channel) | Chưa đề cập đến hệ thống chăm sóc khách hàng số hoặc đa kênh. | Có kế hoạch nâng cấp tổng đài hoặc nghiên cứu ứng dụng Chatbot hỗ trợ khách hàng. | Đã vận hành hệ thống CSKH đa kênh (Omni-channel Contact Center, Chatbot/Voicebot) kết nối các điểm chạm. | Vận hành hệ thống Omni-channel/AI Bot hiệu quả với số liệu cụ thể (tỷ lệ xử lý tự động, triệu lượt tương tác, điểm hài lòng). |

| Mã | Cần tìm để xét mức 2 | Ví dụ đủ căn cứ | Ví dụ chưa đủ căn cứ |
|---|---|---|---|
| CX1 | Kênh giao dịch và tình trạng sử dụng. | Công ty đã mở kênh bán hàng trực tuyến cho khách đặt hàng và thanh toán. | Trang chỉ đăng thông tin liên hệ. |
| CX2 | Dữ liệu khách hàng được dùng để cá nhân hóa. | Công ty đã vận hành CRM để phân tích hồ sơ và gửi ưu đãi riêng theo hành vi. | Có danh sách khách hàng trên CRM, chưa rõ cách sử dụng. |
| CX3 | Nêu kênh và cách liên thông khi hỗ trợ khách hàng. | Tổng đài đa kênh đang chuyển lịch sử hội thoại chatbot cho nhân viên tiếp nhận cuộc gọi. | Liệt kê số điện thoại và email liên hệ. |

## ST · Chiến lược số

| Mã và chỉ báo | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|---|
| **ST1** · Tầm nhìn và mục tiêu chiến lược số | Không đề cập đến tầm nhìn hay chiến lược chuyển đổi số. | Có nêu khẩu hiệu hoặc định hướng chung về chuyển đổi số nhưng chưa có lộ trình cụ thể. | Đã phê duyệt chiến lược, lộ trình chuyển đổi số chính thức theo từng giai đoạn gắn với mục tiêu hoạt động. | Chiến lược chuyển đổi số toàn diện có KPI định lượng rõ ràng theo năm/giai đoạn và đánh giá kết quả hoàn thành mục tiêu. |
| **ST2** · Kế hoạch phân bổ ngân sách/đầu tư CĐS | Không thấy thông tin đầu tư số phù hợp. | Chủ trương hoặc dự toán, kể cả danh mục đã duyệt nhưng chưa giải ngân và chưa nêu quy mô ngân sách. | Danh mục dự án số đã được phê duyệt và triển khai giải ngân. | Có quy mô ngân sách được duyệt hoặc thực chi, gắn với dự án số và kỳ báo cáo. |
| **ST3** · Đổi mới mô hình kinh doanh dựa trên công nghệ | Chưa đề cập đến đổi mới mô hình kinh doanh dựa trên công nghệ số. | Đang nghiên cứu, thử nghiệm mô hình kinh doanh mới hoặc hợp tác đối tác công nghệ. | Đã ra mắt mô hình kinh doanh số mới (Open API, SaaS, D2C, hệ sinh thái số) trên thị trường. | Mô hình kinh doanh số tạo ra kết quả định lượng rõ nét (doanh thu dịch vụ số, tốc độ tăng trưởng, số lượng đối tác tích hợp). |

| Mã | Cần tìm để xét mức 2 | Ví dụ đủ căn cứ | Ví dụ chưa đủ căn cứ |
|---|---|---|---|
| ST1 | Quyết định, giai đoạn và mục tiêu của doanh nghiệp. | Hội đồng quản trị đã phê duyệt lộ trình chuyển đổi số theo hai giai đoạn, số hóa bán hàng rồi kết nối kho. | Dẫn chiến lược quốc gia trong phần bối cảnh. |
| ST2 | Dự án số, phê duyệt và việc triển khai giải ngân trong kỳ. | Công ty đã phê duyệt danh mục dự án số và đang giải ngân cho hệ thống ERP. | Đã duyệt danh mục, chưa giải ngân, chưa nêu tiền. Chỉ đủ mức 1. |
| ST3 | Dịch vụ hoặc mô hình kinh doanh số đã đưa ra thị trường. | Công ty đã ra mắt mô hình kinh doanh số cho khách thuê phần mềm theo tháng. | Thay máy tính tại phòng kế toán. |

## IN · Hạ tầng và công nghệ

| Mã và chỉ báo | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|---|
| **IN1** · Hạ tầng điện toán đám mây và mạng lõi | Chưa đề cập đến hạ tầng điện toán đám mây hoặc trung tâm dữ liệu. | Có kế hoạch nâng cấp máy chủ hoặc lộ trình dịch chuyển lên điện toán đám mây (Cloud). | Đã vận hành hạ tầng Cloud (Private/Hybrid/Public Cloud) và Trung tâm dữ liệu hiện đại. | Hạ tầng Cloud/Data Center quy mô lớn đạt chuẩn quốc tế kèm chỉ số định lượng (% tải công việc trên Cloud, Uptime 99.98%, công suất rack). |
| **IN2** · Hệ thống phần mềm quản trị lõi (ERP, CRM, Core) | Chưa đề cập đến hệ thống phần mềm quản trị lõi (ERP, Core, CRM). | Đang trong giai đoạn khảo sát, lựa chọn nhà thầu hoặc lập kế hoạch triển khai ERP/Core mới. | Đã triển khai và vận hành hệ thống ERP, Core Banking hoặc CRM tại các đơn vị/nhà máy. | Hệ thống ERP/Core/CRM vận hành đồng bộ trên toàn hệ thống với số liệu minh chứng (% đơn vị kết nối, công suất xử lý giao dịch). |
| **IN3** · Năng lực an toàn thông tin và bảo mật mạng | Chưa đề cập đến công tác an toàn thông tin và bảo mật mạng. | Có nêu quy định nội bộ hoặc kế hoạch nâng cao an toàn thông tin cơ bản. | Đã triển khai hệ thống bảo mật chuyên sâu, Trung tâm SOC hoặc áp dụng tiêu chuẩn ISO/IEC 27001, PCI DSS. | Đạt chứng nhận quốc tế (ISO/IEC 27001, PCI DSS), vận hành SOC 24/7 kèm chỉ số định lượng (0 sự cố trọng yếu, % hệ thống được bảo vệ). |

| Mã | Cần tìm để xét mức 2 | Ví dụ đủ căn cứ | Ví dụ chưa đủ căn cứ |
|---|---|---|---|
| IN1 | Hạ tầng thuộc phạm vi vận hành của doanh nghiệp. | Công ty đã đưa vào vận hành điện toán đám mây riêng tại trung tâm dữ liệu của mình. | Nhà cung cấp giới thiệu trung tâm dữ liệu. |
| IN2 | Tên hệ thống quản trị lõi và phạm vi đã vận hành. | Công ty đã đưa hệ thống ERP vào vận hành tại nhà máy. | ERP chỉ xuất hiện trong danh mục từ viết tắt. |
| IN3 | Biện pháp chuyên sâu hay chuẩn bảo mật đang áp dụng. | Công ty đã triển khai trung tâm giám sát an ninh mạng SOC. | Liệt kê rủi ro tấn công mạng của ngành. |

## OP · Vận hành số

| Mã và chỉ báo | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|---|
| **OP1** · Số hóa quy trình nội bộ và văn phòng điện tử | Chưa đề cập đến số hóa quy trình nội bộ hay văn phòng điện tử. | Có chủ trương giảm giấy tờ, bước đầu chuẩn hóa quy trình để chuẩn bị số hóa. | Đã vận hành hệ thống văn phòng điện tử (E-Office), chữ ký số và phê duyệt quy trình trực tuyến. | Số hóa toàn diện quy trình nội bộ kèm minh chứng định lượng (% văn bản/quy trình ký số, số giờ/chi phí tiết kiệm được). |
| **OP2** · Tự động hóa quy trình nghiệp vụ/sản xuất (RPA/IoT) | Chưa đề cập đến tự động hóa quy trình (RPA) hay tự động hóa sản xuất (IoT/SCADA). | Đang nghiên cứu, thử nghiệm PoC giải pháp RPA hoặc cảm biến IoT tại một số khâu. | Đã triển khai RPA trong nghiệp vụ hoặc hệ thống IoT/SCADA/Robot trong vận hành sản xuất. | Vận hành tự động hóa quy mô lớn kèm số liệu định lượng (số quy trình RPA, % tự động hóa nhà máy, năng suất tăng thêm). |
| **OP3** · Quản trị rủi ro và chuỗi cung ứng trên môi trường số | Chưa đề cập đến số hóa công tác quản trị rủi ro hoặc chuỗi cung ứng. | Định hướng xây dựng công cụ số hỗ trợ kiểm soát rủi ro và theo dõi chuỗi cung ứng. | Đã vận hành phần mềm quản trị rủi ro tự động (EWS/Basel) hoặc hệ thống chuỗi cung ứng số (SCM/WMS). | Hệ thống quản trị rủi ro/chuỗi cung ứng số vận hành theo thời gian thực với minh chứng định lượng (tỷ lệ nợ xấu kiểm soát, độ chính xác tồn kho, rút ngắn thời gian giao hàng). |

| Mã | Cần tìm để xét mức 2 | Ví dụ đủ căn cứ | Ví dụ chưa đủ căn cứ |
|---|---|---|---|
| OP1 | Quy trình điện tử đã sử dụng trong thực tế. | Công ty đang vận hành văn phòng điện tử để ký số và phê duyệt văn bản trực tuyến. | Đăng mẫu đơn PDF cho khách hàng in. |
| OP2 | Công nghệ tự động hóa và công đoạn áp dụng. | Nhà máy đã vận hành hệ thống SCADA để tự động hóa giám sát dây chuyền. | Dự kiến lắp cảm biến vào năm sau. |
| OP3 | Hệ thống số gắn với chuỗi cung ứng hay kiểm soát rủi ro. | Công ty đã đưa hệ thống WMS vào vận hành để quản lý kho và theo dõi lô hàng. | Mô tả quy trình kiểm kê thủ công. |

## CU · Văn hóa và nhân lực

| Mã và chỉ báo | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|---|
| **CU1** · Bộ máy lãnh đạo và ban chỉ đạo/khối CĐS chuyên trách | Không đề cập đến bộ máy hay nhân sự lãnh đạo phụ trách chuyển đổi số. | Giao nhiệm vụ kiêm nhiệm bước đầu cho bộ phận CNTT mà chưa có ban chỉ đạo chuyên trách. | Đã thành lập Ban chỉ đạo/Ủy ban Chuyển đổi số hoặc Khối CĐS chuyên trách do lãnh đạo cấp cao đứng đầu. | Bộ máy CĐS chuyên trách vận hành bài bản với đội ngũ nhân sự/kỹ sư số quy mô lớn (có số liệu nhân sự CNTT/CĐS cụ thể). |
| **CU2** · Đào tạo kỹ năng số và văn hóa đổi mới sáng tạo | Chưa đề cập đến đào tạo kỹ năng số hay văn hóa đổi mới sáng tạo. | Có định hướng khuyến khích cán bộ nhân viên học tập, làm quen với công nghệ mới. | Đã triển khai hệ thống đào tạo trực tuyến (E-learning) về kỹ năng số và phát động phong trào sáng kiến số. | Hoạt động đào tạo số và đổi mới sáng tạo có kết quả định lượng rõ ràng (số giờ đào tạo/người, số lượt học E-learning, số sáng kiến số được áp dụng). |
| **CU3** · Môi trường làm việc số linh hoạt cho nhân sự | Chưa đề cập đến môi trường làm việc số hay công cụ cộng tác cho nhân sự. | Bắt đầu trang bị các công cụ họp trực tuyến cơ bản cho nhân viên. | Đã vận hành nền tảng Digital Workplace, hệ thống HRMS/App nhân sự nội bộ trên toàn doanh nghiệp. | Môi trường làm việc số hợp nhất với tỷ lệ gắn kết và sử dụng cao (minh chứng bằng % CBNV sử dụng hàng ngày, số lượng người dùng nội bộ). |

| Mã | Cần tìm để xét mức 2 | Ví dụ đủ căn cứ | Ví dụ chưa đủ căn cứ |
|---|---|---|---|
| CU1 | Đầu mối chuyên trách, quyết định thành lập và lãnh đạo phụ trách. | Công ty đã thành lập Ban chỉ đạo chuyển đổi số do Tổng giám đốc đứng đầu. | Cử cán bộ dự hội thảo công nghệ. |
| CU2 | Chương trình phát triển kỹ năng số, hoạt động và người học. | Công ty đã mở hệ thống đào tạo trực tuyến về kỹ năng số cho nhân viên và phát động sáng kiến số. | Chỉ đào tạo kỹ năng sống cho nhân viên. |
| CU3 | Nền tảng, đối tượng và quy mô nhân viên sử dụng. | Công ty đã vận hành HRMS để toàn bộ nhân viên đăng ký và duyệt nghỉ phép trực tuyến. | Cho phép làm việc linh hoạt, chưa thấy công cụ số. |

## DA · Dữ liệu

| Mã và chỉ báo | Mức 0 | Mức 1 | Mức 2 | Mức 3 |
|---|---|---|---|---|
| **DA1** · Xây dựng kho dữ liệu tập trung (Data Warehouse/Lake) | Chưa đề cập đến việc xây dựng kho dữ liệu tập trung (Data Warehouse/Data Lake). | Có kế hoạch quy hoạch lại cơ sở dữ liệu phân tán để tiến tới xây dựng kho dữ liệu chung. | Đã xây dựng và đưa vào vận hành hệ thống Data Warehouse (EDW) hoặc Data Lake tập trung. | Kho dữ liệu EDW/Data Lakehouse vận hành ở quy mô lớn với số liệu định lượng (dung lượng dữ liệu, % hệ thống nguồn được tích hợp, số bản ghi xử lý). |
| **DA2** · Chuẩn hóa quy trình quản trị và làm sạch dữ liệu | Chưa đề cập đến quy trình quản trị dữ liệu hay làm sạch dữ liệu. | Bước đầu rà soát, thống nhất quy tắc nhập liệu và danh mục dữ liệu cơ bản. | Đã ban hành khung Quản trị dữ liệu (Data Governance), hệ thống Master Data (MDM) và quy trình làm sạch dữ liệu. | Hoạt động quản trị và làm sạch dữ liệu đạt hiệu quả định lượng cao (% hồ sơ khách hàng được làm sạch/xác thực sinh trắc, độ chính xác dữ liệu chuẩn hóa). |
| **DA3** · Ứng dụng phân tích dữ liệu lớn (Big Data/BI) và AI | Chưa đề cập đến ứng dụng phân tích dữ liệu lớn (Big Data/BI) hay Trí tuệ nhân tạo (AI). | Định hướng nghiên cứu ứng dụng báo cáo BI hoặc thử nghiệm AI trong hoạt động. | Đã triển khai hệ thống báo cáo quản trị thông minh (BI) và các mô hình phân tích Big Data/AI vào vận hành. | Làm chủ và ứng dụng sâu Big Data, BI, AI/GenAI tạo giá trị định lượng rõ rệt (số mô hình AI vận hành, độ chính xác dự báo, hiệu quả kinh tế mang lại). |

| Mã | Cần tìm để xét mức 2 | Ví dụ đủ căn cứ | Ví dụ chưa đủ căn cứ |
|---|---|---|---|
| DA1 | Kho tập trung, nguồn tích hợp và trạng thái hoạt động. | Công ty đã vận hành kho dữ liệu tập trung hợp nhất dữ liệu bán hàng và kế toán. | Mô tả kho hàng vật lý. |
| DA2 | Khung quản trị, dữ liệu chủ và quy trình kiểm tra chất lượng. | Công ty đã ban hành khung quản trị dữ liệu và đưa hệ thống MDM vào vận hành để làm sạch dữ liệu chủ. | Chỉ nói sao lưu tệp định kỳ. |
| DA3 | Công cụ phân tích áp dụng cho một quyết định hay nghiệp vụ. | Công ty đang vận hành báo cáo BI và mô hình AI để dự báo nhu cầu mua hàng. | Chữ “ai” trong câu hỏi tiếng Việt hoặc dự báo ngành chung. |

## Kiểm tra trường hợp dễ nhầm

- ST2 chưa giải ngân, chưa công bố số tiền, mới duyệt danh mục được **1**. Đã duyệt và triển khai giải ngân được **2**. Nếu có quy mô ngân sách đã duyệt hoặc thực chi gắn đúng dự án và kỳ, xét **3**. Dự toán tương lai có con số chưa đủ cho mức 3.
- Tám lượt khớp từ khóa tại SMC trang PDF 48 đều thuộc mã hợp đồng. Loại những lượt đó khi tìm dẫn chứng và kiểm tra các phần khác của báo cáo.
- [Kiểm thử tự động](../backend/dti/tests/test_engine.py) dùng các câu ngắn để kiểm logic quy tắc. Các ví dụ trong bảng phục vụ chuyên gia đọc và đối chiếu. Chưa có kết quả đánh giá độ chính xác trên nhãn độc lập.
