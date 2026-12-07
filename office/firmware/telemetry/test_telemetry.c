#include <assert.h>
#include <stdint.h>
#include <stdio.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef int16_t s16;
#include "../office_control_v21.h"
static u8 TMOD,PCON,SCON,TH1,TL1,TF1,ET1,ES,TR1,TI,SBUF;
static u8 PUMP,temp_status,adc_valid,adc_raw,rtc_status,rtc[7],screen,nv_state;
static volatile u16 pump_left;
static s16 temp_raw;
#ifndef FOSC
#define FOSC 12000000UL
#endif
#include "telemetry.h"

static unsigned collect(u16 t,u8 *out)
{
    unsigned n=0,i;
    for(i=0;i<100;i++) {
        telemetry_poll(t);
        if(!TI) { out[n++]=SBUF;TI=1; }
    }
    return n;
}
int main(void)
{
    u8 out[84];
    unsigned i,n;
    /* Exercise original controller functions; original regressions run separately. */
    control_init();control_key(3);control_mode();control_sample(1,200);
    control_sample(1,200);control_sample(1,200);control_second();control_finished();
    control_alarm_clock(0,1,17,30);
    TMOD=1;PCON=0x80;telemetry_init();
    assert(TMOD==0x21 && !(PCON&0x80) && SCON==0x40 && !ES && !ET1 && TR1);
    assert(TH1==TM_RELOAD && TL1==TM_RELOAD);
    temp_status=1;temp_raw=-88;adc_valid=1;adc_raw=201;rtc_status=3;
    rtc[0]=0x59;rtc[1]=0x58;rtc[2]=0x23;rtc[3]=0x07;rtc[4]=0x12;rtc[5]=1;rtc[6]=0x26;
    c.mode=1;c.mute=1;c.auto_pump=1;c.count=7;c.cooldown=1234;
    c.seconds=5;c.gap=120;c.dry_limit=180;c.wet_limit=80;c.high_dry=0;
    c.alarm_on=1;c.ah=6;c.am=30;c.alarm=2;c.round=3;c.phase_left=299;
    PUMP=0;pump_left=321;screen=2;nv_state=1;
    assert(collect(99,out)==0);
    /* UART backpressure must return immediately and leave the pending byte intact. */
    TI=0;telemetry_poll(100);assert(tm_pos==0);
    for(i=0;i<10000;i++) telemetry_poll(100);
    assert(tm_pos==0);TI=1;
    n=collect(100,out);assert(n==TM_FRAME && tm_pos==TM_FRAME);
    assert(out[0]==0xa5 && out[1]==0x5a && out[4]==0);
    assert(collect(199,out+TM_FRAME)==0);
    /* New snapshot at 1 second; freeze captured values while sending. */
    telemetry_poll(200);assert(tm_pos==1 && !TI);out[42]=SBUF;TI=1;
    temp_raw=777;adc_raw=44;
    assert(collect(200,out+43)==41);
    assert(out[46]==1 && out[48]==(u8)-88); /* sequence and frozen temp low */
    for(i=0;i<84;i++) printf("%02x",out[i]);puts("");
    /* Tick rollover keeps exactly the same 100-tick scheduling. */
    tm_when=65500;tm_pos=TM_FRAME;TI=1;
    assert(collect(63,out)==0);assert(collect(64,out)==TM_FRAME);
    PUMP=1;pump_left=99;
    assert(collect(164,out)==TM_FRAME);
    assert(out[5+17]==0 && out[5+18]==0 && !(out[5+15]&1));
    return 0;
}
