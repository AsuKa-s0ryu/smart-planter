/* Generated Office V0.2.7. DO NOT EDIT: use generate.py.
 * V0.2.4 baseline SHA256: b33ca19addd339a93312e67499612c3fda6d695f4381fdc19cb7ec415941e20f
 * All original functions retained; explicit pointer memory spaces. */
/* Office planter V0.2.4, 12T; agreed menu/alarm/watering control. */
/* SDCC/mcs51, the compiler used to produce this firmware. */
#include <8052.h>
#define ISR(n) __interrupt(n)
#define NOP() __asm nop __endasm
#define PIN(name, port, bit) __sbit __at ((port)+(bit)) name
PIN(ADC_CS,0x90,0); PIN(ADC_CLK,0x90,1); PIN(ADC_D,0x90,2);
PIN(PUMP,0x90,3); PIN(LED,0x90,4); PIN(BEEP,0x90,5); PIN(ONE,0x90,6);
PIN(S1,0xa0,1); PIN(S2,0xa0,2); PIN(S3,0xa0,3); PIN(S4,0xa0,4);
PIN(LCD_RS,0xa0,5); PIN(LCD_RW,0xa0,6); PIN(LCD_E,0xa0,7);
PIN(RTC_IO,0xb0,3); PIN(RTC_CE,0xb0,4); PIN(RTC_CLK,0xb0,5);
PIN(I2C_D,0xb0,6); PIN(I2C_C,0xb0,7);

typedef unsigned char u8;
typedef unsigned int u16;
typedef signed int s16;

#ifndef FOSC
#define FOSC 12000000UL
#endif
#if FOSC == 12000000UL
#define TIMER0_RELOAD 0xd8f0u
#elif FOSC == 11059200UL
#define TIMER0_RELOAD 0xdc00u
#else
#error Select 12000000 or 11059200 Hz (12T).
#endif
#define T_CONVERT 0
#define T_OK 1
#define T_NO_DEV 2
#define T_BUSY 3
#define T_CRC 4

static volatile u16 ticks;
static volatile u16 pump_left;
static volatile u8 sound_pattern, led_pattern;
static u8 fast_phase, blink_phase;
static u16 slow_phase;
static u16 temp_at;
static u8 temp_pending, temp_status;
static s16 temp_raw;
static u8 lcd_line[16];

/* Timer0 powers off the loads even while the foreground is busy. */
void timer0_isr(void) ISR(1)
{
    TH0=(u8)(TIMER0_RELOAD>>8); TL0=(u8)TIMER0_RELOAD;
    ++ticks;
    if(++fast_phase>=50) fast_phase=0;
    if(++blink_phase>=20) blink_phase=0;
    if(++slow_phase>=500) slow_phase=0;
    LED=led_pattern==2 ? (blink_phase<10 ? 0:1) : led_pattern==1 ? (slow_phase<250 ? 0:1) : 1;
    if (pump_left && !--pump_left) PUMP=1;
    /* No division library calls in ISR: avoid reentrancy with foreground. */
    BEEP=sound_pattern==2 ? (fast_phase<20 ? 0:1) : sound_pattern==1 ? (slow_phase<20 ? 0:1) : 1;
}

static u16 now(void)
{
    u16 t;
    EA=0; t=ticks; EA=1;
    return t;
}

/* Timer2 runs at FOSC/12. Each short wait is below 256 counts. */
static void delay_counts(u8 n)
{
    u8 start;
#if FOSC == 12000000UL
    /* Approximate scaling, avoiding slow multiply/divide in 1-wire slots. */
    n=(u8)(n+(n>>4)+(n>>6));
#endif
    start=TL2;
    while ((u8)(TL2-start)<n) {}
}

static void lcd_put(u8 data_byte, u8 is_data)
{
    LCD_RS=is_data; LCD_RW=0; P0=data_byte;
    LCD_E=1; NOP(); LCD_E=0;
    delay_counts(65);
}

