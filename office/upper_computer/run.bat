@echo off
setlocal
cd /d "%~dp0"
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
if exist "D:\Codex\venvs\smart-planter-office\Scripts\python.exe" (
    "D:\Codex\venvs\smart-planter-office\Scripts\python.exe" "%~dp0run.py" %*
    exit /b
)
echo No packaged application or local Python environment was found.
echo Run setup.bat first, or build the EXE with build_exe.bat.
pause
exit /b 1
