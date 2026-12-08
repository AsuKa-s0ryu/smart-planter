@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist "%~dp0dist\CareBloom.exe" (
  start "" "%~dp0dist\CareBloom.exe" %*
  exit /b 0
)
if not defined CAREBLOOM_PYTHON if exist "%~dp0.venv\Scripts\python.exe" set "CAREBLOOM_PYTHON=%~dp0.venv\Scripts\python.exe"
if not defined CAREBLOOM_PYTHON if exist "D:\Codex\venvs\smart-planter-office\Scripts\python.exe" set "CAREBLOOM_PYTHON=D:\Codex\venvs\smart-planter-office\Scripts\python.exe"
if not defined CAREBLOOM_PYTHON if exist "D:\Codex\venvs\carebloom\Scripts\python.exe" set "CAREBLOOM_PYTHON=D:\Codex\venvs\carebloom\Scripts\python.exe"
if not defined CAREBLOOM_PYTHON (
  echo 未找到运行环境，请先双击 setup.bat，或直接使用已打包的 CareBloom.exe。
  pause
  exit /b 1
)
"%CAREBLOOM_PYTHON%" "%~dp0run.py" %*
if errorlevel 1 (
  echo 安心养护未能正常启动，请查看上方错误，或使用 setup.bat 检查依赖。
  pause
  exit /b 1
)
