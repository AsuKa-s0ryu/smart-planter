#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "office_control_v21.h"
static uint8_t chip[256];
static int budget=-1,offline,protected,writes;
static uint8_t nv_read(uint8_t address,uint8_t *out)
{ if(offline) return 0; *out=chip[address]; return 1; }
static uint8_t nv_write(uint8_t address,uint8_t value)
{
    if(offline || budget==0) return 0;
    if(budget>0) --budget;
    ++writes;
    if(!protected) chip[address]=value;
    return 1;
}
#include "office_nv_v23.h"
static void reboot(void) { control_init(); nv_load(); }
int main(void)
{
    uint8_t previous[256],active;
    unsigned i;
    int n,before;
    /* Use controller entry points too: same core is regression-tested separately. */
    control_init(); control_mode(); control_key(3); control_sample(1,200);
    control_sample(1,200); control_sample(1,200); control_second(); control_finished();
    control_stop(); control_alarm_start(); control_key(4);
    control_alarm_clock(0,1,17,30);
    memset(chip,255,sizeof chip); reboot(); assert(nv_state==1);
    c.mute=1; c.seconds=5; c.gap=120; c.dry_limit=200; c.wet_limit=40;
    c.high_dry=0; c.alarm_on=1; c.ah=8; c.am=15; c.last_day=13400;
    assert(nv_save()); active=nv_active; reboot();
    assert(nv_state==0 && c.mute==0 && c.seconds==5 && c.gap==120 &&
       c.dry_limit==200 && c.wet_limit==40 && !c.high_dry && c.alarm_on &&
       c.ah==8 && c.am==15 && c.last_day==13400 && !c.mode && !c.pump);
    before=writes; assert(nv_save() && writes==before);
    /* Sound is runtime-only: even a save request must not write this state. */
    before=writes; control_key(3); assert(c.mute==1);
    assert(nv_save() && writes==before);
    reboot(); assert(!c.mute && c.seconds==5 && c.alarm_on);
    /* V0.2.2 record with mute=1 must load other settings without restoring mute. */
    memcpy(nv_buf,nv_best,NV_SIZE); nv_buf[3]=1; nv_buf[14]=nv_crc();
    memcpy(chip+nv_active,nv_buf,NV_SIZE);
    before=writes; reboot();
    assert(!c.mute && c.seconds==5 && c.am==15 && writes==before);
    assert(nv_save() && writes==before); /* no migration write needed */
    memcpy(previous,chip,256);
    /* Cut power after each possible byte-write prefix. Old slot must survive. */
    for(n=0;n<16;n++) {
        memcpy(chip,previous,256); budget=-1; reboot(); c.am=16;
        budget=n; assert(!nv_save() && nv_state==3);
        budget=-1; reboot(); assert(nv_state==0 && c.am==15 && nv_active==active);
    }
    memcpy(chip,previous,256); reboot(); c.am=16; assert(nv_save());
    active=nv_active;
    for(i=0;i<15;i++) {
        chip[active+i]^=1; reboot(); assert(c.am==15);
        chip[active+i]^=1;
    }
    reboot(); assert(c.am==16);
    protected=1; c.am=17; assert(!nv_save() && nv_state==3);
    protected=0; reboot(); assert(c.am==16);
    for(i=0;i<260;i++) { c.gap=(c.gap==120)?119:120; assert(nv_save()); reboot(); assert(nv_state==0 && c.am==16 && !c.mute); }
    offline=1; reboot(); assert(nv_state==2 && c.seconds==1 && !c.mode);
    assert(!nv_save() && nv_state==3);
    puts("PASS: runtime-only mute, legacy config compatible, persistence/ranges, safe boot, no-change no-write, 16 power-cut prefixes, corrupt-slot fallback, write-protect, sequence wrap, NO ACK");
    return 0;
}

