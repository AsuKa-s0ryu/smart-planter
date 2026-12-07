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
    c.mode=c.mute=c.soil=c.stable=c.dry_run=0;
    c.seconds=1; c.gap=30; c.dry_limit=120; c.wet_limit=80; c.high_dry=1;
    c.pump=c.auto_pump=c.start=c.stop=c.count=0;
    c.alarm_on=0; c.ah=17; c.am=30; c.alarm=c.round=0;
    c.phase_left=c.cooldown=0; c.last_day=65535u; c.dry_age=0;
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

