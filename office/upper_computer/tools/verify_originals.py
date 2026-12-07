"""Verify every original delivered file remains byte-identical."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[3]


def main():
    manifest = json.loads((ROOT / 'UPLOAD_CHECKSUMS.json').read_text(encoding='utf-8'))
    changed = []
    for name, expected in manifest.items():
        path = ROOT / name
        if not path.is_file() or path.stat().st_size != expected['size_bytes'] or hashlib.sha256(path.read_bytes()).hexdigest() != expected['sha256']:
            changed.append(name)
    if changed:
        raise SystemExit('Original files changed: ' + ', '.join(changed))
    print(f'PASS: {len(manifest)} original files unchanged, including elderly, PCB, V0.2.4 source/HEX/tests.')


if __name__ == '__main__':
    main()