static void lcd_init(void)
{
    u16 t=now();
    while ((u16)(now()-t)<5) {}
    lcd_put(0x30,0); t=now();
    while ((u16)(now()-t)<1) {}
    lcd_put(0x30,0); delay_counts(120);
    lcd_put(0x30,0); lcd_put(0x38,0); lcd_put(0x08,0);
    lcd_put(0x01,0); t=now();
    while ((u16)(now()-t)<2) {}
    lcd_put(0x06,0); lcd_put(0x0c,0);
}

static void line_set(const __code char *s)
{
    u8 i=0;
    while (i<16 && *s) lcd_line[i++]=(u8)*s++;
    while (i<16) lcd_line[i++]=' ';
}

/* Copy a short label without crossing the LCD's 16-column boundary. */
static void text_at(u8 pos,const __code char *text)
{
    while(pos<16 && *text) lcd_line[pos++]=*text++;
}

static void line_send(u8 row)
{
    u8 i;
    lcd_put(row ? 0xc0 : 0x80,0);
    for (i=0;i<16;i++) lcd_put(lcd_line[i],1);
}

#ifdef __SDCC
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
static void dec3(u8 pos, u8 x)
{
    lcd_line[pos]=(u8)('0'+x/100);
    lcd_line[pos+1]=(u8)('0'+x/10%10);
    lcd_line[pos+2]=(u8)('0'+x%10);
}

#endif

static void adc_send(u8 value)
{
    ADC_D=value;
    delay_counts(4); ADC_CLK=1; delay_counts(4); ADC_CLK=0;
}

/* DO and DI are tied together. Release D BEFORE the null-bit falling edge. */
static u8 adc_read(u8 __idata *out)
{
    u8 i, a=0, b, null_ok;
    if (!ADC_D) return 0;
    EA=0;
    ADC_CLK=0; ADC_CS=0;
    adc_send(1); adc_send(1);             /* START, single ended */
    ADC_D=0; delay_counts(4);
    ADC_CLK=1; delay_counts(4);
    ADC_D=1; ADC_CLK=0; delay_counts(4);
    null_ok=!ADC_D;
    for (i=0;i<8;i++) {
        ADC_CLK=1; delay_counts(4); ADC_CLK=0; delay_counts(4);
        a=(u8)((a<<1) | (ADC_D ? 1 : 0));
    }
    b=(a&1u) ? 0x80u : 0;               /* D0 shared by both streams */
    for (i=1;i<8;i++) {
        ADC_CLK=1; delay_counts(4); ADC_CLK=0; delay_counts(4);
        b>>=1;
        if (ADC_D) b|=0x80u;
    }
    ADC_CS=1; ADC_D=1; EA=1;
    *out=a;
    return (u8)(null_ok && a==b);
}

/* DS1302 clock burst read. The first data bit appears at the command's
 * last falling edge. Do not write clock registers or the trickle charger. */
static void rtc_read(u8 __idata *out)
{
    u8 cmd=0xbf, i, j, value;
    RTC_CLK=0; RTC_IO=1; RTC_CE=1; delay_counts(5);
    for (i=0;i<8;i++) {
        RTC_IO=(cmd&1u); NOP(); RTC_CLK=1;
        if (i==7) RTC_IO=1;
        NOP(); RTC_CLK=0; cmd>>=1;
    }
    for (j=0;j<7;j++) {
        value=0;
        for (i=0;i<8;i++) {
            delay_counts(4);
            /* DS1302 sends bit 0 first; assemble without a variable shift. */
            value>>=1;
            if (RTC_IO) value|=0x80;
            RTC_CLK=1; NOP(); RTC_CLK=0;
        }
        out[j]=value;
    }
    RTC_CE=0; RTC_IO=1;
}

#ifdef __SDCC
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
static u8 bcd_ok(u8 value, u8 maximum_bcd)
{
    return (u8)((value&15)<=9 && value<=maximum_bcd);
}
#endif

static void one_wait_500(void)
{
    u8 j;
    for (j=0;j<5;j++) delay_counts(92);
}

/* Probe idle and post-reset recovery as well, to reject a shorted bus. */
static u8 one_reset(void)
{
    u8 present;
    if (!ONE) return 0;
    EA=0;
    ONE=0; one_wait_500(); ONE=1;
    /* Include the call and loop overhead: sample about 70 us after release. */
    delay_counts(47);
    present=!ONE;
    delay_counts(225);
    EA=1;
    delay_counts(175);
    return (u8)(present && ONE);
}

