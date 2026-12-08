"""Build a standalone Windows EXE. All generated files stay on D: / under --work & --output."""
import argparse
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def _generate_office_icon(path: Path) -> bool:
    """Render a crisp 256x256 Braun/forest-green workstation icon to ICO."""
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    # Rounded forest-green chassis
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(12, 12, 232, 232), 48, 48)
    p.fillPath(bg, QColor('#1C342B'))
    p.setPen(QPen(QColor('#365B4C'), 4))
    p.drawPath(bg)
    # Precision gauge arc
    p.setPen(QPen(QColor('#DCE8E1'), 14, Qt.SolidLine, Qt.RoundCap))
    p.drawArc(QRectF(56, 56, 144, 144), -40 * 16, 260 * 16)
    # Botanical sage leaf silhouette inside dial
    leaf = QPainterPath()
    leaf.moveTo(128, 86)
    leaf.cubicTo(164, 96, 170, 142, 128, 174)
    leaf.cubicTo(86, 142, 92, 96, 128, 86)
    p.fillPath(leaf, QColor('#4CA978'))
    p.setPen(QPen(QColor('#1C342B'), 5, Qt.SolidLine, Qt.RoundCap))
    p.drawLine(128, 108, 128, 166)
    p.end()
    return pm.save(str(path), 'ICO')


def main():
    if sys.platform != 'win32':
        raise SystemExit('Build Windows EXE on Windows.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist')
    parser.add_argument('--work', type=Path, default=ROOT / 'build')
    args = parser.parse_args()

    output = args.output.resolve()
    work = args.work.resolve()
    output.mkdir(parents=True, exist_ok=True)
    tmp_dir = work / 'tmp'
    cfg_dir = work / 'pyinstaller_cfg'
    tmp_dir.mkdir(parents=True, exist_ok=True)
    cfg_dir.mkdir(parents=True, exist_ok=True)

    icon_path = work / 'OfficePlanterMonitor.ico'
    has_icon = _generate_office_icon(icon_path)

    env = dict(
        os.environ,
        TEMP=str(tmp_dir),
        TMP=str(tmp_dir),
        PYINSTALLER_CONFIG_DIR=str(cfg_dir),
    )
    command = [
        sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed',
        '--name', 'OfficePlanterMonitor',
        '--distpath', str(output),
        '--workpath', str(work / 'work'),
        '--specpath', str(work),
        '--exclude-module', 'PyQt5', '--exclude-module', 'PyQt6',
        '--exclude-module', 'matplotlib', '--exclude-module', 'tkinter',
    ]
    if has_icon:
        command.extend(['--icon', str(icon_path)])
    command.append(str(ROOT / 'run.py'))

    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (work / 'packaging.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        print(result.stdout + result.stderr)
        return result.returncode
    binary = output / 'OfficePlanterMonitor.exe'
    manifest = {
        'file': binary.name,
        'size_bytes': binary.stat().st_size,
        'sha256': hashlib.sha256(binary.read_bytes()).hexdigest(),
        'python': sys.version,
        'platform': 'Windows x64',
        'product': 1,
        'version': '2.0.0',
        'database_bundled': False,
        'demo_data_bundled': False,
        'hardware_verified': False,
    }
    (output / 'BUILD_MANIFEST.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest, indent=2), flush=True)
    print('Standalone EXE:', binary)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
