"""Deterministically derive V1.0.3; original V1.0.2 inputs are read-only."""
from pathlib import Path
import argparse
import hashlib
import json

ROOT = Path(__file__).resolve().parent
INPUTS = {
    'planter_elderly_v10.c': 'ca1e7bf5350f6aae44f4e21063c3116be2c4f90b04cc39924023ecfc4ea3f881',
    'elderly_control_v10.h': '74de623f86c69a615d6d41f246b95333ed6ef239b10f691cd8934bfb32e8f992',
}


def derive():
    originals = {}
    for name, expected in INPUTS.items():
        raw = (ROOT.parent / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f'Protected baseline SHA-256 mismatch: {name}')
        originals[name] = raw.decode('utf-8').replace('\r\n', '\n')
    transformations = []

    def replace(text, before, after, label):
        if text.count(before) != 1:
            raise ValueError(f'Non-unique anchor ({text.count(before)}): {label}')
        transformations.append({'anchor': label, 'before': before, 'after': after})
        return text.replace(before, after)

    c = originals['planter_elderly_v10.c']
    h = originals['elderly_control_v10.h']
    def hc(before, after, label):
        nonlocal h
        h = replace(h, before, after, 'control:' + label)
    def cc(before, after, label):
        nonlocal c
        c = replace(c, before, after, 'firmware:' + label)

    hc('        c.temp_pending=0; c.warm_ready=0;\n        control_stop(t); return;',
       '        c.temp_pending=0; c.warm_ready=0;\n        tm_reason(4);control_stop(t); return;', 'temperature invalid')
    hc('    if(c.temp_mode==E_LOW || !c.warm_ready) control_stop(t);',
       '    if(c.temp_mode==E_LOW || !c.warm_ready) { tm_reason(c.temp_mode==E_LOW ? 8:9);control_stop(t); }', 'cold guard')
    hc('        c.soil=0; c.demand=c.dry_pending=0;\n        control_stop(t); return;',
       '        c.soil=0; c.demand=c.dry_pending=0;\n        tm_reason(5);control_stop(t); return;', 'soil invalid')
    hc('        c.demand=c.dry_pending=c.attempts=c.retry_lock=0;\n        control_stop(t);',
       '        c.demand=c.dry_pending=c.attempts=c.retry_lock=0;\n        tm_reason(3);control_stop(t);', 'wet stop')
    hc('        c.temp_ok=c.warm_ready=c.temp_pending=0;',
       '        tm_reason(6);\n        c.temp_ok=c.warm_ready=c.temp_pending=0;', 'temperature stale')
    hc('        c.soil_ok=0; c.soil=c.demand=c.dry_pending=0;',
       '        tm_reason(7);\n        c.soil_ok=0; c.soil=c.demand=c.dry_pending=0;', 'soil stale')
    hc('    if(c.pump && (u16)(t-c.pump_at)>=(u16)c.pulse_seconds*100u)\n        control_stop(t);',
       '    if(c.pump && (u16)(t-c.pump_at)>=(u16)c.pulse_seconds*100u) {\n        tm_reason(1);control_stop(t); }', 'foreground pulse deadline')
    hc('       c.temp_mode==E_LOW || c.setup) control_stop(t);',
       '       c.temp_mode==E_LOW || c.setup) { tm_reason(!c.temp_ok ? 4:!c.soil_ok ? 5:!c.warm_ready ? 9:c.temp_mode==E_LOW ? 8:10);control_stop(t); }', 'poll protection')
    hc('    if(!c.pump && c.demand && control_allowed()) control_start(t);',
       '    if(!c.pump && c.demand && control_allowed()) { tm_start(2);control_start(t); }', 'true automatic source')
    hc('    if(c.pump) control_stop(t);\n    else if(control_allowed()) control_start(t);',
       '    if(c.pump) { tm_reason(2);control_stop(t); }\n    else if(control_allowed()) { tm_start(1);control_start(t); }\n    else tm_event(14,(u8)(tm_allowance()&127));', 'true manual source or refusal')
    hc('static void control_reconfigure(u16 t)\n{\n    control_stop(t);',
       'static void control_reconfigure(u16 t)\n{\n    tm_reason(11);control_stop(t);', 'reconfigure')

    cc('static volatile u16 ticks;', '#include "telemetry.h"\n\nstatic volatile u16 ticks;', 'observer declarations')
    cc('static void line_set(const char *s)', 'static void line_set(const TCODE char *s)', 'ROM LCD string pointer')
    cc('static void text_at(u8 pos,const char *text)', 'static void text_at(u8 pos,const TCODE char *text)', 'ROM overlay string pointer')
    cc('static u8 adc_read(u8 *out)', 'static u8 adc_read(u8 TMEM *out)', 'internal RAM ADC result pointer')
    cc('static const char * const menu_names[]=', 'static const TCODE char * const menu_names[]=', 'ROM menu pointer table')
    cc('    ++ticks;', '    ++ticks;\n    if(!ticks) ++tm_hi;', 'uptime extension')
    cc('    if (pump_left && !--pump_left) PUMP=1;',
       '    if (pump_left && !--pump_left) {\n        PUMP=1;\n        tm_cut_lo=ticks;tm_cut_hi=tm_hi;\n        tm_cutcode=(u8)(2u|((tm_cause&3u)<<6));\n    }', 'inline deadline mailbox')
    cc('    BEEP=sound_pattern==2 ? (fast_phase<20 ? 0:1) : sound_pattern==1 ? (slow_phase<20 ? 0:1) : 1;',
       '    BEEP=sound_pattern==2 ? (fast_phase<20 ? 0:1) : sound_pattern==1 ? (slow_phase<20 ? 0:1) : 1;\n    ++tm_guard;', 'generation guard')
    cc('#include "elderly_control_v10.h"', '#include "elderly_control_v103_telemetry.h"', 'derived control include')
    cc('    if(item<7) control_reconfigure(t);',
       '    if(item<7) control_reconfigure(t);\n    ++tm_revision;tm_flags|=1;tm_event((u8)(32u+item),draft);', 'actual commits')
    cc('    if(key==1 && c.pump) { control_stop(t);return; }',
       '    if(key==1 && c.pump) { tm_reason(2);control_stop(t);return; }', 'S1 stop')
    cc('        if(key==5) { c.setup=1;control_stop(t);screen=1;item=0; }',
       '        if(key==5) { c.setup=1;tm_reason(10);control_stop(t);screen=1;item=0; }', 'setup entry')
    cc('    u8 alert=(u8)(!c.temp_ok || !c.soil_ok || c.temp_mode!=E_NORMAL || c.retry_lock);\n    if(c.stop) { EA=0;PUMP=1;pump_left=0;EA=1;c.stop=0; }',
       '    u8 edge;\n    u8 alert=(u8)(!c.temp_ok || !c.soil_ok || c.temp_mode!=E_NORMAL || c.retry_lock);\n    if(c.stop) { EA=0;edge=!PUMP;PUMP=1;pump_left=0;\n        if(edge && !tm_slot[6]) { TM_EDGE_STAMP(); }\n        EA=1;c.stop=0;if(edge) tm_edge(0); }', 'real stop edge')
    cc('        EA=0;pump_left=(u16)c.pulse_seconds*100u;PUMP=0;EA=1;c.start=0;',
       '        tm_drain_cutoff();\n        EA=0;edge=PUMP;pump_left=(u16)c.pulse_seconds*100u;PUMP=0;\n        if(edge && !tm_slot[6]) { TM_EDGE_STAMP(); }\n        EA=1;c.start=0;if(edge) tm_edge(1);', 'real start edge')
    cc('void main(void)', '#define TELEMETRY_IMPLEMENTATION\n#include "telemetry.h"\n\nvoid main(void)', 'observer implementation')
    cc('    control_init();lcd_init();temp_status=T_CONVERT;',
       '    control_init();telemetry_init();lcd_init();temp_status=T_CONVERT;tm_event(22,3);', 'initialise UART')
    cc('        t=now();\n        if((u16)(t-temp_tick)>=20u)',
       '        t=now();tm_drain_cutoff();\n        if((u16)(t-temp_tick)>=20u)', 'consume mailbox before sensors')
    cc('        outputs_apply();', '        outputs_apply();telemetry_poll(t);', 'one nonblocking byte per loop')
    banner = '/* GENERATED by generate.py; edit generator/header, never this file. */\n'
    outputs = {'planter_elderly_v103_telemetry.c': banner + c,
               'elderly_control_v103_telemetry.h': banner + h}
    # Every transformation is reversibly audited against its protected original.
    for name, text, prefix, original in [('C', c, 'firmware:', originals['planter_elderly_v10.c']),
                                         ('H', h, 'control:', originals['elderly_control_v10.h'])]:
        for change in reversed(transformations):
            if change['anchor'].startswith(prefix):
                if text.count(change['after']) != 1:
                    raise ValueError('Non-reversible observer change: ' + change['anchor'])
                text = text.replace(change['after'], change['before'])
        if text != original:
            raise ValueError('Control normalization failed: ' + name)
    return outputs, transformations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    outputs, changes = derive()
    for name, content in outputs.items():
        path = ROOT / name
        if args.check:
            if not path.exists() or path.read_bytes() != content.encode('utf-8'):
                raise SystemExit('Generated file differs: ' + name)
        else:
            path.write_bytes(content.encode('utf-8'))
    print(f'PASS protected SHA inputs; {len(changes)} unique/reversible observer anchors; deterministic files' + (' checked' if args.check else ' generated'))


if __name__ == '__main__':
    main()
