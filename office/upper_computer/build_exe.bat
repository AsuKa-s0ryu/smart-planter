@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" tools\build_exe.py
    if errorlevel 1 goto failed
    goto done
)
if defined OFFICE_PYTHON (
    "%OFFICE_PYTHON%" tools\build_exe.py
    if errorlevel 1 goto failed
    goto done
)
echo Run setup.bat --dev first, or set OFFICE_PYTHON to your build environment.
goto failed
:done
echo Build completed. See dist\OfficePlanterMonitor.exe.
pause
exit /b 0
:failed
echo Build failed or the build environment is missing.
pause
exit /b 1
