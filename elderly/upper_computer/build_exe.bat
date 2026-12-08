@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if not defined CAREBLOOM_PYTHON if exist "D:\Codex\venvs\smart-planter-office\Scripts\python.exe" set "CAREBLOOM_PYTHON=D:\Codex\venvs\smart-planter-office\Scripts\python.exe"
if not defined CAREBLOOM_PYTHON if exist "D:\Codex\venvs\carebloom\Scripts\python.exe" set "CAREBLOOM_PYTHON=D:\Codex\venvs\carebloom\Scripts\python.exe"
if not defined CAREBLOOM_PYTHON (
  echo 请先运行 setup.bat 或设置 CAREBLOOM_PYTHON。
  pause
  exit /b 1
)
"%CAREBLOOM_PYTHON%" -m pip show pyinstaller >nul 2>nul
if errorlevel 1 "%CAREBLOOM_PYTHON%" -m pip install pyinstaller==6.22.3
if errorlevel 1 exit /b 1
"%CAREBLOOM_PYTHON%" "%~dp0tools\build_exe.py" %*
if errorlevel 1 (
  echo 打包失败，请查看上方错误。
  pause
  exit /b 1
)
echo 打包成功。默认输出为本目录 dist\CareBloom.exe。
pause
