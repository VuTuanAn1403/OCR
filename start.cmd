@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" goto setup
if not exist "backend\ocr\.venv\Scripts\python.exe" goto setup
if not exist "frontend\dist\index.html" goto setup
"backend\.venv\Scripts\python.exe" -B -X utf8 "backend\scripts\launch.py"
if errorlevel 1 pause
exit /b %errorlevel%
:setup
echo Can chay setup.cmd de cai dat Backend, OCR V8 va giao dien. Xem README.md.
pause
exit /b 1
