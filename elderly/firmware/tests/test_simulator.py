#!/usr/bin/env python3
"""Run linked 8052 machine code. Stall the foreground and check ISR cutoff."""
from pathlib import Path
import re
import subprocess
root=Path(__file__).resolve().parent.parent
for tag,freq in [('11M0592',11059200),('12MHz',12000000)]:
    stem=root/'build'/f'elderly_v10_{tag}'
    listing=stem.with_suffix('.rst').read_text()
    def address(name):
        return int(re.search(r'^\s*([0-9A-F]{6}).* _'+name+r':$',listing,re.M).group(1),16)
    tick=address('ticks');pump=address('pump_left')
    # Modify simulator ROM only; the distributed HEX is never changed.
    commands=f'''break 0x{address('render'):x}
run
dump iram 0x{tick:x} 0x{pump+1:x}
set memory iram 0x{pump:x} 200 0
set memory sfr 0x90 0xf7
set memory rom 0x1f00 0x80 0xfe
pc 0x1f00
step 1300000
dump iram 0x{tick:x} 0x{pump+1:x}
dump sfr 0x90 0x90
state
quit
'''
    result=subprocess.run(['s51','-t','C52','-X',str(freq),'-q','-w','-c','-',str(stem.with_suffix('.ihx'))],
                          input=commands,text=True,capture_output=True,timeout=30,check=True)
    out=result.stdout
    dumps=re.findall(r'^0x'+format(tick,'x')+r'\s+((?:[0-9a-f]{2} ){3}[0-9a-f]{2})',out,re.M|re.I)
    assert len(dumps)==2,out
    values=[bytes.fromhex(x) for x in dumps]
    assert values[0][2:]==b'\x00\x00',out
    final_ticks=int.from_bytes(values[1][:2],'little')
    assert values[1][2:]==b'\x00\x00',out
    ports=re.findall(r'^0x90 P1:\s+0b[01]+ 0x([0-9a-f]{2})',out,re.M|re.I)
    assert int(ports[-1],16)&8,out
    seconds=float(re.search(r'Total time since last reset= ([0-9.]+)',out).group(1))
    assert abs(seconds*100-final_ticks)<2,(tag,seconds,final_ticks)
    stack=int(re.search(r'Most value of stack pointer= 0x([0-9a-f]+)',out,re.I).group(1),16)
    assert stack<0x100
    print(f'{tag}: actual 8052 boot PASS; blocked foreground pump cutoff PASS; ticks={final_ticks}, sim={seconds:.4f}s, observed max SP=0x{stack:02x}')
print('ALL MACHINE-CODE SMOKE TESTS PASS (no real peripherals simulated)')
