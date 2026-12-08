"""8052 machine-code UART/ISR/stack sentinel smoke tests. No real peripherals or radio."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STEM = 'planter_office_v26_telemetry'
sys.path.insert(0, str(ROOT.parents[1] / 'upper_computer'))
from protocol.frame import StreamParser


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--s51', required=True)
    parser.add_argument('--work', type=Path, default=ROOT / 'build')
    args = parser.parse_args()
    work = args.work.resolve()
    results = []
    for freq, tag in [(11059200, '11M0592'), (12000000, '12MHz')]:
        directory = work / ('telemetry_' + tag)
        listing = (directory / (STEM + '.rst')).read_text()
        mem_text = (directory / 'memory.txt').read_text()
        stack_m = re.search(r'Stack starts at: 0x([0-9a-f]+).*?with (\d+) bytes available', mem_text, re.I)
        stack_start = int(stack_m[1], 16)
        stack_avail = int(stack_m[2])

        def address(name):
            return int(re.search(r'^\s*([0-9A-F]{6}).* _' + name + r':$', listing, re.M)[1], 16)

        def run(commands, name, uart=False):
            command = [args.s51, '-t', 'C52', '-X', str(freq), '-q', '-w']
            if uart:
                target = directory / 'sim_uart.bin'
                if target.exists():
                    target.write_bytes(b'')
                command += ['-S', 'uart=0,out=sim_uart.bin']
            command += ['-c', '-', STEM + '.ihx']
            result = subprocess.run(command, input=commands, text=True, capture_output=True,
                                    cwd=directory, timeout=45, check=True)
            (directory / (name + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
            return result.stdout

        boot = f'break 0x{address("render"):x}\nrun\ndelete\n'
        # Paint top 8 stack bytes (0xF8..0xFF) with sentinel 0xA5 to detect wrap/overflow.
        sentinel_cmd = 'set memory iram 0xf8 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5\n'
        uart_log = run(boot + sentinel_cmd + 'step 2600000\ndump iram 0xf8 0xff\nstate\nquit\n', 'sim_uart', True)
        frames = StreamParser()
        packets = frames.feed((directory / 'sim_uart.bin').read_bytes())
        assert len(packets) >= 3, uart_log
        assert not frames.stats.crc_errors and not frames.stats.lost_frames
        tick_gaps = [(b.sample.ticks - a.sample.ticks) & 65535 for a, b in zip(packets, packets[1:])]
        assert all(100 <= gap <= 103 for gap in tick_gaps), tick_gaps
        assert all(not p.sample.demo and not p.sample.pump for p in packets)
        # Verify stack top sentinel bytes remained untouched.
        sent_match = re.findall(r'^0xf8\s+((?:[0-9a-f]{2}\s+){7}[0-9a-f]{2})', uart_log, re.M | re.I)
        assert sent_match and sent_match[-1].lower().split() == ['a5'] * 8, f'Stack sentinel overwritten: {uart_log}'

        # Patch simulator ROM at 0x3000 (well outside 8KB Flash, FW-NEW-06).
        # Stop foreground forever; Timer0 must still cut pump power after 2s.
        pump = address('pump_left')
        tick = address('ticks')
        commands = boot + (f'set memory iram 0x{pump:x} 200 0\n'
                           'set memory sfr 0x90 0xf7\n'
                           'set memory rom 0x3000 0x80 0xfe\n'
                           'pc 0x3000\nstep 1500000\n'
                           f'dump iram 0x{pump:x} 0x{pump+1:x}\n'
                           f'dump iram 0x{tick:x} 0x{tick+1:x}\n'
                           'dump sfr 0x90 0x90\nstate\nquit\n')
        cutoff_log = run(commands, 'sim_pump_cutoff')
        value = re.findall(r'^0x' + format(pump, 'x') + r'\s+([0-9a-f]{2})\s+([0-9a-f]{2})', cutoff_log, re.M | re.I)[-1]
        assert value == ('00', '00'), cutoff_log
        port = re.findall(r'^0x90 P1:\s+0b[01]+ 0x([0-9a-f]{2})', cutoff_log, re.M | re.I)
        assert port and int(port[-1], 16) & 8, cutoff_log

        # Exercise deep nv_save() call path (FW-NEW-05) with sentinel check!
        nv_addr = address('nv_save')
        nv_cmd = (boot + sentinel_cmd +
                  f'set memory rom 0x3000 0x12 {(nv_addr >> 8) & 0xff:#x} {nv_addr & 0xff:#x} 0x80 0xfe\n'
                  'pc 0x3000\nstep 400000\ndump iram 0xf8 0xff\nstate\nquit\n')
        nv_log = run(nv_cmd, 'sim_nv_save_stack')
        nv_sent = re.findall(r'^0xf8\s+((?:[0-9a-f]{2}\s+){7}[0-9a-f]{2})', nv_log, re.M | re.I)
        assert nv_sent and nv_sent[-1].lower().split() == ['a5'] * 8, f'nv_save stack sentinel overwritten: {nv_log}'

        stacks = [int(v, 16) for text in (uart_log, cutoff_log, nv_log)
                  for v in re.findall(r'Most value of stack pointer= 0x([0-9a-f]+)', text, re.I)]
        assert len(stacks) == 3 and max(stacks) < 0xF8
        item = {
            'frequency': freq, 'tag': tag,
            'uart_frames': len(packets), 'crc_errors': frames.stats.crc_errors,
            'tick_gaps': tick_gaps,
            'blocked_foreground_pump_cutoff': 'PASS',
            'nv_save_deep_path_sentinel': 'PASS',
            'stack_start': hex(stack_start), 'stack_available': stack_avail,
            'observed_max_sp': hex(max(stacks)),
            'observed_headroom_bytes': 0xFF - max(stacks),
            'stack_scope': 'Executed boot/UART/fault/cutoff/nv_save paths with 0xF8..0xFF sentinel; not a formal all-path upper bound.',
        }
        results.append(item)
        print(json.dumps(item), flush=True)
    (work / 'simulation.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print('PASS: both actual 8052 V0.2.6 images transmit valid Office frames, enforce Timer0 cutoff, and pass nv_save stack sentinel.')


if __name__ == '__main__':
    main()
