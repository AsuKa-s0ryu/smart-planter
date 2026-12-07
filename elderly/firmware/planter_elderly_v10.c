/* Elderly planter V1.0.2, STC89C52, 12T. No RTC/EEPROM transactions. */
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
#define TICK_RELOAD 0xd8f0u
#elif FOSC == 11059200UL
#define TICK_RELOAD 0xdc00u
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

/* Timer2 powers off the loads even while the foreground is busy. */
void timer2_isr(void) ISR(5)
{
    TF2=0; /* Timer2 auto reload: no accumulated ISR reload latency. */
    ++ticks;
    if(++fast_phase>=100) fast_phase=0;
    if(++blink_phase>=20) blink_phase=0;
    if(++slow_phase>=500) slow_phase=0;
    LED=led_pattern==3 ? 0:led_pattern==2 ? (blink_phase<10 ? 0:1) :
        led_pattern==1 ? (fast_phase<50 ? 0:1) : 1;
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

/* Timer0 free-runs at FOSC/12 for the existing 1-wire/LCD/ADC timings. */
static void delay_counts(u8 n)
{
    u8 start;
#if FOSC == 12000000UL
    /* Approximate scaling, avoiding slow multiply/divide in 1-wire slots. */
    n=(u8)(n+(n>>4)+(n>>6));
#endif
    start=TL0;
    while ((u8)(TL0-start)<n) {}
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

static void line_set(const char *s)
{
    u8 i=0;
    while (i<16 && *s) lcd_line[i++]=(u8)*s++;
    while (i<16) lcd_line[i++]=' ';
}

/* Copy a short label without crossing the LCD's 16-column boundary. */
static void text_at(u8 pos,const char *text)
{
    while(pos<16 && *text) lcd_line[pos++]=*text++;
}

static void line_send(u8 row)
{
    u8 i;
    lcd_put(row ? 0xc0 : 0x80,0);
    for (i=0;i<16;i++) lcd_put(lcd_line[i],1);
}

static void dec3(u8 pos, u8 x)
{
    lcd_line[pos]=(u8)('0'+x/100);
    lcd_line[pos+1]=(u8)('0'+x/10%10);
    lcd_line[pos+2]=(u8)('0'+x%10);
}

static void adc_send(u8 value)
{
    ADC_D=value;
    delay_counts(4); ADC_CLK=1; delay_counts(4); ADC_CLK=0;
}

/* DO and DI are tied together. Release D BEFORE the null-bit falling edge. */
static u8 adc_read(u8 *out)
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

static u8 temp_step(u16 t)
{
    u8 i,j,b,lo=0,hi=0,crc=0;
    if (!temp_pending) {
        temp_at=t;
        if (!one_reset()) { temp_status=T_NO_DEV; return 1; }
        one_write(0xcc); one_write(0x44);
        temp_pending=1;
        return 0;
    }
    if ((u16)(t-temp_at)<80u) return 0;
    temp_pending=0;
    if (!one_read_bit()) { temp_status=T_BUSY; return 1; }
    if (!one_reset()) { temp_status=T_NO_DEV; return 1; }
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
    if (crc) { temp_status=T_CRC; return 1; }
    temp_raw=(s16)(((u16)hi<<8)|lo);
    temp_status=(temp_raw < -880 || temp_raw > 2000) ? T_CRC : T_OK;
    return 1;
}

#define E_STORAGE __idata
#include "elderly_control_v10.h"

/* Settings live in RAM. RTC/24C02 pins are parked, never transacted. */
static u8 screen,item,draft,detail,notice;
static u8 hour=12,minute,second;
static u16 mute_left;
static const char * const menu_names[]={
    "LOW TEMP C","HIGH TEMP C","WATER SECONDS","GAP MINUTES",
    "DRY ADC LIMIT","WET ADC LIMIT","HIGH ADC IS DRY","CLOCK HOUR","CLOCK MINUTE"
};
static void two(u8 pos,u8 value)
{
    lcd_line[pos]=(u8)('0'+value/10);
    lcd_line[pos+1]=(u8)('0'+value%10);
}
static u8 setting_get(void)
{
    switch(item) {
    case 0:return c.low;
    case 1:return c.high;
    case 2:return c.seconds;
    case 3:return c.gap;
    case 4:return c.dry_limit;
    case 5:return c.wet_limit;
    case 6:return c.high_dry;
    case 7:return hour;
    default:return minute;
    }
}
static void setting_commit(u16 t)
{
    switch(item) {
    case 0:c.low=draft;break;
    case 1:c.high=draft;break;
    case 2:c.seconds=draft;break;
    case 3:c.gap=draft;break;
    case 4:c.dry_limit=draft;break;
    case 5:c.wet_limit=draft;break;
    case 6:c.high_dry=draft;break;
    case 7:hour=draft;break;
    default:minute=draft;second=0;break;
    }
    if(item<7) control_reconfigure(t);
}
/* Events 5/6 are S4/S2 held for two seconds. */
static void key_event(u8 key,u16 t)
{
    u8 min=0,max=0;
    if(key==1 && c.pump) { control_stop(t);return; }
    if(!screen) {
        if(key==1) { control_manual(t);if(!c.pump) notice=10; }
        if(key==2) detail=!detail;
        if(key==3) mute_left=300;
        if(key==6) { control_ack();notice=0; }
        if(key==5) { c.setup=1;control_stop(t);screen=1;item=0; }
        return;
    }
    if(key==4) {
        if(screen==2) screen=1;
        else { screen=0;c.setup=0; }
        return;
    }
    if(screen==1) {
        if(key==1) item=(u8)((item+1)%9);
        if(key==2) item=item ? item-1:8;
        if(key==3) { draft=setting_get();screen=2; }
        return;
    }
    if(key==3) { setting_commit(t);screen=1;return; }
    switch(item) {
    case 0:min=5;max=20;break;
    case 1:min=25;max=45;break;
    case 2:min=1;max=5;break;
    case 3:min=1;max=120;break;
    case 4:min=(u8)(c.wet_limit+1);max=254;break;
    case 5:min=0;max=(u8)(c.dry_limit-1);break;
    case 6:max=1;break;
    case 7:max=23;break;
    default:max=59;break;
    }
    if(key==1 && draft<max) ++draft;
    if(key==2 && draft>min) --draft;
}
static void render(void)
{
    u16 v;
    if(screen) {
        line_set(menu_names[item]);line_send(0);
        line_set(screen==1 ? "--- S3:EDIT 4:OUT":"--- S3:OK 4:BACK");
        dec3(0,screen==1 ? setting_get():draft);line_send(1);return;
    }
    if(detail) {
        line_set("RAW:--- DIR:HIGH");
        if(c.soil_ok) dec3(4,c.raw);
        if(!c.high_dry) text_at(11,"LOW ");
        line_send(0);
    } else {
        line_set("--:-- AUTO --.-C");two(0,hour);two(3,minute);
        if(c.temp_ok) {
            v=temp_raw<0 ? (u16)(-temp_raw):(u16)temp_raw;
            dec3(10,(u8)(v/16));
            if(v<1600u) lcd_line[10]=' ';
            if(v<160u) lcd_line[11]=' ';
            if(temp_raw<0) lcd_line[v<160u ? 11:10]='-';
            lcd_line[14]=(u8)('0'+((v%16)*10)/16);
        }
        line_send(0);
    }
    if(!c.temp_ok) line_set(temp_status==T_CONVERT ? "TEMP CHECK":"TEMP ERROR");
    else if(c.temp_mode==E_LOW) line_set("LOW TEMP NO PUMP");
    else if(!c.warm_ready) line_set("COLD CHECK WAIT");
    else if(!c.soil_ok) line_set("SOIL ERROR");
    else if(c.retry_lock) line_set("CHECK WATER S2>>");
    else if(c.pump) line_set(c.temp_mode==E_HIGH ? "HOT PUMP ON":"WATERING...");
    else if(c.temp_mode==E_HIGH) line_set("HIGH TEMP ALERT");
    else if(c.cooldown) {
        line_set("WAIT ---m --s");dec3(5,(u8)(c.cooldown/60));two(10,(u8)(c.cooldown%60));
    } else if(notice) line_set("PUMP NOT ALLOWED");
    else if(c.dry_pending && !c.demand) line_set("DRY CHECK...");
    else if(detail) { line_set("L:-- H:-- N:-/3");two(2,c.low);two(7,c.high);lcd_line[12]=(u8)('0'+c.attempts); }
    else line_set(c.soil==3 ? "SOIL WET READY":"AUTO READY");
    line_send(1);
    if(notice) --notice;
}
static u8 keys(void) { return (u8)((~P2>>1)&15); }
static void outputs_apply(void)
{
    u8 alert=(u8)(!c.temp_ok || !c.soil_ok || c.temp_mode!=E_NORMAL || c.retry_lock);
    if(c.stop) { EA=0;PUMP=1;pump_left=0;EA=1;c.stop=0; }
    if(c.start) {
        EA=0;pump_left=(u16)c.pulse_seconds*100u;PUMP=0;EA=1;c.start=0;
    }
    led_pattern=alert ? 2:c.pump ? 1:3;
    sound_pattern=(alert && !mute_left) ? 1:0;
}
static void clock_second(void)
{
    if(mute_left) --mute_left;
    if(++second>=60) {
        second=0;
        if(++minute>=60) { minute=0;if(++hour>=24) hour=0; }
    }
}
void main(void)
{
    u8 stable,candidate,n=0,k,pressed_key=0,long_sent=0;
    u8 raw=0,valid;
    u16 t,remain,key_at=0,press_at=0,temp_tick=0,soil_tick=0,second_tick,view_tick=0;
    EA=0;PUMP=1;BEEP=1;LED=1;
    S1=1;S2=1;S3=1;S4=1;LCD_E=0;LCD_RW=0;LCD_RS=0;
    ADC_CS=1;ADC_CLK=0;ADC_D=1;ONE=1;
    RTC_CE=0;RTC_CLK=0;RTC_IO=1;I2C_D=1;I2C_C=1;
    /* Timer0 free-runs for short delays; Timer2 auto-reloads every 10ms. */
    TMOD=1;TH0=0;TL0=0;TR0=1;
    T2CON=0;RCAP2H=(u8)(TICK_RELOAD>>8);RCAP2L=(u8)TICK_RELOAD;
    TH2=RCAP2H;TL2=RCAP2L;TF2=0;ET2=1;TR2=1;EA=1;
    control_init();lcd_init();temp_status=T_CONVERT;
    /* A key held at boot must be released before it can act. */
    stable=candidate=keys();second_tick=now();
    for(;;) {
        t=now();
        if((u16)(t-temp_tick)>=20u) {
            temp_tick=t;
            if(temp_step(t)) control_temp((u8)(temp_status==T_OK),temp_raw,now());
        }
        if((u16)(t-soil_tick)>=100u) {
            soil_tick=t;valid=adc_read(&raw);control_soil(valid,raw,now());
        }
        t=now();control_poll(t);
        EA=0;remain=pump_left;EA=1;
        if(c.pump && !remain && !c.start) control_stop(t);
        if((u16)(t-key_at)>=1u) {
            key_at=t;k=keys();
            if(k!=candidate) { candidate=k;n=0; }
            else if(n<2 && ++n==2 && candidate!=stable) {
                stable=candidate;
                if(!stable) {
                    if(pressed_key && !long_sent && pressed_key!=1) key_event(pressed_key,t);
                    pressed_key=0;long_sent=0;
                } else if(stable==1 || stable==2 || stable==4 || stable==8) {
                    if(!pressed_key && !long_sent) {
                        pressed_key=stable==1 ? 1:stable==2 ? 2:stable==4 ? 3:4;
                        press_at=t;long_sent=0;
                        if(pressed_key==1) key_event(1,t);
                    } else { pressed_key=0;long_sent=1; }
                } else { pressed_key=0;long_sent=1; }
            }
            if(!screen && !long_sent && pressed_key && (u16)(t-press_at)>=200u) {
                if(pressed_key==4 || pressed_key==2) {
                    key_event(pressed_key==4 ? 5:6,t);long_sent=1;
                }
            }
        }
        if((u16)(t-second_tick)>=100u) {
            second_tick+=100u;
            clock_second();
        }
        outputs_apply();
        if((u16)(t-view_tick)>=20u) { view_tick=t;render(); }
    }
}
