# Locked Evaluation Protocol: External GT Benchmarks (`OCR PDF v8.0`)

**Protocol Version:** `extgt-protocol-v1` | **Code Target:** `OCR PDF v8.0` (`HEAD e8c3c81`) | **Date:** `2026-12-02`

## 1. Research Questions
- **RQ1:** What end-to-end text, table, formula, and reading-order accuracy does OCR PDF v8.0 achieve on internationally published benchmarks (`EXT-01` OmniDocBench v1.6, `EXT-02` MDPBench Public `vi`) compared to reproduced open pipelines (`Docling default`, `PP-StructureV3`, `Vintern-1B-v3.5`) and published leaderboard references?
- **RQ2:** Does OCR PDF v8.0's two-phase Vietnamese bridge (`PP-OCRv6_medium_det` + `VietOCR vgg_transformer` -> `raster-plus-gpu-text-v1` -> `Docling`) provide measurable advantage on Vietnamese digital and photographed documents (`EXT-02`) and where do its modules fail?
- **RQ3:** How does each module/configuration choice (bridge vs no-bridge, Phase B Docling structure, retry subsystems, `table_mode: fast` vs `accurate`, `vgg_transformer` vs `vgg_seq2seq`, `financial_tables` geometry) affect accuracy, coverage, latency, and VRAM on a locked paired ablation set?

## 2. Locked Benchmark Scopes & Denominator Policies
1. **EXT-02 (MDPBench Public Vietnamese, P0):**
   - Full official Vietnamese public split: **160 images** (40 digital, 120 photographed across 40 source documents and 9 doc types).
   - Evaluated using pinned `Yuliang-Liu/MultimodalOCR/MDPBench @ 5770b5c93855027207b3d6511f11d108853a18c3`.
   - Formula `CDM` is `NOT_EVALUATED` on Windows (no TeX Live / ImageMagick / Ghostscript). Therefore we report three transparent aggregate views:
     - `Exact_144p_NoFormula`: exact score over the 144 pages where GT has 0 display formulas (100% invariant to CDM presence).
     - `Official_160p_TextTable`: exact output of `MDPBench/tools/calculate_scores.py` over all 160 pages (`s_formula = NaN`).
     - `All_160p_NonCDM_Proxy`: using `1 - Edit_dist` for display formulas on the 16 formula pages (explicitly labeled as non-CDM proxy).
   - Supplementary Vietnamese diacritic metrics (`CER`, `WER`, `DSER_strict` via `benchmark/scientific_evaluation/ocr_metric.py`) computed after aligning full-page reading-order text.
2. **EXT-01 (OmniDocBench v1.6, P0):**
   - Pre-registered stratified subset (`N = 100`, `seed = 20261201`): 55 English general + 15 English hard (`equation_hard`/`table_hard`/`layout_hard`) + 30 ZH/En-Zh mixed (15 ZH `research_report`, 10 `en_ch_mixed`, 5 ZH tables).
   - Evaluated using pinned `opendatalab/OmniDocBench @ ea2d138c7d2e185feb71ef8014e97d7206820b34` (`quick_match`, `match_workers: 1`, `teds_workers: 1`).
   - Reported separately from full 1,651-page `reported` leaderboard numbers.
3. **EXT-04 (DocLayNet v1.2, P1 Layout Track):**
   - 200 stratified test pages across all 6 document categories (`seed = 20261201`), evaluated via `pycocotools` (`mAP@[.50:.95]`, `AP50`, `AP75`, per-class AP).
   - Evaluated for both `PP-DocLayout_plus-L` (Phase A) and `Docling Heron` (Phase B, `KNOWN_OVERLAP` caveat).
4. **EXT-03 (PubTables-1M, P1 Table Structure Oracle Crop Track):**
   - 200 stratified test table crops (100 simple + 100 complex spanning-cell, `seed = 20261201`).
   - Evaluated for `TableFormer fast` (v8.0 production) vs `TableFormer accurate` on `GriTS_Top`, `GriTS_Loc`, and `TEDS-Struct`. `GriTS_Con` is `NOT_EVALUATED_ORACLE_NO_GT_WORDS`.
5. **Failure & Coverage Policy:**
   - Every sample in a locked manifest stays in the denominator.
   - Missing/timed-out/OOM outputs are materialized as empty `.md` files and explicitly reported in `coverage` and `failure_rate`.
   - No `0.0` score substitution without explicit failure accounting.

## 3. Statistical Protocol
- **Confidence Intervals:** Document-clustered percentile bootstrap (`B = 1,000`, `seed = 20261201`) clustering MDPBench `vi` by the 40 unique source document clusters (`vi_<type>_<num>`) and OmniDocBench/DocLayNet/PubTables by page/table ID.
- **Paired Tests:** Paired Wilcoxon signed-rank test + paired bootstrap difference `delta = v8 - baseline` with 95% CI on identical sample manifests.

## 4. Hardware & Runtime Policy
- All runs executed sequentially on single GPU (`NVIDIA GeForce RTX 2050 4096 MiB VRAM`) or CPU (`PP-StructureV3`).
- GPU clock/memory sampled via `nvidia-smi` + `torch.cuda.max_memory_allocated()` / `gpu_scheduler.json`.
- Zero concurrent GPU processes permitted.
