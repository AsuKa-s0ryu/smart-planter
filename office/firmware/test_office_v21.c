#include <assert.h>
#include <stdio.h>
#include "office_control_v21.h"
#include "office_editor_v21.h"
static void seconds(unsigned long n) { while(n--) control_second(); }
int main(void)
{
    unsigned i;
    control_init();
    assert(!c.pump && !c.mode);
    control_key(1); assert(c.start && c.pump && !c.auto_pump);
    control_key(1); assert(c.stop && !c.pump && c.cooldown==1800);
    control_key(3); assert(c.mute);
    control_key(2); assert(c.mode && !c.count && c.mute);
    control_sample(1,200); control_sample(1,200); assert(!c.dry_run);
    control_sample(1,200); assert(c.dry_run);
    seconds(1799); assert(!c.pump);
    control_second(); assert(c.pump && c.auto_pump);
    control_finished(); assert(c.count==1 && c.cooldown==1800);
    seconds(1799); assert(!c.pump); control_second(); assert(c.pump);
    control_sample(0,0); assert(!c.pump && !c.soil && c.stop);
    control_mode(); control_mode(); assert(!c.count);
    control_init(); c.dry_run=1;
    seconds(86399); assert(!c.mode); control_second(); assert(c.mode && !c.count);
    control_mode(); assert(!c.mode && !c.dry_age);
    control_init(); c.alarm_on=1;
    control_alarm_clock(0,1,17,30); assert(!c.alarm);
    control_alarm_clock(1,1,17,30); assert(c.alarm==1 && c.round==1);
    for(i=1;i<=4;i++) {
        seconds(29); assert(c.alarm==1 && c.round==i && c.phase_left==1);
        control_second();
        if(i<4) { assert(c.alarm==2 && c.phase_left==300); seconds(299); assert(c.alarm==2); control_second(); assert(c.alarm==1); }
    }
    assert(!c.alarm && c.round==4);
    control_alarm_clock(1,1,17,30); assert(!c.alarm);
    control_alarm_clock(1,2,17,30); assert(c.alarm==1);
    assert(control_key(1)==1 && !c.alarm && !c.pump);
    control_alarm_clock(1,2,17,30); assert(!c.alarm);
    control_alarm_start(); c.mute=1; seconds(30); assert(c.alarm==2);
    seconds(300); assert(c.alarm==1 && c.round==2 && c.mute);
    assert(control_key(2)==1 && !c.mode);
    control_init(); control_mode();
    control_sample(1,200); control_sample(1,200); control_sample(1,200);
    control_second(); assert(c.mode && c.pump && c.auto_pump);
    editor_begin(23,59); assert(!editor_key(1) && editor.hour==0);
    assert(!editor_key(2) && editor.hour==23);
    assert(!editor_key(3) && editor.phase==1);
    assert(!editor_key(1) && editor.minute==0);
    assert(!editor_key(2) && editor.minute==59);
    assert(editor_key(3)==1 && editor.hour==23 && editor.minute==59);
    editor_begin(12,30); editor_key(1); assert(editor_key(4)==2);
    editor_begin(12,30); editor_key(3); editor_key(1); assert(editor_key(4)==2);
    puts("PASS: manual/stop, mute/mode, direct AUTO + staged HH/MM editor, ADC fault, cooldown/count, 24h, alarm 30s/300s/4, dismiss consumption, daily latch, muted retries");
    return 0;
}

