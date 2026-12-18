"""Configuration sources, CLI routing and path precedence (P12).

docs/architecture/CAU_HINH_VA_DU_LIEU.md is the table these tests pin."""
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from ocr_runtime import config, paths

ROOT = Path(__file__).resolve().parents[3]
UNICODE_DIR = "thư mục có dấu cách"


@pytest.mark.parametrize("name,pipeline", [("profiles.yaml", "v8.0"), ("profiles-v62.yaml", "v8.0"),
                                           ("profiles-v63.yaml", "v8.0")])
def test_each_profile_file_declares_its_pipeline(name, pipeline):
    assert config.read_declaration(ROOT / "config" / name) == {"config_schema": config.CONFIG_SCHEMA,
                                                               "pipeline": pipeline}
    config.load_profiles(ROOT / "config" / name)


def profile_file(directory, name, pipeline=None):
    source = (ROOT / "config/profiles.yaml").read_text(encoding="utf-8")
    body = source[source.index("profiles:"):]
    head = f"config_schema: ocr-profiles-v1\npipeline: {pipeline}\n" if pipeline else ""
    path = Path(directory) / name
    path.write_text(head + body, encoding="utf-8")
    return str(path)


def test_versioned_paths_resolve_the_same_canonical_profile():
    canonical, profiles = config.load_profiles(ROOT / "config/profiles.yaml")
    assert list(profiles) == ["unified_gpu_full_ocr"]
    for name in ("profiles-v62.yaml", "profiles-v63.yaml"):
        assert config.load_profiles(ROOT / "config" / name) == (canonical, profiles)


@pytest.mark.parametrize("legacy_pipeline", ["v6.3", "v7.0"])
def test_existing_aliases_and_cli_version_resolve_to_v80(tmp_path, capsys, legacy_pipeline):
    from ocr_pipeline.cli import main
    from ocr_document.manifest_exporter import PIPELINE_VERSION

    alias = tmp_path / "previous.yaml"
    canonical = ROOT / "config/profiles.yaml"
    alias.write_text(f"pipeline: {legacy_pipeline}\nprofiles_file: {canonical.as_posix()}\n", encoding="utf-8")
    assert config.resolve_config_path(alias) == canonical
    assert config.declared_pipeline(alias) == "v8.0"
    assert PIPELINE_VERSION == "8.0.0"
    with pytest.raises(SystemExit) as error:
        main(False, argv=["--version"])
    assert error.value.code == 0 and capsys.readouterr().out.strip() == "OCR PDF v8.0 (8.0.0)"


@pytest.mark.parametrize("head,message", [("pipeline: v7\n", "pipeline must be one of"),
                                          ("config_schema: other-v9\n", "config_schema")])
def test_an_unknown_declaration_is_an_error(tmp_path, head, message):
    path = tmp_path / "profiles.yaml"
    path.write_text(head + "profiles:\n  p: {}\n", encoding="utf-8")
    with pytest.raises(config.ConfigError, match=message):
        config.load_profiles(path)
    with pytest.raises(config.ConfigError, match=message):
        config.read_declaration(path)


def test_v63_backend_refuses_a_file_declared_for_another_pipeline(tmp_path):
    from ocr_pipeline.backend import prepare_backend
    path = profile_file(tmp_path, "profiles-v63.yaml", "legacy")
    with pytest.raises(ValueError, match="declares pipeline 'legacy'"):
        prepare_backend(path, "unified_gpu_full_ocr", tmp_path / "envs", preflight=False)


def test_legacy_config_precedence(tmp_path, monkeypatch):
    explicit = tmp_path / "explicit.yaml"
    configured = tmp_path / "configured.yaml"
    for path in (explicit, configured):
        path.write_text("profiles:\n  p: {}\n", encoding="utf-8")
    monkeypatch.setenv("OCR_CONFIG_PATH", str(configured))
    assert config.resolve_config_path(explicit) == explicit.resolve()
    assert config.resolve_config_path() == configured.resolve()
    monkeypatch.delenv("OCR_CONFIG_PATH")
    assert config.resolve_config_path() == config.DEFAULT_CONFIG_PATH.resolve()


def test_cli_honors_ocr_config_path(tmp_path, monkeypatch):
    import ocr_pipeline.backend as backend
    from ocr_pipeline.cli import main_v63
    selected = profile_file(tmp_path, "selected.yaml", "v6.3")
    monkeypatch.setenv("OCR_CONFIG_PATH", selected)
    seen = []

    def stop(config_path, profile, env_root, **kwargs):
        seen.append(Path(config_path))
        raise SystemExit(0)

    monkeypatch.setattr(backend, "prepare_backend", stop)
    with pytest.raises(SystemExit):
        main_v63(argv=["--input", str(tmp_path), "--output", str(tmp_path / "out")])
    assert seen == [Path(selected)]