static u8 one_read_bit(void)
{
    u8 b;
    EA=0;
    ONE=0; NOP(); NOP(); ONE=1;
    NOP(); NOP(); NOP(); NOP(); NOP(); NOP(); NOP();
    b=ONE;
    delay_counts(53); EA=1;
    return b;
}

static void one_write(u8 x)
{
    u8 i;
    for (i=0;i<8;i++) {
        EA=0;
        if (x&1u) {
            ONE=0; NOP(); NOP(); NOP(); ONE=1;
            delay_counts(58);
        } else {
            ONE=0; delay_counts(57); ONE=1; delay_counts(8);
        }
        EA=1;
        x>>=1;
    }
}

static void temp_step(u16 t)
{
    u8 i,j,b,lo=0,hi=0,crc=0;
    if (!temp_pending) {
        temp_at=t;
        if (!one_reset()) { temp_status=T_NO_DEV; return; }
        one_write(0xcc); one_write(0x44);
        temp_pending=1;
        return;
    }
    if ((u16)(t-temp_at)<80u) return;
    temp_pending=0;
    if (!one_read_bit()) { temp_status=T_BUSY; return; }
    if (!one_reset()) { temp_status=T_NO_DEV; return; }
    one_write(0xcc); one_write(0xbe);
    for (i=0;i<9;i++) {
        b=0;
        for (j=0;j<8;j++) {
            b >>= 1;
            if (one_read_bit()) b|=0x80;
        }
        if (i==0) lo=b;
        if (i==1) hi=b;
        crc^=b;
        for (j=0;j<8;j++) crc=(u8)((crc>>1)^((crc&1u) ? 0x8c : 0));
    }
    if (crc) { temp_status=T_CRC; return; }
    temp_raw=(s16)(((u16)hi<<8)|lo);
    temp_status=(temp_raw < -880 || temp_raw > 2000) ? T_CRC : T_OK;
}

static void i2_pause(void) { delay_counts(6); }

static u8 i2_start(void)
{
    I2C_D=1; i2_pause(); I2C_C=1; i2_pause();
    if (!I2C_D || !I2C_C) return 0;
    I2C_D=0; i2_pause(); I2C_C=0;
    return 1;
}

static void i2_stop(void)
{
    I2C_C=0; I2C_D=0; i2_pause();
    I2C_C=1; i2_pause(); I2C_D=1; i2_pause();
}

static u8 i2_write(u8 v)
{
    u8 i,ack;
    for (i=0;i<8;i++) {
        I2C_D=(v&0x80u) ? 1 : 0;
        i2_pause(); I2C_C=1; i2_pause();
        if (!I2C_C) return 0;
        I2C_C=0; v<<=1;
    }
    I2C_D=1; i2_pause(); I2C_C=1; i2_pause();
    ack=(u8)(I2C_C && !I2C_D);
    I2C_C=0;
    return ack;
}

/* 24C02 random byte read. */
static u8 eeprom_at(u8 address,u8 __idata *out)
{
    u8 i,v=0;
    if (!i2_start()) return 1;
    if (!i2_write(0xa0) || !i2_write(address) ||
        !i2_start() || !i2_write(0xa1)) { i2_stop(); return 2; }
    I2C_D=1;
    for (i=0;i<8;i++) {
        i2_pause(); I2C_C=1; i2_pause();
        if (!I2C_C) { i2_stop(); return 1; }
        v=(u8)((v<<1)|(I2C_D ? 1 : 0)); I2C_C=0;
    }
    i2_pause(); I2C_C=1; i2_pause(); I2C_C=0;  /* master's NACK */
    i2_stop();
    *out=v;
    return 0;
}

