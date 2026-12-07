#ifndef ELDERLY_CONTROL_V10_H
#define ELDERLY_CONTROL_V10_H
/* Portable control core. u8/u16/s16 must be 8/16/16 bit types. Tick = 10ms. */
#define E_NORMAL 0
#define E_LOW 1
#define E_HIGH 2
#define E_CONFIRM 3000u
#define E_FRESH 250u
#define E_DRY_CONFIRM 1000u
#define E_RETRY_MAX 3u
#ifndef E_STORAGE
#define E_STORAGE
#endif

static E_STORAGE struct {
    u8 low,high,seconds,gap,dry_limit,wet_limit,high_dry;
    u8 temp_ok,soil_ok,warm_ready,temp_mode,temp_target,temp_pending;
    u8 soil,raw,demand,dry_pending,attempts,retry_lock,setup;
    u8 pump,start,stop,pulse_seconds;
    u16 temp_at,soil_at,confirm_at,dry_at,pump_at,cool_at,cooldown;
} c;

static void control_init(void)
{
    u8 i;
    u8 *p=(u8 *)&c;
    for(i=0;i<sizeof(c);++i) p[i]=0;
    c.low=12; c.high=32; c.seconds=5; c.gap=10;
    c.dry_limit=180; c.wet_limit=130; c.high_dry=1;
    c.stop=1;
}

static void control_stop(u16 t)
{
    c.start=0;
    c.stop=1;
    if(c.pump) {
        c.pump=0;
        c.cooldown=(u16)c.gap*60u;
        c.cool_at=t;
    }
}

static void control_temp(u8 valid,s16 raw,u16 t)
{
    u8 target=c.temp_mode;
    s16 lo=(s16)c.low*16,hi=(s16)c.high*16;
    /* Never bridge a missing interval with an old confirmation timestamp. */
    if(!c.temp_ok || (u16)(t-c.temp_at)>E_FRESH) c.temp_pending=0;
    c.temp_at=t;
    c.temp_ok=(u8)(valid && raw>=-880 && raw<=2000);
    if(!c.temp_ok) {
        c.temp_pending=0; c.warm_ready=0;
        control_stop(t); return;
    }
    if(raw>lo) c.warm_ready=1;
    if(c.temp_mode==E_LOW) {
        if(raw>=lo+32) target=raw>=hi ? E_HIGH:E_NORMAL;
    } else if(c.temp_mode==E_HIGH) {
        if(raw<=hi-32) target=raw<=lo ? E_LOW:E_NORMAL;
    } else {
        if(raw<=lo) target=E_LOW;
        else if(raw>=hi) target=E_HIGH;
    }
    if(target==c.temp_mode) c.temp_pending=0;
    else if(!c.temp_pending || target!=c.temp_target) {
        c.temp_target=target; c.temp_pending=1; c.confirm_at=t;
    } else if((u16)(t-c.confirm_at)>=E_CONFIRM) {
        c.temp_mode=target; c.temp_pending=0;
    }
    if(c.temp_mode==E_LOW || !c.warm_ready) control_stop(t);
}

static void control_soil(u8 valid,u8 raw,u16 t)
{
    u8 v=c.high_dry ? raw:(u8)(255u-raw);
    if(!c.soil_ok || (u16)(t-c.soil_at)>E_FRESH) c.dry_pending=0;
    c.soil_at=t; c.soil_ok=valid; c.raw=raw;
    if(!valid) {
        c.soil=0; c.demand=c.dry_pending=0;
        control_stop(t); return;
    }
    c.soil=v>=c.dry_limit ? 1:v<=c.wet_limit ? 3:2;
    if(c.soil==3) {
        c.demand=c.dry_pending=c.attempts=c.retry_lock=0;
        control_stop(t);
    } else if(c.soil==1) {
        if(!c.dry_pending) { c.dry_pending=1; c.dry_at=t; }
        else if((u16)(t-c.dry_at)>=E_DRY_CONFIRM) c.demand=1;
    } else c.dry_pending=0;
}

static u8 control_allowed(void)
{
    return (u8)(c.temp_ok && c.soil_ok && c.warm_ready &&
        c.temp_mode!=E_LOW && !c.setup && !c.retry_lock && !c.cooldown);
}

static void control_start(u16 t)
{
    c.pulse_seconds=c.seconds; c.pump_at=t;
    c.pump=c.start=1; c.stop=0;
    ++c.attempts; /* Both manual and auto pulses count toward the burst budget. */
}

static void control_poll(u16 t)
{
    if(c.cooldown && (u16)(t-c.cool_at)>=100u) {
        c.cool_at+=100u; --c.cooldown;
    }
    if(c.temp_ok && (u16)(t-c.temp_at)>E_FRESH) {
        c.temp_ok=c.warm_ready=c.temp_pending=0;
    }
    if(c.soil_ok && (u16)(t-c.soil_at)>E_FRESH) {
        c.soil_ok=0; c.soil=c.demand=c.dry_pending=0;
    }
    if(c.pump && (u16)(t-c.pump_at)>=(u16)c.pulse_seconds*100u)
        control_stop(t);
    if(!c.temp_ok || !c.soil_ok || !c.warm_ready ||
       c.temp_mode==E_LOW || c.setup) control_stop(t);
    /* Allow absorption/cooldown after the last pulse before latching a warning. */
    if(!c.pump && !c.cooldown && c.attempts>=E_RETRY_MAX) c.retry_lock=1;
    if(!c.pump && c.demand && control_allowed()) control_start(t);
}

static void control_manual(u16 t)
{
    if(c.pump) control_stop(t);
    else if(control_allowed()) control_start(t);
}

static void control_ack(void)
{
    /* After checking/refilling water, deliberately hold S2 to re-arm. */
    c.retry_lock=c.attempts=c.demand=c.dry_pending=0;
}

static void control_reconfigure(u16 t)
{
    control_stop(t);
    c.temp_pending=0; c.temp_ok=c.warm_ready=0;
    c.soil_ok=0; c.soil=c.demand=c.dry_pending=0;
    /* Preserve active low protection and the retry budget across menu edits. */
}
#endif