def test_storage_variables_and_defaults(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("OCR_DATA_DIR", "OCR_OUTPUT_DIR", "OCR_CACHE_DIR", "OCR_MODELS_DIR"):
        monkeypatch.delenv(name, raising=False)
    assert (paths.data_dir(), paths.output_dir(), paths.cache_dir()) == (Path("inputs"), Path("output"), Path(".cache"))
    assert paths.models_dir() == paths.PROJECT_ROOT / "models"
    assert paths.v63_cache_root() == paths.PROJECT_ROOT / ".cache"
    monkeypatch.setenv("OCR_DATA_DIR", f"{UNICODE_DIR}/pdf")
    monkeypatch.setenv("OCR_CACHE_DIR", f"{UNICODE_DIR}/cache")
    assert paths.data_dir() == Path(f"{UNICODE_DIR}/pdf")
    assert paths.v63_cache_root() == (tmp_path / UNICODE_DIR / "cache").resolve()


def test_children_receive_absolute_path_variables(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in paths.PATH_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OCR_MODELS_DIR", f"{UNICODE_DIR}/models")
    monkeypatch.setenv("OCR_GPU_LEASE_DIR", str(tmp_path / "leases"))
    assert paths.absolute_path_env() == {"OCR_MODELS_DIR": str((tmp_path / UNICODE_DIR / "models").resolve()),
                                         "OCR_GPU_LEASE_DIR": str((tmp_path / "leases").resolve())}


def test_scheduler_uses_the_cache_root_and_hands_workers_absolute_paths(tmp_path, monkeypatch):
    from ocr_pipeline import scheduler
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OCR_CACHE_DIR", f"{UNICODE_DIR}/cache")
    monkeypatch.setenv("OCR_MODELS_DIR", "models here")
    monkeypatch.setenv("OCR_GPU_LEASE_DIR", str(tmp_path / "leases"))
    monkeypatch.setattr(scheduler, "sys", SimpleNamespace(modules={}))
    seen = {}

    def capture(command, **kwargs):
        seen.update(kwargs["env"])
        raise RuntimeError("captured")

    monkeypatch.setattr(scheduler, "supervised_run", capture)
    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes(b"%PDF fixture")
    request = {"pdf": str(pdf), "config": {"ocr_source_policy": "gpu_ocr_only_v1"}, "device": "cpu",
               "allow_cpu_benchmark": True, "text_python": sys.executable, "docling_python": sys.executable,
               "model_hashes": {}, "lock_hashes": {}, "output": str(tmp_path / "out")}
    with pytest.raises(RuntimeError, match="captured"):
        scheduler.run_document(request)
    cache = (tmp_path / UNICODE_DIR / "cache").resolve()
    assert list((cache / "v62-jobs").glob("*/request.json"))
    assert list((cache / "v63-stages" / "text").glob("*.tmp-*"))
    assert seen["OCR_CACHE_DIR"] == str(cache)
    assert seen["OCR_MODELS_DIR"] == str((tmp_path / "models here").resolve())


def test_diagnosis_is_read_only_and_light(tmp_path):
    code = ("import json, sys\nfrom ocr_runtime import diagnose\nreport = diagnose.collect()\n"
            "heavy = [m for m in ('torch', 'numpy', 'cv2', 'pymupdf', 'fitz', 'onnxruntime') if m in sys.modules]\n"
            "print(json.dumps({'report': report, 'heavy': heavy}, ensure_ascii=False))")
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("OCR_")},
           "PYTHONPATH": os.pathsep.join([str(ROOT), str(ROOT / "src")]), "PYTHONIOENCODING": "utf-8",
           "OCR_CACHE_DIR": str(tmp_path / UNICODE_DIR)}
    before = sorted(tmp_path.rglob("*"))
    result = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True,
                            encoding="utf-8", timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    data = json.loads(result.stdout.strip().splitlines()[-1])
    assert data["heavy"] == []
    assert sorted(tmp_path.rglob("*")) == before
    report = data["report"]
    assert report["layout"]["is_checkout"] is True and report["layout"]["source_tree"] is True
    rows = {row["name"]: row for row in report["paths"]}
    cache = rows["V6.3 job and stage cache"]
    assert Path(cache["path"]) == (tmp_path / UNICODE_DIR).resolve()
    assert cache["source"] == "OCR_CACHE_DIR" and cache["exists"] is False
    declared = {Path(row["file"]).name: row["declaration"].get("pipeline") for row in report["profile_files"]}
    assert set(declared.values()) == {"v8.0"}
    cli = subprocess.run([sys.executable, "-m", "ocr_runtime.diagnose"], cwd=tmp_path, env=env, capture_output=True,
                         text=True, encoding="utf-8", timeout=120)
    assert cli.returncode == 0 and "[layout]" in cli.stdout
