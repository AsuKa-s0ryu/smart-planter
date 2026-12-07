#!/usr/bin/env python3
"""Compile actual UI/output/ISR functions with host register and LCD stubs."""
from pathlib import Path
import subprocess
import tempfile
root=Path(__file__).resolve().parent.parent
src=(root/'planter_elderly_v10.c').read_text()
def function(name):
    start=src.index(name)
    end=src.index('\n}',start)+2
    return src[start:end]+'\n'
pre=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef int16_t s16;
#define ISR(n)
#define T_CONVERT 0
#define T_OK 1
static u8 EA,PUMP,LED,BEEP,P2,TF2;
static volatile u16 ticks,pump_left;
static volatile u8 sound_pattern,led_pattern;
static u8 fast_phase,blink_phase;
static u16 slow_phase;
static u8 temp_status,lcd_line[16];
static s16 temp_raw;
static char display[2][17];
static void line_send(u8 row) { memcpy(display[row],lcd_line,16);display[row][16]=0; }
'''
chunks=[pre,function('void timer2_isr'),function('static void line_set'),
        function('static void text_at'),function('static void dec3'),
        '#include "elderly_control_v10.h"\n',
        src[src.index('static u8 screen,item'):src.index('void main(void)')]]
chunks.append(r'''
static void fresh(u16 t,s16 temp,u8 soil) {
    temp_raw=temp;temp_status=T_OK;
    control_temp(1,temp,t);control_soil(1,soil,t);
}
int main(void) {
    u16 i;
    control_init();fresh(0,25*16,150);control_poll(0);outputs_apply();
    assert(PUMP==1 && !pump_left);
    key_event(1,0);outputs_apply();assert(PUMP==0 && pump_left==500);
    /* Foreground is deliberately absent: only the real ISR runs. */
    for(i=0;i<499;i++) timer2_isr();
    assert(PUMP==0 && pump_left==1);
    timer2_isr();assert(PUMP==1 && pump_left==0 && ticks==500);
    control_stop(500);outputs_apply();
    key_event(5,500);assert(screen==1 && c.setup);
    key_event(3,500);assert(screen==2 && draft==12);
    key_event(1,500);assert(draft==13);key_event(4,500);assert(c.low==12);
    key_event(3,500);key_event(1,500);key_event(3,500);assert(c.low==13);
    assert(!c.temp_ok && !c.soil_ok);
    key_event(4,500);assert(screen==0 && !c.setup);
    key_event(3,500);assert(mute_left==300);
    fresh(500,25*16,150);c.temp_mode=E_LOW;
    key_event(1,500);outputs_apply();assert(PUMP==1 && !c.pump && led_pattern==2 && !sound_pattern);
    render();assert(strncmp(display[1],"LOW TEMP NO PUMP",16)==0);
    mute_left=0;outputs_apply();assert(sound_pattern==1);
    c.temp_mode=E_NORMAL;c.cooldown=0;
    temp_raw=-55*16;render();assert(strncmp(display[0]+10,"-55.0C",6)==0);
    temp_raw=125*16;render();assert(strncmp(display[0]+10,"125.0C",6)==0);
    temp_raw=25*16+8;render();assert(strncmp(display[0]+10," 25.5C",6)==0);
    temp_raw=5*16+8;render();assert(strncmp(display[0]+10,"  5.5C",6)==0);
    temp_raw=-5*16-8;render();assert(strncmp(display[0]+10," -5.5C",6)==0);
    temp_raw=0;render();assert(strncmp(display[0]+10,"  0.0C",6)==0);
    temp_raw=-1;render();assert(strncmp(display[0]+10," -0.0C",6)==0);
    c.cooldown=600;render();assert(strncmp(display[1],"WAIT 010m 00s",13)==0);
    /* Exercise real menu limits through events rather than mirroring assignments. */
    screen=1;item=0;key_event(3,500);
    for(i=0;i<300;++i) key_event(1,500);
    assert(draft==20);for(i=0;i<300;++i) key_event(2,500);assert(draft==5);
    key_event(4,500);item=1;key_event(3,500);
    for(i=0;i<300;++i) key_event(2,500);assert(draft==25);
    for(i=0;i<300;++i) key_event(1,500);assert(draft==45);
    key_event(4,500);item=4;key_event(3,500);
    for(i=0;i<300;++i) key_event(2,500);assert(draft==c.wet_limit+1);
    key_event(4,500);item=5;key_event(3,500);
    for(i=0;i<300;++i) key_event(1,500);assert(draft==c.dry_limit-1);
    key_event(4,500);item=8;key_event(3,500);draft=59;key_event(3,500);assert(minute==59 && second==0);
    P2=0xff;assert(keys()==0);P2=0xfd;assert(keys()==1);P2=0xef;assert(keys()==8);
    c.retry_lock=1;c.attempts=3;screen=0;key_event(6,500);assert(!c.retry_lock && !c.attempts);
    control_init();assert(c.low==12 && c.high==32 && c.seconds==5); /* Power-on defaults, no EEPROM. */
    hour=23;minute=59;second=59;mute_left=300;
    clock_second();assert(hour==0 && minute==0 && second==0 && mute_left==299);
    for(i=0;i<299;++i) clock_second();
    assert(hour==0 && minute==4 && second==59 && !mute_left);
    control_init();fresh(0,25*16,150);outputs_apply();
    assert(led_pattern==3);
    for(i=0;i<600;++i) { timer2_isr();assert(LED==0); }
    c.pump=1;outputs_apply();assert(led_pattern==1);
    fast_phase=0;
    for(i=0;i<99;++i) { timer2_isr();assert(LED==(i<49 ? 0:1)); }
    c.temp_mode=E_LOW;mute_left=300;outputs_apply();
    assert(led_pattern==2 && !sound_pattern);
    blink_phase=0;
    for(i=0;i<19;++i) { timer2_isr();assert(LED==(i<9 ? 0:1)); }
    puts("ACTUAL FIRMWARE UI/ISR TESTS PASS: ISR cutoff, keys, menu commit/cancel/limits, LCD leading spaces, mute, reset defaults, steady/slow/fast LED");
    return 0;
}
''')
with tempfile.TemporaryDirectory(prefix='elderly_ui_') as tmp:
    path=Path(tmp)/'test_ui.c';path.write_text('\n'.join(chunks))
    subprocess.run(['gcc','-std=c99','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
                    '-fsanitize=undefined,address','-g','-I',str(root),str(path),'-o',str(Path(tmp)/'test')],check=True)
    import os
    env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0')
    subprocess.run([str(Path(tmp)/'test')],check=True,env=env)
