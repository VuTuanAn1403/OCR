@echo off
setlocal
cd /d "%~dp0"
if not exist "backend\.venv\Scripts\python.exe" goto setup
if /i "%~1"=="cpu" goto demo
if /i "%~1"=="readonly" goto demo
if /i "%~1"=="lab" goto lab
if /i "%~1"=="lab-gpu" goto lab
if not "%~1"=="" exit /b 2
if not exist "backend\ocr\.venv\Scripts\python.exe" goto setup
if not exist "frontend\dist\index.html" goto setup
"backend\.venv\Scripts\python.exe" -B -X utf8 "backend\scripts\launch.py"
if errorlevel 1 pause
exit /b %errorlevel%
:setup
echo Can chay setup.cmd de cai dat Backend, OCR V8 va giao dien. Xem README.md.
pause
exit /b 1

:demo
if "%~2"=="" goto defaultdemo
"backend\.venv\Scripts\python.exe" -B -X utf8 "backend\scripts\cpu_demo.py" "%~1" "%~2"
exit /b %errorlevel%
:defaultdemo
"backend\.venv\Scripts\python.exe" -B -X utf8 "backend\scripts\cpu_demo.py" "%~1"
exit /b %errorlevel%

:lab
if "%~2"=="" goto defaultlab
"backend\.venv\Scripts\python.exe" -B -X utf8 "backend\scripts\lab.py" "%~1" "%~2"
exit /b %errorlevel%
:defaultlab
"backend\.venv\Scripts\python.exe" -B -X utf8 "backend\scripts\lab.py" "%~1"
exit /b %errorlevel%
