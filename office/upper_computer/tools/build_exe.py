"""Build a standalone Windows EXE. All generated files stay beside this project."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent


def main():
    if sys.platform != 'win32':
        raise SystemExit('Build Windows EXE on Windows.')
    runtime = ROOT / 'runtime'
    (runtime / 'tmp').mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, TEMP=str(runtime / 'tmp'), TMP=str(runtime / 'tmp'),
               PYINSTALLER_CONFIG_DIR=str(runtime / 'pyinstaller'))
    command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile', '--windowed',
               '--name', 'OfficePlanterMonitor', '--distpath', str(ROOT / 'dist'),
               '--workpath', str(ROOT / 'build'), '--specpath', str(ROOT / 'build'),
               '--exclude-module', 'PyQt5', '--exclude-module', 'PyQt6',
               '--exclude-module', 'matplotlib', '--exclude-module', 'tkinter', str(ROOT / 'run.py')]
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    (ROOT / 'build/packaging.log').write_text(result.stdout + result.stderr, encoding='utf-8')
    if result.returncode:
        print(result.stdout + result.stderr)
        return result.returncode
    binary = ROOT / 'dist/OfficePlanterMonitor.exe'
    manifest = {'file': binary.name, 'size_bytes': binary.stat().st_size,
                'sha256': hashlib.sha256(binary.read_bytes()).hexdigest(), 'python': sys.version,
                'platform': 'Windows x64', 'database_bundled': False, 'demo_data_bundled': False}
    (ROOT / 'dist/BUILD_MANIFEST.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest, indent=2), flush=True)
    print('Standalone EXE:', binary)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
