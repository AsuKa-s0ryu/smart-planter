"""Reproducible Windows one-file build; no local databases or secrets included."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--work", type=Path, default=ROOT / "build" / "pyinstaller")
    args = parser.parse_args()
    output, work = args.output.resolve(), args.work.resolve()
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication
    from ui.components import icon_pixmap
    app = QApplication.instance() or QApplication([])
    icon = work / "CareBloom.ico"
    if not icon_pixmap("leaf", size=256).save(str(icon), "ICO"):
        raise RuntimeError("无法生成程序ICO图标")
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
               "--name", "CareBloom", "--icon", str(icon), "--distpath", str(output),
               "--workpath", str(work / "work"), "--specpath", str(work),
               "--add-data", str(ROOT / "tools/controller_traces.json") + os.pathsep + "tools",
               "--hidden-import", "PySide6.QtSvg", str(ROOT / "run.py")]
    subprocess.run(command, cwd=ROOT, check=True)
    exe = output / "CareBloom.exe"
    report = {"exe": str(exe), "bytes": exe.stat().st_size, "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
              "python": sys.version, "command": command, "product": 2, "hardware_verified": False}
    (output / "BUILD_EXE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("exe", "bytes", "sha256")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
