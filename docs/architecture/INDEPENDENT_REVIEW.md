# Review độc lập kiến trúc OCR_DTI_PLATFORM trước triển khai

**Kết luận của Technical Lead · REQUEST_CHANGES.** Cả ba reviewer đề nghị chỉnh thiết kế trước GĐ1–2. Giữ hướng local, FastAPI theo module, SQLite, giao diện MP bằng React, tự lưu và nút **Lưu nháp**. Chín vấn đề R01–R09 cần giải quyết trước khi mở các luồng liên quan. R10–R13 bổ sung điều kiện kiểm chứng từ GĐ0 đến GĐ4.

**Quyết định hiện tại.** Chưa triển khai GĐ0. Có thể lập đặc tả dữ liệu giả và tiêu chí kiểm thử ngay. Chỉ đề nghị bắt đầu dựng bộ thử sau khi chốt cách cô lập ở R10 và có quyết định triển khai. Ưu tiên đầu tiên là tránh lộ điểm khi chấm mù, bảo vệ lịch sử khi nâng cấp và xác định chính xác nội dung được duyệt.

## 1. Phạm vi và tính độc lập

Mốc đối chiếu mã nguồn là `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Mười tài liệu 00–09 là tệp chưa được Git theo dõi tại thời điểm đọc. Mục 5 ghi dấu nhận dạng từng bản. Báo cáo riêng này giữ nguyên bộ tài liệu được review.

| Reviewer | Đọc độc lập | Kết luận riêng và phát hiện tiêu biểu |
|---|---|---|
| `review_data` | 10/10 | Yêu cầu sửa. R01, R03, R04, R06, R07. Đặc biệt, tệp trọng số có thể đúng hash khi căn cứ chốt đã thay đổi. |
| `review_client` | 10/10 | Yêu cầu sửa. R01–R02, R07–R09, R11–R12. Ưu tiên ngăn lộ gợi ý và bảo toàn nội dung khi chuyển từ duyệt đơn sang nhóm. |
| `review_release` | 10/10 | Yêu cầu sửa. R03–R05, R07, R10, R13. Ưu tiên nâng cấp, hoàn tác, kiểm vùng và thứ tự nghiệm thu. |

Ba subagent làm việc song song, chỉ đọc và trả kết quả riêng. Lead đối chiếu các đường gọi chính, gộp nhận xét trùng và xếp thứ tự theo thời điểm có thể phát sinh hậu quả. Ví dụ, hai reviewer đánh giá khác mức độ của timeout nhưng cùng thấy T09 cần chức năng này trước khi GĐ2 kết thúc. Các mã R là kết quả tổng hợp của Lead. Cả ba có dẫn chứng, chưa ai cung cấp kết quả chạy thực tế vì phạm vi là review tĩnh.

- **VERIFIED** áp dụng cho nội dung tài liệu và đường gọi trong mã hiện tại. Ký hiệu `05:20–23` trỏ tới tài liệu 05, dòng 20–23.
- **HYPOTHESIS** áp dụng cho các tình huống lỗi có thể xảy ra trong thiết kế đích. Mỗi mục nêu cách kiểm chứng khi được triển khai.
- **NOT_EVALUATED** áp dụng cho T01–T12, CI, phục hồi thực, hiệu năng, UX, chất lượng OCR và accuracy DTI. Chưa chạy ứng dụng, test, benchmark hoặc truy cập dữ liệu vận hành, GT và holdout.

## 2. Chín vấn đề cần chốt trước khi mở luồng liên quan

### R01 · Quyền xem phải bao phủ từng tài liệu trong phản hồi

**GĐ1, kiểm lại GĐ2 · Backend và Frontend · 01:47, 02:74–76, 03:60–68, 04:38, 05:17–19, 08:17.**

[Dashboard và danh sách](../../backend/api/src/report_app/routes/v1/__init__.py#L68) chưa nhận người xem nhưng trả [điểm máy, điểm duyệt và số chỉ báo dương](../../backend/api/src/report_app/services/__init__.py#L34). [Route kiểm định](../../backend/api/src/report_app/routes/v1/__init__.py#L208) kiểm hồ sơ A rồi [đọc điểm cả lượt](../../backend/api/src/report_app/services/validation.py#L89). [Tải bản xuất](../../backend/api/src/report_app/routes/v1/__init__.py#L315) cũng chưa có người xem. Người được phép xem A có thể nhận điểm B đang được giao chấm mù.

**Đề nghị và T07.** Trước khi chọn người dùng, chỉ trả dữ liệu trung tính đã liệt kê rõ. Trước khi trả gợi ý, kiểm người dùng đã chuẩn hóa trên từng SHA và ghi nhận lượt xem (`exposure`) tương ứng. Nếu bản xuất hoặc chỉ số tổng hợp chứa B không thể tách an toàn, từ chối toàn bộ. Áp dụng cho HTTP, CLI và tải lại tệp. Thử A hợp lệ, B bị chặn, B′ cùng SHA ở lượt khác, xem trước rồi phân công và thứ tự ngược lại. Đổi người khi request chưa xong. So cả dữ liệu trả về, màn hình và exposure. Danh sách trung tính không tạo exposure. Mã tự khai trên máy tin cậy vẫn có giới hạn nếu người dùng cố tình giả danh.

### R02 · Client cũ, CLI và nhập lịch sử cần chính sách ghi riêng

**GĐ1–2 · Lead chốt chính sách, Backend và Frontend đặc tả · 03:71, 04:21,37,45, 05:13,21–22,35.**

[Schema hiện hành](../../backend/api/src/report_app/schemas/__init__.py#L45), [CLI](../../backend/api/src/report_app/cli.py#L124) và [API duyệt nhóm](../../backend/api/src/report_app/routes/v1/__init__.py#L216) chưa truyền mã thao tác và tham chiếu nháp như thiết kế mới. [Nhập JSONL](../../backend/api/src/report_app/exports/__init__.py#L332) có cơ chế nhận diện sự kiện nguồn riêng. Tài liệu vừa yêu cầu duy trì đường gọi cũ vừa yêu cầu đóng đúng phiên bản nháp.

**Đề nghị và T05–T06.** Ghi ma trận quyền theo phiên bản. Ưu tiên chỉ cho client cũ đọc dữ liệu được phép khi bật quy trình mới. Đường ghi đơn và nhóm cần hợp đồng mới. CLI cập nhật dùng cùng dịch vụ. Nhập lịch sử là nghiệp vụ riêng, đối chiếu nguồn và sự kiện gốc, không tự đóng nháp đang mở. Nếu cần giữ ghi cũ, chỉ bật qua bộ chuyển đổi đáp ứng cùng điều kiện. Thử gửi lại sau mất phản hồi, nhập trùng, ghi khi có nháp và quay lui giao diện. Lệnh bị từ chối phải có lý do rõ và không đổi lịch sử.

### R03 · Nâng cấp SQLite và quay lui có thể gây ghi ngoài dự kiến

**GĐ1, diễn tập lại sau GĐ2 · Backend · 02:101,128, 04:43–45, 07:33–37, 08:33–36.**

[Khởi tạo DB](../../backend/api/src/report_app/persistence/__init__.py#L24) chỉ chạy schema 001. [Ghi và đọc hồ sơ](../../backend/api/src/report_app/services/__init__.py#L264) có khoảng giữa commit và ghi JSON. [GET chi tiết](../../backend/api/src/report_app/services/__init__.py#L298) có thể ghi exposure. [Phục hồi job](../../backend/api/src/report_app/jobs/__init__.py#L158) đổi trạng thái hàng đợi khi mở kho. Chỉ chặn POST chưa bảo đảm phiên bản cũ đọc an toàn.

**Đề nghị và T02–T03.** Khóa kho trước thao tác khởi tạo có ghi, kể cả CLI. Dùng DB 001 giả có lịch sử, phân công mù, lượt đóng, job sống và hàng thiếu JSON. Ngắt migration, chạy lại hai lần. So khóa ngoại, thứ tự sự kiện, revision, SHA và tập hồ sơ khả dụng. Dùng bản tương thích để quay lui. Ở chế độ chỉ đọc, chặn cả thao tác cần ghi exposure. Sau GĐ2 phải giữ nháp, mã yêu cầu, kết quả phát lại và bản cách ly. Không ghi đè bằng bản sao cũ.

### R04 · T02 cần hai kết quả hợp lệ và quy tắc riêng cho trọng số

**GĐ1 · Backend · 02:109–128, 04:29,39, 07:33, 08:12–13.**

T02 đòi một bản hợp lệ sau mọi lần ngắt. Tài liệu 02 cho phép cách ly khi thiếu dữ liệu hoặc sai hash. [Chốt trọng số](../../backend/api/src/report_app/services/weights.py#L126) còn kiểm phiếu, phân công theo doanh nghiệp và revision. Nếu các điều kiện thay đổi sau khi chuẩn bị tệp, chỉ so hash khi phục hồi có thể công bố trọng số không còn hợp lệ.

**Đề nghị và T02a–b.** Lưu căn cứ tạo tệp cùng mã thao tác. Kiểm lại trong giao dịch chốt, kể cả sau khởi động lại. Với từng khóa nghiệp vụ, sau hai lần phục hồi phải có **một bản hiển thị** nếu đủ chứng cứ hoặc **không bản nào của thao tác lỗi được hiển thị** nếu cần cách ly. Giữ nguyên bản hợp lệ trước đó. Thử ngắt trước và sau đổi tên, commit, đóng lượt cho hồ sơ, manifest, export và trọng số. Xen thay phiếu, sửa điểm hoặc giao chấm mù. Đối chiếu danh sách, ID trực tiếp, CLI và export sau khi lượt đóng.

### R05 · Xác nhận điểm 0 cần bằng chứng kiểm vùng trên cả đường nhập

**Trước khi mở ghi GĐ2 · Backend phụ trách DTI và API, OCR đối chiếu cảnh báo · 04:27–31, 06:54–58, 07:41–53, 08:20.**

[DTI](../../backend/dti/src/dti_engine/source/__init__.py#L16) chọn hai mẫu cảnh báo văn bản và thông tin dòng OCR bị loại. [Dịch vụ duyệt](../../backend/api/src/report_app/services/__init__.py#L454) kiểm danh sách cảnh báo đã lọc khi duyệt 0 nhưng câu lệnh ghi quyết định không lưu `coverage_checked`. [Nhập JSONL](../../backend/api/src/report_app/exports/__init__.py#L365) gán sẵn `coverage_checked=True`. Có thể thiếu chứng cứ người duyệt từng kiểm vùng dù dữ liệu nguồn khớp.

**Đề nghị và T10a.** Đưa phần kiểm điểm 0 lên GĐ2. Gắn chứng cứ kiểm vùng với sự kiện, phiên bản nguồn và cảnh báo liên quan. Khi lịch sử không đủ chứng cứ, giữ bản gốc và yêu cầu kiểm lại trước khi áp dụng quyết định mới có ràng buộc. Thử cảnh báo Docling liên quan, cảnh báo không liên quan, dữ liệu cũ thiếu cảnh báo, điểm trống và 0 qua đơn, nhóm, nhập HTTP và CLI. Phần tọa độ, biên ô và đơn vị ST2 tiếp tục ở T10b GĐ3. Tách phạm vi nếu cần đổi nội bộ OCR.

### R06 · Job phải phân biệt nguồn OCR, hồ sơ DTI và bước có thể thử lại

**GĐ1 thiết kế trạng thái, GĐ2 nghiệm thu · Backend và Frontend · 00:29, 01:37–39, 02:101–105, 04:30, 05:24–25, 07:41–49.**

[OCR](../../backend/api/src/report_app/jobs/__init__.py#L132) trả ID nguồn, còn [phân tích DTI](../../backend/api/src/report_app/services/__init__.py#L188) trả ID hồ sơ. Trường `ids` chưa đủ phân biệt hai loại. [Bridge](../../backend/api/src/report_app/adapters/__init__.py#L34) giữ khóa và chờ `readline()` trong khi [hàng đợi](../../backend/api/src/report_app/jobs/__init__.py#L155) dùng một worker. T09 yêu cầu xử lý im lặng ở GĐ2, lộ trình mới nêu chuyển timeout vào adapter tại GĐ3.

**Đề nghị và T08–T09.** Lưu tập đầu vào ngay khi nhận job. Mỗi mục có định danh đầu vào, `source_id` và `report_id` khi có, bước, trạng thái công bố, lỗi và hành động tiếp theo. Khi hủy đua với hoàn tất, đối soát từng mục đã commit trước khi chốt trạng thái. Chỉ mở hồ sơ khi lượt đã đóng nhất quán. Thử cả `ocr`, `pipeline`, `analyze` với A xong, B dở và tiến trình chết trước khi ghi kết quả job. Retry DTI chỉ dùng nguồn hợp lệ trên CPU. OCR lỗi phải cho chọn riêng PDF lỗi. Đặt hạn chờ, thu hồi worker thuộc quyền quản lý và kiểm job kế tiếp bằng worker giả ngay GĐ2. GĐ3 chuyển phần đã kiểm vào adapter.

### R07 · Mở lại ứng dụng phải tìm được yêu cầu chưa rõ kết quả

**GĐ2 · Backend và Frontend · 04:27–28,36–37, 05:20–23, 06:54–57, 08:14–16.**

PUT có mã thao tác nhưng chưa có quy tắc phát lại. POST có sổ kết quả thành công nhưng GET yêu cầu biết `request_id`. Nếu đóng tab rồi mở lại khi POST cũ chưa commit, nháp vẫn mở và lịch sử chưa thay đổi. Nếu PUT đã commit mà mất phản hồi, gửi lại phiên bản cũ có thể bị hiểu là xung đột với chính lần lưu đó.

**Đề nghị và T04–T05.** Định danh nháp từ lần lưu đầu. Cho phép lấy lại mã theo người, hồ sơ và tập phiên bản nháp, kể cả nhóm. Có thể đăng ký ý định xác nhận trong SQLite trước khi gửi lệnh thực thi, lưu trạng thái chờ, dấu vết nội dung chuẩn hóa và quy tắc hết hạn. Kết quả thành công phải được ghi cùng giao dịch với quyết định. Sau khi kiểm quyền, tra mã lặp trước kiểm nháp đã đóng. Cùng mã và nội dung trả cùng kết quả, khác nội dung trả xung đột. Khi chưa rõ, giữ nguyên mã và trạng thái chờ. Không lưu nội dung nháp trong bộ nhớ trình duyệt dùng chung.

Thử mất phản hồi PUT đầu, PUT cập nhật, POST đơn và nhóm, hai yêu cầu đồng thời, sai người, mở lại trước và sau commit. Đếm event và revision theo từng quyết định hợp lệ. Lưu nháp hoặc phát lại không làm tăng revision lượt. Chỉ bảo đảm nội dung đã lưu, chưa thể khôi phục ký tự chưa gửi.

### R08 · Duyệt nhóm có thể bỏ mất bằng chứng của nháp đơn

**GĐ2 · Backend và Frontend · 03:62,68–71, 04:27,37, 05:21–22, 06:55–56.**

[Biểu mẫu đơn](../../frontend/src/features/assessment/index.tsx#L114) nhận nhiều nguồn và phần chép tay. [Biểu mẫu nhóm](../../frontend/src/mp/batch.tsx#L50) gửi tối đa một nguồn, dùng `row_version: 0` và không gửi chép tay. POST mới vừa nhận nội dung vừa tham chiếu nháp. Chưa có quy tắc xử lý khi phiên bản khớp nhưng nội dung lệch.

**Đề nghị và T04–T06.** Tách kiểu nháp nhập dở khỏi kiểu quyết định hợp lệ. Tạo quyết định từ phiên bản nháp đã lưu mà người dùng vừa xác nhận. Nếu vẫn truyền nội dung, từ chối khi khác bản đã xác nhận. Mỗi mục nhóm cần mã chỉ báo, ID nháp, phiên bản nháp và phiên bản quyết định gốc. Nếu màn hình nhóm chưa biểu diễn đủ dữ liệu, giữ nguyên và yêu cầu mở duyệt đơn. Thử đơn → nhóm → tải lại → đơn với hai nguồn, vùng chưa gõ chữ, chép tay, null, 0 và cảnh báo. Một mục sai phải giữ nguyên cả nhóm.

### R09 · Màn hình so sánh sau 409 cần hành động kết thúc xung đột

**GĐ2 · Backend và Frontend · 00:54, 03:62, 04:27,36–37, 06:16,56.**

Khi nháp dựa trên v3 và quyết định đã lên v4, gửi lại v3 tiếp tục xung đột. Tạo nháp khác vướng giới hạn một nháp mở. Tự đổi nền thành v4 có thể ghi đè thay đổi người khác. Đây là khoảng trống của quy tắc đề xuất.

**Đề nghị và T06.** Cho người dùng giữ nháp để xem sau, chủ động hợp nhất trên v4 hoặc bỏ nháp có xác nhận. Khi hợp nhất, kiểm đồng thời phiên bản nháp và phiên bản quyết định đang hiển thị, lưu nháp mới rồi yêu cầu xác nhận riêng. Nếu bên thứ ba đã đưa v4 lên v5, dừng và hiển thị lại so sánh. Thử cả thay đổi do nhập lịch sử và phản hồi lưu cũ đến sau khi bỏ nháp.

## 3. Bốn phần cần bổ sung để nghiệm thu

| Mã và thời điểm | Căn cứ | Yêu cầu kiểm chứng và người phụ trách |
|---|---|---|
| **R10 · GĐ0 và GĐ2** | 07:27, 08:26–29, 09:10–13. Hai người không đủ để thử thành công [hai phiếu và một người phân xử riêng](../../backend/api/src/report_app/blind/__init__.py#L144). [Máy chủ thử](../../backend/scripts/ui_test_server.py#L13) sao chép DB và trỏ nguồn cục bộ. [Workflow](../../.github/workflows/verify.yml#L14) chưa gọi Playwright. [Test hợp đồng](../../backend/tests/test_contracts.py#L9) so schema và ví dụ. | Lead bổ sung ít nhất ba danh tính giả cho ca phân xử. Backend cô lập script và sinh schema. Test Engineer dựng fixture, chạy E2E từ môi trường sạch, báo lỗi nếu ca bắt buộc bị bỏ qua. GĐ2 so phản hồi thật, status, MIME, 409, trường cũ và diff OpenAPI, review.schema.json, kiểu TypeScript. |
| **R11 · GĐ1, GĐ4** | 03:60–64, 05:17–18. [App](../../frontend/src/app/App.tsx#L38) suy ra lựa chọn từ danh sách. ID hợp lệ ngoài trang khác với ID sai. | Frontend và Backend mở rộng T01, T08, T12. Tra trực tiếp ID đúng quyền, thử trang 2, A → B → A, hai lần tải dashboard trả ngược và đổi người. Không tự chọn B hay ghi exposure nhầm. Nếu POST đã thành công mà tải lại lỗi, báo lỗi tải lại và giữ trạng thái đã ghi. |
| **R12 · GĐ2 định nghĩa, GĐ3 kiểm T11** | 03:73, 05:31, 08:21. [CSV và JSON](../../frontend/src/app/App.tsx#L147) lấy chi tiết đang giữ, Excel yêu cầu cả lượt. [version](../../backend/api/src/report_app/services/__init__.py#L45) chỉ trọng số, [revision lượt](../../backend/api/src/report_app/services/__init__.py#L478) tăng theo sự kiện. | Backend và Frontend nêu rõ phạm vi, run_id, run_revision, weights_version và thời điểm từng tệp. Xen một commit giữa GET và xuất. Đối chiếu cùng hồ sơ ở cùng mốc hoặc thông báo phiên bản đã thay đổi. Bảo toàn nguồn chuyên gia, loại nháp và phân biệt null với 0. |
| **R13 · GĐ0 đặt đường cơ sở, GĐ4 đo** | 07:57–59. [Danh sách](../../backend/api/src/report_app/services/__init__.py#L288) và [dashboard](../../backend/api/src/report_app/routes/v1/__init__.py#L68) là căn cứ ước tính số truy vấn. Số truy vấn cố định vẫn có thể đọc toàn bộ lịch sử. | Test Engineer cùng Backend đo 10, 100 và 1.000 hồ sơ giả, cố định trang, phân bố lịch sử, kích thước nội dung và cache. Tách client lấy toàn bộ. Theo dõi số hàng đọc, dung lượng phản hồi, độ trễ, thời gian giữ khóa và thứ tự trang. Chốt ngưỡng trước khi đo. |

## 4. Trình tự xử lý đề xuất

1. **Trước GĐ0**, Lead chốt chính sách ghi cho client cũ ở R02, bổ sung đặc tả dữ liệu thử R10 và cách đo R13. Đóng băng phiên bản tài liệu mới để reviewer kiểm lại. Chưa cần truy cập dữ liệu thật.
2. **Trước khi mở đọc và nâng cấp ở GĐ1**, kiểm R01, R03, R04 và R11 qua API lẫn CLI. Định nghĩa ngay dữ liệu bền vững của R06 để tránh phải suy đoán tập đầu vào sau sự cố.
3. **Trước khi cho ghi ở GĐ2**, xử lý R02 và R05–R09. Đưa kiểm quyền T07 lên từ GĐ1 rồi chạy lại ở GĐ2. Đưa timeout T09 và phần duyệt 0 của T10 vào điều kiện qua GĐ2. Chốt hợp đồng xuất R12 trước khi sinh kiểu. Diễn tập lại R03 sau khi có nháp và yêu cầu đã ghi.
4. **GĐ3–4**, tách module, thay dần bốn tab, chạy T10b–T12, đo R13 và chạy lại các ca trước. Reviewer độc lập kiểm phiên bản cuối, bao gồm tệp mới và bằng chứng hoàn tác.

Mỗi mục cần ghi người chịu trách nhiệm, đoạn tài liệu đã sửa, trường hợp phản chứng và kết quả kiểm lại. Review tài liệu chỉ có thể xác nhận quy tắc đã rõ. Nghiệm thu triển khai còn cần kết quả thực thi trên đúng phiên bản.

## 5. Đối chiếu đủ 10 tài liệu

Cột SHA-256 dùng 12 ký tự đầu của mã băm tệp để nhận diện bản làm việc. Các liên kết dẫn tới bản gốc đã đọc.

| Tài liệu | SHA-256 rút gọn | Nội dung cần đối chiếu khi sửa |
|---|---|---|
| [00_MASTER_PLAN](00_MASTER_PLAN.md) | `9D58A3EE8D72` | Điều kiện mở A sau hủy và phạm vi cam kết xác nhận một lần · R06–R07 |
| [01_SYSTEM_ARCHITECTURE](01_SYSTEM_ARCHITECTURE.md) | `C09BB7E2921B` | Danh tính trước khi xem điểm và ID theo chế độ · R01, R06 |
| [02_BACKEND_ARCHITECTURE](02_BACKEND_ARCHITECTURE.md) | `3EF7A89AB050` | Điều kiện chốt và phục hồi, chủ kho, timeout · R03–R06 |
| [03_FRONTEND_ARCHITECTURE](03_FRONTEND_ARCHITECTURE.md) | `01F94A6EDEE0` | Dữ liệu phiên, chuyển đơn và nhóm, xuất · R01, R08–R09, R11–R12 |
| [04_DATABASE_DESIGN](04_DATABASE_DESIGN.md) | `07E69896EE01` | Migration, thao tác bền vững và bằng chứng kiểm vùng · R03–R09 |
| [05_API_CONTRACT](05_API_CONTRACT.md) | `12FC297767E1` | Quyền đọc, client cũ, hợp đồng từng thao tác và phiên bản · R01–R02, R06–R09, R11–R12 |
| [06_DRAFT_MANAGEMENT](06_DRAFT_MANAGEMENT.md) | `9A7C914B848B` | Mất phản hồi, xác nhận nhóm và xử lý 409 · R07–R09 |
| [07_REFACTOR_ROADMAP](07_REFACTOR_ROADMAP.md) | `65829180C0E8` | Thứ tự GĐ0–4, phụ thuộc timeout và kiểm vùng · R03–R06, R10, R13 |
| [08_TEST_AND_ROLLBACK_PLAN](08_TEST_AND_ROLLBACK_PLAN.md) | `1A191167F8D4` | Mở rộng T01–T12 và diễn tập quay lui · R01–R13 |
| [09_AI_TEAM_ASSIGNMENTS](09_AI_TEAM_ASSIGNMENTS.md) | `8984DD6B0529` | Chỉ định người phụ trách chuyển hợp đồng, script, CI và review lại · R02, R05–R06, R10 |

**Phạm vi bàn giao.** Chỉ bổ sung báo cáo này. Không thay mã, bản thiết kế 00–09, schema, PDF, SQLite, model, lockfile, profile, GT, Knowledge Map hoặc dữ liệu vận hành. Không commit hay push. Đối chiếu tĩnh bằng Git, đọc tệp và tính SHA-256. Không có kết quả chạy để suy luận về accuracy.
