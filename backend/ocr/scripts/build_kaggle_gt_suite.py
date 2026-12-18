"""Build three disjoint Kaggle notebooks and an inference-only source package."""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import textwrap
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAMES = {
    "EXT-01": "ext01_omnidocbench_v16_strat100.json",
    "EXT-03": "ext03_pubtables1m_tsr_test200.json",
    "EXT-04": "ext04_doclaynet_v12_test200.json",
}
JOB_TASKS = {
    "k1": [{"id": "EXT01_V8_PROD_100", "kind": "v8", "benchmark": "EXT-01", "samples": 100}],
    "k2": [{"id": "EXT01_PPSTRUCT_CPU_100", "kind": "ppstructure", "benchmark": "EXT-01", "samples": 100}],
    "k3": [
        {"id": "EXT04_PP_LAYOUT_200", "kind": "layout_pp", "benchmark": "EXT-04", "samples": 200},
        {"id": "EXT04_HERON_200", "kind": "layout_heron", "benchmark": "EXT-04", "samples": 200},
        {"id": "EXT03_TF_FAST_200", "kind": "table", "table_mode": "fast", "benchmark": "EXT-03", "samples": 200},
        {"id": "EXT03_TF_ACCURATE_200", "kind": "table", "table_mode": "accurate", "benchmark": "EXT-03", "samples": 200},
    ],
}
LOCAL_TASKS = ["EXT02_VINTERN_160", "EXT02_PPSTRUCT_CPU_160", "EXT01_DOCLING_DEFAULT_100",
               "RQ3_ABLATIONS_PAIRED_30", "OFFICIAL_EVAL_AND_NOFORMULA_FIX", "MERGE_EXCEL_REPORT_AND_AUDIT"]
ADAPTER_NAMES = ("prepare_image_pdfs.py", "export_v8_to_markdown.py", "run_ppstructure_baseline.py",
                 "eval_doclaynet_layout.py", "eval_pubtables_tsr.py")