#ifndef OFFICE_CONTROL_V21_H
#define OFFICE_CONTROL_V21_H
#include <stdint.h>
typedef struct {
    uint8_t mode,mute,soil,stable,dry_run,seconds,gap;
    uint8_t dry_limit,wet_limit,high_dry;
    uint8_t pump,auto_pump,start,stop,count;
    uint8_t alarm_on,ah,am,alarm,round;
    uint16_t phase_left,cooldown,last_day;
    uint32_t dry_age;
} Control;
#ifdef __SDCC
static __idata Control c;
#else
static Control c;
#endif
static void control_init(void)
{
    uint8_t i;
    for(i=0;i<sizeof(c);i++) ((__idata uint8_t *)&c)[i]=0;
    c.seconds=1; c.gap=30; c.dry_limit=120; c.wet_limit=80; c.high_dry=1;
    c.ah=17; c.am=30; c.last_day=65535u;
}

static void control_stop(void)
{
    if(c.pump) c.cooldown=(uint16_t)c.gap*60;
    c.stop=1; c.start=0; c.pump=0;
}
static void control_mode(void)
{
    control_stop(); c.mode^=1; c.dry_age=0;
    if(c.mode) c.count=0;
}
static void control_start(uint8_t automatic)
{
    c.dry_age=0;
    c.pump=1; c.auto_pump=automatic; c.start=1;
}
static void control_finished(void)
{
    if(c.pump) {
        c.dry_age=0;
        if(c.auto_pump && c.mode && c.count<255) ++c.count;
        c.cooldown=(uint16_t)c.gap*60;
    }
    c.pump=0;
}
static void control_alarm_start(void)
{
    control_stop(); c.cooldown=(uint16_t)c.gap*60;
    c.alarm=1; c.round=1; c.phase_left=30;
}
static void control_alarm_clock(uint8_t valid,uint16_t day,uint8_t hh,uint8_t mm)
{
    if(valid && c.alarm_on && !c.alarm && c.last_day!=day && hh==c.ah && mm==c.am) {
        c.last_day=day; control_alarm_start();
    }
}
/* Returns 1 if consumed by the alarm. The same press must do nothing else. */
static uint8_t control_key(uint8_t key)
{
    if(c.alarm==1) { c.alarm=0; c.phase_left=0; return 1; }
    if(key==1) { if(c.pump) control_stop(); else if(!c.mode) control_start(0); }
    if(key==2) control_mode();
    if(key==3) c.mute^=1;
    return 0;
}
static void control_sample(uint8_t valid,uint8_t raw)
{
    uint8_t n= c.high_dry ? raw : (uint8_t)(255-raw);
    if(!valid) { c.soil=0; c.stable=c.dry_run=0; c.dry_age=0; if(c.pump) control_stop(); return; }
    c.soil=n>=c.dry_limit ? 1 : n<=c.wet_limit ? 3 : 2;
    if(c.soil==1) { if(c.stable<3) ++c.stable; if(c.stable>=3) c.dry_run=1; }
    else { c.stable=0; c.dry_run=0; c.dry_age=0; }
}
static void control_second(void)
{
    if(c.cooldown) --c.cooldown;
    if(c.alarm && c.phase_left && !--c.phase_left) {
        if(c.alarm==1) {
            if(c.round>=4) c.alarm=0;
            else { c.alarm=2; c.phase_left=300; }
        } else { ++c.round; c.alarm=1; c.phase_left=30; }
    }
    if(c.dry_run && !c.mode) {
        if(c.dry_age<86400UL) ++c.dry_age;
        if(c.dry_age>=86400UL) control_mode();
    }
    if(c.mode && c.dry_limit>c.wet_limit && c.dry_run && !c.cooldown && !c.pump && c.alarm!=1) control_start(1);
}
#endif


#include "../office_editor_v21.h"
/* EEPROM byte writes avoid page-wrap dependencies. Bounded ACK polling. */
static u8 nv_read(u8 address,u8 __idata *out) { return (u8)(eeprom_at(address,out)==0); }
static u8 nv_write(u8 address,u8 value)
{
    u16 started;
    u8 ok;
    if(!i2_start()) { i2_stop(); return 0; }
    ok=(u8)(i2_write(0xa0) && i2_write(address) && i2_write(value));
    i2_stop();
    if(!ok) return 0;
    started=now();
    do {
        ok=i2_start();
        if(ok) ok=i2_write(0xa0);
        i2_stop();
        if(ok) return 1;
    } while((u16)(now()-started)<2);
    return 0;
}
#ifdef __SDCC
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
/* A/B settings journal. nv_read/nv_write return 1 on successful I/O.
 * EEPROM ranges 0x20..0x2e and 0x40..0x4e are reserved for this firmware.
 * Invalidate destination first; commit marker last. Keep old slot intact.
 */
