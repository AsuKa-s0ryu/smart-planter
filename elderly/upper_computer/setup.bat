@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
if exist "D:\Codex\venvs\smart-planter-office\Scripts\python.exe" (
  "D:\Codex\venvs\smart-planter-office\Scripts\python.exe" -c "import PySide6, serial, pyqtgraph, numpy"
  if not errorlevel 1 (
    echo 已有环境可用，无需重复安装。请双击 run.bat 或 run_demo.bat。
    pause
    exit /b 0
  )
)
if not exist "D:\Python312\python.exe" (
  echo 请先准备 Python 3.11 或 3.12，或直接运行独立 CareBloom.exe。
  echo 本脚本不会自动下载Python。可设置 CAREBLOOM_PYTHON 指向已有环境。
  pause
  exit /b 1
)
if not exist "D:\Codex\venvs\carebloom\Scripts\python.exe" "D:\Python312\python.exe" -m venv "D:\Codex\venvs\carebloom"
"D:\Codex\venvs\carebloom\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
  echo 依赖安装失败，请检查网络及上方提示。
  pause
  exit /b 1
)
echo 安装完成，请双击 run.bat 或 run_demo.bat。
pause
