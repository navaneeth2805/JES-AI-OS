@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe call setup.cmd
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m pip install -r requirements-browser.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe -m playwright install chromium
