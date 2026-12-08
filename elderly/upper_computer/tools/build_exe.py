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
    tmp_dir = work / "tmp"
    cfg_dir = work / "pyinstaller_cfg"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtWidgets import QApplication
    from ui.components import icon_pixmap
    app = QApplication.instance() or QApplication([])
    icon = work / "CareBloom.ico"
    if not icon_pixmap("leaf", size=256).save(str(icon), "ICO"):
        raise RuntimeError("无法生成程序ICO图标")
    env = dict(os.environ, TEMP=str(tmp_dir), TMP=str(tmp_dir), PYINSTALLER_CONFIG_DIR=str(cfg_dir))
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
               "--name", "CareBloom", "--icon", str(icon), "--distpath", str(output),
               "--workpath", str(work / "work"), "--specpath", str(work),
               "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
               "--exclude-module", "matplotlib", "--exclude-module", "tkinter",
               "--add-data", str(ROOT / "tools/controller_traces.json") + os.pathsep + "tools",
               "--hidden-import", "PySide6.QtSvg", str(ROOT / "run.py")]
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    exe = output / "CareBloom.exe"
    report = {"exe": str(exe), "bytes": exe.stat().st_size, "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
              "python": sys.version, "command": command, "product": 2, "version": "2.1.0",
              "database_bundled": False, "demo_data_bundled": False, "hardware_verified": False}
    report['source_sha256'] = {
        str(p.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ('app', 'ui', 'charts', 'communication', 'protocol', 'services', 'database', 'tools')
        for p in sorted((ROOT / folder).glob('*.py'))
    }
    (output / "BUILD_EXE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("exe", "bytes", "sha256")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