#ifndef OFFICE_NV_V23_H
#define OFFICE_NV_V23_H
#define NV_SIZE 15
#ifdef __SDCC
static __idata uint8_t nv_buf[NV_SIZE],nv_best[NV_SIZE];
#else
static uint8_t nv_buf[NV_SIZE],nv_best[NV_SIZE];
#endif
static uint8_t nv_active,nv_state;
static uint8_t nv_crc(void)
{
    uint8_t i,x=0;
    for(i=1;i<14;i++) {
        x=crc8_byte(x,nv_buf[i]);
    }
    return x;
}
static uint8_t nv_valid(void)
{
    return (uint8_t)(nv_buf[0]==0xc7 && nv_buf[1]==1 && nv_buf[14]==nv_crc() &&
        nv_buf[3]<2 && nv_buf[4]>=1 && nv_buf[4]<=5 &&
        nv_buf[5]>=1 && nv_buf[5]<=120 && nv_buf[6]>nv_buf[7] &&
        nv_buf[8]<2 && nv_buf[9]<2 && nv_buf[10]<24 && nv_buf[11]<60);
}
static void nv_pack(void)
{
    uint8_t i;
    nv_buf[3]=0; /* reserved: ignore legacy mute, do not persist UI sound */ for(i=0;i<5;i++) nv_buf[4+i]=((__idata uint8_t *)&c.seconds)[i];
    for(i=0;i<3;i++) nv_buf[9+i]=((__idata uint8_t *)&c.alarm_on)[i];
    nv_buf[12]=(uint8_t)c.last_day; nv_buf[13]=(uint8_t)(c.last_day>>8);
}
static void nv_unpack(void)
{
    uint8_t i;
    for(i=0;i<5;i++) ((__idata uint8_t *)&c.seconds)[i]=nv_best[4+i];
    for(i=0;i<3;i++) ((__idata uint8_t *)&c.alarm_on)[i]=nv_best[9+i];
    c.last_day=(uint16_t)(nv_best[12]|((uint16_t)nv_best[13]<<8));
}
static void nv_load(void)
{
    uint8_t addr,i,ok,readable=0;
    nv_active=0;
    for(addr=0x20;addr<=0x40;addr+=0x20) {
        ok=1;
        for(i=0;i<NV_SIZE;i++) if(!nv_read((uint8_t)(addr+i),&nv_buf[i])) { ok=0; break; }
        if(!ok) continue;
        readable=1;
        if(nv_valid() && (!nv_active || (uint8_t)(nv_buf[2]-nv_best[2])<128)) {
            for(i=0;i<NV_SIZE;i++) nv_best[i]=nv_buf[i];
            nv_active=addr;
        }
    }
    nv_state=readable?1:2;
    if(nv_active) { nv_unpack(); nv_state=0; }
}
static uint8_t nv_put(uint8_t addr,uint8_t value)
{
    uint8_t actual;
    return (uint8_t)(nv_write(addr,value) && nv_read(addr,&actual) && actual==value);
}
static uint8_t nv_save(void)
{
    uint8_t i,target,same=1;
    nv_pack();
    if(nv_active) {
        for(i=4;i<14;i++) if(nv_buf[i]!=nv_best[i]) same=0;
        if(same) { nv_state=0; return 1; }
    }
    nv_buf[0]=0xc7; nv_buf[1]=1;
    nv_buf[2]=nv_active?(uint8_t)(nv_best[2]+1):0;
    nv_buf[14]=nv_crc(); target=nv_active==0x20 ? 0x40:0x20;
    nv_state=3;
    if(!nv_put(target,0)) return 0;
    for(i=1;i<NV_SIZE;i++) if(!nv_put((uint8_t)(target+i),nv_buf[i])) return 0;
    if(!nv_put(target,0xc7)) return 0;
    for(i=0;i<NV_SIZE;i++) nv_best[i]=nv_buf[i];
    nv_active=target; nv_state=0; return 1;
}
#endif


