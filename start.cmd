@echo off
setlocal
set JES_HYBRID=0
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  call setup.cmd
  if errorlevel 1 exit /b 1
)
echo Open http://127.0.0.1:8765 in your browser once the server starts.
.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
if errorlevel 1 pause
