@echo off
setlocal
cd /d "%~dp0backend"
set UV_LINK_MODE=copy
set PYTHONDONTWRITEBYTECODE=1
if /i "%~1"=="cpu" goto cpu
if /i "%~1"=="lab" goto lab
if /i "%~1"=="lab-gpu" goto lab
if not "%~1"=="" exit /b 2
if not exist "ocr\models\v62\runtime-models.json" goto missing
if not exist ".env" copy /-Y ".env.example" ".env" >nul
:lab
uv sync --locked --all-packages --python 3.11 || goto failed
cd /d "%~dp0backend\ocr"
if not exist ".venv\Scripts\python.exe" (
  uv venv --python 3.11 --relocatable .venv || goto failed
)
uv pip install --python .venv\Scripts\python.exe --require-hashes -r requirements\v63\windows-cpu-app.lock || goto failed
uv pip install --python .venv\Scripts\python.exe --no-deps -e . || goto failed
if /i "%~1"=="lab" goto labweb
.\.venv\Scripts\python.exe -B -X utf8 scripts\setup_v62.py --python 3.11 --env-root .venv-v62 || goto failed
if /i "%~1"=="lab-gpu" goto labweb
cd /d "%~dp0frontend"
call npm.cmd ci || goto failed
call npm.cmd run build || goto failed
cd /d "%~dp0backend"
.\.venv\Scripts\python.exe -B -X utf8 scripts\check_runtime.py || goto failed
echo Cai dat hoan tat. Mo start.cmd de chay.
exit /b 0
:missing
echo Thieu danh muc model V8. Kiem tra backend\ocr\models.
exit /b 1
:failed
echo Cai dat chua hoan tat. Xem loi ben tren va README.md.
exit /b 1

:cpu
uv sync --locked --all-packages --python 3.11 || goto failed
:labweb
cd /d "%~dp0frontend"
call npm.cmd ci || goto failed
call npm.cmd run build:cpu || goto failed
cd /d "%~dp0backend"
.\.venv\Scripts\python.exe -B -X utf8 scripts\cpu_demo.py --help >nul || goto failed
echo Da cai dat. Chay start.cmd %~1 de mo kho thu.
exit /b 0
