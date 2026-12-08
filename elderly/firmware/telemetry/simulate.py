"""Execute actual C52 V1.0.4 images; independently decode wire fields, 2-slot FIFO, and ISR mailbox."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess

from build import CTRL_H, ROOT, STEM, WORK, addresses

S51 = Path(r'D:\Codex\tools\sdcc-office\portable\sdcc\bin\s51.exe')
LENGTHS = {1: 32, 2: 27, 3: 11, 4: 19}


def crc8(raw):
    crc = 0
    for v in raw:
        crc ^= v
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return crc


def decode(raw):
    assert crc8(b'123456789') == 0xf4
    packets = []; offset = 0
    while len(raw) - offset >= 6:
        assert raw[offset:offset + 3] == b'\xa5\x5a\x21', (offset, raw[offset:offset + 8].hex())
        size = raw[offset + 3]
        if len(raw) - offset < size + 6:
            break
        frame = raw[offset:offset + size + 6]; p = frame[5:-1]
        assert p[0] in LENGTHS and LENGTHS[p[0]] == size
        assert crc8(frame[2:-1]) == frame[-1]
        if packets:
            assert (frame[4] - packets[-1]['seq']) & 255 == 1
        packets.append({'type': p[0], 'seq': frame[4], 'payload': p})
        offset += len(frame)
    return packets


def u16(p, at): return int.from_bytes(p[at:at + 2], 'little')
def u32(p, at): return int.from_bytes(p[at:at + 4], 'little')


def validate_fields(packets, profile):
    bytype = {t: [x['payload'] for x in packets if x['type'] == t] for t in LENGTHS}
    assert all(bytype.values()), {t: len(p) for t, p in bytype.items()}
    for p in bytype[2]:
        assert p[1] == 0 and p[2:9] == bytes([12, 32, 5, 10, 180, 130, 1])
        assert (u16(p, 9), u16(p, 11), u16(p, 13)) == (250, 3000, 1000)
        assert p[15:23] == bytes([3, 5, 32, 1, 0, 4, profile, 0])
    for p in bytype[1]:
        assert not (p[2] & 1) and not u16(p, 14) and p[10] == 0
        # FW-NEW-04: Boot status before any watering reports stop_code == 0!
        assert p[11] == 0, f'Expected boot stop_code=0, got {p[11]}'
        assert p[24] == 0 and p[25] <= 23 and p[26] <= 59 and p[27] <= 59 and not (p[31] & 224)
    for p in bytype[4]:
        assert not (p[1] & 128) and p[2] == 0
        assert bool(p[1] & 32) == (u16(p, 7) > 250)
        assert bool(p[1] & 64) == (u16(p, 9) > 250)
        if not (p[1] & 1): assert u16(p, 11) == u16(p, 13) == 65535
        if not (p[1] & 2): assert u16(p, 15) == u16(p, 17) == 65535
    events = bytype[3]
    assert any((p[1] & 63) == 22 and p[2] == 3 for p in events)
    ticks = [u32(p, 18) for p in bytype[1]]
    assert all(100 <= b - a <= 110 for a, b in zip(ticks, ticks[1:])), ticks
    return {str(t): len(p) for t, p in bytype.items()}, ticks


def symbol(listing, name):
    return int(re.search(r'^\s*([0-9A-F]{6})\s+\d+ _' + name + r':$', listing, re.M)[1], 16)


def dump_commands(address, size):
    return f'dump iram 0x{address:x} 0x{address+size-1:x}\n'


def dump_bytes(log, address, size):
    values = []
    for line in log.splitlines():
        m = re.match(r'^0x([0-9a-f]+)\s+((?:[0-9a-f]{2}\s+)+)', line, re.I)
        if m and int(m[1], 16) == address:
            values.append(bytes.fromhex(m[2])[:size])
    assert values and len(values[-1]) == size, (address, size, log)
    return values[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--s51', type=Path, default=S51)
    parser.add_argument('--work', type=Path, default=WORK)
    args = parser.parse_args()
    work = args.work.resolve()
    results = []
    for freq, tag in [(11059200, '11M0592'), (12000000, '12MHz')]:
        directory = work / ('telemetry_' + tag)
        listing = (directory / (STEM + '.rst')).read_text()
        image = directory / (STEM + '.ihx')
        assert max(addresses(image)) < 8192
        get = lambda n: symbol(listing, n)
        state = 0x0b; tick = get('ticks'); pump = get('pump_left'); slot = get('tm_slot'); qaddr = get('tm_q'); core = get('c')

        def run(commands, name, uart=False):
            target = directory / (name + '.bin')
            if target.exists():
                target.write_bytes(b'')
            cmd = [str(args.s51), '-t', 'C52', '-X', str(freq), '-q', '-w']
            if uart:
                cmd += ['-S', 'uart=0,out=' + target.name + ',raw']
            cmd += ['-c', '-', image.name]
            completed = subprocess.run(cmd, input=commands, cwd=directory, text=True, capture_output=True, timeout=55, check=True)
            log = completed.stdout + completed.stderr
            (directory / (name + '.log')).write_text(log, encoding='utf-8')
            return log, target.read_bytes() if uart else b''

        boot = f'break 0x{get("render"):x}\nrun\ndelete\n'
        marker = bytes.fromhex('de ad be ef 0a 0d 0d 0a 0d 01 a5 5a')
        stub = []
        for value in marker:
            stub += [0x30, 0x99, 0xfd, 0xc2, 0x99, 0x75, 0x99, value]
        stub += [0x80, 0xfe]
        calibration = boot + 'set memory rom 0x3000 ' + ' '.join(hex(x) for x in stub) + '\npc 0x3000\nstep 200000\nquit\n'
        _, transport = run(calibration, 'sim_transport_calibration', True)
        expected = marker
        if transport.endswith(expected):
            translation = 'binary'
        else:
            assert transport.endswith(expected.replace(b'\n', b'\r\n')), transport.hex()
            translation = 'windows_crt_lf_to_crlf'

        def wire_bytes(raw):
            return raw.replace(b'\r\n', b'\n') if translation != 'binary' else raw

        log, wire = run(boot + 'step 3500000\nstate\nquit\n', 'sim_uart', True)
        wire = wire_bytes(wire)
        (directory / 'sim_uart.wire').write_bytes(wire)
        frames = decode(wire)
        counts, ticks = validate_fields(frames, 1 if freq == 11059200 else 0)
        stacks = [int(v, 16) for v in re.findall(r'Most value of stack pointer= 0x([0-9a-f]+)', log, re.I)]
        cut_results = []
        # Test BOTH 2-slot paired START+cutoff (queue had START in slot 0 -> cutoff lands in slot 1, ZERO loss!)
        # AND truly full 2-slot queue (both slots occupied -> cutoff counted in lost=1)!
        for full_2slots in (False, True):
            stub = [0x12, get('control_manual') >> 8, get('control_manual') & 255,
                    0x12, get('outputs_apply') >> 8, get('outputs_apply') & 255, 0x80, 0xfe]
            setup = boot + f'set memory iram 0x{core+7:x} 1 1 1 0\nset memory iram 0x{core+2:x} 2\n'
            setup += f'set memory iram 0x{qaddr:x} 0\nset memory sfr 0x82 0\nset memory sfr 0x83 0\n'
            setup += 'set memory rom 0x3000 ' + ' '.join(hex(x) for x in stub) + '\nbreak 0x3006\npc 0x3000\nrun\ndelete\n'
            setup += dump_commands(tick, 2) + dump_commands(slot, 8)
            if full_2slots:
                # Simulate 2nd slot also occupied (count=2 -> tm_q=0x20) before Timer2 cutoff!
                setup += f'set memory iram 0x{qaddr:x} 0x20\n'
            # When full_2slots=False, keep START in slot 0 (tm_q=0x10) so cutoff MUST fit in slot 1 with ZERO loss!
            setup += 'step 1500000\n' + dump_commands(pump, 2) + dump_commands(state + 2, 5) + dump_commands(state + 7, 1) + dump_commands(tick, 2) + 'dump sfr 0x90 0x90\nstate\n'
            setup += f'pc 0x{get("render"):x}\nstep 2600000\n' + dump_commands(state + 7, 1) + dump_commands(state + 9, 4) + 'state\nquit\n'
            clog, cwire = run(setup, 'sim_cutoff_' + ('full2' if full_2slots else 'paired_fifo'), True)
            assert dump_bytes(clog, pump, 2) == b'\0\0'
            cutoff = int.from_bytes(dump_bytes(clog, state + 2, 5)[:4], 'little')
            ports = re.findall(r'^0x90 P1:\s+0b[01]+ 0x([0-9a-f]{2})', clog, re.M | re.I)
            assert ports and int(ports[0], 16) & 8
            assert dump_bytes(clog, state + 7, 1) == b'\0'
            published = re.findall(r'^0x' + format(state + 7, 'x') + r'\s+([0-9a-f]{2})', clog, re.M | re.I)
            assert [int(x, 16) for x in published] == [2 | 64, 0], published
            records = decode(wire_bytes(cwire))
            starts = [p['payload'] for p in records if p['type'] == 3 and (p['payload'][1] & 63) == 1]
            stops = [p['payload'] for p in records if p['type'] == 3 and (p['payload'][1] & 63) == 2]
            start = int.from_bytes(dump_bytes(clog, slot, 8)[:4], 'little')
            assert (cutoff - start) & 0xffffffff == 200, (start, cutoff)
            counters = dump_bytes(clog, state + 9, 4); lost = u16(counters, 2)
            if full_2slots:
                assert not stops and lost == 1
            else:
                # E-06 WIN: BOTH manual START and Timer2 cutoff STOP emitted cleanly with lost == 0!
                assert len(starts) == 1 and len(stops) == 1
                assert stops[0][1] == (2 | 64) and stops[0][2] == 0
                assert u32(stops[0], 5) == cutoff and lost == 0
            stacks += [int(v, 16) for v in re.findall(r'Most value of stack pointer= 0x([0-9a-f]+)', clog, re.I)]
            cut_results.append({
                'event_fifo_full_2slots': full_2slots, 'start_tick': start, 'cutoff_tick': cutoff,
                'deadline_ticks': 200, 'start_frames': len(starts), 'stop_frames': len(stops),
                'lost_events': lost, 'mailbox_consumed': True,
            })
        assert stacks and max(stacks) <= 0xef
        entry = {
            'tag': tag, 'frequency': freq, 'ihx_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
            'frames_by_type': counts, 'status_capture_ticks': ticks, 'cutoff_cases': cut_results,
            'simulator_file_transport': translation, 'calibration_uart_bytes': expected.hex(),
            'calibration_file_bytes': transport.hex(),
            'observed_max_sp': hex(max(stacks)), 'observed_headroom_bytes': 255 - max(stacks),
            'test_loop_rom': '0x3000 (simulator only, outside delivered 8KB)',
            'scope': 'Actual machine code boot, UART, fault, 2-slot paired START+cutoff FIFO and full-FIFO loss paths.',
        }
        results.append(entry)
        print(json.dumps(entry), flush=True)
    host = decode((work / 'host/host_uart.bin').read_bytes())
    assert {p['type'] for p in host} == set(LENGTHS)
    assert any(p['seq'] == 255 for p in host) and any(p['seq'] == 0 for p in host)
    for packet in host:
        p = packet['payload']
        if packet['type'] == 1:
            assert int.from_bytes(p[4:6], 'little', signed=True) == -880 and u32(p, 18) >> 16 == 0x1234
    names = ['generate.py', 'telemetry.h', STEM + '.c', CTRL_H, 'runtime.s']
    evidence = {
        'passed': True,
        'source_hashes': {n: hashlib.sha256((ROOT / n).read_bytes()).hexdigest() for n in names},
        'builds': results, 'host_wire_frames_independently_decoded': len(host),
    }
    (work / 'simulation.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
