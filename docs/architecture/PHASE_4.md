# GĐ4 · Bàn giao bản trình diễn CPU

**Chốt nghiệm thu kỹ thuật GĐ0–GĐ4 trên kho tổng hợp cho bản QA1.** Đã cập nhật frontend/dist, đo lại T15 và kiểm trực tiếp 4/4 tab trên Chrome. M.3 đã diễn tập trên bản sao. M.4 giữ nguyên `staged`, `activated=false`. Quyết định này không cấp phép chuyển dịch vụ. Xem docs/architecture/ACCEPTANCE.md và .tmp/qa1-final.

## Các mốc trước QA1

**Chốt T15 và bốn tab MP trên bản CPU V3.1 với kho tổng hợp.** M.4 giữ nguyên `staged`, `activated=false`. Chưa ký nghiệm thu độc lập toàn hệ thống và chưa chuyển dịch vụ. Xem docs/architecture/ACCEPTANCE.md và .tmp/tabs-v31/chrome.log, erp.log. Gói CPU giữ nguyên.

## CPU V3.1 · T15 và cài mới trên Windows

Gói hiện hành `.tmp/t15-v31/DTI-CPU-V31-T15.zip` thay các ZIP trước. Trên NTFS, trang 10/1.000 hồ sơ sau mở kho đạt 9,451 và 10,389 ms. Đã cài CPU và bộ đọc V8 ở `C:/kk_2/CPU V31 T15 Clean`. M.4 tiếp tục dừng. Chưa có review độc lập bản này. Chi tiết ở docs/architecture/ACCEPTANCE.md.

## Lịch sử trước tối ưu T15

Ngày 21/12/2026, main 3499975915e5bd2c7b7524f6546f927cdbee4fc9. Người dùng chốt [mốc triển khai GĐ3](PHASE_3.md). Tiếp tục trên kho tổng hợp theo [lộ trình](07_REFACTOR_ROADMAP.md). Giữ M.3 và M.4 dừng. Không chuyển kho vận hành hoặc phát hành bản chính thức.

## Windows

Từ mã nguồn dùng `setup.cmd cpu`, sau đó `start.cmd cpu`. Lệnh không có tham số trong repo vẫn dùng luồng gốc. Trong bản ZIP, setup.cmd và start.cmd mặc định chỉ dùng CPU. Kho thử nằm ngoài mã ứng dụng ở %LOCALAPPDATA%\DTI_AR\Synthetic-v1. Cổng 8074 chỉ lắng nghe 127.0.0.1. Xem [mở ứng dụng, minh họa ERP, sao lưu và quay lui](CPU_HANDOVER.md).

Đóng gói từ gốc repo sau khi đã cài theo khóa. Chọn tên ZIP chưa tồn tại.

```powershell
Set-Location frontend
npm.cmd run build:cpu
Set-Location ../backend
uv run --locked python -B -X utf8 scripts/pack_cpu.py ../DTI-CPU-Windows.zip
```

Bản đã kiểm tại .tmp/gd4-c05e/DTI-CPU-Windows.zip, 602.106 byte. SHA-256 `f8e2b4159e9fe1411ca316a3a5c3260a32dbcb1f577a1113cf53d95754a6c320`. Gói chứa mã dịch vụ, cấu hình DTI, giao diện đã build, lệnh Windows và hướng dẫn. Tạo PDF mẫu khi mở lần đầu. Không đóng gói .env, kho dữ liệu, model hoặc môi trường Python.

## Phạm vi xác minh