static u8 save_pending,notice_left;

static u8 rtc[7], rtc_status, last_sec=255, still, adc_raw, adc_valid;
static u8 screen,item,draft,ee_state,ee_value;
static const __code char * const __code names[]={"SET CLOCK","SET ALARM","ALARM ON/OFF","WATER SECONDS","GAP MINUTES","DRY LIMIT","WET LIMIT","HIGH IS DRY","TEST ALARM","SYSTEM STATUS"};
static u8 unbcd(u8 x) { return (u8)((x>>4)*10+(x&15)); }
#ifdef __SDCC
static u8 bcd(u8 x) __naked
{
    x;
    __asm
        mov a,dpl
        mov b,#10
        div ab
        swap a
        anl a,#0xf0
        orl a,b
        mov dpl,a
        ret
    __endasm;
}
#else
static u8 bcd(u8 x) { return (u8)((x/10)*16+x%10); }
#endif
#ifdef __SDCC
static void two(u8 pos,u8 value) __naked
{
    pos; value;
    __asm
        mov a,dpl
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
        ret
    __endasm;
}
#else
static void two(u8 pos,u8 value) { lcd_line[pos]=(u8)('0'+value/10); lcd_line[pos+1]=(u8)('0'+value%10); }
#endif
static void clock_poll(void)
{
    u8 hh=0;
    rtc_read(rtc);
    hh=(u8)(rtc[2]&((rtc[2]&0x80) ? 0x1f:0x3f));
    if(!bcd_ok((u8)(rtc[0]&0x7f),0x59) || !bcd_ok(rtc[1],0x59) ||
       (rtc[1]&0x80) || (rtc[2]&0x40) || !bcd_ok(hh,(rtc[2]&0x80)?0x12:0x23) || ((rtc[2]&0x80)&&!hh)) {
        rtc_status=0; last_sec=255; still=0; return;
    }
    if(rtc[2]&0x80) { hh=(u8)(unbcd(hh)%12); if(rtc[2]&0x20) hh+=12; rtc[2]=bcd(hh); }
    if(rtc[0]&0x80) rtc_status=1;
    else if(last_sec==255) rtc_status=2;
    else if(rtc[0]!=last_sec) { rtc_status=3; still=0; }
    else if(still<10 && ++still>=10) rtc_status=4;
    last_sec=rtc[0];
    control_alarm_clock((u8)(rtc_status==3 && bcd_ok(rtc[3],0x31) && rtc[3] &&
        bcd_ok(rtc[4],0x12) && rtc[4] && bcd_ok(rtc[6],0x99)),
        (u16)(unbcd(rtc[6])*512u+unbcd(rtc[4])*32u+unbcd(rtc[3])),unbcd(rtc[2]),unbcd(rtc[1]));
}
static void rtc_write(u8 command,u8 value)
{
    u8 i,j,x;
    RTC_CE=0; RTC_CLK=0; RTC_IO=1; delay_counts(8); RTC_CE=1; delay_counts(8);
    for(j=0;j<2;j++) {
        x=j ? value:command;
        for(i=0;i<8;i++) { RTC_IO=(x&1); delay_counts(4); RTC_CLK=1; delay_counts(4); RTC_CLK=0; delay_counts(4); x>>=1; }
    }
    RTC_CE=0; RTC_IO=1; delay_counts(8);
}
/* Menu items 2..7 edit one byte; the time editor handles items 0 and 1. */
static u8 __idata *setting_ref(void)
{
    switch(item) {
    case 2:return &c.alarm_on;
    case 3:return &c.seconds;
    case 4:return &c.gap;
    case 5:return &c.dry_limit;
    case 6:return &c.wet_limit;
    default:return &c.high_dry;
    }
}
static void commit(void)
{
    if(item==0) {
        rtc_write(0x8e,0);
        /* Save both fields only after minute confirmation. */
        rtc_write(0x84,bcd(editor.hour)); rtc_write(0x82,bcd(editor.minute));
        if(!rtc[3] || rtc[3]>0x31 || !rtc[4] || rtc[4]>0x12) {
            rtc_write(0x86,1); rtc_write(0x88,1); rtc_write(0x8a,7); rtc_write(0x8c,0);
        }
        rtc_write(0x80,0); last_sec=255; clock_poll();
    } else if(item==1) { c.ah=editor.hour; c.am=editor.minute; }
    else *setting_ref()=draft;
    if(item!=0) save_pending=1;
    if(item>=5 && item<=7) { c.stable=c.dry_run=0; c.dry_age=0; }
    if(item==1 || item==2) { c.alarm=0; c.phase_left=0; }
}
static void key_event(u8 key)
{
    u8 max,min=0,result;
    if(c.alarm==1) { control_key(key); screen=0; return; }
    if(!screen) { control_key(key); if(key==4) screen=1; return; }
    if(screen==2 && item<2) {
        result=editor_key(key);
        if(result==1) { commit(); screen=1; }
        if(result==2) screen=1;
        return;
    }
    if(key==4) { screen=screen==2 ? 1:0; return; }
    if(screen==3) return;
    if(screen==1) {
        if(key==1) item=(u8)((item+1)%10);
        if(key==2) item=item ? item-1:9;
        if(key==3) {
            if(item==8) { control_alarm_start(); screen=0; }
            else if(item==9) { ee_state=eeprom_at(0,&ee_value); screen=3; }
            else {
                if(item==0) editor_begin(rtc_status ? unbcd(rtc[2]):12,rtc_status ? unbcd(rtc[1]):0);
                else if(item==1) editor_begin(c.ah,c.am);
                else draft=*setting_ref();
                screen=2;
            }
        }
    } else {
        if(key==3) { commit(); screen=1; return; }
        max=item==3 ? 5:item==4 ? 120:item==5 ? 255:item==6 ? (u8)(c.dry_limit-1):1;
        if(item==3||item==4) min=1;
        if(item==5) min=(u8)(c.wet_limit+1);
        if(key==1 && draft<max) ++draft;
        if(key==2 && draft>min) --draft;
    }
}
static void render(void)
{
    u8 phase=(u8)((now()/50)&1),whole;
    u16 v;
    if(c.alarm==1) {
        line_set(phase ? "!!!  ALARM  !!!":"     ALARM"); line_send(0);
        line_set(phase ? ">>>  --:--  <<<":"     --:--"); two(5,c.ah); two(8,c.am); line_send(1); return;
    }
    if(notice_left) {
        line_set(nv_state==0 ? "SETTINGS SAVED":"SAVE FAILED"); line_send(0);
        line_set(nv_state==0 ? "24C02 VERIFIED":"RAM ONLY !"); line_send(1); --notice_left; return;
    }
    if(screen==1 || screen==2) {
        if(screen==2 && item<2) {
            line_set(item==0 ? (editor.phase ? "CLOCK:SET MIN":"CLOCK:SET HOUR") :
                                  (editor.phase ? "ALARM:SET MIN":"ALARM:SET HOUR")); line_send(0);
            line_set(editor.phase ? "--:-- S3:SAVE":"--:-- S3:NEXT");
            two(0,editor.hour); two(3,editor.minute);
            if(phase) { lcd_line[editor.phase ? 3:0]=' '; lcd_line[editor.phase ? 4:1]=' '; }
        } else {
            line_set(names[item]); line_send(0);
            if(item==2) {
                if(screen==1) line_set(c.alarm_on ? "ON  S3:EDIT":"OFF S3:EDIT");
                else line_set(draft ? "ON  S3:OK 4:ESC":"OFF S3:OK 4:ESC");
            }
            else {
                line_set(screen==1 ? "S3:SET S4:BACK":"--- S3:OK S4:ESC");
                if(screen==2) dec3(0,draft);
            }
        }
        line_send(1); return;
    }
    if(screen==3) {
        line_set("RTC:- EE:- NV:-"); lcd_line[13]=(u8)('0'+nv_state); lcd_line[4]=(u8)('0'+rtc_status); lcd_line[9]=(u8)('0'+ee_state); line_send(0);
        line_set("RAW:--- S4:BACK"); if(adc_valid) dec3(4,adc_raw); line_send(1); return;
    }
    line_set("--:-- DESK --.-C");
    if(rtc_status) { two(0,unbcd(rtc[2])); two(3,unbcd(rtc[1])); }
    if(c.mode) text_at(6,"AUTO");
    if(temp_status==T_OK) {
        v=temp_raw<0 ? (u16)(-temp_raw):(u16)temp_raw; whole=(u8)(v/16);
        if(temp_raw>=0 && whole<100) { two(11,whole); lcd_line[14]=(u8)('0'+((v%16)*10)/16); }
        else if(temp_raw<0 && whole<10) { lcd_line[11]='-'; lcd_line[12]=(u8)('0'+whole); lcd_line[14]=(u8)('0'+((v%16)*10)/16); }
    }
    line_send(0);
    line_set(c.soil==0 ? "ERR ":c.soil==1 ? "DRY ":c.soil==2 ? "OK  ":"WET ");
    if(c.mode) { text_at(4,"N:"); dec3(6,c.count); }
    else text_at(4,c.dry_run ? "WATER!":"READY");
    if(c.pump) lcd_line[10]='*';
    if(nv_state>=2) lcd_line[11]='!';
    text_at(12,c.mute ? "MUTE":"BEEP"); line_send(1);
}
static void clock_update(void)
{
    u16 day=c.last_day;
    clock_poll();
    if(c.last_day!=day) save_pending=1;
}
static u8 keys(void) { return (u8)((~P2>>1)&15); }
static void outputs_apply(void)
{
    if(c.stop) { EA=0; PUMP=1; pump_left=0; EA=1; c.stop=0; }
    if(c.start) { EA=0; pump_left=(u16)c.seconds*100; PUMP=0; EA=1; c.start=0; }
    sound_pattern=c.mute ? 0:c.alarm==1 ? 2:(!c.mode && c.dry_run) ? 1:0;
    led_pattern=c.alarm==1 ? 2:(!c.mode && c.dry_run) ? 1:0;
}
#include "telemetry.h"

