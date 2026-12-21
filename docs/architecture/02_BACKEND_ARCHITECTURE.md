# 02 · Backend FastAPI theo chức năng

[Kiến trúc A](00_MASTER_PLAN.md) · [SQLite](04_DATABASE_DESIGN.md) · [API](05_API_CONTRACT.md) · [Frontend](03_FRONTEND_ARCHITECTURE.md)

## 1. Một yêu cầu đi qua đâu?

```mermaid
flowchart TD
    HTTP["FastAPI · kiểm kiểu và người gọi"] --> Use["Hàm nghiệp vụ của chức năng"]
    CLI["CLI · kiểm đầu vào"] --> Use
    Use --> Read["documents · truy vấn được phép"]
    Use --> Review["reviews · nháp và quyết định"]
    Use --> Jobs["jobs · điều phối tác vụ"]
    Use --> Out["reports và weights · xuất và chốt"]
    Jobs --> Engines["Bridge OCR và DTI CPU"]
    Jobs --> Pub["Công bố tệp"]
    Out --> Pub
    Pub --> Files["Tệp và biên nhận"]
    Pub --> DB[("SQLite")]
    Review --> DB
    Read --> DB
```

Sơ đồ nhóm các đường gọi theo trách nhiệm. Mỗi chức năng có hàm nghiệp vụ riêng, HTTP và CLI cùng gọi hàm đó. Ví dụ `reviews` kiểm quyền, phiên bản và dẫn chứng trước khi lưu. Route chỉ nhận dữ liệu và chuyển kết quả thành HTTP.

## 2. Cây thư mục đích

```text
backend/
├── api/
│   ├── migrations/
│   ├── src/report_app/
│   │   ├── main.py, cli.py
│   │   ├── core/                 Cấu hình và đường dẫn
│   │   ├── modules/
│   │   │   ├── documents/        Hồ sơ và quyền đọc
│   │   │   ├── jobs/             Nhận việc, hủy, thử lại
│   │   │   ├── reviews/          Nháp, xác nhận, chấm mù
│   │   │   ├── reports/          Tổng hợp, kiểm định và xuất
│   │   │   └── weights/          Phiếu và trọng số
│   │   └── infrastructure/
│   │       ├── database/         Kết nối, khóa, migration
│   │       ├── storage/          Công bố và đối soát tệp
│   │       └── ocr/              Quản lý tiến trình và giao thức
│   └── tests/
├── bridge/ocr_cpu_worker.py
├── dti/src/dti_engine/
├── ocr/
└── scripts/
```

Bắt đầu mỗi module bằng `routes.py` và `service.py` khi có đường HTTP. Chỉ tách `schemas.py`, `queries.py` hoặc một tệp nghiệp vụ cụ thể khi cần. Không tạo lớp chuyển tiếp chỉ để gọi một hàm khác. Một chức năng gọi hàm công khai của chức năng khác và giữ một giao dịch chung khi nhiều thao tác cần thành công cùng nhau.