- **T13**. Giải nén vào thư mục mới có khoảng trắng trên máy Windows hiện tại. Cài lần đầu ngoại tuyến thiếu pydantic-core. Cài bằng setup.cmd qua mạng với uv và Python 3.11 mới trong môi trường ảo đạt. Không cần Node trên máy nhận. Đã mở PDF, sửa và mở lại nháp sau restart, xác nhận và xuất Excel. Chặn nhận dạng mới. Chrome headless chạy giao diện trong gói, mở trang 2, liên kết trực tiếp LLL và giữ nháp sau reload.
- **T14a–b**. Kiểm chặn PUT bằng dti-1.5, chặn mở kho qua App không tương thích, sao lưu, xem danh sách trung tính chỉ đọc, từ chối đọc nháp và ghi quyết định, phục hồi vào thư mục mới và phát lại mã xác nhận. Lịch sử còn đúng một sự kiện. Chế độ chỉ đọc chỉ phục vụ snapshot đã kiểm. Giữ kho mới khi quay lui. Không bảo vệ trước người có quyền sửa trực tiếp tệp SQLite.
- **T15**. Catalog.refresh kiểm công bố rồi lập chỉ mục hồ sơ bất biến theo lượt. Catalog.page chọn 10 hồ sơ theo công ty, năm giảm dần và ID. Chỉ lấy điểm của các hồ sơ đủ quyền trên trang. Kiểm tra chữ ký dữ liệu hàng với mốc đầu phiên. Kiểm công bố đầy đủ khi vào chi tiết và xuất. Tra quyết định mới nhất bằng chỉ mục report, code, row_version. EXPLAIN cho thấy tra chỉ mục và khóa chính, không quét bảng reviews. Giữ đường dashboard toàn bộ riêng. Kiểm trước, sau và tìm ID ngoài trang đầu không ghi exposure trước khi chọn xem điểm.

## Đo tại máy

Trong backend chạy `uv run --locked python -B -X utf8 scripts/phase4_baseline.py`. Cùng mẫu một lượt, 18 chỉ báo, một quyết định và một dòng dẫn chứng mỗi hồ sơ. Trung vị ba lần HTTP cục bộ qua TestClient sau làm nóng. Lần đầu gồm xác minh công bố và lập chỉ mục trên dữ liệu vừa tạo. Cột ghi là giới hạn trên cho lần đầu yêu cầu xem điểm của trang, gồm thời gian chờ ghi. Hàng là số SQLite trả cho ứng dụng, không tương đương số trang đĩa đọc.

| Hồ sơ | Lần đầu (ms) | SELECT / hàng trên trang | Byte trang | Trang (ms) | Ghi (ms) | Hàng toàn bộ | Toàn bộ (ms) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 97,68 | 7 / 31 | 36.340 | 11,738 | 2,695 | 54 | 15,030 |
| 100 | 466,65 | 7 / 31 | 36.347 | 11,955 | 2,531 | 504 | 58,717 |
| 1.000 | 3.782,84 | 7 / 31 | 36.349 | 10,988 | 3,468 | 5.004 | 503,135 |

Chi phí mở kho và bộ nhớ chỉ mục tăng theo số hồ sơ. Các phép đo trang đã làm nóng không bao gồm kiểm toàn bộ tệp xuất hoặc mở chi tiết. Chưa đủ hai vòng so sánh cùng tải để kết luận ngưỡng hồi quy 20%.

Log và bản đối chiếu tại .tmp/gd4-c05e gồm before.json, after.json, build.log, load.json, install-online.log, installed-smoke.log, browser.log và các ca kiểm trực tiếp smoke.py, ui.py, ui.cjs. Ruff và kiểm định dạng đạt cho 7 tệp Python liên quan. Theo yêu cầu giới hạn kiểm thử, chưa chạy toàn ma trận T01–T15, Windows sạch độc lập, GPU thật, CI từ xa hoặc review độc lập bản cuối. Chưa xác nhận sẵn sàng vận hành hay chất lượng OCR.

## Chốt triển khai

Người dùng chốt mốc triển khai GĐ4 để rà lại toàn kế hoạch. Bản ZIP và số đo trên thuộc mốc này. Không tự thay trạng thái nghiệm thu kho vận hành, M.3 và M.4.
