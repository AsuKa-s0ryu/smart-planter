"""Derive Elderly V1.0.5 from the protected V1.0.4 observer and V1.0.2 core."""
from pathlib import Path
import argparse
import importlib.util

ROOT = Path(__file__).resolve().parent
STEM = 'planter_elderly_v105_remote'
CTRL_H = 'elderly_control_v105_remote.h'


def generated():
    spec = importlib.util.spec_from_file_location('elderly_observer', ROOT.parent / 'telemetry/generate.py')
    observer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(observer)
    outputs, _ = observer.derive()
    c = outputs[observer.C_OUT]
    h = outputs[observer.H_OUT]

    def change(old, new):
        nonlocal c
        assert c.count(old) == 1, old
        c = c.replace(old, new)

    change(observer.H_OUT, CTRL_H)
    # All nine settings retain the original order; first seven are contiguous.
    start = c.index('static u8 setting_get(void)')
    end = c.index('/* Events 5/6', start)
    c = c[:start] + '''static u8 setting_get(void)
{
    if(item<7u) return ((TMEM u8 *)&c)[item];
    return item==7u ? hour:minute;
}
static void setting_commit(u16 t)
{
    if(item<7u) { ((TMEM u8 *)&c)[item]=draft;control_reconfigure(t); }
    else if(item==7u) hour=draft;
    else { minute=draft;second=0; }
    ++tm_revision;tm_flags|=1;tm_event((u8)(32u+item),draft);
}
''' + c[end:]
    h = h.replace('u8 *p=(u8 *)&c;', 'u8 E_STORAGE *p=(u8 E_STORAGE *)&c;')
    # Restrict constant pointers to program memory, including the table itself.
    change('static const TCODE char * const menu_names[]=', 'static const TCODE char * const TCODE menu_names[]=')
    change('#define TELEMETRY_IMPLEMENTATION', '#include "remote.h"\n\n#define TELEMETRY_IMPLEMENTATION')
    change('        outputs_apply();telemetry_poll(t);',
           '        remote_before((u8)(stable|candidate|keys()));\n        outputs_apply();remote_after();telemetry_poll(t);')
    # Equivalent smaller decimal formatter: the remainder after /100 is <100.
    change("    lcd_line[pos+1]=(u8)('0'+x/10%10);\n    lcd_line[pos+2]=(u8)('0'+x%10);",
           "    x%=100u;\n    lcd_line[pos+1]=(u8)('0'+x/10);\n    lcd_line[pos+2]=(u8)('0'+x%10);")
    # Smaller byte-exact decimal routines; portable C remains for differential tests.
    for name, assembly in {
        'two': '''mov a,dpl
        add a,#_lcd_line
        mov r0,a
        mov a,_two_PARM_2
        mov b,#10
        div ab
        add a,#0x30
        mov @r0,a
        inc r0
        mov a,b
        add a,#0x30
        mov @r0,a
        ret''',
        'dec3': '''mov a,dpl
        add a,#_lcd_line
        mov r0,a
        mov a,_dec3_PARM_2
        mov b,#100
        div ab
        add a,#0x30
        mov @r0,a
        mov _two_PARM_2,b
        inc dpl
        ljmp _two''',
    }.items():
        start = c.index('static void ' + name + '(')
        end = c.index('\n}', start) + 2
        old = c[start:end]
        declaration = old[:old.index('\n{')]
        change(old, '#ifdef __SDCC\n' + declaration + ' __naked\n{\n    __asm\n        ' + assembly + '\n    __endasm;\n}\n#else\n' + old + '\n#endif')
    change('/* Events 5/6', '''static const TCODE u8 setting_min[]={5,25,1,1,0,0,0,0,0};
static const TCODE u8 setting_max[]={20,45,5,120,254,254,1,23,59};
/* Events 5/6''')
    change('        if(key==1) item=(u8)((item+1)%9);',
           '        if(key==1) { if(++item>=9u) item=0; }')
    start = c.index('    switch(item) {\n    case 0:min=5;')
    end = c.index('    if(key==1 && draft<max)', start)
    c = c[:start] + '''    min=setting_min[item];max=setting_max[item];
    if(item==4u) min=(u8)(c.wet_limit+1u);
    if(item==5u) max=(u8)(c.dry_limit-1u);
''' + c[end:]
    change('    u16 t,remain,key_at=', '    u16 t,key_at=')
    change('        EA=0;remain=pump_left;EA=1;\n        if(c.pump && !remain && !c.start)',
           '        if(c.pump && !remaining() && !c.start)')
    change('void main(void)', '''static u16 remaining(void)
{
    u16 value;
    EA=0;value=pump_left;EA=1;
    return value;
}
void main(void)''')
    # Cooldown is bounded by 120*60 seconds. This shares quotient/remainder and
    # removes both generic 16-bit division libraries; interrupts stay enabled.
    change('static void render(void)\n{\n    u16 v;', 'static void render(void)\n{\n    u16 v;u8 minutes;')
    change('        line_set("WAIT ---m --s");dec3(5,(u8)(c.cooldown/60));two(10,(u8)(c.cooldown%60));',
           '        v=c.cooldown;minutes=0;\n        while(v>=60u) { v-=60u;++minutes; }\n        line_set("WAIT ---m --s");dec3(5,minutes);two(10,(u8)v);')
    banner = '/* GENERATED Elderly V1.0.5; edit remote/generate.py and headers. */\n'
    return {STEM + '.c': banner + c, CTRL_H: banner + h}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    for name, content in generated().items():
        path = ROOT / name
        if args.check:
            assert path.read_text(encoding='utf-8') == content, name
        else:
            path.write_text(content, encoding='utf-8', newline='\n')
    print('PASS protected Elderly baseline and V1.0.5 generation')


if __name__ == '__main__':
    main()
