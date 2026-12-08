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

/* Host-side Timer0 ISR preemption injection harness for O-05 verification. */
static int inject_step = -1;
static int hook_calls = 0;
static int inject_mode = 0; /* 0=none, 1=expire_once, 2=decrement_once, 3=continuous_storm */

static void maybe_preempt(void)
{
    ++hook_calls;
    if (inject_mode == 1 && hook_calls == inject_step) {
        if (pump_left && !--pump_left) PUMP = 1;
        inject_mode = 0;
    } else if (inject_mode == 2 && hook_calls == inject_step) {
        if (pump_left > 1) --pump_left;
        inject_mode = 0;
    } else if (inject_mode == 3) {
        /* Adversarial storm: keep decrementing pump_left on every read to verify bounded exit. */
        if (pump_left > 0) --pump_left;
        if (pump_left == 0) PUMP = 1;
    }
}

static u8 host_read_pump(void) { u8 v = PUMP; maybe_preempt(); return v; }
static u16 host_read_pump_left(void) { u16 v = pump_left; maybe_preempt(); return v; }

#define TM_READ_PUMP() host_read_pump()
#define TM_READ_PUMP_LEFT() host_read_pump_left()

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

static void test_o05_preemption_boundaries(void)
{
    u8 out[TM_FRAME];
    int boundary;
    /* Inject Timer0 final-tick expiration at every possible read boundary (1..4). */
    for (boundary = 1; boundary <= 4; ++boundary) {
        u8 flags;
        u16 remain;
        PUMP = 0;
        pump_left = 1;
        tm_pos = TM_FRAME;
        tm_when = 0;
        TI = 1;
        hook_calls = 0;
        inject_step = boundary;
        inject_mode = 1;
        assert(collect(100, out) == TM_FRAME);
        flags = out[5 + 15];
        remain = (u16)(out[5 + 17] | ((u16)out[5 + 18] << 8));
        /* Must NEVER emit inconsistent (pump=1, remain=0) or (pump=0, remain>0)! */
        if (flags & 1u) {
            assert(remain > 0u);
        } else {
            assert(remain == 0u);
        }
        /* For boundaries 1..3 (preempt before final read completes), retry catches expiry -> OFF/0. */
        if (boundary <= 3) {
            assert(!(flags & 1u) && remain == 0u);
        }
    }

    /* Inject mid-pulse decrement (pump_left 50 -> 49, PUMP stays 0): must stay consistent ON/49. */
    for (boundary = 1; boundary <= 3; ++boundary) {
        u8 flags;
        u16 remain;
        PUMP = 0;
        pump_left = 50;
        tm_pos = TM_FRAME;
        tm_when = 0;
        TI = 1;
        hook_calls = 0;
        inject_step = boundary;
        inject_mode = 2;
        assert(collect(100, out) == TM_FRAME);
        flags = out[5 + 15];
        remain = (u16)(out[5 + 17] | ((u16)out[5 + 18] << 8));
        assert((flags & 1u) && remain == 49u);
    }

    /* Adversarial storm: verify strictly bounded retry (<= 3 tries = 12 reads) and self-consistent frame. */
    PUMP = 0;
    pump_left = 100;
    tm_pos = TM_FRAME;
    tm_when = 0;
    TI = 1;
    hook_calls = 0;
    inject_mode = 3;
    assert(collect(100, out) == TM_FRAME);
    assert(hook_calls <= 12);
    {
        u8 flags = out[5 + 15];
        u16 remain = (u16)(out[5 + 17] | ((u16)out[5 + 18] << 8));
        assert(((flags & 1u) && remain > 0u) || (!(flags & 1u) && remain == 0u));
    }
    inject_mode = 0;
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
    /* Verify O-05 atomic pump/pump_left snapshot across all preemption points. */
    test_o05_preemption_boundaries();
    return 0;
}
