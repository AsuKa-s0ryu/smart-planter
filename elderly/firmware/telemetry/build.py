"""Build isolated V1.0.4 copies on D:. Export into release/v104/ only after fresh verification."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
WORK = Path(r'D:\温度计PCB\smart_planter_phase3_work\elderly_build')
SDCC = Path(r'D:\Codex\tools\sdcc-office\portable\sdcc\bin\sdcc.exe')
STEM = 'planter_elderly_v104_telemetry'
CTRL_H = 'elderly_control_v104_telemetry.h'
S51 = SDCC.with_name('s51.exe')


def addresses(path):
    memory = {}; base = 0
    for line in path.read_text().splitlines():
        raw = bytes.fromhex(line[1:])
        if sum(raw) % 256:
            raise ValueError('Invalid Intel HEX checksum')
        if raw[3] == 0:
            memory.update({base + int.from_bytes(raw[1:3], 'big') + i: v for i, v in enumerate(raw[4:-1])})
        elif raw[3] in (2, 4):
            base = int.from_bytes(raw[4:-1], 'big') << (4 if raw[3] == 2 else 16)
    return memory


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def linked_movx(directory, name, s51_path=S51):
    """Disassemble all linked instruction areas, including SDCC runtime libs."""
    mapping = (directory / (name + '.map')).read_text()
    areas = []
    for area, start, size in re.findall(r'^(\w+)\s+([0-9A-F]{8})\s+([0-9A-F]{8})\s+=.*\(.*CODE\)', mapping, re.M):
        if area not in ('CONST', 'XINIT') and int(size, 16):
            areas.append((area, int(start, 16), int(size, 16)))
    commands = ''.join(f'dc 0x{start:x} 0x{start+size-1:x}\n' for _, start, size in areas) + 'quit\n'
    run = subprocess.run([str(s51_path), '-t', 'C52', '-q', '-c', '-', name + '.ihx'], input=commands,
                         cwd=directory, text=True, capture_output=True, check=True, timeout=15)
    (directory / 'linked_disassembly.log').write_text(run.stdout + run.stderr, encoding='utf-8')
    sites = []
    for line in run.stdout.splitlines():
        if re.search(r'\bMOVX\b', line) and line.startswith('0x'):
            sites.append(int(line.split()[0], 16))
    return sites


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdcc', type=Path, default=SDCC)
    parser.add_argument('--work', type=Path, default=WORK)
    parser.add_argument('--analysis', action='store_true', help='Allow >8KB for diagnostics; never export')
    parser.add_argument('--release', action='store_true', help='Requires fresh host/assembly/simulator evidence')
    args = parser.parse_args()
    work = args.work.resolve()
    s51 = args.sdcc.with_name('s51.exe')
    subprocess.run([sys.executable, str(ROOT / 'generate.py'), '--check'], check=True)
    work.mkdir(parents=True, exist_ok=True)
    source_hashes = {p.name: digest(p) for p in [ROOT / 'generate.py', ROOT / 'telemetry.h', ROOT / (STEM + '.c'), ROOT / CTRL_H, ROOT / 'runtime.s']}
    report = {
        'firmware_version': 'V1.0.4-telemetry',
        'protocol_version': '0x21',
        'compiler': subprocess.check_output([str(args.sdcc), '--version'], text=True).splitlines()[0],
        'source_hashes': source_hashes,
        'builds': [],
        'analysis_only': args.analysis,
    }
    from generate import INPUTS
    report['protected_baseline_sha256'] = INPUTS
    report['persistent_telemetry_ram_bytes'] = 70  # 21B tm_state + 32B tm_tx + 16B tm_slot[2][8] + 1B tm_q
    report['event_queue_slots'] = 2
    report['emitted_event_codes'] = list(range(1, 15)) + [22, 23] + list(range(32, 41))
    report['defined_but_not_emitted_event_codes'] = list(range(15, 22))
    all_ok = True
    for variant in ('baseline', 'telemetry'):
        for freq, tag in [(11059200, '11M0592'), (12000000, '12MHz')]:
            directory = work / (variant + '_' + tag)
            directory.mkdir(exist_ok=True)
            if variant == 'baseline':
                name = 'planter_elderly_v10'
                for file in (name + '.c', 'elderly_control_v10.h'):
                    shutil.copyfile(ROOT.parent / file, directory / file)
            else:
                name = STEM
                for file in (name + '.c', CTRL_H, 'telemetry.h', 'runtime.s'):
                    shutil.copyfile(ROOT / file, directory / file)
                assembled = subprocess.run([str(args.sdcc.with_name('sdas8051.exe')), '-plosgff', 'runtime.rel', 'runtime.s'],
                                           cwd=directory, text=True, capture_output=True, timeout=20)
                (directory / 'assembler.log').write_text(assembled.stdout + assembled.stderr, encoding='utf-8')
                if assembled.returncode:
                    raise SystemExit('RAM-only runtime assembler failed')
                runtime = (directory / 'runtime.rel').read_text()
                if any(int(n, 16) for n in re.findall(r'^A \w+ size (\w+)', runtime, re.M)):
                    raise SystemExit('runtime.s must contain zero code/data bytes')
                if set(re.findall(r'^S (\w+) Def', runtime, re.M)) != {'__mcs51_genXINIT', '__mcs51_genXRAMCLEAR'}:
                    raise SystemExit('runtime.s may only replace empty external-memory labels')
            command = [str(args.sdcc), '-mmcs51', '--model-small', '--norestartseqatomics', '--opt-code-size', '--iram-size', '256',
                       '--code-size', '16384' if args.analysis else '8192', '-DFOSC=' + str(freq) + 'UL', name + '.c']
            if variant == 'telemetry':
                command.append('runtime.rel')
            run = subprocess.run(command, cwd=directory, text=True, capture_output=True, timeout=90)
            (directory / 'compiler.log').write_text(run.stdout + run.stderr, encoding='utf-8')
            mem = (directory / (name + '.mem')).read_text() if (directory / (name + '.mem')).exists() else ''
            size = re.search(r'ROM/EPROM/FLASH\s+0x[0-9a-f]+\s+0x[0-9a-f]+\s+(\d+)', mem, re.I)
            stack = re.search(r'Stack starts at: (0x[0-9a-f]+).*?with (\d+) bytes available', mem, re.I)
            asm = (directory / (name + '.asm')).read_text() if (directory / (name + '.asm')).exists() else ''
            entry = {
                'variant': variant, 'frequency': freq, 'tag': tag, 'exit': run.returncode,
                'code_bytes': int(size[1]) if size else None,
                'code_free_bytes': (8192 - int(size[1])) if size else None,
                'stack_start': stack[1] if stack else None, 'stack_available': int(stack[2]) if stack else None,
                'source_asm_no_movx': not bool(re.search(r'^\s*movx\b', asm, re.M | re.I)),
                'command': command, 'uart_profile': (1 if freq == 11059200 else 0) if variant == 'telemetry' else None,
                'nominal_baud': (9600 if freq == 11059200 else 2400) if variant == 'telemetry' else None,
                'actual_baud': (9600 if freq == 11059200 else 2403.846153846154) if variant == 'telemetry' else None,
                'th1': ('0xfd' if freq == 11059200 else '0xf3') if variant == 'telemetry' else None,
            }
            mapping = (directory / (name + '.map')).read_text() if (directory / (name + '.map')).exists() else ''
            entry['memory_areas'] = {a: int(n, 16) for a, n in re.findall(r'^\s*(DSEG|ISEG|OSEG|XSEG|XISEG)\s+[0-9A-F]+\s+([0-9A-F]+)', mapping, re.M)}
            ihx = directory / (name + '.ihx')
            entry['external_ram_bytes'] = 0
            for area in ('XSEG', 'PSEG', 'XISEG', 'XINIT'):
                found = re.search(r'C:\s+([0-9A-F]{8})\s+l_' + area + r'\b', mapping)
                if found:
                    entry['external_ram_bytes'] += int(found[1], 16)
            if variant == 'telemetry' and run.returncode == 0:
                from verify_assembly import memory_audit
                entry['ram_audit'] = memory_audit((directory / (name + '.rst')).read_text(), mapping, mem)
                if entry['external_ram_bytes']:
                    raise SystemExit('Zero-byte runtime cannot initialize external RAM; forbidden build')
                assert '[ crtclear.rel ]' in mapping and '[ crtstart.rel ]' in mapping
                assert '[ crtxinit.rel ]' not in mapping and '[ crtxclear.rel ]' not in mapping
                entry['standard_internal_startup_preserved'] = True
                entry['zero_byte_external_runtime'] = True
            if run.returncode == 0 and ihx.exists():
                memory = addresses(ihx)
                entry.update(highest_address=max(memory), ihx_sha256=digest(ihx))
                entry['linked_movx_sites'] = linked_movx(directory, name, s51)
                entry['no_movx'] = not entry['linked_movx_sites']
            entry['within_7680_target'] = bool(size and int(size[1]) <= 7680)
            good = (run.returncode == 0 and size and int(size[1]) <= 8192 and entry.get('highest_address', 8192) < 8192
                    and (entry.get('no_movx', False) or variant == 'baseline') and entry['external_ram_bytes'] == 0)
            if variant == 'telemetry' and stack and int(stack[2]) < 48:
                good = False
            all_ok &= bool(good)
            report['builds'].append(entry)
            print(json.dumps({k: v for k, v in entry.items() if k != 'ram_audit'}), flush=True)
            if run.stderr:
                print(run.stderr, flush=True)
    report['within_release_resource_gates'] = all_ok
    (work / 'compilation.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    if args.release:
        if args.analysis or not all_ok:
            raise SystemExit('Resource gates reject V1.0.4 release')
        host = json.loads((work / 'host_results.json').read_text())
        assembly = json.loads((work / 'assembly.json').read_text())
        simulation = json.loads((work / 'simulation.json').read_text())
        for evidence in (host, assembly, simulation):
            if evidence['source_hashes'] != source_hashes or not evidence['passed']:
                raise SystemExit('Evidence stale or failed; rerun validation')
        expected = {b['tag']: b['ihx_sha256'] for b in report['builds'] if b['variant'] == 'telemetry'}
        for evidence in (assembly, simulation):
            if {b['tag']: b['ihx_sha256'] for b in evidence['builds']} != expected:
                raise SystemExit('Evidence does not match newly linked machine code')
        report.update(host=host, assembly=assembly, simulation=simulation,
                      hardware_verified=False, stack_scope='Observed SP is executed-path evidence, not an all-path upper bound.')
        release = ROOT / 'release' / 'v104'
        release.mkdir(parents=True, exist_ok=True)
        for entry in report['builds']:
            if entry['variant'] != 'telemetry':
                continue
            directory = work / ('telemetry_' + entry['tag'])
            ihx = directory / (STEM + '.ihx')
            packed = subprocess.run([str(args.sdcc.with_name('packihx.exe')), ihx.name], cwd=directory, capture_output=True, check=True).stdout
            file = 'elderly_v104_telemetry_' + entry['tag'] + '_' + str(entry['nominal_baud']) + '.hex'
            (release / file).write_bytes(packed)
            entry['release_hex'] = 'v104/' + file
            entry['hex_sha256'] = hashlib.sha256(packed).hexdigest()
            assert addresses(release / file) == addresses(ihx)
        report['validation_tool_sha256'] = {p.name: digest(p) for p in [ROOT / 'build.py', ROOT / 'verify_assembly.py', ROOT / 'simulate.py', ROOT / 'tests/test_all.py', ROOT / 'tests/host_scenarios.c']}
        (release / 'BUILD_REPORT.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
        print('Exported Elderly V1.0.4 release into', release, flush=True)
    return 0 if all_ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
