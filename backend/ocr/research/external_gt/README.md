# External Ground-Truth Evaluation Suite (`OCR PDF v8.0`)

Đánh giá độc lập **OCR PDF v8.0** (`HEAD e8c3c81`) trên các bộ dữ liệu benchmark công bố quốc tế (`EXT-01` OmniDocBench v1.6, `EXT-02` MDPBench Public `vi`, `EXT-03` PubTables-1M TSR, `EXT-04` DocLayNet v1.2) theo kế hoạch `EXTERNAL_GT_BENCHMARK_PLAN.md` và giao thức [PROTOCOL.md](PROTOCOL.md).

## Cấu trúc thư mục

- [BENCHMARK_REGISTRY.yaml](BENCHMARK_REGISTRY.yaml) — nguồn, revision, commit evaluator, license và trạng thái benchmark.
- [PROTOCOL.md](PROTOCOL.md) & [ADAPTER_CONTRACT.md](ADAPTER_CONTRACT.md) — giao thức khóa mẫu số (`Exact_144p_NoFormula`), bootstrap cluster, và quy tắc chỉ đọc prediction.
- [MODEL_TRAINING_AUDIT.csv](MODEL_TRAINING_AUDIT.csv) & [evidence/data_overlap_check.json](evidence/data_overlap_check.json) — kiểm toán rò rỉ huấn luyện và trùng lặp dữ liệu.
- [manifests/](manifests/) — sample manifests và PDF maps cố định (`SHA-256` bất biến).
- [adapters/](adapters/) — prediction-only adapters, challenger runners, evaluators (`run_official_eval.py`, `eval_pubtables_tsr.py`, `eval_doclaynet_layout.py`), và bộ sinh báo cáo (`build_weakness_and_audit.py`, `build_excel_report.py`).
- [evidence/](evidence/) — [weakness_log.jsonl](evidence/weakness_log.jsonl), [operational_incidents.jsonl](evidence/operational_incidents.jsonl).
- [WEAKNESS_REGISTER.md](WEAKNESS_REGISTER.md) / [WEAKNESS_REGISTER.json](WEAKNESS_REGISTER.json) — sổ điểm yếu mô-đun tổng hợp.
- [results/](results/) — kết quả tổng hợp (`ext02_comparison.json`, `abl06_table_engine_audit.json`, `abl_local_partial_summary.json`, `reproducibility_audit.json`, `KET_QUA_EXTERNAL_GT_BENCHMARK_V8.xlsx`).

## Trạng thái thực thi & bàn giao Kaggle (`EXTGT-SHARDS-20261202-001`)

| Gói / Benchmark | Nơi chạy | Trạng thái | Đường dẫn chính |
|---|---|---|---|
| **EXT-02** MDPBench `vi` (160p, cohort GT144) | Local RTX 2050 + CPU | Hoàn tất 4 hệ thống | [results/ext02_comparison.json](results/ext02_comparison.json) |
| **EXT-01** K1 `EXT01_V8_PROD_100` | Kaggle T4 (98/100) + RTX 2050 retry (2p) | Hoàn tất chấm CPU riêng 2 nhánh | [runs/ext01_v8_k1_baseline98](runs/ext01_v8_k1_baseline98/evaluation_summary.json), [runs/ext01_v8_k1_recovery100](runs/ext01_v8_k1_recovery100/evaluation_summary.json) |
| **EXT-03** PubTables-1M (200 crops) | Kaggle K3 -> Local CPU | Hoàn tất `TableFormer fast/accurate` | [runs/ext03_pubtables_200_k3](runs/ext03_pubtables_200_k3/eval_fast.json) |
| **EXT-04** DocLayNet v1.2 (200p) | Kaggle K3 -> Local CPU | Hoàn tất `PP-DocLayout_plus-L` & `Heron` | [runs/ext04_doclaynet_200p_k3](runs/ext04_doclaynet_200p_k3/evaluation_summary.json) |
| **EXT-01** K2 `EXT01_PPSTRUCT_CPU_100` (`extgt_k2_r2`) | Kaggle CPU (đang chạy) | Chờ ZIP retry (`OP-01` bảo lưu trên Kaggle) | `scratch/kaggle_gt_retry02_20261202_001/KAGGLE_02_CHAY_LAI.zip` |
| **EXT-01** Docling Default (`docling_01..04`) | Kaggle T4 (4×25p) | Đã đóng gói `_002`, chờ chạy Kaggle | `scratch/kaggle_shards_20261202_002/KAGGLE_CHIA_NHO_12_GOI.zip` |
| **RQ3** Paired 30p (`ab00/03/04/05` × 2 shards) | Kaggle T4 (8×15p) | Đã đóng gói `_002`, chờ chạy Kaggle | `scratch/kaggle_shards_20261202_002/shards.json` |
| **RQ3** Local-only (`ABL-01` MDP20, `ABL-02` Phase-A-only, `ABL-06` Audit) | Local CPU/files | Hoàn tất phần local | [results/abl_local_partial_summary.json](results/abl_local_partial_summary.json), [results/abl06_table_engine_audit.json](results/abl06_table_engine_audit.json) |

## Lệnh tiếp nhận ZIP Kaggle & tái tạo báo cáo tại local

Khi nhận đủ kết quả Kaggle (`RESULT_<JOB>.zip` theo `plan_id: EXTGT-SHARDS-20261202-001` và K2 retry ZIP):

```powershell
Set-Location c:\kk_2\OCR_pdf
# 1. Verify & ghép từng nhóm shard từ gói _002 bằng scripts/kaggle_benchmark_shards.py merge
# 2. Import K2 retry bằng scripts/import_kaggle_gt_results.py -> output mới
# 3. Chấm CPU bằng .\.venv-v8-extgt-eval\Scripts\python.exe research\external_gt\adapters\run_official_eval.py
# 4. Tái tạo sổ điểm yếu, audit tái lập và file Excel 11 sheet:
.\.venv-v8-extgt-eval\Scripts\python.exe research\external_gt\adapters\build_weakness_and_audit.py
.\.venv-v8-extgt-eval\Scripts\python.exe research\external_gt\adapters\build_excel_report.py
```
