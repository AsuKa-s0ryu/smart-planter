"""Compile preserved baseline and telemetry for both crystals into build/ only."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def addresses(path):
    base = 0
    memory = {}
    for line in path.read_text().splitlines():
        raw = bytes.fromhex(line[1:])
        assert sum(raw) % 256 == 0
        if raw[3] == 0:
            memory.update({base + int.from_bytes(raw[1:3], 'big') + i: v for i, v in enumerate(raw[4:-1])})
        elif raw[3] in (2, 4):
            base = int.from_bytes(raw[4:-1], 'big') << (4 if raw[3] == 2 else 16)
    return memory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdcc', default=shutil.which('sdcc'))
    parser.add_argument('--code-size', type=int, default=8192, help='>8192 is analysis only; never exports HEX')
    parser.add_argument('--opt-code-size', action='store_true')
    args = parser.parse_args()
    if not args.sdcc:
        parser.error('Set --sdcc to an installed SDCC executable')
    subprocess.run([sys.executable, str(ROOT / 'generate.py'), '--check'], check=True)
    compiler = str(Path(args.sdcc).resolve())
    packihx = str(Path(compiler).with_name('packihx.exe' if sys.platform == 'win32' else 'packihx'))
    output = ROOT / 'build'
    output.mkdir(exist_ok=True)
    for name in ('office_control_v21.h', 'office_editor_v21.h', 'office_nv_v23.h'):
        shutil.copyfile(ROOT.parent / name, output / name)
    report = {'compiler': subprocess.check_output([compiler, '--version'], text=True).splitlines()[0], 'builds': []}
    all_ok = True
    for variant in ('baseline', 'telemetry'):
        for freq, tag in [(11059200, '11M0592'), (12000000, '12MHz')]:
            directory = output / f'{variant}_{tag}'
            directory.mkdir(exist_ok=True)
            if variant == 'baseline':
                name = 'planter_office_v24'
                shutil.copyfile(ROOT.parent / (name + '.c'), directory / (name + '.c'))
                for header in ('office_control_v21.h', 'office_editor_v21.h', 'office_nv_v23.h'):
                    shutil.copyfile(ROOT.parent / header, directory / header)
            else:
                name = 'planter_office_v25_telemetry'
                shutil.copyfile(ROOT / (name + '.c'), directory / (name + '.c'))
                shutil.copyfile(ROOT / 'telemetry.h', directory / 'telemetry.h')
            command = [compiler, '-mmcs51', '--model-small', '--iram-size', '256', '--code-size', str(args.code_size), '-DFOSC=' + str(freq) + 'UL']
            if args.opt_code_size:
                command.append('--opt-code-size')
            command.append(name + '.c')
            result = subprocess.run(command, cwd=directory, capture_output=True, text=True, timeout=90)
            (directory / 'compiler.log').write_text(result.stdout + result.stderr, encoding='utf-8')
            mem_path = directory / (name + '.mem')
            mem = mem_path.read_text() if mem_path.exists() else ''
            (directory / 'memory.txt').write_text(mem, encoding='utf-8')
            match = re.search(r'ROM/EPROM/FLASH\s+0x[0-9a-f]+\s+0x[0-9a-f]+\s+(\d+)', mem, re.I)
            size = int(match[1]) if match else None
            stack = re.search(r'Stack starts at: (0x[0-9a-f]+).*?with (\d+) bytes available', mem, re.I)
            entry = {'variant': variant, 'frequency': freq, 'tag': tag, 'exit': result.returncode,
                     'code_bytes': size, 'stack_start': stack[1] if stack else None,
                     'stack_available': int(stack[2]) if stack else None,
                     'code_size_limit': args.code_size, 'opt_code_size': args.opt_code_size,
                     'baud': (9600 if freq == 11059200 else 2403.846153846154) if variant == 'telemetry' else None}
            ihx = directory / (name + '.ihx')
            good = result.returncode == 0 and size is not None and size <= 8192 and ihx.exists()
            if good:
                memory = addresses(ihx)
                assert max(memory) < 8192
                entry['highest_address'] = max(memory)
                entry['data_bytes'] = len(memory)
                if variant == 'baseline':
                    delivered = ROOT.parent / f'office_v24_{tag}.hex'
                    entry['matches_delivered_machine_code'] = memory == addresses(delivered)
                elif args.code_size <= 8192:
                    # Keep development output inside ignored build until all gates pass.
                    packed = subprocess.run([packihx, ihx.name], cwd=directory, capture_output=True, check=True)
                    target = directory / f'office_v25_telemetry_{tag}.hex'
                    target.write_bytes(packed.stdout)
                    entry['hex_sha256'] = hashlib.sha256(packed.stdout).hexdigest()
            else:
                all_ok = False
            report['builds'].append(entry)
            print(json.dumps(entry), flush=True)
            if result.stderr:
                print(result.stderr, flush=True)
    report['within_8kb'] = all_ok
    (output / 'compilation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return 0 if all_ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
