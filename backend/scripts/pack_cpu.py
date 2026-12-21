"""Package only the synthetic CPU application and prebuilt web assets."""

import argparse
import subprocess
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
PYTHON = r'"backend\.venv\Scripts\python.exe" -B -X utf8'
PRELUDE = '@echo off\nsetlocal\ncd /d "%~dp0"\n'
COMMANDS = {
    "setup": r"""cd backend
uv sync --locked --all-packages --python 3.11 || exit /b 1
.\.venv\Scripts\python.exe -B -X utf8 scripts\cpu_demo.py --help >nul || exit /b 1
echo Hoan tat. Mo start.cmd""",
    "start": r"""if "%~1"=="" goto default
{py} backend\scripts\cpu_demo.py cpu "%~1"
exit /b %errorlevel%
:default
{py} backend\scripts\cpu_demo.py cpu""",
    "readonly": r"""if "%~1"=="" exit /b 2
{py} backend\scripts\cpu_demo.py readonly "%~1" """,
}
for operation, source in (("backup", "data-root"), ("restore", "snapshot")):
    COMMANDS[operation] = (
        f'if "%~2"=="" exit /b 2\n{{py}} -m report_app.cli --client-contract dti-2 {operation} --phase2 --{source} "%~1" --destination "%~2"'
    )


def package(destination, with_reader=False):
    commands = COMMANDS.copy()
    paths = [
        "backend/pyproject.toml",
        "backend/uv.lock",
        "backend/api/pyproject.toml",
        "backend/dti/pyproject.toml",
        "backend/api/migrations/001_init.sql",
        "backend/scripts/cpu_demo.py",
        "backend/scripts/ui_test_server.py",
        "frontend/dist-cpu/index.html",
        "frontend/dist-cpu/dti.svg",
    ]
    if with_reader:
        paths.extend(
            [
                "backend/scripts/check_runtime.py",
                "backend/scripts/lab.py",
                "backend/bridge/ocr_cpu_worker.py",
                "backend/ocr/requirements/v63/windows-cpu-app.lock",
                "backend/ocr/config/profiles.yaml",
                "backend/ocr/config/keywords.txt",
                "backend/ocr/pyproject.toml",
                "backend/ocr/scripts/docling_structure_worker.py",
            ]
        )
        # Ship tracked source only. Never include inputs, caches, model files or private local scripts.
        sources = (
            subprocess.check_output(["git", "ls-files", "-z", "--", "backend/ocr/src"], cwd=ROOT)
            .decode()
            .split("\0")
        )
        if "backend/ocr/src/ocr_runtime/paths.py" not in sources:
            raise ValueError("Missing V8 reader")
        paths.extend(x for x in sources if x.endswith(".py"))
        commands["setup-reader"] = r"""call setup.cmd || exit /b 1
cd backend\ocr
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.11 --relocatable .venv || exit /b 1
)
uv pip install --python .venv\Scripts\python.exe --require-hashes -r requirements\v63\windows-cpu-app.lock || exit /b 1
echo Mo start-lab.cmd de doc lo V8 da cong bo."""
        commands["start-lab"] = r"""if "%~1"=="" goto default
{py} backend\scripts\lab.py lab "%~1"
exit /b %errorlevel%
:default
{py} backend\scripts\lab.py lab"""
    for folder, suffixes in (
        ("backend/api/src", {".py", ".html", ".json"}),
        ("backend/dti/src", {".py"}),
        ("backend/dti/config", {".yaml", ".json"}),
        ("frontend/dist-cpu/assets", {".js", ".css", ".woff2", ".svg", ".woff"}),
    ):
        paths.extend(
            p.relative_to(ROOT).as_posix()
            for p in (ROOT / folder).rglob("*")
            if p.is_file() and p.suffix in suffixes
        )
    if not any(p.endswith(".js") for p in paths):
        raise ValueError("Run npm run build:cpu first")
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as archive:
        for path in sorted(paths):
            if (ROOT / path).resolve() != ROOT / path:
                raise ValueError(path)
            archive.write(ROOT / path, path)
        archive.write(ROOT / "docs/architecture/CPU_HANDOVER.md", "README.md")
        archive.write(
            ROOT / "frontend/node_modules/@fontsource/be-vietnam-pro/LICENSE",
            "licenses/Be-Vietnam-Pro.txt",
        )
        if with_reader:
            archive.write(ROOT / "docs/architecture/V8_LAB.md", "V8-LAB.md")
        for name, command in commands.items():
            body = PRELUDE + command.format(py=PYTHON) + "\nexit /b %errorlevel%\n"
            archive.writestr(name + ".cmd", body.replace("\n", "\r\n").encode("ascii"))
    with ZipFile(destination) as archive:
        if archive.testzip() is not None:
            raise ValueError("Invalid ZIP")
    print(sha256(destination.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    parser.add_argument("--with-reader", action="store_true")
    args = parser.parse_args()
    package(args.destination, args.with_reader)
