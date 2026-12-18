# Adapter Contract: External Ground Truth Benchmark Suite (`OCR PDF v8.0`)

**Contract version:** `extgt-adapter-v1` | **Target code:** `HEAD e8c3c81` (`PIPELINE_VERSION 8.0.0`)

## 1. Zero-Leakage & Production Immutability Invariants
1. **No production edits:** `src/**/*.py`, `scripts/docling_structure_worker.py`, `config/profiles.yaml`, `.venv`, and `.venv-v62/*` MUST remain untouched (`git diff` empty for `src/` and production configs).
2. **Inference isolation:** Inference runners (`run_batch.py`, `run_docling_default_baseline.py`, `run_ppstructure_baseline.py`, `run_vintern_baseline.py`) NEVER receive GT JSON paths, annotations, category distributions, or GT image dimensions beyond the raw input image/PDF itself.
3. **Pixel-preserving 1-page PDF packaging (`prepare_image_pdfs.py`):**
   - Each benchmark image is embedded into a single-page PDF (`width = W * 72 / 180`, `height = H * 72 / 180`, `dpi = 180` matching `config/profiles.yaml`).
   - Images with alpha channels (RGBA/LA) are composited onto opaque white RGB and flagged `alpha_flattened: true` with both original and composited pixel SHA-256 hashes logged.
   - Verification checks: `len(pdf) == 1`, `page.rotation == 0`, empty native text (`page.get_text() == ""`), zero vector drawings, zero annotations/widgets, zero image masks (`Mask`/`SMask == null`), full-rect placement, and exact pixel equality between embedded/rendered image and source RGB bytes.
   - Filename mapping uses deterministic ASCII IDs (`ext02_0001_<safe_stem>.pdf` / `ext01_0001_<safe_stem>.pdf`) with a frozen `pdf_to_sample_map.json` to prevent Windows path-length or character-encoding collisions while keeping GT hidden from inference.

## 2. Prediction-Only Markdown Export & Failure Accounting (`export_v8_to_markdown.py`)
- Reads ONLY `output/<run_id>/<doc_id>/{result.md, COMPLETED.json, gpu_scheduler.json, quality.json, manifest.json, pages/page-0001.json}`.
- Strips OCR PDF v8.0 document prologue (`# Báo cáo trích xuất tài liệu:...`), page header marker (`<!-- PAGE:1 -->` / `## Trang 1`), and trailing `---` separator (identical logic to `benchmark/scientific_evaluation/omnidocbench_adapter.py::_page_markdown`).
- Outputs one `.md` file per GT sample:
  - **EXT-01 (OmniDocBench):** `<image_name[:-4]>.md` (matching `OmniDocBench/src/dataset/end2end_dataset.py::_resolve_prediction_path`).
  - **EXT-02 (MDPBench):** `<Path(image_name).stem>.md` (matching `MDPBench/dataset/end2end_dataset.py` `os.path.splitext(img_name)[0] + ".md"`).
- **Missing/Failed Output Rule:** If any document failed (`outcome != "SUCCEEDED"` or missing `COMPLETED.json`), writes an empty `.md` file (`""`) so the official evaluator includes the sample in the denominator, AND records the failure in `failures.jsonl` (coverage, error type, reason).
- Writes immutable `predictions_manifest.json` (SHA-256 of every exported `.md`, source `COMPLETED.json`, `result.md`, coverage stats) **before** calling any evaluator.

## 3. Coordinate Space & Layout/Table Track Contracts
- **EXT-04 (DocLayNet v1.2 Layout):** Predictions from Phase A (`PP-DocLayout_plus-L` ONNX, `PaddleDetrLayoutAdapter`) and Phase B (`Docling Heron` RT-DETR, `RTDetrLayoutAdapter`) are decoded directly in original image pixel space `[x1, y1, x2, y2]` and converted to COCO `[x, y, width, height]` matching DocLayNet COCO GT (`coco_width x coco_height`). Both full 11-class COCO AP and 10-class supported subset AP (noting missing `List-item` class in `PP-DocLayout_plus-L` and `runtime-models.json` lossy mapping of `footnote` -> `text`) are reported.
- **EXT-03 (PubTables-1M TSR):** Runs TableFormer directly on GT-cropped table images (`track: oracle_table_crop_not_end2end`). Cell bounding boxes predicted by TableFormer are aligned back to crop pixel coordinates and scored against PASCAL VOC XML GT (`table row`, `table column`, `table spanning cell`, `table column header`, `table projected row header`) using `GriTS_Top`, `GriTS_Loc`, and `TEDS-Struct`. `GriTS_Con` is explicitly marked `NOT_EVALUATED_ORACLE_NO_GT_WORDS`.

## 4. Evaluator Execution Lock
- Both official evaluators (`OmniDocBench @ ea2d138c7d2e185feb71ef8014e97d7206820b34`, `MultimodalOCR/MDPBench @ 5770b5c93855027207b3d6511f11d108853a18c3`) run unmodified in `.venv-v8-extgt-eval` with `PYTHONUTF8=1`, `match_method: quick_match`, `match_workers: 1`, `teds_workers: 1`.
- Formula `CDM` is disabled and explicitly recorded as `NOT_EVALUATED (Windows lacks TeX Live, ImageMagick, and Ghostscript)`.
