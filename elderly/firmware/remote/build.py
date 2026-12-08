"""Build V1.0.5 in internal RAM / 8KB Flash; export only verified release images."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys

from generate import ROOT, STEM, CTRL_H

SDCC = Path(r'D:\Codex\tools\sdcc-office\portable\sdcc\bin\sdcc.exe')
WORK = Path(r'D:\温度计PCB\elderly_remote_20261209\build')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def addresses(path):
    memory, base = {}, 0
    for line in path.read_text().splitlines():
        assert line.startswith(':')
        raw = bytes.fromhex(line[1:])
        assert sum(raw) % 256 == 0 and len(raw) == raw[0]+5
        if raw[3] == 0:
            memory.update({base+int.from_bytes(raw[1:3], 'big')+i:v for i,v in enumerate(raw[4:-1])})
        elif raw[3] in (2,4):
            base = int.from_bytes(raw[4:-1], 'big') << (4 if raw[3] == 2 else 16)
    return memory


def source_hashes():
    return {name: digest(ROOT / name) for name in ('generate.py', 'remote.h', 'telemetry.h',
                                                   STEM + '.c', CTRL_H, 'runtime.s')}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--sdcc', type=Path, default=SDCC)
    p.add_argument('--analysis', action='store_true')
    p.add_argument('--release', action='store_true')
    args = p.parse_args()
    subprocess.run([sys.executable, str(ROOT / 'generate.py'), '--check'], check=True)
    spec = importlib.util.spec_from_file_location('elderly_build_base', ROOT.parent / 'telemetry/build.py')
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    report = dict(firmware='V1.0.5-remote', protocol='0x21 + C7/D7', source_hashes=source_hashes(),
                  compiler=subprocess.check_output([str(args.sdcc), '--version'], text=True).splitlines()[0], builds=[])
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    for freq, tag, baud in ((11059200, '11M0592', 2400), (12000000, '12MHz', 2400)):
        d = work / ('remote_' + tag)
        d.mkdir(exist_ok=True)
        for name in (STEM + '.c', CTRL_H, 'remote.h', 'telemetry.h', 'runtime.s'):
            shutil.copyfile(ROOT / name, d / name)
        subprocess.run([str(args.sdcc.with_name('sdas8051.exe')), '-plosgff', 'runtime.rel', 'runtime.s'], cwd=d, check=True)
        cmd = [str(args.sdcc), '-mmcs51', '--model-small', '--norestartseqatomics', '--opt-code-size',
               '--max-allocs-per-node', '100000', '--peep-return', '--iram-size', '256', '--code-size', '16384' if args.analysis else '8192',
               '-DFOSC=' + str(freq) + 'UL', '--callee-saves', 'crc8_byte,tm_put16', STEM + '.c', 'runtime.rel']
        run = subprocess.run(cmd, cwd=d, text=True, capture_output=True, timeout=90)
        (d / 'compiler.log').write_text(run.stdout + run.stderr, encoding='utf-8')
        mem = (d / (STEM + '.mem')).read_text()
        mapping = (d / (STEM + '.map')).read_text()
        size = int(re.search(r'ROM/EPROM/FLASH\s+0x\w+\s+0x\w+\s+(\d+)', mem, re.I)[1])
        stack = re.search(r'Stack starts at: (0x\w+).*?with (\d+) bytes available', mem)
        entry = dict(frequency=freq, tag=tag, nominal_baud=baud, code_bytes=size,
                     flash_free=8192-size, stack_start=stack[1], stack_bytes=int(stack[2]), exit=run.returncode)
        print(json.dumps(entry), flush=True)
        if run.returncode:
            print(run.stderr)
            raise SystemExit('Compile/link failed')
        entry['linked_movx'] = base.linked_movx(d, STEM, args.sdcc.with_name('s51.exe'))
        entry['highest_address'] = max(base.addresses(d / (STEM + '.ihx')))
        # Fixed observer gap, no extra banks/external RAM, no overlapping stack.
        for area in ('XSEG', 'XISEG', 'XINIT', 'PSEG', 'REG_BANK_1', 'REG_BANK_2', 'REG_BANK_3'):
            m = re.search(r'C:\s+([0-9A-F]{8})\s+l_' + area + r'\b', mapping)
            assert not m or int(m[1], 16) == 0, area
        o = re.search(r'^OSEG\s+([0-9A-F]{8})\s+([0-9A-F]{8})', mapping, re.M)
        assert o and int(o[1], 16) + int(o[2], 16) <= 11
        m0 = re.search(r'^0x00:\|(.+)\|$', mem, re.M)
        m1 = re.search(r'^0x10:\|(.+)\|$', mem, re.M)
        cells = m0[1].split('|') + m1[1].split('|')
        assert all(cell == ' ' for cell in cells[11:32]), 'Observer gap overlaps linker-managed RAM'
        areas = {a:(int(start,16),int(size,16)) for a,start,size in re.findall(r'^(\w+)\s+([0-9A-F]{8})\s+([0-9A-F]{8})\s+=',mapping,re.M)}
        assert areas['BSEG_BYTES'] == (32,2)
        assert areas['ISEG'][0]+areas['ISEG'][1] <= areas['SSEG'][0]
        assert '[ crtclear.rel ]' in mapping and '[ crtstart.rel ]' in mapping
        assert '[ crtxinit.rel ]' not in mapping and '[ crtxclear.rel ]' not in mapping
        entry['ram_layout_verified'] = True
        assert not entry['linked_movx']
        if not args.analysis:
            assert size <= 8192 and entry['highest_address'] < 8192
            assert entry['stack_bytes'] >= 48, entry
        report['builds'].append(entry)
    (work / 'compilation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    if args.release:
        assert not args.analysis
        evidence = json.loads((work / 'verification.json').read_text())
        assert evidence['passed'] and evidence['source_hashes'] == source_hashes(), 'Rerun verification for current source'
        for entry in report['builds']:
            assert evidence['image_sha256'][entry['tag']] == digest(work/('remote_'+entry['tag'])/(STEM+'.ihx'))
        dest = ROOT / 'release/v105'
        dest.mkdir(parents=True, exist_ok=True)
        for entry in report['builds']:
            d = work / ('remote_' + entry['tag'])
            raw = subprocess.run([str(args.sdcc.with_name('packihx.exe')), STEM + '.ihx'], cwd=d, capture_output=True, check=True).stdout
            name = f"elderly_v105_remote_{entry['tag']}_{entry['nominal_baud']}.hex"
            (dest / name).write_bytes(raw)
            assert addresses(dest/name) == addresses(d/(STEM+'.ihx'))
            entry['hex'] = name
            entry['sha256'] = digest(dest / name)
        (dest / 'BUILD_REPORT.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        shutil.copyfile(work / 'verification.json', dest / 'VERIFICATION.json')
        shutil.copyfile(work / 'host_results.json', dest / 'HOST_RESULTS.json')
        shutil.copyfile(work / 'simulation.json', dest / 'SIMULATION.json')


if __name__ == '__main__':
    main()
