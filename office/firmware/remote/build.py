"""Compile preserved baseline and V0.2.7 telemetry for both crystals with strict resource gates."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STEM = 'planter_office_v27_remote'
DEFAULT_SDCC = Path(r'D:\Codex\tools\sdcc-office\portable\sdcc\bin\sdcc.exe')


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


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def linked_movx(directory, name, s51_path):
    """Disassemble all linked instruction areas, including SDCC runtime libs."""
    mapping = (directory / (name + '.map')).read_text()
    areas = []
    for area, start, size in re.findall(r'^(\w+)\s+([0-9A-F]{8})\s+([0-9A-F]{8})\s+=.*\(.*CODE\)', mapping, re.M):
        if area not in ('CONST', 'XINIT') and int(size, 16):
            areas.append((area, int(start, 16), int(size, 16)))
    commands = ''.join(f'dc 0x{start:x} 0x{start+size-1:x}\n' for _, start, size in areas) + 'quit\n'
    run = subprocess.run([str(s51_path), '-t', 'C52', '-q', '-c', '-', name + '.ihx'],
                         input=commands, cwd=directory, text=True, capture_output=True, check=True, timeout=20)
    (directory / 'linked_disassembly.log').write_text(run.stdout + run.stderr, encoding='utf-8')
    sites = []
    for line in run.stdout.splitlines():
        if re.search(r'\bMOVX\b', line) and line.startswith('0x'):
            sites.append(int(line.split()[0], 16))
    return sites


def parse_map_bounds(mapping):
    bounds = {}
    for area in ('REG_BANK_0', 'REG_BANK_1', 'REG_BANK_2', 'REG_BANK_3',
                 'OSEG', 'BSEG_BYTES', 'DSEG', 'ISEG', 'SSEG',
                 'XSEG', 'PSEG', 'XISEG', 'XINIT', 'IABS', 'BIT_BANK'):
        m = re.search(rf'^{area}\s+([0-9A-F]{{8}})\s+([0-9A-F]{{8}})\s+=', mapping, re.M)
        if m:
            bounds[area] = (int(m[1], 16), int(m[2], 16))
            continue
        s = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+s_{area}\b', mapping, re.M)
        l = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+l_{area}\b', mapping, re.M)
        if s or l:
            bounds[area] = (int(s[1], 16) if s else 0, int(l[1], 16) if l else 0)
    return bounds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    default_sdcc = shutil.which('sdcc') or (str(DEFAULT_SDCC) if DEFAULT_SDCC.exists() else None)
    parser.add_argument('--sdcc', default=default_sdcc)
    parser.add_argument('--work', type=Path, default=ROOT / 'build')
    parser.add_argument('--code-size', type=int, default=8192, help='>8192 is analysis only; never exports HEX')
    parser.add_argument('--no-opt-code-size', action='store_true')
    parser.add_argument('--remote-only', action='store_true')
    parser.add_argument('--release', action='store_true', help='Export V0.2.7 HEX into release/v027/ after gates pass')
    args = parser.parse_args()
    if not args.sdcc:
        parser.error('Set --sdcc to an installed SDCC executable')
    subprocess.run([sys.executable, str(ROOT / 'generate.py'), '--check'], check=True)
    compiler = Path(args.sdcc).resolve()
    packihx = compiler.with_name('packihx.exe' if sys.platform == 'win32' else 'packihx')
    sdas = compiler.with_name('sdas8051.exe' if sys.platform == 'win32' else 'sdas8051')
    s51 = compiler.with_name('s51.exe' if sys.platform == 'win32' else 's51')
    output = args.work.resolve()
    output.mkdir(parents=True, exist_ok=True)
    for name in ('office_control_v21.h', 'office_editor_v21.h', 'office_nv_v23.h'):
        shutil.copyfile(ROOT.parent / name, output / name)

    opt_size = not args.no_opt_code_size
    source_hashes = {
        p.name: digest(p) for p in [
            ROOT / 'generate.py', ROOT / 'telemetry.h', ROOT / 'remote.h', ROOT / (STEM + '.c'), ROOT / 'runtime.s'
        ]
    }
    report = {
        'firmware_version': 'V0.2.7-remote',
        'protocol_version': '0x11',
        'compiler': subprocess.check_output([str(compiler), '--version'], text=True).splitlines()[0],
        'opt_code_size': opt_size,
        'source_hashes': source_hashes,
        'builds': [],
    }
    all_ok = True
    variants = ('telemetry',) if args.remote_only else ('baseline', 'baseline_opt', 'telemetry')
    for variant in variants:
        for freq, tag in [(11059200, '11M0592'), (12000000, '12MHz')]:
            directory = output / f'{variant}_{tag}'
            directory.mkdir(exist_ok=True)
            if variant in ('baseline', 'baseline_opt'):
                name = 'planter_office_v24'
                shutil.copyfile(ROOT.parent / (name + '.c'), directory / (name + '.c'))
                for header in ('office_control_v21.h', 'office_editor_v21.h', 'office_nv_v23.h'):
                    shutil.copyfile(ROOT.parent / header, directory / header)
            else:
                name = STEM
                shutil.copyfile(ROOT / (name + '.c'), directory / (name + '.c'))
                shutil.copyfile(ROOT / 'telemetry.h', directory / 'telemetry.h')
                shutil.copyfile(ROOT / 'remote.h', directory / 'remote.h')
                shutil.copyfile(ROOT / 'runtime.s', directory / 'runtime.s')
                assembled = subprocess.run([str(sdas), '-plosgff', 'runtime.rel', 'runtime.s'],
                                           cwd=directory, text=True, capture_output=True, timeout=20)
                (directory / 'assembler.log').write_text(assembled.stdout + assembled.stderr, encoding='utf-8')
                if assembled.returncode:
                    raise SystemExit('RAM-only runtime assembler failed')
                runtime_rel = (directory / 'runtime.rel').read_text()
                if any(int(n, 16) for n in re.findall(r'^A \w+ size (\w+)', runtime_rel, re.M)):
                    raise SystemExit('runtime.s must contain zero code/data bytes')
                if set(re.findall(r'^S (\w+) Def', runtime_rel, re.M)) != {'__mcs51_genXINIT', '__mcs51_genXRAMCLEAR'}:
                    raise SystemExit('runtime.s may only replace empty external-memory labels')

            command = [str(compiler), '-mmcs51', '--model-small', '--iram-size', '256',
                       '--code-size', str(args.code_size), '-DFOSC=' + str(freq) + 'UL']
            if variant != 'baseline':
                command.append('--norestartseqatomics')
                if opt_size:
                    command.append('--opt-code-size')
            command.append(name + '.c')
            if variant == 'telemetry':
                command.extend(['--callee-saves', 'crc8_byte', 'runtime.rel'])
            result = subprocess.run(command, cwd=directory, capture_output=True, text=True, timeout=90)
            (directory / 'compiler.log').write_text(result.stdout + result.stderr, encoding='utf-8')
            mem_path = directory / (name + '.mem')
            mem = mem_path.read_text() if mem_path.exists() else ''
            (directory / 'memory.txt').write_text(mem, encoding='utf-8')
            mapping = (directory / (name + '.map')).read_text() if (directory / (name + '.map')).exists() else ''
            bounds = parse_map_bounds(mapping)
            match = re.search(r'ROM/EPROM/FLASH\s+0x[0-9a-f]+\s+0x[0-9a-f]+\s+(\d+)', mem, re.I)
            size = int(match[1]) if match else None
            stack = re.search(r'Stack starts at: (0x[0-9a-f]+).*?with (\d+) bytes available', mem, re.I)
            ext_ram = sum(bounds.get(a, (0, 0))[1] for a in ('XSEG', 'PSEG', 'XISEG', 'XINIT'))
            entry = {
                'variant': variant, 'frequency': freq, 'tag': tag, 'exit': result.returncode,
                'code_bytes': size, 'code_free_bytes': (8192 - size) if size is not None else None,
                'stack_start': stack[1] if stack else None,
                'stack_available': int(stack[2]) if stack else None,
                'code_size_limit': args.code_size, 'opt_code_size': (variant != 'baseline' and opt_size),
                'external_ram_bytes': ext_ram,
                'memory_bounds': {k: [hex(v[0]), v[1]] for k, v in bounds.items()},
                'baud': (9600 if freq == 11059200 else 2403.846153846154) if variant == 'telemetry' else None,
                'nominal_baud': (9600 if freq == 11059200 else 2400) if variant == 'telemetry' else None,
            }
            ihx = directory / (name + '.ihx')
            good = result.returncode == 0 and size is not None and size <= 8192 and ihx.exists() and ext_ram == 0
            if good:
                memory = addresses(ihx)
                assert max(memory) < 8192
                entry['highest_address'] = max(memory)
                entry['data_bytes'] = len(memory)
                entry['ihx_sha256'] = digest(ihx)
                if variant == 'baseline':
                    delivered = ROOT.parent / f'office_v24_{tag}.hex'
                    entry['matches_delivered_machine_code'] = memory == addresses(delivered)
                elif variant == 'telemetry':
                    oseg_start, oseg_len = bounds.get('OSEG', (0x08, 0))
                    bseg_start, bseg_len = bounds.get('BSEG_BYTES', (0x20, 0))
                    iseg_start, iseg_len = bounds.get('ISEG', (0x80, 0))
                    sseg_start, _ = bounds.get('SSEG', (0xff, 0))
                    # Verify fixed 21B TM_State at 0x0B..0x1F does not overlap any linker-managed area.
                    assert oseg_start + oseg_len <= 0x0B, f'OSEG overlaps 0x0B: {oseg_start:#x}+{oseg_len}'
                    assert bseg_start == 0x20 and bseg_len == 2, f'Unexpected BSEG_BYTES: {bseg_start:#x}+{bseg_len}'
                    assert all(bounds.get(rb, (0, 0))[1] == 0 for rb in ('REG_BANK_1', 'REG_BANK_2', 'REG_BANK_3', 'BIT_BANK', 'IABS'))
                    assert iseg_start + iseg_len <= sseg_start, 'ISEG overlaps SSEG'
                    # Confirm .mem marks 0x0B..0x1F entirely unoccupied by linker areas.
                    m0 = re.search(r'^0x00:\|(.+)\|$', mem, re.M)
                    m1 = re.search(r'^0x10:\|(.+)\|$', mem, re.M)
                    assert m0 and m1, 'Missing .mem layout lines'
                    cells_00_1f = m0[1].split('|') + m1[1].split('|')
                    assert len(cells_00_1f) == 32 and all(c == ' ' for c in cells_00_1f[0x0b:0x20]), f'0x0B..0x1F occupied: {cells_00_1f[0x0b:0x20]}'
                    assert '[ crtclear.rel ]' in mapping and '[ crtstart.rel ]' in mapping
                    assert '[ crtxinit.rel ]' not in mapping and '[ crtxclear.rel ]' not in mapping
                    entry['oseg_end'] = hex(oseg_start + oseg_len)
                    entry['tm_state_range'] = '0x0b..0x1f'
                    entry['ram_layout_verified'] = True
                    entry['standard_internal_startup_preserved'] = True
                    entry['zero_byte_external_runtime'] = True
                    if s51.exists():
                        asm_src = (directory / (name + '.asm')).read_text()
                        entry['source_asm_no_movx'] = not bool(re.search(r'^\s*movx\b', asm_src, re.M | re.I))
                        sites = linked_movx(directory, name, s51)
                        # Verify any linked MOVX sites belong strictly to SDCC's _gptrget/_gptrput
                        # inherited from untouched original v24 generic-pointer functions.
                        gptr_ranges = []
                        for sym in ('__gptrget', '__gptrput'):
                            m_sym = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+{sym}\b', mapping, re.M)
                            if m_sym:
                                gptr_ranges.append((int(m_sym[1], 16), int(m_sym[1], 16) + 0x30))
                        non_gptr = [addr for addr in sites if not any(lo <= addr < hi for lo, hi in gptr_ranges)]
                        entry['linked_movx_sites'] = sites
                        entry['non_gptr_movx_sites'] = non_gptr
                        entry['no_telemetry_movx'] = entry['source_asm_no_movx'] and not non_gptr
                        good &= entry['no_telemetry_movx']
                    if entry['stack_available'] is None or entry['stack_available'] < 48:
                        good = False
                    if args.code_size <= 8192:
                        packed = subprocess.run([str(packihx), ihx.name], cwd=directory, capture_output=True, check=True)
                        target = directory / f'office_v27_remote_{tag}_{entry["nominal_baud"]}.hex'
                        target.write_bytes(packed.stdout)
                        entry['hex_sha256'] = hashlib.sha256(packed.stdout).hexdigest()
            else:
                all_ok = False
            all_ok &= bool(good)
            report['builds'].append(entry)
            print(json.dumps({k: v for k, v in entry.items() if k != 'memory_bounds'}), flush=True)
            if result.stderr:
                print(result.stderr, flush=True)

    report['within_8kb'] = all_ok
    (output / 'compilation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.release:
        if not all_ok or args.code_size > 8192:
            raise SystemExit('Resource gates reject V0.2.7 release')
        rel_dir = ROOT / 'release' / 'v027'
        rel_dir.mkdir(parents=True, exist_ok=True)
        for entry in report['builds']:
            if entry['variant'] != 'telemetry':
                continue
            directory = output / f'telemetry_{entry["tag"]}'
            fname = f'office_v27_remote_{entry["tag"]}_{entry["nominal_baud"]}.hex'
            shutil.copyfile(directory / fname, rel_dir / fname)
            entry['release_hex'] = f'v027/{fname}'
        (rel_dir / 'BUILD_REPORT.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('Exported V0.2.7 release into', rel_dir, flush=True)
    return 0 if all_ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
