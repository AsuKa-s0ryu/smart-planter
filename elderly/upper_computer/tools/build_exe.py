"""Reproducible Windows one-file build for CareBloom V4.0; bundles all PNG UI assets, no local databases or secrets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def _generate_carebloom_icon(path: Path) -> bool:
    """Generate a crisp 256x256 CareBloom V4.0 luminous pastel glass icon for CareBloom.exe."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
    asset = ROOT / "ui" / "assets" / "v4_plant_bloom.png"
    if not asset.is_file():
        asset = ROOT / "ui" / "assets" / "plant_calm.png"
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(10, 10, 236, 236), 56, 56)
    grad = QLinearGradient(0, 0, 256, 256)
    grad.setColorAt(0.0, QColor("#CFFFBD"))
    grad.setColorAt(0.55, QColor("#ACFFF1"))
    grad.setColorAt(1.0, QColor("#B9DFFF"))
    p.fillPath(bg, grad)
    p.setPen(QPen(QColor("#FFFFFF"), 6))
    p.drawPath(bg)
    if asset.is_file():
        icon_pm = QPixmap(str(asset)).scaled(214, 214, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((256 - icon_pm.width()) // 2, (256 - icon_pm.height()) // 2, icon_pm)
    else:
        from ui.components import icon_pixmap
        p.drawPixmap(0, 0, icon_pixmap("leaf", size=256))
    p.end()
    return pm.save(str(path), "ICO")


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
    icon = work / "CareBloom.ico"
    if not _generate_carebloom_icon(icon):
        raise RuntimeError("无法生成程序ICO图标")
    env = dict(os.environ, TEMP=str(tmp_dir), TMP=str(tmp_dir), PYINSTALLER_CONFIG_DIR=str(cfg_dir))
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed",
        "--name", "CareBloom", "--icon", str(icon), "--distpath", str(output),
        "--workpath", str(work / "work"), "--specpath", str(work),
        "--exclude-module", "PyQt5", "--exclude-module", "PyQt6",
        "--exclude-module", "matplotlib", "--exclude-module", "tkinter",
        "--add-data", str(ROOT / "tools" / "controller_traces.json") + os.pathsep + "tools",
        "--add-data", str(ROOT / "ui" / "assets") + os.pathsep + os.path.join("ui", "assets"),
        "--hidden-import", "PySide6.QtSvg",
        str(ROOT / "run.py"),
    ]
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    exe = output / "CareBloom.exe"
    report = {
        "exe": str(exe), "bytes": exe.stat().st_size, "sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
        "python": sys.version, "command": command, "product": 2, "version": "4.0.0",
        "database_bundled": False, "demo_data_bundled": False, "hardware_verified": False,
    }
    report["source_sha256"] = {
        str(p.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for folder in ("app", "ui", "charts", "communication", "protocol", "services", "database", "tools")
        for p in sorted((ROOT / folder).glob("*.py"))
    }
    (output / "BUILD_EXE.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("exe", "bytes", "sha256")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
