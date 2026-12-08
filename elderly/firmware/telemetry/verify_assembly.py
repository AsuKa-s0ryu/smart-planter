"""Audit linked RAM/OSEG bounds (FW-NEW-02), FW-NEW-01 guard order, ljmp stack, untouched funcs & EA-off time."""
from pathlib import Path
import argparse
import hashlib
import json
import re

from build import CTRL_H, ROOT, STEM, WORK, addresses, linked_movx
from generate import derive

UNCHANGED = ['now', 'delay_counts', 'lcd_put', 'lcd_init', 'line_send', 'dec3',
             'adc_send', 'one_wait_500', 'one_reset', 'one_read_bit', 'one_write', 'temp_step',
             'control_init', 'control_stop', 'control_allowed', 'control_start', 'control_ack',
             'two', 'setting_get', 'keys', 'clock_second']


def functions(asm):
    result = {}
    matches = list(re.finditer(r'^;\s*function (\w+)\s*$', asm, re.M))
    for i, m in enumerate(matches):
        body = asm[m.end():matches[i + 1].start() if i + 1 < len(matches) else len(asm)]
        body = body[body.index('_' + m[1] + ':'):]
        body = body.split('\n\t.area')[0]
        code = []
        for line in body.splitlines():
            line = line.split(';')[0].strip()
            if not line or '=' in line:
                continue
            line = re.sub(r'_(\d+)_(\d+)(?=\W|$)', '_N_N', line)
            code.append(re.sub(r'\s+', ' ', line))
        result[m[1]] = code
    return result


def _map_area(mapping, area):
    m = re.search(rf'^{area}\s+([0-9A-F]{{8}})\s+([0-9A-F]{{8}})\s+=', mapping, re.M)
    if m:
        return int(m[1], 16), int(m[2], 16)
    s = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+s_{area}\b', mapping, re.M)
    l = re.search(rf'^C:\s+([0-9A-F]{{8}})\s+l_{area}\b', mapping, re.M)
    return (int(s[1], 16) if s else 0, int(l[1], 16) if l else 0)


def memory_audit(rst, mapping, mem_text=''):
    reserved = set(range(11, 32))
    actual = {}
    area = ''
    pending = ''
    allocations = []
    for line in rst.splitlines():
        m = re.search(r'\.area\s+(\w+)', line)
        if m:
            area = m[1]
        m = re.match(r'\s*([0-9A-F]{6})\s+\d+\s+(\w+):', line)
        if m:
            pending = m[2]
        m = re.match(r'\s*([0-9A-F]{6})\s+\d+\s+(?:\w+:\s*)?\.ds\s+(\d+)', line)
        if m and area in ('REG_BANK_0', 'REG_BANK_1', 'REG_BANK_2', 'REG_BANK_3', 'DSEG', 'OSEG', 'ISEG'):
            start = int(m[1], 16)
            size = int(m[2])
            cells = set(range(start, start + size))
            assert not (cells & reserved), (area, pending, start, size)
            allocations.append({'area': area, 'name': pending, 'start': start, 'size': size})
            actual.setdefault(area, set()).update(cells)
    assert re.search(r'_tm_state\s*=\s*0x000b', rst)

    # FW-NEW-02: Enforce LINKER .map bounds directly so linked library OSEG/DSEG can NEVER collide with 0x0B..0x1F!
    oseg_start, oseg_len = _map_area(mapping, 'OSEG')
    bseg_start, bseg_len = _map_area(mapping, 'BSEG_BYTES')
    iseg_start, iseg_len = _map_area(mapping, 'ISEG')
    sseg_start, sseg_len = _map_area(mapping, 'SSEG')
    assert oseg_start == 0x08 and oseg_start + oseg_len <= 0x0B, f'Linked OSEG overlaps 0x0B: {oseg_start:#x}+{oseg_len}'
    assert bseg_start == 0x20 and bseg_len == 1, f'Unexpected BSEG_BYTES: {bseg_start:#x}+{bseg_len}'
    for zero_area in ('REG_BANK_1', 'REG_BANK_2', 'REG_BANK_3', 'BIT_BANK', 'IABS', 'XSEG', 'PSEG', 'XISEG', 'XINIT'):
        _, zlen = _map_area(mapping, zero_area)
        assert zlen == 0, f'Area {zero_area} must be 0, got {zlen}'
    assert iseg_start + iseg_len <= sseg_start, f'ISEG {iseg_start:#x}+{iseg_len} overlaps SSEG {sseg_start:#x}'
    if mem_text:
        m0 = re.search(r'^0x00:\|(.+)\|$', mem_text, re.M)
        m1 = re.search(r'^0x10:\|(.+)\|$', mem_text, re.M)
        assert m0 and m1
        cells = m0[1].split('|') + m1[1].split('|')
        assert all(c == ' ' for c in cells[0x0b:0x20]), f'0x0B..0x1F occupied in .mem: {cells[0x0b:0x20]}'

    assert actual['REG_BANK_0'] == set(range(8))
    assert min(actual['DSEG']) >= 0x21 and max(actual['DSEG']) < 128
    assert min(actual['ISEG']) > max(actual['DSEG'])
    return {
        'reserved_state_start': '0x0b', 'reserved_state_end': '0x1f', 'reserved_state_bytes': 21,
        'linked_oseg_start': hex(oseg_start), 'linked_oseg_bytes': oseg_len,
        'linked_oseg_margin_before_0x0b': 0x0B - (oseg_start + oseg_len),
        'register_bank_bytes': len(actual['REG_BANK_0']),
        'allocated_data_bytes': len(actual['DSEG']),
        'idata_bytes': iseg_len,
        'sseg_start': hex(sseg_start), 'stack_bytes': 256 - sseg_start,
        'bit_ram_bytes': bseg_len,
        'allocations': allocations,
    }


