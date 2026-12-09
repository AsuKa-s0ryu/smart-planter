"""Execute linked 8052 RX/ACK/menu, telemetry, pump cutoff, stack and math paths."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess

from build import ROOT, STEM, WORK, SDCC, source_hashes


def crc8(data):
    crc = 0
    for v in data:
        crc ^= v
        for _ in range(8):
            crc = ((crc << 1) ^ (7 if crc & 128 else 0)) & 255
    return crc


def command(seq, key, ctx=0, value=0):
    body = bytes((seq, key, ctx, value))
    return b'\xc7'+body+bytes((crc8(body),))


def decode(data):
    records = []
    while data:
        if data.startswith(b'\xa5\x5a\x21'):
            if len(data) < 5 or len(data) < data[3]+6:
                break
            size = data[3]+6
            raw = data[:size]
            assert crc8(raw[2:-1]) == raw[-1], raw.hex()
            assert {1:32, 2:27, 3:11, 4:19}[raw[5]] == raw[3]
            records.append(('telemetry', raw))
        elif data[0] == 0xd7:
            if len(data) < 7:
                break
            size, raw = 7, data[:7]
            assert crc8(raw[1:6]) == raw[6] and raw[5] == 0x25, raw.hex()
            records.append(('ack', raw))
        elif data in (b'\xa5', b'\xa5\x5a'):
            break
        else:
            raise AssertionError('Interleaved/corrupt UART output: '+data[:40].hex())
        data = data[size:]
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--s51', type=Path, default=SDCC.with_name('s51.exe'))
    args = p.parse_args()
    results, fixtures = [], {}
    for freq, tag in ((11059200, '11M0592'), (12000000, '12MHz')):
        d = args.work / ('remote_'+tag)
        listing = (d/(STEM+'.rst')).read_text()
        def addr(name):
            m = re.search(r'^\s*([0-9A-F]{6}).* _'+re.escape(name)+r':$', listing, re.M)
            assert m, name
            return int(m[1], 16)
        def run(script, name, uart=False):
            cli = [str(args.s51), '-t', 'C52', '-X', str(freq), '-q', '-w']
            if uart:
                (d/(name+'.bin')).write_bytes(b'')
                cli += ['-S', 'uart=0,out='+name+'.bin,raw']
            r = subprocess.run(cli+['-c', '-', STEM+'.ihx'], cwd=d, input=script,
                               text=True, capture_output=True, timeout=55, check=True)
            log = r.stdout+r.stderr
            (d/(name+'.log')).write_text(log, encoding='utf-8')
            assert not re.search('stack overflow|invalid instruction', log, re.I), log
            return log
        boot = f'break 0x{addr("render"):x}\nrun\ndelete\n'
        sentinel = 'set memory iram 0xf8 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5\n'
        cases = [(1,0,0,0), (2,5,0,0), (3,3,16,0), (4,2,88,12),
                 (5,3,88,12), (6,3,88,11), (7,3,88,11), (6,1,16,0),
                 (8,4,16,0), (9,2,0,0), (10,3,8,0), (11,6,10,0), (12,1,10,0)]
        script = boot+sentinel+'set hardware uart[0] raw 1\n'
        for i, values in enumerate(cases):
            name = f'cmd_{i:02}.bin'
            (d/name).write_bytes(command(*values))
            script += f'set hardware uart[0] in "{name}"\nstep 400000\n'
        (d/'flood.bin').write_bytes(b'\xc6\x00\xff\x55'*80)
        script += 'set hardware uart[0] in "flood.bin"\nstep 1600000\n'
        (d/'query.bin').write_bytes(command(14,0))
        script += 'set hardware uart[0] in "query.bin"\nstep 600000\n'
        (d/'busy.bin').write_bytes(command(15,3,10))
        script += 'set memory sfr 0xa0 0xfd\nstep 350000\nset hardware uart[0] in "busy.bin"\nstep 600000\ndump iram 0xf8 0xff\nstate\nquit\n'
        log = run(script, 'remote_uart', True)
        wire = (d/'remote_uart.bin').read_bytes().replace(b'\r\n', b'\n')
        records = decode(wire)
        acks = [raw for kind, raw in records if kind == 'ack']
        expected = [(1,0,0,0), (2,5,16,0), (3,3,88,12), (4,2,88,11),
                    (5,11,88,11), (6,3,16,0), (7,11,16,0), (6,25,16,0),
                    (8,4,0,0), (9,2,8,0), (10,3,10,0), (11,6,10,0), (12,1,10,0), (14,0,10,0), (15,19,10,0)]
        assert [tuple(raw[1:5]) for raw in acks] == expected, [raw.hex() for raw in acks]
        telemetry = [raw for kind, raw in records if kind == 'telemetry']
        assert {raw[5] for raw in telemetry} == {1,2,3,4}
        assert all(((b[4]-a[4]) & 255) == 1 for a,b in zip(telemetry,telemetry[1:]))
        statuses = [raw[5:-1] for raw in telemetry if raw[5] == 1]
        params = [raw[5:-1] for raw in telemetry if raw[5] == 2]
        assert params[0][20] == 6 and params[0][4] == 3 and params[0][16] == 3  # V1.0.6, default/max 3s
        ticks = [int.from_bytes(raw[18:22], 'little') for raw in statuses]
        assert all(98 <= b-a <= 115 for a,b in zip(ticks,ticks[1:])), ticks
        def check_sentinel(log):
            m = re.findall(r'^0xf8\s+((?:[0-9a-f]{2}\s+){7}[0-9a-f]{2})', log, re.M|re.I)
            assert m and m[-1].lower().split() == ['a5']*8
        check_sentinel(log)
        pump = addr('pump_left')
        cutoff = run(boot+sentinel+f'set memory iram 0x{pump:x} 44 1\nset memory sfr 0x90 0xf7\n'
                     'set memory rom 0x3000 0x80 0xfe\npc 0x3000\nstep 2500000\n'
                     f'dump iram 0x{pump:x} 0x{pump+1:x}\ndump sfr 0x90 0x90\ndump iram 0xf8 0xff\nstate\nquit\n', 'cutoff')
        m = re.findall(r'^0x'+format(pump,'x')+r'\s+([0-9a-f]{2})\s+([0-9a-f]{2})',cutoff,re.M|re.I)
        assert m[-1] == ('00','00')
        ports = re.findall(r'^0x90 P1:\s+0b[01]+ 0x([0-9a-f]{2})',cutoff,re.M|re.I)
        assert ports and int(ports[-1],16)&8
        check_sentinel(cutoff)
        # Native decimal and CRC routines, not their portable C fallbacks.
        math_checks = 0
        # One run can contain many calls; capture three LCD bytes after each.
        math = boot+'set memory sfr 0xa8 0\n'
        ret = 0x3103
        for value in range(256):
            math += f'set memory iram 0x{addr("dec3_PARM_2"):x} {value}\nset memory sfr 0x82 0\n'
            math += f'set memory rom 0x3100 0x12 {addr("dec3")>>8} {addr("dec3")&255} 0x80 0xfe\n'
            math += f'pc 0x3100\nbreak 0x{ret:x}\nrun\ndelete\ndump iram 0x{addr("lcd_line"):x} 0x{addr("lcd_line")+2:x}\n'
        math += 'state\nquit\n'
        math_log = run(math, 'decimal_math')
        values = re.findall(r'0x'+format(addr('lcd_line'),'x')+r'\s{10,}([0-9a-f]{2})\s+([0-9a-f]{2})\s+([0-9a-f]{2})',math_log,re.M|re.I)
        assert len(values) == 256
        for n, row in enumerate(values):
            assert bytes(int(v,16) for v in row) == f'{n:03}'.encode(), (n,row)
            math_checks += 1
        native = boot+'set memory sfr 0xa8 0\n'
        for value in range(256):
            native += f'set memory iram 0x{addr("crc8_byte_PARM_2"):x} {value}\nset memory sfr 0x82 0x5a\n'
            native += f'set memory rom 0x3100 0x12 {addr("crc8_byte")>>8} {addr("crc8_byte")&255} 0x85 0x82 0x7f 0x80 0xfe\n'
            native += 'pc 0x3100\nbreak 0x3106\nrun\ndelete\ndump iram 0x7f 0x7f\n'
        native_log = run(native+'quit\n','crc_math')
        crc_values = re.findall(r'0x7f\s{10,}([0-9a-f]{2})\s',native_log,re.I)
        assert len(crc_values) == 256
        assert [int(v,16) for v in crc_values] == [crc8(bytes((0x5a^v,))) for v in range(256)]
        native = boot+'set memory sfr 0xa8 0\n'
        expected_words = []
        for at in (0,8,14,18,30):
            for word in (0,65535,13,0x0d0a,255,65280,0xabcd,0x1234):
                native += f'set memory iram 0x{addr("tm_put16_PARM_2"):x} {word&255} {word>>8}\nset memory sfr 0x82 {at}\n'
                native += f'set memory rom 0x3100 0x12 {addr("tm_put16")>>8} {addr("tm_put16")&255} 0x80 0xfe\n'
                native += f'pc 0x3100\nbreak 0x3103\nrun\ndelete\ndump iram 0x{addr("tm_tx")+at:x} 0x{addr("tm_tx")+at+1:x}\n'
                expected_words.append((addr('tm_tx')+at,word))
        native += 'quit\n'
        native_log = run(native,'word_math')
        for address in {address for address,_ in expected_words}:
            rows = re.findall(r'0x'+format(address,'x')+r'\s{10,}([0-9a-f]{2})\s+([0-9a-f]{2})',native_log,re.I)
            # At=8 aliases CRC scratch; require two-byte rows only.
            expected = [word for a,word in expected_words if a==address]
            assert [int(lo,16)|(int(hi,16)<<8) for lo,hi in rows] == expected
        stacks = [int(v,16) for text in (log,cutoff) for v in re.findall(r'Most value of stack pointer= 0x([0-9a-f]+)',text,re.I)]
        assert stacks and max(stacks) < 0xf8, stacks
        entry = dict(tag=tag, commands_acked=len(acks), frames=len(telemetry), status_ticks=ticks,
                     ack_hex=[raw.hex() for raw in acks], native_decimal_values=math_checks,
                     native_crc_xor_values=256,native_word_copy_cases=len(expected_words),
                     timer2_cutoff=True, stack_max=hex(max(stacks)), stack_sentinel_intact=True,
                     image_sha256=hashlib.sha256((d/(STEM+'.ihx')).read_bytes()).hexdigest())
        results.append(entry)
        fixtures[tag] = dict(wire_hex=wire.hex(), wire_sha256=hashlib.sha256(wire).hexdigest(), image_sha256=entry['image_sha256'])
        print(json.dumps(entry), flush=True)
    report = dict(passed=True, source_hashes=source_hashes(), builds=results,
                  scope='Linked C52 machine-code execution; sensor electrical behavior and actual Bluetooth hardware untested.')
    (args.work/'simulation.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    (args.work/'MCU_WIRE_V106.json').write_text(json.dumps(dict(builds=fixtures),indent=2),encoding='utf-8')


if __name__ == '__main__':
    main()