def checksum(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def inference_manifest(source):
    fields = ("sample_id", "image_id", "image_path", "local_image_rel", "image_sha256", "bytes", "width", "height")
    rows = [{k: row[k] for k in fields if k in row} for row in source["samples"]]
    if source["benchmark_id"] == "EXT-03":
        for row in rows:
            row["complexity"] = "NOT_USED_IN_INFERENCE"
    return {"schema_version": "ocr-extgt-inference-manifest-v1", "benchmark_id": source["benchmark_id"],
            "dataset_repo": source["dataset_repo"], "dataset_revision": source["dataset_revision"],
            "sample_count": len(rows), "samples": rows}


def portable_adapter(name, source):
    tree = ast.parse(source)
    root_nodes = [n for n in tree.body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ROOT" for t in n.targets)]
    if len(root_nodes) != 1:
        raise ValueError(f"Expected exactly one ROOT assignment in {name}")
    node = root_nodes[0]
    lines = source.splitlines(keepends=True)
    lines[node.lineno - 1:node.end_lineno] = ["ROOT = Path(__file__).resolve().parents[3]\n"]
    portable = "".join(lines)
    # Upstream import statements remain unchanged; only package root resolution changes.
    compile(portable, name, "exec")
    return portable.encode("utf-8")


DIRECTORY_HELPER = r'''
_prepare_zip_source = prepare_source_archive
def prepare_source_archive(source, runtime, expected_sha256=None):
    source = Path(source).resolve()
    if source.is_file():
        return _prepare_zip_source(source, runtime, expected_sha256)
    marker = source / "kaggle-source-manifest.json"
    if sha256_file(marker) != EXPECTED_SOURCE_MANIFEST_SHA256:
        raise ValueError("Unzipped source manifest checksum mismatch")
    manifest = json.loads(marker.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != "kaggle-source-v1":
        raise ValueError("Unsupported source manifest")
    files = manifest["files"]
    for name, expected in files.items():
        parts = name.split("/")
        if not name or "\\" in name or ":" in name or any(p in ("", ".", "..") for p in parts):
            raise ValueError("Unsafe unzipped source path")
        p = source / name
        if p.is_symlink() or not p.is_file() or sha256_file(p) != expected:
            raise ValueError("Unzipped source file checksum mismatch")
    target = Path(runtime) / ("source-archive-" + EXPECTED_SOURCE_ARCHIVE_SHA256[:16])
    if target.exists():
        if any(not (target/n).is_file() or sha256_file(target/n) != h for n,h in files.items()):
            raise ValueError("Existing source snapshot changed")
    else:
        target.mkdir(parents=True)
        for name in files:
            p = target / name
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, p)
    # The original ZIP bytes are unavailable after Kaggle unpacks them.
    return target, manifest, None
'''


def markdown(cell_id, text):
    return {"cell_type": "markdown", "id": cell_id, "metadata": {}, "source": text.splitlines(keepends=True)}


def code(cell_id, text):
    compile(text, cell_id, "exec")
    return {"cell_type": "code", "id": cell_id, "metadata": {}, "source": text.splitlines(keepends=True),
            "execution_count": None, "outputs": []}


def notebook(job, base, archive_hash, manifest_hash):
    source = {c["id"]: "".join(c["source"]) for c in base["cells"]}
    number = job[-1]
    title = {"k1": "OCR PDF v8 — OmniDocBench 100 trang", "k2": "PP-Structure CPU — OmniDocBench 100 trang",
             "k3": "DocLayNet 200 trang + PubTables 200 bảng"}[job]
    params = source["parameters"] + textwrap.dedent(f'''

        JOB_ID = {job!r}
        EXPECTED_SOURCE_ARCHIVE_SHA256 = {archive_hash!r}
        EXPECTED_SOURCE_MANIFEST_SHA256 = {manifest_hash!r}
        GPU_REQUIRED = JOB_ID in {{"k1", "k3"}}
        REPO_REF = "e8c3c81772f02d2989292d50acee6e86be7e3700"
        REFRESH_SOURCE = False
        RETRY_SUFFIX = "_r2" if JOB_ID == "k2" else ""
        RESULTS_DIR = Path("/kaggle/working/extgt_" + JOB_ID + RETRY_SUFFIX)
        LOG_DIR = RESULTS_DIR / "logs"
        BATCH_DIR = RESULTS_DIR / "documents"
        ARCHIVE_PATH = Path("/kaggle/working/KAGGLE_{number}_RESULTS" + RETRY_SUFFIX + ".zip")
        RUNTIME_ROOT = Path("/tmp/ocr_extgt_" + JOB_ID + RETRY_SUFFIX)
        candidates = sorted(Path("/kaggle/input").rglob("ocr_extgt_source.zip"))
        if len(candidates) == 1:
            SOURCE_ARCHIVE = candidates[0]
        elif not candidates:
            roots = sorted({{p.parent for p in Path("/kaggle/input").rglob("kaggle-source-manifest.json")}})
            if len(roots) != 1:
                raise RuntimeError("Gắn đúng một gói ocr_extgt_source qua Add Input rồi Run All.")
            SOURCE_ARCHIVE = roots[0]
        else:
            raise RuntimeError("Có nhiều gói source; chỉ gắn đúng gói đi kèm notebook này.")
        SOURCE_ARCHIVE_SHA256 = EXPECTED_SOURCE_ARCHIVE_SHA256
        INPUT_MAPPING = [None] * (100 if JOB_ID != "k3" else 400)
        INPUTS_READY = True
        print("Job:", JOB_ID, "| Input:", SOURCE_ARCHIVE)
    ''')
    setup = source["setup"]
    setup = setup.replace('"pymupdf>=1.24,<=1.28.2",', '"Pillow==10.4.0", "pymupdf>=1.24,<=1.28.2",')
    setup = setup.replace('"backend": "gpu_two_phase"', '"backend": ("gpu_two_phase" if JOB_ID == "k1" else "ppstructure_cpu" if JOB_ID == "k2" else "module_gpu")')
    setup = setup.replace('uv = shutil.which("uv")', textwrap.dedent('''
        GT_RUNNER = REPO_DIR / "scripts/kaggle_gt_runner.py"
        assignment_plan = json.loads((REPO_DIR / "kaggle_gt/assignments.json").read_text(encoding="utf-8"))
        write_frozen_json(RESULTS_DIR / "assignment.json", {
            "plan_id": assignment_plan["plan_id"], "job": JOB_ID,
            "assignment": assignment_plan["jobs"][JOB_ID],
            "assignments_sha256": sha256_file(REPO_DIR / "kaggle_gt/assignments.json")})
        uv = shutil.which("uv")
    '''))
    start = setup.index('if shutil.which("nvidia-smi")')
    end = setup.index("SOURCE_ARCHIVE_ACTUAL_SHA256")
    setup = setup[:start] + "if GPU_REQUIRED:\n" + textwrap.indent(setup[start:end], "    ") + setup[end:]
    start = setup.index("setup_gpu_command =")
    end = setup.index("KEYWORDS_PATH =")
    setup = setup[:start] + "if GPU_REQUIRED:\n" + textwrap.indent(setup[start:end], "    ") + setup[end:]
    setup += '\nRUNTIME_ENV["PYTHONPATH"] = str(REPO_DIR) + os.pathsep + str(REPO_DIR / "src")\n'
    setup += textwrap.dedent('''
        PP_PYTHON = REPO_DIR / ".venv-ppstructure/bin/python"
        if JOB_ID == "k2":
            if not PP_PYTHON.is_file():
                run_logged([uv, "venv", "--python", "3.11", PP_PYTHON.parent.parent], LOG_DIR / "pp-venv.log", env=RUNTIME_ENV)
            run_logged([uv, "pip", "install", "--python", PP_PYTHON,
                "--constraint", REPO_DIR / "kaggle_gt/ppstructure-core-constraints.txt",
                "--requirement", REPO_DIR / "kaggle_gt/ppstructure-linux-py311.txt",
                "paddleocr[doc-parser]==3.7.0", "paddlex[ocr]==3.7.2", "paddlepaddle==3.2.2", "psutil==7.2.2"],
                LOG_DIR / "pp-install.log", env=RUNTIME_ENV, echo=False)
            run_logged([uv, "pip", "check", "--python", PP_PYTHON], LOG_DIR / "pp-dependency-check.log", env=RUNTIME_ENV)
            run_logged([uv, "pip", "freeze", "--python", PP_PYTHON], LOG_DIR / "pp-runtime-freeze.txt", env=RUNTIME_ENV)
        if JOB_ID == "k1":
            run_logged([uv, "pip", "install", "--python", SUPERVISOR_PYTHON,
                "beautifulsoup4==4.15.0", "apted==1.0.3", "lxml==6.2.1", "numpy==1.24.4", "scipy==1.10.1"],
                LOG_DIR / "markdown-export-deps.log", env=RUNTIME_ENV, echo=False)
        run_logged([uv, "pip", "freeze", "--python", SUPERVISOR_PYTHON], LOG_DIR / "supervisor-freeze.txt", env=RUNTIME_ENV)
        write_frozen_json(RESULTS_DIR / "package_identity.json", {
            "job": JOB_ID, "archive_sha256_expected": EXPECTED_SOURCE_ARCHIVE_SHA256,
            "archive_sha256_verified": SOURCE_ARCHIVE_ACTUAL_SHA256,
            "source_manifest_sha256": EXPECTED_SOURCE_MANIFEST_SHA256,
            "git_head": SOURCE_COMMIT, "gt_annotations_in_input": False,
            "quality_acceptance": "NOT_EVALUATED"})
    ''')
    models = source["models"] if job != "k2" else 'print("CPU baseline: model được tải bởi Paddle, không cài model GPU.")\n'
    preflight = source["runtime-check"] if job != "k2" else 'run_logged([PP_PYTHON, "-c", "import paddle; from paddlex.utils.deps import require_extra; require_extra(\'ocr\', obj_name=\'PP-StructureV3\'); from paddleocr import PPStructureV3; print(paddle.__version__); assert not paddle.is_compiled_with_cuda(); print(\'PP-Structure OCR dependency group verified\')"], LOG_DIR / "pp-runtime.log", env=RUNTIME_ENV)\n'
    prepare = textwrap.dedent('''
        GT_RUNNER = REPO_DIR / "scripts/kaggle_gt_runner.py"
        run_logged([SUPERVISOR_PYTHON, GT_RUNNER, "prepare", "--job", JOB_ID, "--output", RESULTS_DIR],
            LOG_DIR / "verified-inputs.log", cwd=REPO_DIR, env=RUNTIME_ENV)
        STAGED_INPUT = REPO_DIR / "scratch/external_gt_data/inputs/k1_ext01_pdfs"
    ''')
    if job == "k1":
        batch = source["batch"]
        # The GT exporter runs after the canonical batch, never during inference.
        batch += '\nrun_logged([SUPERVISOR_PYTHON, GT_RUNNER, "export-v8", "--output", RESULTS_DIR], LOG_DIR / "gt-export.log", cwd=REPO_DIR, env=RUNTIME_ENV)\n'
    else:
        batch = textwrap.dedent('''
            run_logged([SUPERVISOR_PYTHON, GT_RUNNER, "run", "--job", JOB_ID, "--output", RESULTS_DIR,
                "--gpu-env", GPU_ENV_ROOT, "--pp-python", PP_PYTHON],
                LOG_DIR / "inference.log", cwd=REPO_DIR, env=RUNTIME_ENV)
        ''')
    download = textwrap.dedent('''
        run_logged([sys.executable, GT_RUNNER, "seal", "--output", RESULTS_DIR, "--archive", ARCHIVE_PATH],
            LOG_DIR / "seal-console.log", cwd=REPO_DIR, env=RUNTIME_ENV)
        from IPython.display import FileLink, display
        print("Tải ZIP này về máy Anti:", ARCHIVE_PATH.name)
        display(FileLink(str(ARCHIVE_PATH.relative_to(Path("/kaggle/working")))))
    ''')
    cells = [markdown("intro", f"# Tài khoản Kaggle {number}: {title}\n\n"
        "Gắn gói `ocr_extgt_source.zip` đi kèm qua **Add Input**, bật **Internet**, rồi **Run All**. "
        + ("Chọn accelerator **GPU**.\n\n" if job != "k2" else "Job này dùng **CPU** theo protocol baseline, có thể để accelerator None.\n\n")
        + "File này chỉ chạy các task đã phân cho tài khoản này. GT gốc và chấm điểm cuối giữ ở máy Anti. "
        "Giữ notebook và dataset ở chế độ Private. Khi xong, tải ZIP kết quả ở cell cuối; status PARTIAL nghĩa là còn task thiếu/lỗi.\n\n"
        "Bản này chưa được chạy trên Kaggle tại thời điểm đóng gói; kiểm thử local chỉ xác minh cấu trúc, mapping và tính toàn vẹn. "
        "Kết quả accuracy giữ NOT_EVALUATED đến khi máy Anti kiểm và chấm prediction.\n"),
        markdown("params-title", "## 1. Nhận job và gói mã\n"), code("parameters", params),
        markdown("helpers-title", "## 2. Log và kiểm gói nguồn\n"), code("helpers", source["helpers"] + DIRECTORY_HELPER),
        markdown("setup-title", "## 3. Cài môi trường cô lập\n"), code("setup", setup),
        markdown("models-title", "## 4. Tải model đúng registry\n"), code("models", models),
        markdown("runtime-check-title", "## 5. Kiểm runtime\n"), code("runtime-check", preflight),
        markdown("prepare-title", "## 6. Xác minh toàn bộ ảnh, giữ nguyên danh sách mẫu\n"), code("prepare", prepare),
        markdown("run-title", "## 7. Chạy phần việc được giao\n"), code("run", batch),
        markdown("download-title", "## 8. Tải kết quả\n\nCó thể chạy riêng cell này sau lỗi để lấy ZIP PARTIAL và log.\n"), code("download", download)]
    metadata = copy.deepcopy(base["metadata"])
    metadata["kaggle"]["accelerator"] = "gpu" if job != "k2" else "none"
    metadata["ocr_extgt"] = {"job": job, "tasks": [t["id"] for t in JOB_TASKS[job]], "source_zip_sha256": archive_hash}
    return {"nbformat": 4, "nbformat_minor": 5, "metadata": metadata, "cells": cells}


def build(output):
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError("Use a new output directory")
    output.mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("source_builder", ROOT / "scripts/build_kaggle_source.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base_zip = output / "base_source.zip"
    module.build(base_zip)
    with zipfile.ZipFile(base_zip) as archive:
        files = {name: archive.read(name) for name in archive.namelist() if name != "kaggle-source-manifest.json"}
        source_meta = json.loads(archive.read("kaggle-source-manifest.json"))
    snapshot_proofs = []
    watched = {}
    source_names = {}
    for bid, name in MANIFEST_NAMES.items():
        path = ROOT / "research/external_gt/manifests" / name
        raw = path.read_bytes()
        watched[path] = checksum(raw)
        full = json.loads(raw)
        clean = inference_manifest(full)
        clean["source_manifest_sha256"] = checksum(raw)
        files["research/external_gt/manifests/" + name] = dump(clean)
        source_names[bid] = name
        if bid in ("EXT-03", "EXT-04"):
            for row in full["samples"]:
                image = ROOT / row["local_image_rel"]
                content = image.read_bytes()
                if checksum(content) != row["image_sha256"]:
                    raise ValueError(f"Input image changed: {image}")
                files[row["local_image_rel"]] = content
    for name in ADAPTER_NAMES:
        raw = (ROOT / "research/external_gt/adapters" / name).read_bytes()
        watched[ROOT / "research/external_gt/adapters" / name] = checksum(raw)
        converted = portable_adapter(name, raw.decode("utf-8"))
        files["research/external_gt/adapters_kaggle/" + name] = converted
        snapshot_proofs.append({"adapter": name, "original_sha256": checksum(raw), "portable_sha256": checksum(converted),
                                "change": "ROOT resolved relative to package; inference unchanged"})
    for path in (ROOT / "benchmark").rglob("*.py"):
        if "__pycache__" not in path.parts:
            files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    for path in (ROOT / "research/external_gt/evaluator_locks").glob("*README.md"):
        if "DocLayNet" in path.name or "PubTables" in path.name:
            files["kaggle_gt/licenses/" + path.name] = path.read_bytes()
    plan = {"schema_version": "ocr-extgt-kaggle-assignment-v1", "plan_id": "EXTGT-3K-20261202-001",
        "git_head": source_meta["git_head"], "status": "PREPARED_NOT_UPLOADED", "jobs": {}, "local_anti": LOCAL_TASKS,
        "adapter_snapshots": snapshot_proofs, "evaluation": "Local only, after predictions are sealed",
        "note": "PubTables complexity is joined from local GT during evaluation, not passed to inference."}
    for job, tasks in JOB_TASKS.items():
        plan["jobs"][job] = {"tasks": tasks, "manifests": [source_names[x] for x in sorted({t["benchmark"] for t in tasks})]}
    ids = [t["id"] for tasks in JOB_TASKS.values() for t in tasks] + LOCAL_TASKS
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate task ownership")
    files["kaggle_gt/assignments.json"] = dump(plan)
    pp_freeze = (ROOT / "research/external_gt/evaluator_locks/venv_ppstructure_freeze.txt").read_text(encoding="utf-8")
    pp_core = {"numpy", "opencv-contrib-python", "paddleocr", "paddlepaddle", "paddlex", "pillow", "pydantic", "pyyaml", "safetensors", "tokenizers"}
    constraints = [line for line in pp_freeze.splitlines() if line.split("==")[0].lower() in pp_core]
    if len(constraints) != len(pp_core):
        raise ValueError("Reference PP-Structure core versions are incomplete")
    files["kaggle_gt/ppstructure-core-constraints.txt"] = ("\n".join(constraints) + "\n").encode("utf-8")
    files["kaggle_gt/ppstructure-linux-py311.txt"] = (ROOT / "kaggle/requirements/ppstructure-linux-py311.txt").read_bytes()
    source_meta["files"] = {name: checksum(raw) for name, raw in sorted(files.items())}
    source_meta["excludes"] = ["model weights", "GT text/annotations/XML/COCO JSON", "user PDFs", "outputs", "credentials", "virtual environments"]
    source_meta["included_inputs"] = "400 licensed P1 images only; OmniDocBench images downloaded at pinned official revision"
    manifest_raw = dump(source_meta)
    source_zip = output / "ocr_extgt_source.zip"
    with zipfile.ZipFile(source_zip, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
        for name, raw in sorted(files.items()):
            archive.writestr(name, raw)
        archive.writestr("kaggle-source-manifest.json", manifest_raw)
    archive_hash = checksum(source_zip.read_bytes())
    base = json.loads((ROOT / "kaggle/ocr_pdf_kaggle.ipynb").read_text(encoding="utf-8"))
    generated = []
    for job in JOB_TASKS:
        name = {"k1": "01_KAGGLE_V8_OMNIDOC100.ipynb", "k2": "02_KAGGLE_PPSTRUCT_OMNIDOC100.ipynb",
                "k3": "03_KAGGLE_DOCLAYNET_PUBTABLES.ipynb"}[job]
        (output / name).write_bytes(dump(notebook(job, base, archive_hash, checksum(manifest_raw))))
        generated.append(name)
    (output / "assignments.json").write_bytes(dump(plan))
    (output / "checksums.json").write_bytes(dump({"source_zip_sha256": archive_hash,
        "source_manifest_sha256": checksum(manifest_raw), "notebooks": {n: checksum((output/n).read_bytes()) for n in generated}}))
    if any(checksum(path.read_bytes()) != expected for path, expected in watched.items()):
        raise RuntimeError("An Anti-owned adapter or cohort changed during packaging; rebuild into a new directory")
    return {"output": str(output), "source_zip": str(source_zip), "source_sha256": archive_hash,
            "source_mib": round(source_zip.stat().st_size / 2**20, 2), "notebooks": generated,
            "tasks": len(ids), "remote_tasks": len(ids) - len(LOCAL_TASKS)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(build(parser.parse_args().output)))