def audit_guard_barrier_order(name, code_lines):
    """FW-NEW-01: Strictly prove tm_guard is read BEFORE _ticks and compared AGAIN AFTER _ticks!"""
    guard_pat = re.compile(r'\(_tm_state \+ 0x0006\)')
    ticks_pat = re.compile(r'\b_ticks\b')
    guard_idxs = [i for i, ln in enumerate(code_lines) if guard_pat.search(ln)]
    ticks_idxs = [i for i, ln in enumerate(code_lines) if ticks_pat.search(ln)]
    assert ticks_idxs, f'{name}: missing _ticks read'
    first_tick = min(ticks_idxs)
    last_tick = max(ticks_idxs)
    pre_guards = [i for i in guard_idxs if i < first_tick]
    post_guards = [i for i in guard_idxs if i > last_tick]
    assert pre_guards, f'{name}: tm_guard pre-read was optimized away before _ticks! code={code_lines}'
    assert post_guards, f'{name}: tm_guard post-compare missing after _ticks! code={code_lines}'
    # Also verify post-compare does NOT compare (_tm_state + 0x0006) against itself!
    for idx in post_guards:
        if idx > 0 and 'cjne' in code_lines[idx] and guard_pat.search(code_lines[idx - 1]):
            raise AssertionError(f'{name}: self-comparison bug detected at {code_lines[idx-1:idx+1]}')
    return {'pre_guard_line_idx': pre_guards[0], 'first_tick_idx': first_tick, 'post_guard_line_idx': post_guards[0]}


def ea_cycles(rst, function):
    start = re.search(r'^\s*[0-9A-F]{6}\s+\d+ _' + function + r':$', rst, re.M).end()
    end = re.search(r'^\s*[0-9A-F]{6}\s+\d+ _\w+:$', rst[start:], re.M)
    body = rst[start:start + end.start()] if end else rst[start:]
    groups = []; current = None
    for line in body.splitlines():
        m = re.search(r'\[(\d+)\]\s+\d+\s+(.+)', line)
        if not m:
            continue
        ins = m[2].strip()
        if re.match(r'clr\s+_EA$', ins):
            current = []
        if current is not None:
            current.append((int(m[1]), ins))
            if re.match(r'setb\s+_EA$', ins):
                assert not any(re.match(r'(lcall|acall|sjmp|ljmp)\b', x) for _, x in current)
                groups.append({'machine_cycles_upper': sum(c for c, _ in current) // 12,
                               'instructions': len(current), 'body': [x for _, x in current]})
                current = None
    return groups


def stack_inspection(funcs):
    """FW-NEW-02: Follow BOTH lcall AND ljmp tail-calls to internal module functions."""
    local = {}; calls = {}
    for name, code in funcs.items():
        depth = peak = 0; sites = []
        for ins in code:
            if ins.startswith('push '):
                depth += 1; peak = max(peak, depth)
            elif ins.startswith('pop '):
                depth -= 1
            elif ins.startswith('lcall '):
                sites.append((depth, 2, ins.split()[-1].lstrip('_')))
            elif ins.startswith('ljmp _'):
                target = ins.split()[-1].lstrip('_')
                if target in funcs and target != name:
                    sites.append((depth, 0, target))
        local[name] = peak; calls[name] = sites

    def walk(name, path):
        if name in path:
            return (0, path + [name, 'RECURSION'])
        best = (local.get(name, 0), path + [name])
        for depth, ret_bytes, callee in calls.get(name, []):
            cost, chain = walk(callee, path + [name])
            candidate = depth + ret_bytes + cost
            if candidate > best[0]:
                best = (candidate, chain)
        return best

    count, path = walk('main', [])
    return {
        'inspected_foreground_call_save_bytes': count, 'inspected_path': path,
        'startup_return_bytes': 2, 'timer2_hardware_and_saved_bytes': 2 + local.get('timer2_isr', 0),
        'includes_ljmp_tail_calls': True,
        'scope': 'Source-module call-save + ljmp tail-call inspection; linked library internals and all CFG paths not formally bounded.',
    }


