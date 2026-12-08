"""Compile real baseline/derived foreground against deterministic peripheral mocks."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import generate

ROOT = Path(__file__).resolve().parent

def replace_function(source, name, replacement):
    m = re.search(r'(?m)^(?:static )?(?:void|u8|u16) '+name+r'\([^\n]*\)\s*(?:ISR\(\d\))?\s*\{', source)
    assert m, name
    depth = 1
    i = m.end()
    while depth:
        depth += (source[i] == '{') - (source[i] == '}')
        i += 1
    return source[:m.start()] + replacement + source[i:]

def host_source(remote):
    source = generate.generated() if remote else (ROOT.parent/'planter_office_v24.c').read_text(encoding='utf-8')
    source = source.replace('#include <8052.h>', '')
    source = source.replace('#define ISR(n) __interrupt(n)', '#define ISR(n)')
    source = source.replace('#define NOP() __asm nop __endasm', '#define NOP() ((void)0)')
    source = re.sub(r'#define PIN\([^\n]*', '#define PIN(name,port,bit) static unsigned char name', source)
    for name in ('office_control_v21.h','office_editor_v21.h','office_nv_v23.h'):
        source = source.replace(f'#include "../{name}"', (ROOT.parent/name).read_text(encoding='utf-8'))
        source = source.replace(f'#include "{name}"', (ROOT.parent/name).read_text(encoding='utf-8'))
    for name, body in {
        'delay_counts': 'static void delay_counts(u8 n) { (void)n; }',
        'lcd_put': 'static void lcd_put(u8 b,u8 d) { (void)b;(void)d; }',
        'lcd_init': 'static void lcd_init(void) {}',
        'rtc_read': 'static void rtc_read(u8 *out) { memcpy(out,fake_rtc,7); }',
        'rtc_write': 'static void rtc_write(u8 command,u8 value) { if(command>=0x80 && command<=0x8c) fake_rtc[(command-0x80)/2]=value; }',
        'eeprom_at': 'static u8 eeprom_at(u8 address,u8 *out) { if(fake_fail) return 1; *out=fake_eeprom[address]; return 0; }',
        'nv_write': 'static u8 nv_write(u8 address,u8 value) { if(fake_fail) return 0;fake_eeprom[address]=value;return 1; }',
        'main': '',
    }.items():
        source = replace_function(source,name,body)
    prefix = '''#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <assert.h>
#define __idata
#define __code
static unsigned char EA,TH0,TL0,TH1,TL1,TL2,TMOD,T2CON,ET0,TR0,TF0;
static unsigned char PCON,SCON,TF1,ET1,ES,TR1,TI,RI,SBUF,PT0,P0,P2;
static unsigned char fake_rtc[7],fake_eeprom[256],fake_fail;
'''
    return prefix + source + '\n#define TEST_REMOTE '+str(int(remote))+'\n' + (ROOT/'test_foreground.c').read_text(encoding='utf-8')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--gcc',default=r'C:\Strawberry\c\bin\gcc.exe')
    args=p.parse_args()
    output=args.work.resolve()/'host'
    output.mkdir(parents=True,exist_ok=True)
    results={}
    for remote in (False,True):
        name='remote' if remote else 'baseline'
        path=output/(name+'.c')
        path.write_text(host_source(remote),encoding='utf-8',newline='\n')
        exe=output/(name+'.exe')
        subprocess.run([args.gcc,'-std=c99','-O2','-Wall','-Wextra','-Wno-unused-function','-Wno-unused-variable',
                        '-I',str(ROOT),str(path),'-o',str(exe)],check=True,capture_output=True,text=True,encoding='utf-8',errors='replace')
        run=subprocess.run([str(exe)],capture_output=True,text=True,encoding='utf-8',errors='replace')
        (output/(name+'.log')).write_text(run.stdout+run.stderr,encoding='utf-8')
        run.check_returncode()
        results[name]=run.stdout.splitlines()
        print(name,run.stdout.strip())
    assert results['baseline'][0]==results['remote'][0], results
    (args.work/'host_regression.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print('PASS: baseline/derivative differential foreground and remote protocol tests')

if __name__=='__main__':
    main()
