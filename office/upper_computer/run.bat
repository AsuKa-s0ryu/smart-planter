@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\tmp" mkdir "runtime\tmp"
set "TEMP=%~dp0runtime\tmp"
set "TMP=%~dp0runtime\tmp"
if not defined OFFICE_DATA_DIR set "OFFICE_DATA_DIR=%~dp0data"
if exist "%~dp0dist\OfficePlanterMonitor.exe" (
    start "" "%~dp0dist\OfficePlanterMonitor.exe" %*
    exit /b 0
)
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0run.py" %*
    exit /b
)
if defined OFFICE_PYTHON (
    "%OFFICE_PYTHON%" "%~dp0run.py" %*
    exit /b
)
echo No packaged application or local Python environment was found.
echo Run setup.bat first, or build the EXE with build_exe.bat.
pause
exit /b 1
