# OCR_DTI_PLATFORM · Kiến trúc ứng dụng và cách triển khai

**21/12/2026 · Chốt QA1.1 và đóng băng chức năng V3.1.** Không mở lại đợt rà soát toàn bộ. Lỗi nhỏ chuyển sang [V3.2](V3_2_BACKLOG.md). M.4 giữ nguyên `staged`, `activated=false`, chưa chuyển dịch vụ.

[Đối chiếu chức năng với mã nguồn](SOURCE_AUDIT.md) ghi các thay đổi sau M.4 và phạm vi kiểm lần cuối.

[Kết quả M.3](M3_PREFLIGHT.md) và [quy trình M.4](M4_CUTOVER.md) cập nhật tình trạng chuyển kho. [Rà soát sau GĐ4](PLAN_REVIEW.md) tổng hợp phần đã triển khai, kết quả kiểm tra và điều kiện còn lại. [Kho thử V8](V8_LAB.md) dùng dữ liệu riêng.

**Thứ tự ưu tiên đã chốt** là dễ phát triển, dễ triển khai, sau đó dễ giải thích cho người khác. Khi hai phương án đều bảo toàn dữ liệu và đáp ứng nghiệp vụ, ưu tiên phương án giúp lập trình viên thay đổi một chức năng độc lập hơn.

**Kiến trúc A đã chọn** là một ứng dụng chia theo chức năng (Modular Monolith + Feature-Based). Đề xuất phát hành web và API cùng phiên bản. React phụ trách tương tác, FastAPI điều phối và kiểm tra nghiệp vụ, SQLite cùng kho tệp lưu dữ liệu local. Giữ OCR chạy riêng do yêu cầu mô hình và GPU. DTI tiếp tục chạy trên CPU trong ứng dụng.

[Sơ đồ đang chạy](../KIEN_TRUC_BACKEND_FRONTEND.md) · [Kế hoạch kiến trúc A](00_MASTER_PLAN.md) · [Theo dõi R01–R13](09_AI_TEAM_ASSIGNMENTS.md)

[GĐ1.1 · Đối soát một lượt và thử migration trong RAM](PHASE_1_1_RECONCILIATION.md) mô tả điều kiện công nhận lượt lịch sử, cách chạy trên kho giả và giới hạn của kết quả.

[GĐ1.2 · Chặn mở nhầm hồ sơ](PHASE_1_2_F2.md) mô tả cách xử lý liên kết lỗi và cách kiểm tra người xem trên kho giả.

[GĐ1.3 · Công bố hồ sơ và bản xuất nhất quán](PHASE_1_3_PUBLICATION.md) mô tả cách chặn F1, phục hồi sau gián đoạn, kiểm từng ô Excel và giới hạn hiệu năng của lượt lớn.

[GĐ1.4 · Quyền ghi và hiệu năng SQLite](PHASE_1_4_SQLITE.md) mô tả vòng đời khóa, hành vi khi mở hai tiến trình, cách kiểm thử phục hồi và số đo trước, sau tối ưu.

## 1. Dễ phát triển · Thay đổi một chức năng ở đâu?

Dùng tên nghiệp vụ nhất quán ở cả hai phía. Bảng dưới mô tả cách chia trách nhiệm đề xuất. Đây là các phần của cùng sản phẩm, có thể phát hành cùng nhau.

| Chức năng | Frontend React | Backend FastAPI |
|---|---|---|
| Hồ sơ | Danh sách, tìm kiếm, mở hồ sơ | Trả đúng hồ sơ và kiểm quyền xem |
| Tác vụ | Chọn đầu vào, theo dõi, hủy và thử lại | Điều phối OCR và DTI, ghi trạng thái từng nguồn |
| Duyệt | Duyệt đơn, nhóm, nháp, so sánh xung đột | Lưu nháp, xác nhận, kiểm phiên bản và chấm mù |
| Báo cáo | Chọn phạm vi, kiểm định và tải tệp | Xác định phiên bản và xuất dữ liệu |
| Trọng số | Nhập phiếu và xem trước | Tính và kiểm tra căn cứ trước khi chốt |

