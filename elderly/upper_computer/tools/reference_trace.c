/* Host-only scenario oracle. Uses the unchanged V1.0.2 controller.
 * This is not a simulator of sensor electrical timing or the new MCU UART.
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef int16_t s16;
#include "elderly_control_v10.h"
static uint32_t tick;
static s16 temp=400;
static u8 raw=150,tvalid=1,svalid=1,physical,source,stop_code;
static u16 remain,mute_left,event_seq;
static unsigned event_count;
static struct { u8 code,value; u16 seq; uint32_t at; } events[64];
static void event(u8 code,u8 value) {
    assert(event_count<64);
    events[event_count].code=code;events[event_count].value=value;
    events[event_count].seq=event_seq++;events[event_count++].at=tick;
}
static void apply(u8 origin,u8 reason) {
    if(c.stop) {
        if(physical) {
            u8 value=reason==5 || reason==7 ? raw:reason==6 ? (tvalid?1:2):reason==3 || reason==4 ? c.attempts:0;
            physical=0;stop_code=reason;event((u8)(reason|(source<<6)),value);
        }
        remain=0;c.stop=0;
    }
    if(c.start) {
        physical=1;source=origin;remain=(u16)c.pulse_seconds*100u;
        stop_code=0;event((u8)(1|(origin<<6)),c.pulse_seconds);c.start=0;
    }
}
static void fresh(void) {
    control_temp(tvalid,temp,(u16)tick);apply(0,!tvalid?6:c.temp_mode==E_LOW?10:11);
    control_soil(svalid,raw,(u16)tick);apply(0,!svalid?7:5);
}
static void step(void) {
    ++tick;
    /* Mirror the original hard cutoff before the foreground poll. */
    if(remain && !--remain) { physical=0;stop_code=2;event((u8)(2|(source<<6)),0); }
    if(tick%100u==0) { fresh();if(mute_left) --mute_left; }
    control_poll((u16)tick);apply(2,3);
    if(physical) assert(c.temp_ok && c.soil_ok && c.warm_ready && c.temp_mode!=E_LOW && !c.setup && !c.retry_lock);
}
static void advance(uint32_t n) { while(n--) step(); }
static void manual(void) { control_manual((u16)tick);apply(1,4); }
static void sample(void) {
    u8 health=(u8)(c.temp_ok|(c.soil_ok<<1)|(c.warm_ready<<2)|(c.temp_pending<<3)|
        (c.dry_pending<<4)|(c.demand<<5)|(c.retry_lock<<6)|(c.setup<<7));
    u8 outputs=(u8)(physical|(c.pump<<1)|((mute_left!=0)<<4)|(c.setup<<6));
    u8 allowance=(u8)((!c.temp_ok)|((!c.soil_ok)<<1)|((!c.warm_ready)<<2)|
        ((c.temp_mode==E_LOW)<<3)|(c.setup<<4)|(c.retry_lock<<5)|((c.cooldown!=0)<<6)|(control_allowed()<<7));
    u16 te=c.temp_pending?(u16)((u16)tick-c.confirm_at):65535u;
    u16 de=c.dry_pending?(u16)((u16)tick-c.dry_at):65535u;
    u16 ta=(u16)((u16)tick-c.temp_at),sa=(u16)((u16)tick-c.soil_at);
    u8 flags=(u8)(c.temp_pending|(c.dry_pending<<1)|(c.demand<<2)|(c.temp_ok<<3)|(c.soil_ok<<4)|((ta>E_FRESH)<<5)|((sa>E_FRESH)<<6));
    unsigned j;
    if(c.temp_pending && te>E_CONFIRM) te=E_CONFIRM;
    if(c.dry_pending && de>E_DRY_CONFIRM) de=E_DRY_CONFIRM;
    printf("{\"s\":[%u,%u,%u,%d,%u,%u,%u,%u,%u,%u,%u,%u,%u,%u,%lu,0,0,%u,%u,%u,%u,%u,%u],",
        health,outputs,tvalid?1:2,temp,raw,c.soil,c.temp_mode,c.temp_target,physical?source:0,stop_code,
        c.attempts,allowance,physical?remain:0,c.cooldown,(unsigned long)tick,
        (unsigned)((12+tick/360000u)%24u),(unsigned)(tick/6000u%60u),(unsigned)(tick/100u%60u),
        mute_left,c.pulse_seconds,(unsigned)(((ta>E_FRESH)<<3)|((sa>E_FRESH)<<4)));
    printf("\"p\":[%u,0,%lu,%u,%u,%u,%u,%u,%u],\"e\":[",flags,(unsigned long)tick,ta,sa,te,
        c.temp_pending?(unsigned)(E_CONFIRM-te):65535u,de,c.dry_pending?(unsigned)(E_DRY_CONFIRM-de):65535u);
    for(j=0;j<event_count;j++) printf("%s[%u,%u,%u,%lu,0]",j?",":"",events[j].code,events[j].value,events[j].seq,(unsigned long)events[j].at);
    printf("]}\n");event_count=0;
}
static void third_wait(void) {
    raw=200;fresh();
    while(!(c.attempts==3 && !c.pump && c.cooldown)) step();
}
int main(int argc,char **argv) {
    const char *scene=argc>1?argv[1]:"normal";
    unsigned i;
    control_init();fresh();control_poll(0);apply(2,3);
    (void)control_reconfigure; /* This trace suite does not edit configuration. */
    if(!strcmp(scene,"dry") || !strcmp(scene,"auto")) { raw=200;fresh();if(!strcmp(scene,"auto")) advance(1000); }
    if(!strcmp(scene,"manual") || !strcmp(scene,"cooldown") || !strcmp(scene,"wet_stop")) {
        manual();
        if(!strcmp(scene,"cooldown")) advance(500);
        if(!strcmp(scene,"wet_stop")) { advance(100);raw=120;fresh(); }
    }
    if(!strcmp(scene,"low_confirm") || !strcmp(scene,"low") || !strcmp(scene,"low_release") || !strcmp(scene,"mute")) {
        temp=192;fresh();
        if(strcmp(scene,"low_confirm")) advance(3000);
        if(!strcmp(scene,"low_release")) { temp=224;fresh(); }
        if(!strcmp(scene,"mute")) mute_left=300;
    }
    if(!strcmp(scene,"high") || !strcmp(scene,"high_watering")) {
        temp=512;fresh();advance(3000);if(!strcmp(scene,"high_watering")) manual();
    }
    if(!strcmp(scene,"third_wait") || !strcmp(scene,"limit") || !strcmp(scene,"ack")) {
        third_wait();
        if(strcmp(scene,"third_wait")) { while(c.cooldown) step();control_poll((u16)tick);apply(2,3); }
        if(!strcmp(scene,"ack")) control_ack();
    }
    if(!strcmp(scene,"temp_fault")) { tvalid=0;fresh(); }
    if(!strcmp(scene,"soil_fault")) { svalid=0;fresh(); }
    if(!strcmp(scene,"setup")) { c.setup=1;control_stop((u16)tick);apply(0,12); }
    /* Preparation events occurred before this observation window; do not invent
       that the PC saw them. Keep events exactly at the first captured tick. */
    {
        unsigned n=0;
        for(i=0;i<event_count;i++) if(events[i].at==tick) events[n++]=events[i];
        event_count=n;
    }
    for(i=0;i<45;i++) { sample();advance(100); }
    return 0;
}
