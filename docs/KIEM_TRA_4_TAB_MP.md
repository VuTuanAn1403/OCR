# Đối chiếu bốn tab MP Transformation với OCR và DTI_AR

Ngày 18/12/2026 · [Ứng dụng](http://127.0.0.1:8000) · [Thiết kế V3.1](THIET_KE_HE_THONG_V3_1.md) · [Hướng dẫn](../README.md) · [API](../contracts/openapi/v1.json)

Đối chiếu [HTML gốc MP](../frontend/src/mp/original/index.html) và các thao tác mẫu với ứng dụng tích hợp trên máy. Bốn tab sử dụng dữ liệu từ Backend. Các chức năng chấm DTI bằng mô hình AI chưa được kích hoạt. Xem [kết quả sau khi chuyển OCR V8](TICH_HOP_OCR_V8.md).

## 1. Chức năng đã kiểm

| Tab | Điểm thiếu phát hiện | Sau cập nhật |
|---|---|---|
| **1. Tổng quan** | Nút lưu nhóm chỉ mở một chỉ báo. Thiếu thực thể và cờ đối chiếu nguồn. | Lọc theo trụ, điểm, tình trạng duyệt và kiểm tra dẫn chứng. Hiện thực thể trong đoạn đầu, điểm trụ máy và điểm trụ duyệt khi đủ ba mã. Duyệt nhiều dòng đã chọn trong cùng giao dịch hoặc sửa riêng từng hồ sơ. |
| **2. Phân tích và kiểm định** | Thiếu bảng 3.5, đối chiếu chữ PDF, tương quan biến – tổng và báo cáo máy với chuyên gia. Có lưu phân xử nhưng chưa đọc lại trên web. | Mở lớp chữ PDF qua worker CPU đã kiểm hash. Kiểm tra 18 mã, xem khác biệt, đối chiếu cả lượt, tải kiểm định JSON. Hiện bảng 3.5, 18 tương quan, các cặp hợp lệ, ma trận nhầm lẫn, phân nhóm năm và ngành. Tải lại kết quả phân xử đã khóa. |
| **3. Phân đoạn và từ khóa** | Chỉ có bộ đếm và trình xem trang. Thiếu duyệt toàn bộ đoạn, tìm không dấu, phân loại và tô thực thể. | Đọc phân đoạn theo từng trang kết quả. Lọc kết hợp theo từ, nhóm, loại thực thể, mã chỉ báo và trang PDF. Mở ảnh và chữ OCR đúng vị trí, mở chỉ báo từ đúng đoạn. Bộ đếm 86 từ khóa vẫn ở dưới bảng. |
| **4. Khung điểm và trọng số** | Biểu đồ lấy bộ của báo cáo trong khi bảng phía dưới luôn khởi tạo bằng bộ tạm. Thiếu đối chiếu khi điểm tham chiếu thay đổi sau xem trước. | Biểu đồ, bảng 18 chỉ báo, bảng trọng số và thông tin khảo sát đồng bộ theo lựa chọn. Trên web, nút chốt chỉ bật sau khi xem trước. Đổi tham chiếu hoặc phiếu làm mất hiệu lực bản xem trước. Xung đột dữ liệu được trả về để xem lại. |

### Thao tác dùng chung

- **+ Tải lên Báo cáo mới (PDF / OCR)** cho phép chọn kết quả OCR cũ hoặc nhận dạng PDF mới. Có thể khai báo tên doanh nghiệp, ngành và nguồn phân ngành cho một tài liệu. Máy chủ từ chối áp một bộ thông tin riêng cho cả lô nhiều doanh nghiệp.
- **Văn bản** nhận nội dung dán, TXT hoặc Markdown UTF-8, đọc dấu trang như `--- Trang 7 ---` và trả 18 gợi ý cùng JSON xem thử. Bản này dùng trọng số tạm, có `mode=TEXT_PREVIEW` và `verified=false`. Không đưa kết quả vào SQLite, lịch sử duyệt hoặc tham chiếu Entropy. Giới hạn xem nhanh là 600.000 ký tự và 12.000 đoạn. Ưu tiên bộ OCR đã xác minh để xử lý báo cáo chính thức.
- **Phân tích lại** chạy DTI trên nguồn OCR đã đăng ký. **JSON 18 Nhãn**, **CSV Báo cáo** và **Tải PDF Báo cáo** theo tài liệu. **Excel** theo cả lượt. **Tải kiểm định JSON** ở tab 2 lưu kiểm tra của báo cáo hiện hành, thống kê lượt và kết quả đối chiếu cả lượt nếu đã bấm nút này.

## 2. Dùng thử trên lô r2b02_v31_final

1. Chọn `GEG · Báo cáo thường niên 2020`. Trong tab 1, lọc theo điểm máy dương để xem 5 mã. **Duyệt nhiều chỉ báo** chỉ xử lý dòng chưa có quyết định. Chọn rõ từng dòng, kiểm tra nguồn và lý do. Khi duyệt 0 có cảnh báo, xác nhận đã đối chiếu. Nếu một dòng không hợp lệ hoặc bị sửa từ phiên khác, hệ thống hoàn tác cả lần lưu. Dùng **Xem và duyệt** để thêm nhiều nguồn, chép tay, đánh dấu vùng hoặc sửa quyết định đã có.
2. Trong tab 2, tìm **IN2 · Trang 24** rồi chọn **Xem hai nguồn chữ**. OCR thiếu dấu chấm sau “ngành Điện”. Hai đoạn giống 99,90% theo so sánh ký tự sau chuẩn hóa. Khác một dấu chấm vẫn có thể làm phép thử khớp nguyên văn trả về sai. Hệ thống tô phần chữ khác và giữ nguyên điểm đề xuất.
3. Chọn **Đối chiếu PDF cả lượt**. Trên 10 báo cáo có 9 gợi ý máy dương. Đọc được lớp chữ tương ứng cho 5 đoạn đầu của GEG. Cả 5 có khác biệt. Với 4 đoạn của SGN, COM và EVF, chưa lấy được lớp chữ đủ để so. Các đoạn chưa đo được bị loại khỏi mẫu số. Kết quả 0/5 mô tả khớp chuỗi nghiêm ngặt, không cho biết số điểm DTI đúng hay sai.
4. Tại tab 3 của GEG, nhập `he thong ERP`, chọn **Công nghệ**, **IN2**, trang **24**. Mở nguồn và chuyển sang **Chữ OCR**. GEG có 5.740 đoạn, 38 đoạn riêng biệt nằm trong gợi ý. Với SMC, tra `hop dong thue tai chinh so` tại trang 48, đổi giữa **Nghi nhiễu** và **Có trong gợi ý DTI** để phân biệt lượt khớp với căn cứ chấm.
5. Tại tab 4, xem AHP, phần khách quan và trọng số kết hợp. Trước khi chốt, phần khách quan chia đều. Sau khi chọn các báo cáo đã duyệt đủ, xem trước rồi chốt phiên bản 50% AHP và 50% Entropy. Chọn lại một bộ khác chỉ đổi phần đang xem. Điểm trong lượt ban đầu được giữ nguyên.

## 3. Phạm vi đo và giới hạn

- **Kiểm chứng dẫn chứng** xét đoạn đầu tiên của mỗi chỉ báo có điểm máy dương. So nội dung OCR với lớp chữ vùng PDF khi hình học cho phép, tra trên cả trang khi không thể cắt an toàn. Chuẩn hóa Unicode, chữ hoa thường, khoảng trắng. Tỷ lệ giống ký tự chỉ hiện khi có vùng phù hợp và độ dài mỗi phía tối đa 3.500 ký tự. Hiện tối đa 8 vị trí khác nhau. Thử lại luật trên văn bản thô khi đúng mã nguồn và cấu hình, không suy luận lại với bảng cần tiêu đề hoặc đơn vị liên quan.
- **Thực thể** lấy từ [từ điển MP](../backend/api/src/report_app/services/mp_terms.json), bổ sung thuật ngữ tiếng Việt và mẫu số liệu có đơn vị. Các loại gồm công nghệ `TECH_SYS`, số liệu `METRIC_NUM`, tổ chức và chức vụ `ORG_ROLE`, kế hoạch `PLAN_KW`. Bộ lọc nghi nhiễu chỉ phân loại để kiểm tra. Không tự sửa điểm máy hay số đếm.
- **Bảng 3.5** tách điểm duyệt có gợi ý khỏi nhãn độc lập đã phân xử. Cronbach α và tương quan từng mã với tổng 17 mã còn lại chỉ tính khi đủ dữ liệu và có biến thiên phù hợp. Spearman dùng các báo cáo có đủ hai tổng và cùng thang, cùng trọng số. Kappa bậc hai, MAE, khớp mức và F1 nhận biết chỉ báo dương dùng các cặp có điểm. Báo cáo riêng cặp thiếu. Chỉ số tìm đúng trong 5 gợi ý dùng dẫn chứng chuẩn cùng trang. Ngưỡng MP là tham khảo, chưa chứng nhận phương pháp.
- **Trạng thái chưa đo được** áp dụng cho F1 PhoBERT, xác suất mô hình và Rₖ, R_report theo công thức MP. Điểm xếp hạng BM25 không phải xác suất. Dữ liệu hiện tại chưa có nhãn độc lập. Không gán phần trăm mặc định, không gọi API AI bên ngoài. Giai đoạn sau cần tập kiểm định độc lập và cấu hình mô hình thực để so với CPU.

## 4. Kiểm thử và chứng cứ

| Bộ kiểm thử | Kết quả |
|---|---|
| Backend, nguồn OCR, trọng số, API, giao dịch, chỉ số và các ca thiếu dữ liệu | 75 đạt |
| Kiểm thử định dạng Frontend | 2 đạt |
| Chrome, gồm sơ đồ, giao diện MP, lưu nhóm, các tab, trọng số, nhập văn bản và hai gói độc lập | 6 đạt |
| Phục vụ bản dựng tại cổng 8000 | HTTP 200, 37 đường dẫn OpenAPI khớp hợp đồng, JS và CSS khớp bản dựng. Kiểm tra ảnh, chữ và 86 từ khóa của GEG, phiếu AHP và xem thử ST2. |

[Kiểm thử Backend](../backend/api/tests/test_flow.py) · [Kịch bản giao diện](../tests/e2e/dashboard.spec.cjs) · [Kịch bản bốn tab](../tests/e2e/tabs.spec.cjs) · [Hướng dẫn chạy lại](KIEM_THU_V3_1.md)

Ảnh chụp dưới đây lấy trên **bản sao kiểm thử** ở cổng 8071. Các quyết định và phiên bản QA chỉ tồn tại trên bản sao. Sau kiểm tra, dữ liệu vận hành vẫn gồm ba lượt phát triển trên cùng 10 báo cáo, 0 quyết định duyệt, 0 phiếu chấm độc lập, 0 kết quả phân xử và 0 bộ trọng số đã chốt.

[Duyệt theo nhóm](../.tmp/mp-batch.png) · [Đối chiếu chữ](../.tmp/mp-diff.png) · [Bảng 3.5](../.tmp/mp-table35.png) · [Lọc phân đoạn](../.tmp/mp-segments.png) · [Trọng số](../.tmp/mp-weights.png)