def adc_critical_change(before, after):
    def window(code):
        return code[code.index('clr _EA'):code.index('setb _EA') + 1]
    old, new = window(before), window(after)
    rename = {0: 3, 1: 4, 2: 5, 3: 6, 4: 7}
    def canonical(code, original):
        result = []
        for ins in code:
            if ins.startswith(('push ', 'pop ')):
                continue
            if original:
                ins = re.sub(r'\b(ar|r)([0-7])\b', lambda m: m[1] + str(rename.get(int(m[2]), int(m[2]))), ins)
            result.append(ins)
        return result
    assert canonical(old, True) == canonical(new, False), 'ADC critical logic changed beyond register-save optimization'
    return {'non_save_critical_instructions_identical_after_register_renaming': True}


def internal_startup_audit(directory, rst, mapping):
    memory = addresses(directory / (STEM + '.ihx'))
    def sym(name):
        return int(re.search(r'C:\s+([0-9A-F]{8})\s+' + re.escape(name) + r'\s', mapping)[1], 16)
    clear = sym('__mcs51_genRAMCLEAR')
    startup = sym('__sdcc_gsinit_startup')
    sseg_start, _ = _map_area(mapping, 'SSEG')
    expected_sp = bytes([0x75, 0x81, (sseg_start - 1) & 0xff])
    assert bytes(memory[clear + i] for i in range(6)) == bytes.fromhex('e4 78 ff f6 d8 fd')
    assert bytes(memory[startup + i] for i in range(3)) == expected_sp, (bytes(memory[startup + i] for i in range(3)).hex(), expected_sp.hex())
    assert '[ crtclear.rel ]' in mapping and '[ crtstart.rel ]' in mapping
    assert '[ crtxinit.rel ]' not in mapping and '[ crtxclear.rel ]' not in mapping
    return {
        'standard_crtclear_bytes': 'e4 78 ff f6 d8 fd',
        'standard_startup_stack_bytes': expected_sp.hex(' '),
        'no_new_startup_instructions': True,
        'xram_init_and_clear_modules_linked': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=WORK)
    args = parser.parse_args()
    work = args.work.resolve()
    derive()
    results = []
    for tag, freq in [('11M0592', 11059200), ('12MHz', 12000000)]:
        directory = work / ('telemetry_' + tag)
        baseline = work / ('baseline_' + tag)
        asm = (directory / (STEM + '.asm')).read_text()
        rst = (directory / (STEM + '.rst')).read_text()
        mapping = (directory / (STEM + '.map')).read_text()
        mem_text = (directory / (STEM + '.mem')).read_text()
        baseasm = (baseline / 'planter_elderly_v10.asm').read_text()
        baserst = (baseline / 'planter_elderly_v10.rst').read_text()
        f = functions(asm); b = functions(baseasm)
        for name in UNCHANGED:
            assert f[name] == b[name], name
        assert not re.search(r'\b(lcall|acall)\b', '\n'.join(f['timer2_isr']))
        assert not re.search(r'^\s*movx\b', asm, re.M | re.I)
        assert not linked_movx(directory, STEM), 'linked runtime contains MOVX'
        guard_audits = {}
        for name in ('tm_capture', 'tm_event'):
            code = '\n'.join(f[name])
            assert not re.search(r'\b(clr|setb) _EA', code)
            assert '#0x02' in code
            guard_audits[name] = audit_guard_barrier_order(name, f[name])
        current = ea_cycles(rst, 'outputs_apply')
        old = ea_cycles(baserst, 'outputs_apply')
        assert len(current) == len(old) == 2
        delta = [a['machine_cycles_upper'] - b['machine_cycles_upper'] for a, b in zip(current, old)]
        microseconds = [v * 12 / freq * 1e6 for v in delta]
        assert max(microseconds) < 100
        entry = {
            'tag': tag, 'unchanged_functions': UNCHANGED, 'isr_new_calls': 0,
            'ihx_sha256': hashlib.sha256((directory / (STEM + '.ihx')).read_bytes()).hexdigest(),
            'memory': memory_audit(rst, mapping, mem_text),
            'guard_barrier_audit': guard_audits,
            'output_ea_off_original_cycles': [a['machine_cycles_upper'] for a in old],
            'output_ea_off_new_cycles': [a['machine_cycles_upper'] for a in current],
            'output_ea_off_added_cycles': delta, 'output_ea_off_added_us': microseconds,
            'changed_original_function_instructions': sorted(n for n in b if n in f and f[n] != b[n]),
            'explicit_address_space_abi_functions': ['line_set', 'text_at', 'adc_read'],
            'abi_callers_changed': ['render', 'main'],
            'adc_critical_change': adc_critical_change(b['adc_read'], f['adc_read']),
            'internal_startup': internal_startup_audit(directory, rst, mapping),
            'stack_inspection': stack_inspection(f),
        }
        results.append(entry)
        print(json.dumps({k: v for k, v in entry.items() if k != 'memory'}))
    names = ['generate.py', 'telemetry.h', STEM + '.c', CTRL_H, 'runtime.s']
    evidence = {'passed': True, 'source_hashes': {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in names}, 'builds': results}
    (work / 'assembly.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
