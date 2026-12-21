# OCR_DTI_PLATFORM · Kiến trúc backend và frontend

**Phạm vi** · Bản tích hợp `main` tại `3499975915e5bd2c7b7524f6546f927cdbee4fc9`. Đối chiếu mã với [thiết kế V3.1](THIET_KE_HE_THONG_V3_1.md) và [lượt khảo sát trước](FIRST_TEAM_OPERATION.md). Sơ đồ mô tả các đường chạy hiện có. Các đề xuất ở mục 4 và 5 chưa triển khai.

**Kết luận của Technical Lead.** Giữ ứng dụng FastAPI theo module, lõi tính DTI trên CPU, SQLite cục bộ và OCR chạy ngoài tiến trình. Ba điểm cần làm rõ trước khi mở rộng là thời điểm một kết quả được công bố, nơi giữ bản nháp duyệt và hợp đồng phản hồi giữa API với React. Chưa có số đo cho thấy cần chuyển sang microservices hoặc thay cơ sở dữ liệu.

## 1. Backend · Tiến trình và nơi lưu dữ liệu

Mũi tên liền biểu diễn lời gọi hoặc dữ liệu được ghi. Nét đứt chỉ đường đọc kết quả đã có. Sơ đồ tập trung vào luồng do giao diện khởi tạo.

```mermaid
flowchart TB
    UI["React"] -->|HTTP| R
    subgraph API["Tiến trình FastAPI trên máy cục bộ"]
        R["routes/v1 · kiểm đầu vào"]
        J["Jobs · 1 worker mỗi tiến trình"]
        S["App · nhập và phân tích"]
        A["Adapters · published và Bridge"]
        D["dti_engine · CPU<br/>Trích nguồn, truy hồi, chấm 18 chỉ báo"]
        V["App.detail và App.save<br/>Xem và duyệt"]
        E["exports · tạo bản xuất"]
        R -->|POST /jobs| J
        J -->|analyze| S
        J -->|kiểm công bố| A
        J -->|pipeline sau công bố| S
        S -->|discover và verify| A
        S --> D
        R -->|đọc hồ sơ và lưu điểm| V
        R -->|POST /exports| E
    end
    J -->|ocr hoặc pipeline| GPU["Tiến trình OCR V8<br/>run_ocr.py hoặc run_batch.py"]
    GPU --> O[("Kho OCR<br/>batch_state.sqlite, ma trận, receipt")]
    O -.->|revision và hash| A
    A -->|JSON qua stdin và stdout| CPU["Worker CPU riêng<br/>ocr_cpu_worker.py"]
    O -.->|nguồn trích xuất| CPU
    J -->|trạng thái| DB[("SQLite ứng dụng<br/>jobs, reports, reviews, exposure")]
    S -->|hồ sơ và lượt| DB
    V -->|phiên bản và lịch sử| DB
    DB -.->|điểm và quyết định| E
    S --> F[("Tệp ứng dụng<br/>evidence, manifest, bản xuất")]
    F -.->|dẫn chứng| V
    E --> F
    classDef storage fill:#e1f3eb,stroke:#31846b,color:#123c31
    classDef process fill:#e9efff,stroke:#5477c0,color:#183261
    class GPU,CPU process
    class DB,F,O storage
```