**Ví dụ thêm nút Lưu nháp.** Phía React đặt nút và cơ chế tự lưu trong chức năng duyệt. Hai cách lưu dùng cùng một hàng đợi. Phía FastAPI có một quy tắc lưu nháp dùng chung cho duyệt đơn và nhóm. SQLite lưu nội dung cùng phiên bản. Chỉ nút Xác nhận mới tạo quyết định.

- **Cách kiểm tra thiết kế.** Test chức năng này bằng API, DB tạm và giao diện. Nếu phải sửa thuật toán OCR, cách tính điểm DTI hoặc chạy GPU để kiểm nút Lưu nháp, hãy xem lại chỗ phụ thuộc.
- **Giới hạn số lớp.** Bắt đầu bằng màn hình, đường gọi API, hàm nghiệp vụ và nơi lưu dữ liệu. Chỉ thêm lớp trung gian khi nó giải quyết việc cụ thể, như quản lý tiến trình OCR hoặc dùng chung nghiệp vụ giữa CLI và HTTP. Không bắt mọi chức năng tạo đủ các thư mục trong [cây backend đề xuất](02_BACKEND_ARCHITECTURE.md).
- **Kiểm soát thay đổi.** Backend mô tả dữ liệu qua OpenAPI. Frontend dùng kiểu sinh từ hợp đồng đó. Một chức năng có thể tổ chức nhiều tệp nhưng chỉ có một nơi quyết định quy tắc ghi dữ liệu.

## 2. Dễ triển khai · Người vận hành cần làm gì trên máy mới?

