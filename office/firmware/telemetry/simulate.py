"""8052 machine-code UART/ISR smoke tests. No real peripherals or radio."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / 'upper_computer'))
from protocol.frame import StreamParser


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--s51', required=True)
    args = parser.parse_args()
    results = []
    for freq, tag in [(11059200, '11M0592'), (12000000, '12MHz')]:
        directory = ROOT / 'build' / ('telemetry_' + tag)
        listing = (directory / 'planter_office_v25_telemetry.rst').read_text()
        def address(name):
            return int(re.search(r'^\s*([0-9A-F]{6}).* _' + name + r':$', listing, re.M)[1], 16)
        def run(commands, name, uart=False):
            command = [args.s51, '-t', 'C52', '-X', str(freq), '-q', '-w']
            if uart:
                # An existing output must never be mistaken for this run.
                target = directory / 'sim_uart.bin'
                if target.exists():
                    target.write_bytes(b'')
                command += ['-S', 'uart=0,out=sim_uart.bin']
            command += ['-c', '-', 'planter_office_v25_telemetry.ihx']
            result = subprocess.run(command, input=commands, text=True, capture_output=True,
                                    cwd=directory, timeout=45, check=True)
            (directory / (name + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
            return result.stdout

        boot = f'break 0x{address("render"):x}\nrun\ndelete\n'
        uart_log = run(boot + 'step 2600000\nstate\nquit\n', 'sim_uart', True)
        frames = StreamParser()
        packets = frames.feed((directory / 'sim_uart.bin').read_bytes())
        assert len(packets) >= 3, uart_log
        assert not frames.stats.crc_errors and not frames.stats.lost_frames
        tick_gaps = [(b.sample.ticks - a.sample.ticks) & 65535 for a, b in zip(packets, packets[1:])]
        assert all(100 <= gap <= 103 for gap in tick_gaps), tick_gaps
        assert all(not p.sample.demo and not p.sample.pump for p in packets)
        # Patch simulator ROM only at the two unused final bytes of 8KB code.
        # Stop foreground forever; Timer0 must still cut pump power after 2s.
        pump = address('pump_left')
        tick = address('ticks')
        commands = boot + (f'set memory iram 0x{pump:x} 200 0\n'
                           'set memory sfr 0x90 0xf7\n'
                           'set memory rom 0x1ffe 0x80 0xfe\n'
                           'pc 0x1ffe\nstep 1500000\n'
                           f'dump iram 0x{pump:x} 0x{pump+1:x}\n'
                           f'dump iram 0x{tick:x} 0x{tick+1:x}\n'
                           'dump sfr 0x90 0x90\nstate\nquit\n')
        cutoff_log = run(commands, 'sim_pump_cutoff')
        value = re.findall(r'^0x' + format(pump, 'x') + r'\s+([0-9a-f]{2})\s+([0-9a-f]{2})', cutoff_log, re.M | re.I)[-1]
        assert value == ('00', '00'), cutoff_log
        port = re.findall(r'^0x90 P1:\s+0b[01]+ 0x([0-9a-f]{2})', cutoff_log, re.M | re.I)
        assert port and int(port[-1], 16) & 8, cutoff_log
        stacks = [int(v, 16) for text in (uart_log, cutoff_log) for v in re.findall(r'Most value of stack pointer= 0x([0-9a-f]+)', text, re.I)]
        assert len(stacks) == 2 and max(stacks) < 256
        item = {'frequency': freq, 'tag': tag, 'uart_frames': len(packets), 'crc_errors': frames.stats.crc_errors,
                'tick_gaps': tick_gaps, 'blocked_foreground_pump_cutoff': 'PASS',
                'observed_max_sp': hex(max(stacks)), 'stack_scope': 'Only executed boot/UART/fault/cutoff paths, not a proof for all paths'}
        results.append(item)
        print(json.dumps(item), flush=True)
    (ROOT / 'build/simulation.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    print('PASS: both actual 8052 images transmit valid Office frames; foreground stall cannot suppress Timer0 pump cutoff.')


if __name__ == '__main__':
    main()
