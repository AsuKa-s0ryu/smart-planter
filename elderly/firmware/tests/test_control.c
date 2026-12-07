#include <stdint.h>
#include <stdio.h>
#include <assert.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef int16_t s16;
#include "../elderly_control_v10.h"
static uint32_t elapsed;
static u16 base,t;
static s16 degrees;
static u8 soil_value,temp_valid,soil_valid;
static unsigned starts;
static void consume(void) { if(c.start) ++starts; c.start=c.stop=0; }
static void begin(u16 first,s16 temp,u8 soil)
{
    control_init();base=t=first;elapsed=0;starts=0;
    c.seconds=2; /* Retain regression scenarios for the selectable 2-second setting. */
    degrees=temp;soil_value=soil;temp_valid=soil_valid=1;
    control_temp(1,temp,t);control_soil(1,soil,t);control_poll(t);consume();
}
static void advance(uint32_t ticks_to_run)
{
    uint32_t i;
    for(i=0;i<ticks_to_run;++i) {
        ++elapsed;t=(u16)(base+elapsed);
        if(elapsed%100==0) {
            control_temp(temp_valid,degrees,t);control_soil(soil_valid,soil_value,t);
        }
        control_poll(t);
        if(c.pump) {
            assert(c.temp_ok && c.soil_ok && c.warm_ready);
            assert(c.temp_mode!=E_LOW && !c.setup && !c.retry_lock);
            assert((u16)(t-c.pump_at)<(u16)c.pulse_seconds*100);
        }
        consume();
    }
}
static void set_temp(s16 v) { degrees=v;control_temp(1,v,t); }
static void test_default_seconds(void)
{
    begin(65000,25*16,150);
    control_init();assert(c.seconds==5);
    control_temp(1,degrees,t);control_soil(1,soil_value,t);
    control_manual(t);assert(c.pump && c.pulse_seconds==5);consume();
    advance(499);assert(c.pump);advance(1);assert(!c.pump && c.cooldown==600);
    begin(65000,25*16,200);
    control_init();assert(c.seconds==5);
    control_temp(1,degrees,t);control_soil(1,soil_value,t);control_poll(t);
    advance(1000);assert(c.pump && c.pulse_seconds==5);
    advance(499);assert(c.pump);advance(1);assert(!c.pump && c.cooldown==600);
    puts("defaults: manual and automatic 5-second pulse deadlines across tick wrap PASS");
}
static void test_temperature(void)
{
    begin(0,25*16,150);
    set_temp(12*16);advance(2999);assert(c.temp_mode==E_NORMAL);
    advance(1);assert(c.temp_mode==E_LOW);
    control_manual(t);assert(!c.pump);
    set_temp(14*16);advance(2900);assert(c.temp_mode==E_LOW);
    set_temp(14*16-1);advance(100);assert(c.temp_mode==E_LOW);
    set_temp(14*16);advance(2999);assert(c.temp_mode==E_LOW);
    advance(1);assert(c.temp_mode==E_NORMAL);
    set_temp(32*16);advance(3000);assert(c.temp_mode==E_HIGH);
    control_manual(t);assert(c.pump);consume();
    advance(200);assert(!c.pump);
    set_temp(30*16+1);advance(3100);assert(c.temp_mode==E_HIGH);
    set_temp(30*16);advance(3000);assert(c.temp_mode==E_NORMAL);
    begin(65000,12*16,200);advance(2999);assert(!c.pump && !starts);
    advance(1);assert(c.temp_mode==E_LOW && !starts);
    set_temp(14*16);advance(3000);assert(c.temp_mode==E_NORMAL && c.pump);
    puts("temperature: thresholds, hysteresis, reset, high-temp watering, cold boot, rollover PASS");
}
static void test_watering(void)
{
    begin(0,25*16,200);advance(999);assert(!starts);
    advance(1);assert(c.pump && starts==1);
    advance(199);assert(c.pump);advance(1);assert(!c.pump && c.cooldown==600);
    control_manual(t);assert(!c.pump);
    advance(59999);assert(starts==1);
    advance(1);assert(starts==2 && c.pump);
    advance(60200);assert(starts==3 && c.pump);
    advance(60200);assert(starts==3 && !c.pump && c.retry_lock);
    advance(200000);assert(starts==3);
    control_manual(t);assert(!c.pump);
    control_ack();assert(!c.retry_lock);advance(999);assert(!c.pump);
    advance(101);assert(c.pump);
    soil_value=120;advance(100);assert(!c.pump && !c.demand && !c.attempts);
    advance(60000);assert(!c.pump);
    begin(0,25*16,150);control_manual(t);assert(c.pump);consume();
    advance(20);control_manual(t);assert(!c.pump && c.cooldown==600);
    begin(0,25*16,200);c.high_dry=0;soil_value=55;
    control_reconfigure(t);advance(1200);assert(c.pump);
    begin(65000,25*16,200);c.gap=120;
    advance(1200);assert(!c.pump && c.cooldown==7200);
    advance(719999);assert(starts==1 && !c.pump);
    advance(1);assert(starts==2 && c.pump);
    puts("watering: dry confirm, pulse deadline, cooldown, retry budget, ack, wet stop, manual stop, polarity PASS");
}
static void test_faults(void)
{
    begin(0,25*16,150);control_manual(t);consume();
    control_temp(0,25*16,t);assert(!c.pump && !c.temp_ok);
    control_manual(t);assert(!c.pump);
    begin(0,25*16,150);control_manual(t);consume();
    control_soil(0,150,t);assert(!c.pump && !c.soil_ok);
    begin(0,25*16,150);control_manual(t);consume();
    control_poll(251);assert(!c.pump && !c.temp_ok && !c.soil_ok);
    begin(0,25*16,200);set_temp(12*16);advance(2000);
    control_temp(0,0,t);advance(100); /* A single bad reading cancels pending confirmation. */
    advance(2899);assert(c.temp_mode==E_NORMAL);advance(101);assert(c.temp_mode==E_LOW);
    begin(0,25*16,150);control_manual(t);consume();
    c.setup=1;control_poll(t);assert(!c.pump);
    c.setup=0;control_reconfigure(t);control_manual(t);assert(!c.pump);
    begin(0,25*16,200);set_temp(12*16);advance(2800);
    c.pump=1;c.pump_at=t;c.pulse_seconds=5; /* A currently running pulse must stop when low confirms. */
    advance(200);assert(!c.pump && c.temp_mode==E_LOW);
    puts("faults: disconnect, stale data, confirmation discontinuity, setup inhibit, low-temp immediate stop PASS");
}
static void test_random(void)
{
    uint32_t seed=1234567;
    unsigned i;
    begin(65000,25*16,150);
    for(i=0;i<1000000;++i) {
        seed=seed*1664525u+1013904223u;
        if(i%100==0) {
            degrees=(s16)((seed>>16)%800)-200;
            soil_value=(u8)(seed>>24);
            temp_valid=(u8)((seed&31)!=0);soil_valid=(u8)((seed&63)!=1);
        }
        if((seed&16383)==0) control_manual(t);
        if((seed&65535)==2) control_ack();
        advance(1);
    }
    puts("random: 1,000,000 ticks across repeated 16-bit wraps; watering invariants PASS");
}
int main(void) { test_default_seconds();test_temperature();test_watering();test_faults();test_random();puts("ALL CONTROL TESTS PASS");return 0; }
