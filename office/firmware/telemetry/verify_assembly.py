"""Check original functions' symbolic assembly, RAM/OSEG layout, and O-05 snapshot barrier."""
from pathlib import Path
import argparse
import json
import re

ROOT = Path(__file__).resolve().parent
STEM = 'planter_office_v26_telemetry'


def blocks(text):
    matches = list(re.finditer(r'^(_[A-Za-z][A-Za-z0-9_]*):\s*$', text, re.M))
    result = {}
    for i, match in enumerate(matches):
        body = text[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)]
        result[match[1]] = '\n'.join(line.strip().split(';', 1)[0].strip() for line in body.splitlines()
                                     if line.strip() and not line.lstrip().startswith((';', '.')))
    return result


def audit_snapshot_atomicity(asm_text):
    """Verify O-05: telemetry_snapshot genuinely performs two PUMP (P1_3) and two pump_left reads inside retry loop,
    and does NOT re-read P1_3 after the consistency loop."""
    fn = blocks(asm_text).get('_telemetry_snapshot', '')
    assert fn, 'Missing _telemetry_snapshot in assembly'
    p1_reads = re.findall(r'\b_PUMP\b', fn)
    pump_left_reads = re.findall(r'\b_pump_left\b', fn)
    assert len(p1_reads) == 2, f'Expected exactly 2 _PUMP reads inside bounded retry loop, got {len(p1_reads)}: {fn}'
    assert len(pump_left_reads) >= 4, f'Expected >=4 byte loads of volatile _pump_left (2x 16-bit), got {len(pump_left_reads)}'
    assert 'clr\t_EA' not in fn and 'setb\t_EA' not in fn, 'Unexpected EA toggle in _telemetry_snapshot'
    return {'pump_reads': len(p1_reads), 'pump_left_byte_loads': len(pump_left_reads), 'ea_untouched': True}


def audit_map_bounds(map_text, mem_text):
    def get_area(name):
        m = re.search(rf'^{name}\s+([0-9A-F]{{8}})\s+([0-9A-F]{{8}})\s+=', map_text, re.M)
        if m:
            return (int(m[1], 16), int(m[2], 16))
        s = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+s_{name}\b', map_text, re.M)
        l = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+l_{name}\b', map_text, re.M)
        return (int(s[1], 16) if s else 0, int(l[1], 16) if l else 0)

    oseg = get_area('OSEG')
    bseg = get_area('BSEG_BYTES')
    dseg = get_area('DSEG')
    iseg = get_area('ISEG')
    sseg = get_area('SSEG')
    ext = sum(get_area(a)[1] for a in ('XSEG', 'PSEG', 'XISEG', 'XINIT'))
    assert oseg[0] + oseg[1] <= 0x0B, f'OSEG {oseg} overlaps fixed TM_State at 0x0B'
    assert bseg[0] == 0x20 and bseg[1] == 1, f'Unexpected BSEG_BYTES: {bseg}'
    assert all(get_area(rb)[1] == 0 for rb in ('REG_BANK_1', 'REG_BANK_2', 'REG_BANK_3', 'BIT_BANK', 'IABS'))
    assert iseg[0] + iseg[1] <= sseg[0], f'ISEG {iseg} overlaps SSEG {sseg}'
    assert ext == 0, f'External RAM nonzero: {ext}'
    m0 = re.search(r'^0x00:\|(.+)\|$', mem_text, re.M)
    m1 = re.search(r'^0x10:\|(.+)\|$', mem_text, re.M)
    assert m0 and m1
    cells = m0[1].split('|') + m1[1].split('|')
    assert all(c == ' ' for c in cells[0x0b:0x20]), f'0x0B..0x1F occupied in .mem: {cells[0x0b:0x20]}'
    return {
        'oseg': [hex(oseg[0]), oseg[1], hex(oseg[0] + oseg[1])],
        'tm_state': ['0x0b', 21, '0x20'],
        'bseg_bytes': [hex(bseg[0]), bseg[1]],
        'dseg': [hex(dseg[0]), dseg[1]],
        'iseg': [hex(iseg[0]), iseg[1]],
        'sseg_start': hex(sseg[0]),
        'stack_bytes': 256 - sseg[0],
        'external_ram_bytes': ext,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT / 'build')
    args = parser.parse_args()
    work = args.work.resolve()
    source = '\n'.join((ROOT.parent / name).read_text() for name in
                       ('planter_office_v24.c', 'office_control_v21.h', 'office_editor_v21.h', 'office_nv_v23.h'))
    names = set(re.findall(r'(?m)^(?:static\s+)?(?:void|u8|u16|s16|uint8_t|unsigned char)\s+\*?(\w+)\([^;]*?\)\s*(?:ISR\(\d+\))?\s*\{', source)) - {'main'}
    results = []
    for tag in ('11M0592', '12MHz'):
        base_dir = work / ('baseline_opt_' + tag)
        if not base_dir.exists():
            base_dir = work / ('baseline_' + tag)
        base = blocks((base_dir / 'planter_office_v24.asm').read_text())
        ext_asm = (work / ('telemetry_' + tag) / (STEM + '.asm')).read_text()
        ext_map = (work / ('telemetry_' + tag) / (STEM + '.map')).read_text()
        ext_mem = (work / ('telemetry_' + tag) / 'memory.txt').read_text()
        extended = blocks(ext_asm)
        changed = [name for name in sorted(names) if '_' + name not in base or base['_' + name] != extended.get('_' + name)]
        snap_audit = audit_snapshot_atomicity(ext_asm)
        ram_audit = audit_map_bounds(ext_map, ext_mem)
        result = {
            'tag': tag,
            'compared_functions': len(names),
            'changed': changed,
            'snapshot_atomicity': snap_audit,
            'ram_audit': ram_audit,
            'scope': 'Original C functions except main; same compiler symbolic assembly + RAM/OSEG + O-05 double-read audit.',
        }
        results.append(result)
        print(json.dumps(result), flush=True)
    (work / 'preserved_assembly.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    assert all(not item['changed'] for item in results), results


if __name__ == '__main__':
    main()