- **Điểm vào.** [main.py](../backend/api/src/report_app/main.py#L15) khởi tạo dịch vụ và hàng đợi, phục hồi khi mở ứng dụng, đóng worker khi thoát. [CLI](../backend/api/src/report_app/cli.py#L75) dùng chung dịch vụ và có thể gọi các luồng nghiệp vụ trực tiếp.
- **Ba chế độ.** [Jobs](../backend/api/src/report_app/jobs/__init__.py#L82) chạy OCR mới cho `ocr` và `pipeline`. Chỉ `pipeline` tự nối sang DTI sau công bố. `analyze` dùng nguồn đã có. [Adapter](../backend/api/src/report_app/adapters/__init__.py#L203) kiểm revision, mã lô, hash workbook và nội dung danh sách tài liệu. Không gộp DB của lô OCR với DB ứng dụng.
- **Phân tách CPU và GPU.** [Bridge](../backend/api/src/report_app/adapters/__init__.py#L34) duy trì tiến trình [worker CPU](../backend/bridge/ocr_cpu_worker.py#L117) để tìm, xác minh nguồn và xử lý ảnh. Dịch vụ có hai đối tượng Bridge cho nguồn và ảnh. [App.import_one](../backend/api/src/report_app/services/__init__.py#L214) gọi trực tiếp [DTI](../backend/dti/src/dti_engine/retrieval/__init__.py#L21) trong tiến trình ứng dụng. Lõi DTI nhận dữ liệu, không quản lý giao dịch SQLite.
- **Giới hạn vận hành.** [Jobs.recover](../backend/api/src/report_app/jobs/__init__.py#L153) chuyển mọi job đang chờ hoặc chạy thành thất bại khi khởi động. Một worker chỉ giới hạn từng instance. Hai instance cùng kho có thể can thiệp trạng thái của nhau. [Launcher](../backend/scripts/launch.py#L31) có kiểm tra cổng. Chưa tái hiện bằng nhiều tiến trình.

## 2. Frontend · Thành phần và quyền quản lý trạng thái

Mũi tên liền là quan hệ sử dụng khi chạy. Nét đứt là đường sinh kiểu khi phát triển. Sơ đồ phân biệt màn hình MP, các chức năng React và hạ tầng dùng chung.

```mermaid
flowchart TB
    M["main.tsx · React 19 và Vite"] --> APP
    H["URL hash<br/>Màn hình, ID, chỉ báo"] --> APP
    L["localStorage<br/>Người xem, hồ sơ"] --> APP
    APP["App.tsx<br/>Lượt, hồ sơ, dashboard, hộp thoại"]
    APP --> MP["mp/inspector<br/>Tổng quan, độ tin cậy, phân đoạn, thang điểm"]
    T["mp/original/index.html"] --> TM["mp/template.tsx<br/>Chọn vị trí và chuyển thành React"]
    TM --> MP
    TM --> APP
    APP --> TOOLS["features<br/>Jobs, Documents, Exports"]
    APP --> ONE["Assessment<br/>Bản nháp duyệt đơn"]
    MP --> ONE
    MP --> MANY["mp/batch<br/>Duyệt nhiều chỉ báo"]
    ONE --> VIEW["shared/page-viewer<br/>Trang PDF và vùng chọn"]
    APP --> C
    MP --> C
    TOOLS --> C
    ONE --> C
    MANY --> C
    C["shared/api<br/>request, api, kiểu viết tay"]
    C --> HTTP["FastAPI · /api/v1"]
    OA["contracts/openapi/v1.json"] -.->|npm run contract| TS["schema.ts"]
    TS -.->|kiểu Review| C
    classDef state fill:#e9efff,stroke:#5477c0,color:#183261
    classDef api fill:#e1f3eb,stroke:#31846b,color:#123c31
    class APP,ONE,MANY state
    class C,HTTP,OA,TS api
```

| Dữ liệu | Nơi giữ hiện tại | Hệ quả kiến trúc |
|---|---|---|
| Lượt, báo cáo đang xem, người duyệt | [App.tsx](../frontend/src/app/App.tsx#L25), hash và localStorage | ID chỉ định qua URL cần được xác thực trước mọi lựa chọn dự phòng vì GET chi tiết ghi nhận đã xem. |
| Chi tiết báo cáo | App tải theo ID, dashboard và người xem. [Assessment](../frontend/src/features/assessment/index.tsx#L41) tự tải thêm. | Hai bản sao có thể khác thời điểm. Nên chia sẻ dữ liệu theo cặp ID và người xem, tách bản nháp khỏi phản hồi máy chủ. |
| Điểm, lý do, trang, vùng chọn | [Assessment](../frontend/src/features/assessment/index.tsx#L25) và [Batch](../frontend/src/mp/batch.tsx#L16) | Mất state cục bộ khi component bị tháo. Cần quy định khi nào được bỏ bản nháp hoặc chuyển chỉ báo. |
| Job | [Jobs](../frontend/src/features/jobs/index.tsx#L244) hỏi danh sách sau mỗi 2,2 giây khi mở | Chỉ tự cập nhật dashboard sau khi từng thấy danh sách bận rồi hết bận. Job hoàn thành trước lần hỏi đầu vẫn hiện trong Jobs nhưng dashboard có thể cũ. Nút mở báo cáo tải lại được. |
| Hợp đồng dữ liệu và điều hướng | [shared/api](../frontend/src/shared/api/index.ts#L29) chứa DTO, Props và hàm HTTP. [mp/inspector](../frontend/src/mp/inspector.tsx#L19) định nghĩa Report và View. | Tách kiểu dữ liệu do API sở hữu khỏi props và hàm điều hướng do React sở hữu. |

**Điểm đáng giữ.** [Trình xem trang](../frontend/src/shared/page-viewer/index.tsx#L24) có xử lý phản hồi cũ và giải phóng URL ảnh. [Mẫu MP](../frontend/src/mp/template.tsx#L4) lấy bố cục từ HTML tĩnh. Hàm tìm phần tử ném lỗi ngay khi nạp module nếu thiếu selector, kể cả selector phụ thuộc thứ tự. Nên kiểm cấu trúc vùng chèn trong CI mỗi lần đồng bộ mẫu.

## 3. Luồng duyệt · Từ trình duyệt đến SQLite

Dưới đây là trường hợp duyệt một chỉ báo. Duyệt nhóm gọi thêm hậu tố `/batch`, dùng một giao dịch cho các quyết định. Luồng duyệt không đi qua hàng đợi OCR.

```mermaid
sequenceDiagram
    participant UI as React
    participant API as FastAPI
    participant S as App
    participant DB as SQLite
    UI->>API: GET /assessments/{id}?reviewer=...
    API->>S: detail(id, reviewer)
    S->>DB: Kiểm chấm mù và ghi exposure nếu hợp lệ
    DB-->>S: Hồ sơ và lịch sử
    S-->>API: Điểm máy, nguồn, quyết định, row_version
    API-->>UI: 200 · Chi tiết
    Note over UI: Người duyệt đối chiếu PDF và sửa bản nháp
    UI->>API: POST /assessments/{id}/reviews
    API->>S: review → save
    S->>DB: BEGIN IMMEDIATE và đọc phiên bản hiện tại
    alt Phiên bản cũ
        S->>DB: ROLLBACK
        S-->>API: Conflict
        API-->>UI: 409 · Cần tải lại
    else Hợp lệ và đủ chứng cứ
        S->>DB: Thêm sự kiện, tăng revision và COMMIT
        S-->>API: event và row_version mới
        API-->>UI: 200 · Đã ghi
        UI->>API: Đọc lại hồ sơ và dashboard
    end
```

[Route](../backend/api/src/report_app/routes/v1/__init__.py#L181) gọi [detail](../backend/api/src/report_app/services/__init__.py#L316) và [review](../backend/api/src/report_app/services/__init__.py#L410). [Giao dịch](../backend/api/src/report_app/persistence/__init__.py#L9) rollback khi có ngoại lệ. [main.py](../backend/api/src/report_app/main.py#L48) ánh xạ Conflict thành 409. Sơ đồ lược bỏ lỗi đầu vào và các nhánh từ chối khác. Việc máy chủ commit và việc trình duyệt nhận phản hồi là hai thời điểm riêng biệt.

## 4. Phát hiện qua đối chiếu kiến trúc

**P0 đã biết, cần giữ ưu tiên.** [F1 và F2](FIRST_TEAM_OPERATION.md#2-lỗi-đã-xác-nhận-và-đường-đi-của-dữ-liệu) cho thấy báo cáo có thể hiện trong SQLite dù bị loại khỏi manifest, và liên kết sai ID có thể mở hồ sơ khác. Chưa có thay đổi mã trong lượt đánh giá này.

| Mức | Quan sát qua mã và ca kiểm chứng | Đề xuất |
|---|---|---|
| P1 · Tính nhất quán | [Xuất báo cáo](../backend/api/src/report_app/exports/__init__.py#L295) đổi tên thư mục trước khi INSERT và commit. Nếu ngắt giữa hai bước, thư mục có thể còn nhưng thiếu bản ghi để tải. Xuất lại cùng revision bị chặn. [Chốt trọng số](../backend/api/src/report_app/services/weights.py#L125) ghi tệp trước commit cũng có khoảng thời gian tương tự. | Quy định trạng thái chuẩn bị và công bố, đối soát sau gián đoạn theo manifest và hash. Thử lỗi ngay trước commit, bảo đảm thao tác lại an toàn. |
| P1 · Bản nháp | [Lưu đơn](../frontend/src/features/assessment/index.tsx#L106) mới hỏi danh tính khi tên còn mặc định. [App](../frontend/src/app/App.tsx#L134) tạm bỏ chi tiết khi người xem thay đổi, làm tháo biểu mẫu ở dòng 386. Phản hồi lưu A về muộn cũng có thể gọi lại choose khi đang sửa B ở dòng 126–133 của Assessment. | Định danh trước khi chỉnh sửa. Gắn bản nháp với người, hồ sơ, chỉ báo và phiên bản. Kiểm đổi người lần đầu và trì hoãn POST khi chuyển chỉ báo. |
| P1 · Phản hồi sau lưu | [Batch](../frontend/src/mp/batch.tsx#L70) hiển thị “Chưa ghi dòng nào” tại dòng 200–208 cho cả lỗi mất phản hồi sau commit. [Duyệt đơn](../frontend/src/features/assessment/index.tsx#L126) xử lý POST và tải lại chung một catch. | Tách trạng thái bị từ chối, chưa biết kết quả và đã lưu nhưng chưa tải lại. Đối soát sự kiện trước khi thử lại. |
| P1 · Hủy giữa lô | [Test dịch vụ](../backend/api/tests/test_flow.py#L255) mô tả đã lưu A, hủy B, giữ manifest và đóng lượt. [Jobs.work](../backend/api/src/report_app/jobs/__init__.py#L228) bắt Cancelled và ghi result rỗng. [Thẻ job](../frontend/src/features/jobs/index.tsx#L304) phụ thuộc result để hiện lỗi và nút mở báo cáo. | Truyền kết quả một phần kèm trạng thái hủy. Kiểm cả GET job, manifest và thao tác mở A. Hạn chế hiện tại nằm ở liên kết tới kết quả, chưa chứng minh mất A. |
| P1 · Hợp đồng HTTP | **38/38** thao tác trong [OpenAPI](../contracts/openapi/v1.json) khai báo 200 với `application/json` và schema `{}`. Trong đó 5 đường thực trả [PDF](../backend/api/src/report_app/routes/v1/__init__.py#L228), [ảnh trang và ảnh cắt](../backend/api/src/report_app/routes/v1/__init__.py#L279), [tệp xuất và ZIP](../backend/api/src/report_app/routes/v1/__init__.py#L319). Request Review có kiểu sinh, response chưa đủ để TypeScript kiểm tra. | Khai báo response model, media type và lỗi 409 trước khi sinh kiểu. Kiểm nội dung phản hồi so với hợp đồng bằng fixture. Ưu tiên hồ sơ, lưu đơn, lưu nhóm và jobs. |
| P2 · Chi phí đọc | [Dashboard](../backend/api/src/report_app/routes/v1/__init__.py#L68) thực hiện **5 + 2N SELECT** với N hồ sơ. Ba truy vấn metadata, [App.list](../backend/api/src/report_app/services/__init__.py#L288) lấy ID rồi đọc hồ sơ và lịch sử từng ID, một truy vấn [exports](../backend/api/src/report_app/exports/__init__.py#L303). Với 100 hồ sơ là 205 SELECT theo mã. | Phân trang danh sách, gom truy vấn quyết định mới nhất. Đo số truy vấn và độ trễ trên kho giả trước và sau. Đây là số câu lệnh suy ra, chưa phải số đo tốc độ. |
| P2 · Tranh chấp ghi | GET chi tiết có reviewer mở giao dịch ghi để bảo vệ quy tắc chấm mù. Khi có quyết định cũ, [detail](../backend/api/src/report_app/services/__init__.py#L317) có thể đọc và ghép hai tập evidence trong khi giữ khóa. | Giữ kiểm tra quyền và exposure trong giao dịch ngắn. Chụp ID và phiên bản nhất quán trước khi ghép dẫn chứng ngoài khóa. |

## 5. Cách cải thiện theo từng đợt

1. **Bảo vệ dữ liệu và người duyệt.** Backend xử lý F1, quy trình xuất và trạng thái hủy. Frontend xử lý F2, bản nháp và phản hồi đến muộn. Kiểm thử bằng DB tạm và trình duyệt với dữ liệu tổng hợp. Tiêu chí là đúng hồ sơ, cùng tập ID đã công bố, không mất bản nháp khi đổi trạng thái và không khẳng định sai kết quả ghi.
2. **Siết hợp đồng xuyên tầng.** Backend sở hữu schema phản hồi và tách truy cập DB lô OCR vào adapter. Frontend dùng kiểu sinh, tách DTO khỏi props và gom tải chi tiết theo ID cùng người xem. CI kiểm phản hồi thật, kiểu tệp, 409 và hoàn thành tác vụ trước lần poll đầu.
3. **Giảm tải có số đo.** Tách truy vấn danh sách khỏi dịch vụ nhập và duyệt. Theo dõi job theo ID thay vì biến bận chung. Chỉ cân nhắc nhiều tiến trình khi có cơ chế nhận diện chủ job, phục hồi và số liệu tải tương ứng.

**Phương pháp.** Hai subagent đánh giá backend và frontend riêng. Reviewer kiểm độc lập đường tiến trình, hợp đồng HTTP, truy vấn dashboard và polling. Lead đọc lại mã và dùng `ConvertFrom-Json -AsHashtable` để nhóm `paths → method → responses → 200 → content`. Kết luận dựa trên mã và hợp đồng tại checkout. Chưa chạy app, kiểm thử nghiệp vụ, benchmark GPU, đo hiệu năng hoặc đọc dữ liệu vận hành. Các kịch bản lỗi mạng, gián đoạn ghi và thao tác đồng thời là rủi ro suy từ mã, chưa xác nhận sự cố trong sản xuất.
