"""Compile actual generated C, compare baseline, exercise RX and all six key events."""
from pathlib import Path
import argparse
import json
import os
import re
import subprocess

from build import ROOT, STEM, WORK, CTRL_H, source_hashes


def replace_function(source, name, replacement):
    m = re.search(r'(?m)^(?:static )?(?:void|u8|u16) '+name+r'\([^\n]*\)\s*(?:ISR\(\d\))?\s*\{', source)
    assert m, name
    depth, i = 1, m.end()
    while depth:
        depth += (source[i] == '{') - (source[i] == '}')
        i += 1
    return source[:m.start()] + replacement + source[i:]


def host_source():
    source = (ROOT / (STEM+'.c')).read_text(encoding='utf-8')
    source = source.replace('#include <8052.h>', '')
    source = source.replace('#define ISR(n) __interrupt(n)', '#define ISR(n)')
    source = source.replace('#define NOP() __asm nop __endasm', '#define NOP() ((void)0)')
    source = source.replace('typedef unsigned int u16;', 'typedef uint16_t u16;').replace('typedef signed int s16;', 'typedef int16_t s16;')
    source = re.sub(r'#define PIN\([^\n]*', '#define PIN(name,port,bit) static unsigned char name', source)
    source = replace_function(source, 'delay_counts', 'static void delay_counts(u8 n) {(void)n;}')
    source = replace_function(source, 'line_send', 'static void line_send(u8 row) {memcpy(display[row],lcd_line,16);display[row][16]=0;}')
    source = source.replace('void main(void)', 'static void firmware_main(void)')
    prefix = '''#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <assert.h>
#define __idata
#define __code
static unsigned char EA,TH0,TL0,TR0,TMOD,PCON,SCON,TH1,TL1,TF1,ET1,PT2,ES,TR1,TI,RI,SBUF,P0,P2;
static unsigned char T2CON,RCAP2H,RCAP2L,TH2,TL2,TF2,ET2,TR2;
static char display[2][17];
static unsigned inject,reads;
static void interrupt_at(unsigned point);
#define TM_CAPTURE_POINT(p) interrupt_at(p)
static unsigned rx_timeout_inject;
static void rx_timeout_point(void);
#define RX_TIMEOUT_POINT() rx_timeout_point()
'''
    original = (ROOT.parent / 'planter_elderly_v10.c').read_text(encoding='utf-8')
    names = ['c','control_init','control_stop','control_temp','control_soil','control_allowed','control_start',
             'control_poll','control_manual','control_ack','control_reconfigure','screen','item','draft','detail',
             'notice','hour','minute','second','mute_left','menu_names','two','setting_get','setting_commit',
             'key_event','render','keys','outputs_apply','clock_second','timer2_isr','ticks','pump_left','PUMP',
             'LED','BEEP','sound_pattern','led_pattern','fast_phase','blink_phase','slow_phase']
    aliases = '\n'.join('#define '+n+' base_'+n for n in names)
    clean = '\n'.join('#undef '+n for n in names)
    begin = original.index('void timer2_isr')
    end = original.index('\n}', begin)+2
    baseline = aliases + '''
static volatile u16 ticks,pump_left;
static u8 PUMP=1,LED,BEEP,sound_pattern,led_pattern,fast_phase,blink_phase;
static u16 slow_phase;
''' + original[begin:end] + '\n#undef ELDERLY_CONTROL_V10_H\n#include "'+(ROOT.parent/'elderly_control_v10.h').as_posix()+'"\n'
    baseline += original[original.index('static u8 screen,item'):original.index('void main(void)')]+'\n'+clean
    scenarios = (ROOT.parent / 'telemetry/tests/host_scenarios.c').read_text(encoding='utf-8')
    scenarios = re.sub(r'\bTI\b', 'tx_ready', scenarios)
    scenarios = scenarios.replace('SCON==0x40', 'SCON==0x50').replace('!ES && !ET1', 'ES && !ET1')
    scenarios = scenarios.replace('    control_init();ticks=', '    rx_n=action_seq=action_seen=0;\n    control_init();ticks=')
    scenarios = scenarios.replace('int main(void) { scenarios();differential();flooding();return 0; }', '')
    baseline_header=(ROOT.parent/'elderly_control_v10.h').read_text(encoding='utf-8').replace('c.seconds=5;', 'c.seconds=3;')
    baseline=baseline.replace('#include "'+(ROOT.parent/'elderly_control_v10.h').as_posix()+'"', baseline_header)
    baseline=baseline.replace('case 2:min=1;max=5;', 'case 2:min=1;max=3;')
    scenarios=scenarios.replace('event(1,1,5)', 'event(1,1,3)').replace('event(1,2,5)', 'event(1,2,3)')
    return prefix+source+'\n'+baseline+'\n'+scenarios+'\n'+(ROOT/'test_keys.c').read_text(encoding='utf-8')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--gcc', default=r'C:\Strawberry\c\bin\gcc.exe')
    args = p.parse_args()
    d = args.work.resolve() / 'host'
    d.mkdir(parents=True, exist_ok=True)
    (d/'host.c').write_text(host_source(), encoding='utf-8', newline='\n')
    # Use ASCII names and cwd for MinGW; no extra global temporary directory.
    env = dict(os.environ, TEMP=str(d), TMP=str(d))
    run = subprocess.run([args.gcc,'-std=c99','-O2','-Wall','-Wextra','-Wno-unused-function','-Wno-unused-variable',
                          '-I', str(ROOT), 'host.c','-o','host.exe'], cwd=d, env=env, capture_output=True, text=True)
    (d/'compile.log').write_text(run.stdout+run.stderr, encoding='utf-8')
    if run.returncode:
        print(run.stderr)
        run.check_returncode()
    result = subprocess.run([str(d/'host.exe')], cwd=d, capture_output=True, text=True, timeout=60)
    (d/'results.log').write_text(result.stdout+result.stderr, encoding='utf-8')
    print(result.stdout+result.stderr)
    result.check_returncode()
    (args.work/'host_results.json').write_text(json.dumps(dict(passed=True, source_hashes=source_hashes(),
                                                              results=result.stdout.splitlines()), indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