**Hiện tại trên Windows.** [start.cmd](../../start.cmd) kiểm hai môi trường Python và giao diện đã build. [Launcher](../../backend/scripts/launch.py#L31) mở ứng dụng local trên trình duyệt. Việc cài lần đầu vẫn cần chuẩn bị môi trường. [Hướng dẫn hiện hành](../../README.md) có hai đường cài đặt.

| Nhu cầu | Đề xuất cho lần phát hành tới | Bằng chứng cần có trên máy sạch |
|---|---|---|
| Duyệt và chấm lại từ nguồn OCR đã có | Bộ cài CPU gồm web đã build, API, DTI và trình đọc nguồn OCR. Khai báo nơi chứa PDF và nguồn đã xác minh | Máy không có GPU mở được hồ sơ mẫu, xem trang, lưu nháp, đóng ứng dụng rồi mở lại đúng phiên bản |
| Nhận dạng PDF mới | Cùng ứng dụng, bổ sung môi trường OCR, GPU NVIDIA tương thích CUDA và model đã xác minh | Kiểm tra điều kiện trước khi nhận job. Khi thiếu model, báo rõ phần thiếu và giữ luồng duyệt nguồn cũ hoạt động |

**Mục tiêu vận hành.** Cài một lần theo nhu cầu, mở bằng một lệnh, không phải tự khởi động từng dịch vụ. Đóng gói giao diện cùng backend để hai phía luôn đúng phiên bản. Khi nâng cấp, giữ dữ liệu tách khỏi mã cài đặt, sao lưu nhất quán SQLite và kho tệp, kiểm phục hồi trước khi cho ghi. Các tiêu chí trên chưa được chạy thử.

## 3. Dễ thuyết trình · Một báo cáo trở thành bảng điểm như thế nào?

> Người dùng chọn báo cáo thường niên. OCR đọc chữ và giữ vị trí từng đoạn trên trang. DTI tìm dẫn chứng cho 18 chỉ báo và đề xuất điểm. Chuyên gia mở lại đúng trang để đối chiếu, ghi lý do rồi xác nhận. Hệ thống lưu lịch sử để người khác kiểm tra được căn cứ của kết quả xuất ra.

**Minh họa trong một phút.** Mở một báo cáo mẫu đã xử lý, chọn chỉ báo có dẫn chứng về ERP, chỉ vào đoạn gốc trên PDF, rồi cho thấy điểm máy và quyết định chuyên gia được lưu riêng. Dùng [sơ đồ tổng quan](../../README.md) khi giới thiệu luồng này. Dành [sơ đồ backend và frontend](../KIEN_TRUC_BACKEND_FRONTEND.md) cho phần hỏi đáp kỹ thuật.

## 4. Tra cứu nhanh cho người phát triển

| Phần | Việc chính | Bắt đầu đọc ở đâu |
|---|---|---|
| Giao diện React | Chọn hồ sơ, xem trang PDF, sửa điểm và ghi lý do | [App.tsx](../../frontend/src/app/App.tsx) |
| Backend FastAPI | Nhận yêu cầu, điều phối tác vụ, kiểm quy tắc duyệt và trả kết quả | [Các đường gọi API](../../backend/api/src/report_app/routes/v1/__init__.py) |
| OCR V8 | Đọc chữ và bố cục PDF, giữ vị trí để trở về đúng trang | [Hướng dẫn OCR](../../backend/ocr/README.md) |
| DTI | Tìm dẫn chứng và đề xuất điểm cho 18 chỉ báo thuộc 6 trụ cột | [Hàm assess](../../backend/dti/src/dti_engine/retrieval/__init__.py#L22) và [thang điểm](../THANG_DIEM_18_V3_1.md) |
| SQLite và kho tệp | SQLite ứng dụng giữ hồ sơ, phiên bản và lịch sử quyết định. Kho tệp giữ tài liệu, kết quả OCR và bản xuất | [Các bảng dữ liệu](../../backend/api/migrations/001_init.sql) và [mã xuất báo cáo](../../backend/api/src/report_app/exports/__init__.py) |

Đây là năm trách nhiệm trong một ứng dụng local. Backend gọi DTI trực tiếp trên CPU. OCR cho PDF mới chạy ở tiến trình riêng. [Bridge CPU](../../backend/bridge/ocr_cpu_worker.py#L117) giúp backend đọc, kiểm tra nguồn OCR và dựng ảnh trang.

**Ba mã dễ nhầm.** Mã nguồn OCR (`source_id`) nhận diện đầu vào. Mã lượt (`run`) nhóm các hồ sơ được phân tích cùng đợt. Mã hồ sơ (`report_id`) xác định kết quả cụ thể chuyên gia đang duyệt. Phân tích lại cùng nguồn có thể tạo hồ sơ khác ở lượt mới.

### Khi bấm Xác nhận, dữ liệu đi qua đâu?

Mở lần lượt bốn vị trí sau. Chỉ cần theo một chỉ báo và quan sát ba trường `score` (điểm), `reason` (lý do) và `evidence` (dẫn chứng).

| Thứ tự | Vị trí trong mã hiện tại | Điều cần tìm |
|---|---|---|
| 1 | [Biểu mẫu React](../../frontend/src/features/assessment/index.tsx#L114) | Giao diện lấy điểm, lý do và dẫn chứng nào để gửi đi? |
| 2 | [FastAPI nhận yêu cầu](../../backend/api/src/report_app/routes/v1/__init__.py#L216) | Hồ sơ được xác định bằng ID nào? |
| 3 | [Dịch vụ lưu quyết định](../../backend/api/src/report_app/services/__init__.py#L425) | Backend kiểm phiên bản, cảnh báo và dẫn chứng ở đâu? |
| 4 | [Bảng reviews](../../backend/api/migrations/001_init.sql#L7) | Quyết định mới được lưu cùng người duyệt và phiên bản như thế nào? |

Sau đó quay lại [đoạn tải hồ sơ](../../frontend/src/features/assessment/index.tsx#L43) để hiểu cách giao diện đọc kết quả. Lần xác nhận này không cần chạy lại OCR hay chấm lại toàn bộ DTI.

**Trạng thái.** [GĐ0 đã hoàn tất](PHASE_0_BASELINE.md) với hai lỗi đã tái hiện và mức nền trước refactor. Mười tài liệu 00–09 đã được cập nhật theo kiến trúc A. [Báo cáo review lần đầu](INDEPENDENT_REVIEW.md) mô tả phiên bản trước. Phương án đóng gói CPU, cơ chế [nháp SQLite](06_DRAFT_MANAGEMENT.md) và việc phân chia lại module chưa được triển khai. [Chính sách R02 đã chốt](05_API_CONTRACT.md) cho phép bản cũ chỉ đọc dữ liệu an toàn qua API. Chỉ bản mới được phép ghi theo quyền nghiệp vụ.
