"""Real linked 8052 UART RX/IRQ/ACK/state, Timer0 cutoff and stack probes."""
from pathlib import Path
import argparse
import json
import re
import subprocess

ROOT=Path(__file__).resolve().parent
STEM='planter_office_v27_remote'

def crc8(data):
    crc=0
    for value in data:
        crc^=value
        for _ in range(8):
            crc=((crc<<1)^(7 if crc&128 else 0))&255
    return crc

def command(seq,key,ctx):
    body=bytes((seq,key,ctx))
    return b'\xc6'+body+bytes((crc8(body),))

def packets(data):
    result=[]
    while data:
        if data.startswith(b'\xa5\x5a\x11\x24'):
            assert len(data)>=42 and crc8(data[2:41])==data[41],data.hex()
            result.append(('status',data[:42]));data=data[42:]
        elif data[0]==0xd6:
            assert len(data)>=7 and crc8(data[1:6])==data[6],data.hex()
            result.append(('ack',data[:7]));data=data[7:]
        else:
            raise AssertionError('UART frame interleaving or unknown byte: '+data[:50].hex())
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--s51',default=r'D:\Codex\tools\sdcc-office\portable\sdcc\bin\s51.exe')
    args=p.parse_args();results=[]
    for freq,tag in ((11059200,'11M0592'),(12000000,'12MHz')):
        directory=args.work/('telemetry_'+tag)
        listing=(directory/(STEM+'.rst')).read_text()
        def address(name):
            m=re.search(r'^\s*([0-9A-F]{6}).* _'+name+r':$',listing,re.M)
            assert m,name
            return int(m[1],16)
        def run(script,name,uart=False):
            cli=[args.s51,'-t','C52','-X',str(freq),'-q','-w']
            if uart:
                (directory/(name+'.bin')).write_bytes(b'')
                cli+=['-S','uart=0,out='+name+'.bin']
            cli+=['-c','-',STEM+'.ihx']
            r=subprocess.run(cli,input=script,text=True,encoding='utf-8',errors='replace',capture_output=True,cwd=directory,timeout=55,check=True)
            log=r.stdout+r.stderr;(directory/(name+'.log')).write_text(log,encoding='utf-8')
            assert not re.search('stack overflow|invalid instruction',log,re.I),log
            return log
        boot=f'break 0x{address("render"):x}\nrun\ndelete\n'
        sentinel='set memory iram 0xf8 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5 0xa5\n'
        script=boot+sentinel+'set hardware uart[0] raw 1\n'
        seqs=[(1,0,0),(2,4,0),(3,3,8),(4,1,88),(5,3,88),(6,1,96),(7,4,96),(7,4,8),(8,1,96),(9,1,8)]
        for i,values in enumerate(seqs):
            filename=f'cmd_{i:02}.bin';(directory/filename).write_bytes(command(*values))
            if i==9: script+='step 350000\nset memory sfr 0xa0 0xfd\n'
            # Leave time for the slow 2400-baud status+ACK pair to finish.
            # Replacing the UART input file early would correctly drop a new
            # request while rx_lock freezes the preceding ACK buffer.
            script+=f'set hardware uart[0] in "{filename}"\nstep 350000\n'
        script+='set memory sfr 0xa0 0xff\nstep 350000\n'
        (directory/'flood.bin').write_bytes(bytes((0xaa,))*120)
        script+='set hardware uart[0] in "flood.bin"\nstep 1200000\n'
        (directory/'query_after_flood.bin').write_bytes(command(10,0,0))
        script+='set hardware uart[0] in "query_after_flood.bin"\nstep 700000\n'
        script+='dump iram 0xf8 0xff\nstate\nquit\n'
        log=run(script,'sim_remote_uart',True)
        data=(directory/'sim_remote_uart.bin').read_bytes()
        # Windows uCsim opens its UART output through the CRT text stream:
        # each emitted LF becomes CR/LF. Undo only that reversible expansion.
        data=data.replace(b'\r\n',b'\n')
        # Simulation may end during the next status frame: retain only complete
        # prefix for parsing, and report truncation separately from firmware CRC.
        cut=len(data)
        for i in range(max(0,len(data)-41),len(data)):
            if data[i:i+4]==b'\xa5\x5a\x11\x24' and len(data)-i<42:cut=i;break
        decoded=packets(data[:cut]);acks=[v for k,v in decoded if k=='ack'];status=[v for k,v in decoded if k=='status']
        expected=[(1,0,0,0,0),(2,4,8,0,0),(3,3,88,12,0),(4,1,88,13,0),(5,3,96,13,0),(6,1,96,13,1),(7,4,8,0,0),(7,28,8,0,0),(8,9,8,0,0)]
        assert len(acks)==11,[(list(v)) for v in acks]
        assert [tuple(v[1:6]) for v in acks[:9]]==expected,[(list(v)) for v in acks]
        assert acks[9][1]==9 and acks[9][2]==17,acks[9].hex()
        assert acks[10][1]==10 and acks[10][2]==0,acks[10].hex()
        assert len(status)>=3
        gaps=[int.from_bytes(b[39:41],'little')-int.from_bytes(a[39:41],'little') for a,b in zip(status,status[1:])]
        assert all(100<=v<=104 for v in gaps),gaps
        def check_sentinel(text):
            m=re.findall(r'^0xf8\s+((?:[0-9a-f]{2}\s+){7}[0-9a-f]{2})',text,re.M|re.I)
            assert m and m[-1].lower().split()==['a5']*8,text
        check_sentinel(log)
        # Pump remains disconnected in real user setup. This simulator probe
        # independently proves Timer0 cutoff with foreground completely stopped.
        pump=address('pump_left')
        cutoff=run(boot+sentinel+f'set memory iram 0x{pump:x} 200 0\nset memory sfr 0x90 0xf7\n'
            'set memory rom 0x3000 0x80 0xfe\npc 0x3000\nstep 1500000\n'+
            f'dump iram 0x{pump:x} 0x{pump+1:x}\ndump sfr 0x90 0x90\ndump iram 0xf8 0xff\nstate\nquit\n','sim_pump_cutoff')
        m=re.findall(r'^0x'+format(pump,'x')+r'\s+([0-9a-f]{2})\s+([0-9a-f]{2})',cutoff,re.M|re.I)
        assert m[-1]==('00','00'),cutoff
        ports=re.findall(r'^0x90 P1:\s+0b[01]+ 0x([0-9a-f]{2})',cutoff,re.M|re.I)
        assert ports and int(ports[-1],16)&8,cutoff
        check_sentinel(cutoff)
        # Execute deep EEPROM journal path with simultaneous interrupt-driven
        # UART traffic, including Timer0 preemption above serial priority.
        nv=address('nv_save')
        deep=run(boot+sentinel+'set hardware uart[0] raw 1\nset hardware uart[0] in "flood.bin"\n'+
            f'set memory rom 0x3000 0x12 {(nv>>8)&255} {nv&255} 0x80 0xfe\npc 0x3000\nstep 1200000\n'
            'dump iram 0xf8 0xff\nstate\nquit\n','sim_nv_uart_stack')
        check_sentinel(deep)
        stack=[int(v,16) for text in (log,cutoff,deep) for v in re.findall(r'Most value of stack pointer= 0x([0-9a-f]+)',text,re.I)]
        assert len(stack)==3 and max(stack)<0xf8,stack
        report={'tag':tag,'frequency':freq,'commands_acked':len(acks),'status_frames':len(status),
                'acks':[v.hex() for v in acks],'status_tick_gaps':gaps,'timer0_cutoff':'PASS',
                'nv_save_under_uart_interrupts':'PASS','stack_start':'0xd0','stack_available':48,
                'highest_sp_observed':hex(max(stack)),'headroom_to_0xff':255-max(stack),
                'stack_scope':'Executed boot, UART RX/TX, clock draft/cancel, duplicate/stale/busy, flood, cutoff, NV fault paths; not a formal all-path bound.'}
        results.append(report);print(json.dumps(report),flush=True)
    (args.work/'simulation.json').write_text(json.dumps(results,indent=2),encoding='utf-8')

if __name__=='__main__':main()