void main(void)
{
    u8 stable,candidate,previous,n=0,k,key;
    u16 t,remain,key_at=0,temp_at_tick=0,second_at,view_at=0;
    EA=0; PUMP=1; BEEP=1; LED=1;
    S1=1; S2=1; S3=1; S4=1; LCD_E=0; LCD_RW=0; LCD_RS=0;
    ADC_CS=1; ADC_CLK=0; ADC_D=1; RTC_CE=0; RTC_CLK=0; RTC_IO=1;
    ONE=1; I2C_C=1; I2C_D=1;
    TMOD=1; TH0=(u8)(TIMER0_RELOAD>>8); TL0=(u8)TIMER0_RELOAD; TF0=0;
    T2CON=4; ET0=1; TR0=1; EA=1;
    telemetry_init();
    control_init(); lcd_init(); nv_load(); clock_update(); temp_status=T_CONVERT;
    stable=candidate=keys(); second_at=now(); render();
    for(;;) {
        t=now(); EA=0; remain=pump_left; EA=1;
        if(c.pump && !remain && !c.start) control_finished();
        if((u16)(t-key_at)>=1) {
            key_at=t; k=keys();
            if(k!=candidate) { candidate=k; n=0; }
            else if(n<2 && ++n==2 && candidate!=stable) {
                previous=stable; stable=candidate;
                if(!previous) { key=stable==1?1:stable==2?2:stable==4?3:stable==8?4:0; if(key) key_event(key); }
            }
        }
        if((u16)(t-second_at)>=100) {
            second_at+=100;
            adc_valid=adc_read(&adc_raw); control_sample(adc_valid,adc_raw);
            control_second(); clock_update();
        }
        if((u16)(t-temp_at_tick)>=20) { temp_at_tick=t; temp_step(t); }
        remote_before((u8)(stable|candidate|keys()));
        outputs_apply();
        remote_after();
        telemetry_poll(t);
        if(save_pending && !c.pump) { save_pending=0; nv_save(); notice_left=5; }
        if((u16)(t-view_at)>=20) { view_at=t; render(); }
    }
}


