"""Generate V0.2.7 from SHA-pinned V0.2.4, with explicit memory-space pointers."""
from pathlib import Path
import argparse
import hashlib

ROOT = Path(__file__).resolve().parent
BASE_SHA256 = 'b33ca19addd339a93312e67499612c3fda6d695f4381fdc19cb7ec415941e20f'
STEM = 'planter_office_v27_remote'


def generated():
    raw = (ROOT.parent / 'planter_office_v24.c').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == BASE_SHA256, 'V0.2.4 baseline drift'
    source = raw.decode('utf-8')
    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    # Every caller passes a string literal/code-table label or an internal RAM
    # address. Typing these pointers removes unnecessary generic/XRAM helpers.
    change('static void line_set(const char *s)', 'static void line_set(const __code char *s)')
    change('static void text_at(u8 pos,const char *text)', 'static void text_at(u8 pos,const __code char *text)')
    for signature in ('static u8 adc_read(u8 *out)', 'static void rtc_read(u8 *out)',
                      'static u8 eeprom_at(u8 address,u8 *out)', 'static u8 nv_read(u8 address,u8 *out)'):
        change(signature, signature.replace('u8 *out', 'u8 __idata *out'))
    change('static u8 *setting_ref(void)', 'static u8 __idata *setting_ref(void)')
    change('static const char * const names[]', 'static const __code char * const __code names[]')
    control = (ROOT.parent / 'office_control_v21.h').read_text(encoding='utf-8')
    begin = control.index('static void control_init(void)')
    end = control.index('\nstatic void control_stop', begin)
    control = control[:begin] + '''static void control_init(void)
{
    uint8_t i;
    for(i=0;i<sizeof(c);i++) ((__idata uint8_t *)&c)[i]=0;
    c.seconds=1; c.gap=30; c.dry_limit=120; c.wet_limit=80; c.high_dry=1;
    c.ah=17; c.am=30; c.last_day=65535u;
}
''' + control[end:]
    change('#include "office_control_v21.h"', control)
    # Equivalent byte arithmetic, audited exhaustively on the linked 8052 image.
    # The naked routines use the normal SDCC byte-argument ABI; host fallback
    # remains the original implementation, independently checked against s51.
    start = source.index('static void dec3(')
    end = source.index('\nstatic void adc_send', start)
    original = source[start:end]
    change(original, '''#ifdef __SDCC
static void dec3(u8 pos,u8 x) __naked
{
    pos; x;
    __asm
        mov a,dpl
        add a,#_lcd_line
        mov r0,a
        mov a,_dec3_PARM_2
        mov b,#100
        div ab
        add a,#0x30
        mov @r0,a
        mov _two_PARM_2,b
        inc dpl
        ljmp _two
    __endasm;
}
#else
''' + original + '\n#endif\n')
    for name, assembly in {
        'bcd': '''mov a,dpl
        mov b,#10
        div ab
        swap a
        anl a,#0xf0
        orl a,b
        mov dpl,a
        ret''',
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
    }.items():
        line = next(x for x in source.splitlines() if x.startswith('static ') and (' '+name+'(') in x)
        declaration = line.split(' {', 1)[0]
        args = 'x;' if name == 'bcd' else 'pos; value;'
        change(line, '#ifdef __SDCC\n' + declaration + ' __naked\n{\n    '+args+'\n    __asm\n        '+assembly+'\n    __endasm;\n}\n#else\n'+line+'\n#endif')
    # Exact byte-range validation: carry from the low-digit test or maximum
    # comparison produces the original canonical 0/1 return, without Bit RAM.
    old = '''static u8 bcd_ok(u8 value, u8 maximum_bcd)
{
    return (u8)((value&15)<=9 && value<=maximum_bcd);
}'''
    change(old, '''#ifdef __SDCC
static u8 bcd_ok(u8 value,u8 maximum_bcd) __naked
{
    value; maximum_bcd;
    __asm
        mov a,dpl
        anl a,#15
        add a,#246
        jc bcd_invalid$
        mov a,_bcd_ok_PARM_2
        subb a,dpl
    bcd_invalid$:
        mov dpl,#0
        jc bcd_return$
        inc dpl
    bcd_return$:
        ret
    __endasm;
}
#else
''' + old + '\n#endif')
    # Shared polynomial operation is equivalent to the journal's original loop.
    change('#include "office_nv_v23.h"', '''#ifdef __SDCC
/* Leaf CRC uses only ACC/B/DPL/PSW. Its audited register contract avoids
 * spilling live parser/editor variables for every byte. No timing I/O here. */
static u8 crc8_byte(u8 crc,u8 value) __naked
{
    crc; value;
    __asm
        mov a,dpl
        xrl a,_crc8_byte_PARM_2
        mov b,#8
    crc_byte_loop$:
        add a,acc
        jnc crc_byte_no_xor$
        xrl a,#7
    crc_byte_no_xor$:
        djnz b,crc_byte_loop$
        mov dpl,a
        ret
    __endasm;
}
#else
static u8 crc8_byte(u8 crc,u8 value)
{
    u8 i;
    crc^=value;
    for(i=0;i<8u;i++) crc=(u8)((crc<<1)^((crc&0x80u)?7u:0u));
    return crc;
}
#endif
#include "office_nv_v23.h"''')
    nv = (ROOT.parent / 'office_nv_v23.h').read_text(encoding='utf-8')
    nv = nv.replace('uint8_t i,j,x=0;', 'uint8_t i,x=0;').replace('''        x^=nv_buf[i];
        for(j=0;j<8;j++) x=(uint8_t)((x<<1)^((x&128)?7:0));''',
        '        x=crc8_byte(x,nv_buf[i]);')
    nv = nv.replace('''    nv_buf[3]=0; /* reserved:''', '''    uint8_t i;
    nv_buf[3]=0; /* reserved:''')
    nv = nv.replace('''nv_buf[4]=c.seconds; nv_buf[5]=c.gap;
    nv_buf[6]=c.dry_limit; nv_buf[7]=c.wet_limit; nv_buf[8]=c.high_dry;
    nv_buf[9]=c.alarm_on; nv_buf[10]=c.ah; nv_buf[11]=c.am;''',
        '''for(i=0;i<5;i++) nv_buf[4+i]=((__idata uint8_t *)&c.seconds)[i];
    for(i=0;i<3;i++) nv_buf[9+i]=((__idata uint8_t *)&c.alarm_on)[i];''')
    nv = nv.replace('''    c.seconds=nv_best[4]; c.gap=nv_best[5];
    c.dry_limit=nv_best[6]; c.wet_limit=nv_best[7]; c.high_dry=nv_best[8];
    c.alarm_on=nv_best[9]; c.ah=nv_best[10]; c.am=nv_best[11];''',
        '''    uint8_t i;
    for(i=0;i<5;i++) ((__idata uint8_t *)&c.seconds)[i]=nv_best[4+i];
    for(i=0;i<3;i++) ((__idata uint8_t *)&c.alarm_on)[i]=nv_best[9+i];''')
    change('#include "office_nv_v23.h"', nv)
    source = source.replace('#include "office_', '#include "../office_')
    change('void main(void)', '#include "telemetry.h"\n\nvoid main(void)')
    anchor = '    control_init(); lcd_init(); nv_load(); clock_update(); temp_status=T_CONVERT;'
    change(anchor, '    telemetry_init();\n' + anchor)
    change('        outputs_apply();\n', '        remote_before((u8)(stable|candidate|keys()));\n        outputs_apply();\n        remote_after();\n        telemetry_poll(t);\n')
    return ('/* Generated Office V0.2.7. DO NOT EDIT: use generate.py.\n'
            f' * V0.2.4 baseline SHA256: {BASE_SHA256}\n'
            ' * All original functions retained; explicit pointer memory spaces. */\n' + source)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    target = ROOT / (STEM + '.c')
    content = generated()
    if args.check:
        assert target.read_text(encoding='utf-8') == content
        print('PASS SHA-pinned baseline and generated integration')
    else:
        target.write_text(content, encoding='utf-8', newline='\n')

if __name__ == '__main__':
    main()