| Chỗ bắt đầu trong mã hiện tại | Đích | Điều phải giữ |
|---|---|---|
| [App.list và detail](../../backend/api/src/report_app/services/__init__.py#L288) | `documents` | ID đúng, quyền từng SHA và tập hồ sơ đã công bố |
| [App.analyze](../../backend/api/src/report_app/services/__init__.py#L148), [Jobs](../../backend/api/src/report_app/jobs/__init__.py#L132) | `jobs` gọi DTI và phần giao tiếp OCR | Mã nguồn, phiên bản trọng số, trạng thái từng mục |
| [App.save](../../backend/api/src/report_app/services/__init__.py#L425), [blind](../../backend/api/src/report_app/blind/__init__.py#L27), [nhập lịch sử](../../backend/api/src/report_app/exports/__init__.py#L332) | `reviews` | Lịch sử chỉ thêm sự kiện, không tự đóng nháp khi nhập |
| [validation](../../backend/api/src/report_app/services/validation.py#L89), [exports](../../backend/api/src/report_app/exports/__init__.py#L295) | `reports` | Phạm vi đọc và phiên bản xuất |
| [Chốt trọng số](../../backend/api/src/report_app/services/weights.py#L126) | `weights` | Kiểm lại phiếu, phân công và phiên bản điểm |

DTI nhận dữ liệu và trả điểm cùng dẫn chứng. Backend sở hữu việc ghi SQLite. Giữ đường import tương thích trong lúc di chuyển. Sinh OpenAPI không được mở DB vận hành hoặc chạy phục hồi.

## 3. Quyền đọc và kiểm soát phiên bản · R01, R02

**Chặn ghi trước khi gọi nghiệp vụ.** Backend mới áp dụng [ma trận R02](05_API_CONTRACT.md) tại điểm nhận HTTP và CLI. Phiên bản cũ hoặc chưa xác định chỉ được gọi các thao tác đọc đã xác minh không thay đổi dữ liệu. Chặn cả [GET chi tiết có thể ghi exposure](../../backend/api/src/report_app/services/__init__.py#L298). Không bỏ bước kiểm chấm mù để phục vụ client cũ.

`documents` lọc hồ sơ được công bố và kiểm phạm vi người xem. `reviews` cung cấp quy tắc phân công mù và ghi nhận đã xem gợi ý (`exposure`). Dùng cùng kết nối khi kiểm và ghi exposure để tránh đua với phân công. Với phản hồi nhiều hồ sơ, kiểm mọi SHA đóng góp vào dữ liệu và số tổng hợp. Dashboard trung tính không tạo exposure. Nếu không thể tách phần bị cấm, từ chối cả phản hồi hoặc tệp.

Với [phiếu chấm mù](../../backend/api/src/report_app/blind/__init__.py#L124), tách biên nhận nộp phiếu khỏi dữ liệu phân xử. Người chấm chỉ nhận trạng thái của mình. Quyền đọc hai phiếu dành cho người phân xử độc lập sau khi đủ phiếu. Chỉ trả so sánh máy sau khi khóa kết quả, kiểm quyền theo SHA và ghi exposure.

Kiểm lại quyền ở lần tải tệp, kể cả tệp tạo từ trước. Chụp ID và phiên bản, nhả khóa trước thao tác tốn thời gian, kiểm lại nếu nguồn hoặc quyền thay đổi. Áp dụng cho cả CLI và HTTP. Xem [quy tắc API](05_API_CONTRACT.md).

## 4. Khi người dùng hủy tác vụ · R06

Lưu danh sách đầu vào trước khi chạy. Mỗi mục nối mã đầu vào với nguồn OCR và hồ sơ DTI nếu có. Chỉ một tác vụ GPU nặng trên máy. [Bridge](../../backend/api/src/report_app/adapters/__init__.py#L34) phải có hạn chờ, hạn dừng và khả năng thu hồi đúng worker do ứng dụng tạo. Không giữ giao dịch ghi khi đợi worker.

- Nhận lệnh hủy thì ngừng cấp việc mới. Đối chiếu kết quả đã ghi trước khi chốt. Mục hoàn thành hợp lệ được giữ, phần chưa làm chuyển sang đã hủy. Nếu mọi mục đã xong trước khi hủy có hiệu lực, giữ kết quả hoàn thành.
- Khi khởi động lại, chủ kho dựng lại kết quả từ danh sách bền vững, biên nhận và hồ sơ đã công bố. Không suy kết quả chỉ từ trạng thái job. Dùng [ba chế độ](01_SYSTEM_ARCHITECTURE.md) để quyết định thử lại.
- Ví dụ A đã ghi, B chưa làm. Đóng lượt với tập hồ sơ hợp lệ chứa A và trạng thái hủy của B. Giao diện chỉ cho mở A sau khi đóng lượt. Nếu chưa chấm DTI, chỉ cho phân tích nguồn A sau khi xác minh công bố lô OCR mới và biên nhận của A.

## 5. Công bố và phục hồi · R03–R04

[Phát hiện F1](../FIRST_TEAM_OPERATION.md) cho thấy commit SQLite và ghi tệp có thể kết thúc khác thời điểm. Tách bước chuẩn bị, công bố và cho người dùng xem.

```mermaid
flowchart TD
    P["PREPARING · lưu khóa và căn cứ"] --> T["Ghi tệp tạm và hash dự kiến"]
    T --> M["Đổi tên nếu đích còn trống"]
    M --> C{"Tệp và điều kiện còn hợp lệ?"}
    Re["Phục hồi đúng thao tác"] --> C
    C -->|Có| A["Commit PUBLISHED"]
    C -->|Thiếu nhưng tái tạo được| T
    C -->|Sai hoặc mơ hồ| H["Cách ly và giữ chứng cứ"]
    A --> Close["Hồ sơ · đối chiếu manifest và đóng lượt"]
    A --> Other["Export hoặc trọng số · cho đọc đúng phiên bản"]
```

1. Lấy khóa chủ kho trước khởi tạo có ghi. Chỉ chủ kho chạy migration và phục hồi. [GĐ1.4](PHASE_1_4_SQLITE.md) đã kiểm tra hai khóa hệ điều hành cho thư mục dữ liệu và tệp DB, cùng trường hợp tiến trình chết khi tạo schema 001. Dùng mã thao tác, khóa nghiệp vụ, dữ liệu có thể tái dựng và đích cố định. Tệp tạm ở cùng ổ đĩa. Không ghi đè tệp lạ.
2. Khi chốt và khi phục hồi, đối chiếu hash, đích và căn cứ nghiệp vụ trong bước kiểm cuối. Với trọng số, kiểm lại phiếu, phân công mù theo doanh nghiệp và revision của hồ sơ tham chiếu. Với export, giữ đúng tập ID và phiên bản đã chọn. Căn cứ thay đổi thì cách ly thao tác, giữ nguyên bản hợp lệ trước đó.
3. Nếu tiến trình chết sau commit hồ sơ, lập lại manifest từ các mục bền vững. Đối chiếu tập ID và hash rồi mới đánh dấu lượt đã đóng. Mọi đường đọc trực tiếp, duyệt, kiểm định và xuất đều dùng điều kiện này. Hồ sơ cũ phải qua đối soát. Thử đủ hai kết quả [T02a và T02b](08_TEST_AND_ROLLBACK_PLAN.md).
