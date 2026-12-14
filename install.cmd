@echo off
setlocal
cd /d "%~dp0"
call setup.cmd
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe doctor.py
if errorlevel 1 exit /b 1
echo Install and start Ollama separately, then run: ollama pull qwen3:4b-instruct
echo Run start.cmd for personal mode or start-platform.cmd for accounts.
exit /b 0
