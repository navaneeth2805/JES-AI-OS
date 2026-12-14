@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 echo Run setup.cmd first.
 exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements-voice.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python.exe download_voice.py
if errorlevel 1 exit /b 1
echo Local voice setup complete.
