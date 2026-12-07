@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\tmp" mkdir "runtime\tmp"
set "TEMP=%~dp0runtime\tmp"
set "TMP=%~dp0runtime\tmp"
set "PIP_CACHE_DIR=%~dp0runtime\pip-cache"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 py -3.11 -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo Install Python 3.11 or 3.12 with the Windows py launcher first.
    pause
    exit /b 1
)
set "REQ=requirements.txt"
if /i "%~1"=="--dev" set "REQ=requirements-dev.txt"
".venv\Scripts\python.exe" -m pip install -r "%REQ%"
if errorlevel 1 (
    echo Dependency installation failed. Check the network and retry.
    pause
    exit /b 1
)
echo Ready. Double-click run.bat or run_demo.bat.
pause
