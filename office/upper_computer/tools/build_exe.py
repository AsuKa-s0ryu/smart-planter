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
    """Generate a crisp 256x256 sunlit botanical icon for OfficePlanterMonitor.exe."""
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
    from PySide6.QtWidgets import QApplication

    _app = QApplication.instance() or QApplication([])
    asset = ROOT / 'ui' / 'assets' / 'brand_leaf.png'
    if not asset.is_file():
        asset = ROOT / 'ui' / 'assets' / 'nav_overview.png'
    pm = QPixmap(256, 256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(10, 10, 236, 236), 54, 54)
    grad = QLinearGradient(0, 0, 256, 256)
    grad.setColorAt(0.0, QColor('#F7FCF9'))
    grad.setColorAt(1.0, QColor('#DCF1E5'))
    p.fillPath(bg, grad)
    p.setPen(QPen(QColor('#A3D8BC'), 5))
    p.drawPath(bg)
    if asset.is_file():
        icon_pm = QPixmap(str(asset)).scaled(204, 204, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((256 - icon_pm.width()) // 2, (256 - icon_pm.height()) // 2, icon_pm)
    else:
        leaf = QPainterPath()
        leaf.moveTo(128, 64)
        leaf.cubicTo(176, 84, 184, 148, 128, 192)
        leaf.cubicTo(72, 148, 80, 84, 128, 64)
        p.fillPath(leaf, QColor('#1C9C6B'))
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
        '--add-data', str(ROOT / 'ui' / 'assets') + os.pathsep + os.path.join('ui', 'assets'),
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
        'version': '2.1.0',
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
