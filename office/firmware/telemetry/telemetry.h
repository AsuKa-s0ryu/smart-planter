/* Office protocol 0x11. Foreground-only, no UART ISR, no EA changes. */
#ifndef OFFICE_TELEMETRY_H
#define OFFICE_TELEMETRY_H
#include <stddef.h>
#ifdef __SDCC
#define TMEM __idata
#else
#define TMEM
#endif
#define TM_PAYLOAD 36u
#define TM_FRAME 42u
#if FOSC == 11059200UL
#define TM_RELOAD 0xfdu /* 9600 exactly, 12T/SMOD0. */
#elif FOSC == 12000000UL
#define TM_RELOAD 0xf3u /* 2403.846 baud, +0.1603% from 2400. */
#else
#error Unsupported crystal for telemetry.
#endif

/* These five-byte groups must remain contiguous; preserve the original core. */
typedef char tm_settings_layout[(offsetof(Control,high_dry)-offsetof(Control,seconds)==4)?1:-1];
typedef char tm_alarm_layout[(offsetof(Control,round)-offsetof(Control,alarm_on)==4)?1:-1];
static TMEM u8 tm_data[TM_PAYLOAD];
static u8 tm_pos=TM_FRAME,tm_seq=255,tm_crc;
static u16 tm_when;

static void telemetry_init(void)
{
    /* Preserve Timer0's mode; Timer2 is never touched here. REN=0, ES=0. */
    TMOD=(u8)((TMOD&0x0fu)|0x20u);
    PCON&=0x7f; SCON=0x40;
    TH1=TM_RELOAD;TL1=TM_RELOAD;TF1=0;ET1=0;ES=0;TR1=1;TI=1;
}

static void telemetry_snapshot(u16 t)
{
    u8 i;
    u16 remain;
    /* Two equal reads: a 10ms ISR cannot tear both short consecutive reads.
     * No new interrupt-masking section is introduced. Physical output wins
     * over c.pump while foreground has not yet consumed ISR cutoff. */
    do { remain=pump_left; } while(remain!=pump_left);
    tm_data[0]=temp_status;
    tm_data[1]=(u8)temp_raw;tm_data[2]=(u8)(temp_raw>>8);
    tm_data[3]=adc_valid;tm_data[4]=adc_raw;tm_data[5]=c.soil;
    tm_data[6]=rtc_status;
    for(i=0;i<7;i++) tm_data[7+i]=rtc[i];
    tm_data[14]=c.mode;
    tm_data[15]=(u8)((PUMP?0:1)|(c.auto_pump<<1)|(c.mute<<2)|(screen?8:0));
    tm_data[16]=c.count;
    if(PUMP) remain=0;
    tm_data[17]=(u8)remain;tm_data[18]=(u8)(remain>>8);
    tm_data[19]=(u8)c.cooldown;tm_data[20]=(u8)(c.cooldown>>8);
    for(i=0;i<5;i++) {
        tm_data[21+i]=((TMEM u8 *)&c.seconds)[i];
        tm_data[26+i]=((TMEM u8 *)&c.alarm_on)[i];
    }
    tm_data[31]=(u8)c.phase_left;tm_data[32]=(u8)(c.phase_left>>8);
    tm_data[33]=nv_state;
    tm_data[34]=(u8)t;tm_data[35]=(u8)(t>>8);
}

static void telemetry_poll(u16 t)
{
    u8 value,i;
    if(tm_pos==TM_FRAME) {
        if((u16)(t-tm_when)<100u) return;
        tm_when=t;telemetry_snapshot(t);tm_pos=0;tm_crc=0;++tm_seq;
    }
    if(!TI) return; /* Never wait for a byte; foreground and pump ISR continue. */
    switch(tm_pos) {
    case 0:value=0xa5;break;
    case 1:value=0x5a;break;
    case 2:value=0x11;break;
    case 3:value=TM_PAYLOAD;break;
    case 4:value=tm_seq;break;
    case TM_FRAME-1:value=tm_crc;break;
    default:value=tm_data[tm_pos-5];break;
    }
    if(tm_pos>=2 && tm_pos<TM_FRAME-1) {
        tm_crc^=value;
        for(i=0;i<8;i++) tm_crc=(u8)((tm_crc<<1)^((tm_crc&0x80)?7:0));
    }
    TI=0;SBUF=value;++tm_pos;
}
#endif
