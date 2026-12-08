/* Test actual functions; no reimplementation of the ISR or output controls. */
static void interrupt_at(unsigned point) {
    (void)point; ++reads;
    if(inject>=256) { if((inject&255)==point) {inject=0;timer2_isr();} }
    else if(inject) { --inject; timer2_isr(); }
}
static void reset(void) {
    control_init();ticks=tm_hi=pump_left=0;PUMP=1;EA=1;tm_guard=0;
    tm_cutcode=tm_slot[6]=tm_cause=tm_revision=0;
    tm_event_seq=tm_lost=0;tm_flags=1;tm_when=0;
    tm_pos=255;tm_seq=255;tm_crc=0;inject=reads=0;
    screen=item=draft=detail=notice=0;hour=12;minute=second=0;mute_left=0;
    temp_pending=0;temp_status=T_OK;temp_raw=25*16;
}
static void ready(void) {
    reset();control_temp(1,25*16,0);control_soil(1,150,0);tm_slot[6]=0;
}
static void event(u8 code,u8 source,u8 value) {
    assert((tm_slot[6]&63)==code);assert((tm_slot[6]>>6)==source);assert(tm_slot[7]==value);
}
static void manual(void) { ready();key_event(1,0);outputs_apply();event(1,1,5);tm_slot[6]=0; }
static void stop_reason(unsigned reason) {
    manual();ticks=7;
    switch(reason) {
    case 3: c.temp_at=c.soil_at=500;control_poll(500);break;
    case 4: key_event(1,7);break;
    case 5: control_soil(1,120,7);break;
    case 6: temp_status=4;control_temp(0,400,7);break;
    case 7: control_soil(0,222,7);break;
    case 8: c.soil_at=251;control_poll(251);break;
    case 9: c.temp_at=251;control_poll(251);break;
    case 10: c.temp_mode=E_LOW;control_temp(1,12*16,7);break;
    case 11: c.warm_ready=0;control_temp(1,12*16,7);break;
    case 12: key_event(5,7);tm_slot[6]=0;break;
    case 13: control_reconfigure(7);break;
    }
    /* Later repeated stops cannot change the first real path. */
    tm_reason(2);control_stop(7);outputs_apply();
    event((u8)reason,1,reason==3||reason==4 ? 1:reason==5 ? 120:reason==6 ? 4:reason==7 ? 222:0);
    assert(PUMP && !pump_left && !c.pump);
    assert(tm_slot[0]==7 && !tm_slot[1] && !tm_slot[2] && !tm_slot[3]);
    tm_slot[6]=0;outputs_apply();assert(!tm_slot[6]);
}
static void scenarios(void) {
    unsigned i;u8 frozen[32],sent[256];unsigned n=0;
    for(i=3;i<=13;++i) stop_reason(i);
    ready();c.demand=1;control_poll(0);outputs_apply();event(1,2,5);
    ready();c.demand=1;key_event(1,0);outputs_apply();event(1,1,5);
    ready();c.temp_ok=0;key_event(1,0);outputs_apply();event(14,0,1);assert(PUMP);
    ready();key_event(1,0);control_soil(1,120,0);outputs_apply();assert(PUMP && !tm_slot[6]);
    ready();PUMP=0;c.pump=1;assert(tm_build(1) && tm_tx[10]==3);control_stop(0);outputs_apply();event(23,3,0);
    manual();key_event(1,0);outputs_apply();tm_slot[6]=0;
    c.cooldown=0;key_event(1,0);control_soil(1,120,0);outputs_apply();
    assert(tm_build(1));assert(tm_tx[10]==0 && tm_tx[11]==4 && !tm_slot[6]);
    manual();ticks=65535;tm_hi=65535;pump_left=1;timer2_isr();
    assert(ticks==0 && tm_hi==0 && PUMP && tm_cutcode==(2|64));
    assert(!tm_cut_lo && !tm_cut_hi && !tm_slot[6]);
    tm_drain_cutoff();event(2,1,0);assert(!tm_cutcode);tm_slot[6]=0;tm_drain_cutoff();assert(!tm_slot[6]);
    /* Saturating loss, queue retains its original record, all attempts consume seq. */
    reset();tm_event_seq=65535;tm_event(16,1);event(16,0,1);assert(!tm_event_seq);
    tm_lost=65534;tm_event(15,0);tm_event(17,0);assert(tm_lost==65535 && tm_event_seq==2);event(16,0,1);
    tm_cutcode=2|128;tm_cut_lo=42;tm_cut_hi=4;tm_drain_cutoff();assert(!tm_cutcode && tm_event_seq==3 && tm_lost==65535);
    ready();tm_slot[6]=32;tm_cutcode=2|64;tm_cut_lo=42;tm_cut_hi=4;tm_event_seq=5;
    key_event(1,0);outputs_apply();assert(!tm_cutcode && tm_lost==2 && tm_event_seq==7 && !PUMP && tm_cause==1);
    /* Shared tuple is captured with at most two attempts. */
    ready();ticks=255;tm_hi=3;pump_left=1;PUMP=0;inject=1;
    assert(tm_capture());assert(tm_tx[18]==0 && tm_tx[19]==1 && tm_tx[20]==3 && (tm_tx[2]&128));
    assert(!(tm_tx[2]&1) && !tm_tx[14] && !tm_tx[15]);
    inject=100;reads=0;assert(!tm_capture());assert(reads<=16);inject=0;
    tm_pos=255;tm_when=(u16)(ticks-100u);TI=1;inject=100;i=tm_seq;
    telemetry_poll(ticks);assert(tm_pos==255 && TI && tm_seq==i);inject=0;
    for(i=0;i<24;++i) {
        ticks=(i<8) ? 255:65535;tm_hi=(i<16) ? 255:65535;
        pump_left=1;PUMP=0;tm_cutcode=0;inject=256+(i%8);
        assert(tm_capture());assert(!(tm_tx[2]&1) && (tm_tx[2]&128));
        assert(!tm_tx[14] && !tm_tx[15]);
        assert(((u16)tm_tx[18]|((u16)tm_tx[19]<<8))==ticks);
        assert(((u16)tm_tx[20]|((u16)tm_tx[21]<<8))==tm_hi);
    }
    /* Failure after both attempts loses UI event, never invents timestamp. */
    tm_slot[6]=0;inject=100;i=tm_event_seq;tm_event(15,0);assert(!tm_slot[6] && tm_event_seq==(u16)(i+1));inject=0;
    /* Per-frame freezing, TI backpressure including CRC, shared seq wrap. */
    ready();TMOD=0x81;PCON=255;SCON=0xff;telemetry_init();
    assert(TMOD==0x21 && PCON==127 && SCON==0x40 && TH1==0xf3 && TL1==0xf3 && !ES && !ET1 && TR1 && TI);
    for(i=0;i<500 && n<3;++i) { TI=1;telemetry_poll(0);if(!TI) { sent[n++]=SBUF; } }
    assert(n==3 && sent[0]==0xa5 && sent[1]==0x5a && sent[2]==0x21 && tm_seq==0);
    memcpy(frozen,tm_tx,32);c.raw=123;ticks=100;
    TI=0;for(i=0;i<100;++i) telemetry_poll(100);assert(!memcmp(frozen,tm_tx,32) && tm_pos==3);
    while(tm_pos<tm_len+6) { TI=1;telemetry_poll(100); }
    TI=0;telemetry_poll(100);assert(!memcmp(frozen,tm_tx,32));
    /* Real menu commits, wrap, exact progress ages and sentinels. */
    ready();tm_revision=255;screen=2;item=0;draft=13;setting_commit(0);assert(!tm_revision && c.low==13 && (tm_flags&1));
    event(32,0,13);tm_slot[6]=0;item=8;draft=59;setting_commit(0);event(40,0,59);assert(minute==59 && tm_revision==1);
    ticks=4000;c.temp_at=4000;c.soil_at=3749;c.temp_pending=1;c.confirm_at=0;c.dry_pending=0;c.demand=1;
    assert(tm_build(4));assert(tm_tx[0]==4 && tm_tx[7]==0 && tm_tx[8]==0 && tm_tx[9]==251 && (tm_tx[1]&64));
    assert(tm_tx[11]==(3000&255) && tm_tx[12]==(3000>>8) && !tm_tx[13] && !tm_tx[14] && tm_tx[15]==255 && tm_tx[17]==255);
    c.temp_ok=0;c.temp_at=ticks;assert(tm_build(4));assert(!(tm_tx[1]&8) && !tm_tx[7] && !tm_tx[8]);
    c.dry_pending=1;c.dry_at=0;assert(tm_build(4));assert(tm_tx[15]==232 && tm_tx[16]==3 && !tm_tx[17] && !tm_tx[18]);
    {
        static const u8 values[]={13,33,3,11,181,131,0,15,45};
        ready();for(i=0;i<9;++i) { item=(u8)i;draft=values[i];setting_commit(0);event((u8)(32+i),0,values[i]);tm_slot[6]=0; }
        assert(tm_revision==9 && tm_build(2) && tm_tx[1]==9 && !memcmp(tm_tx+2,values,7));
        assert(hour==15 && minute==45 && second==0);
    }
    render();assert(display[0][16]==0);P2=0xff;assert(keys()==0);P2=0xfd;assert(keys()==1);
    hour=23;minute=59;second=59;mute_left=300;clock_second();assert(!hour && !minute && !second && mute_left==299);
    puts("actual control/UI/ISR: all stop causes, true sources, cancellation, cutoff mailbox, loss/seq wrap, snapshot conflicts, TI freeze, commit/progress PASS");
}
static void differential(void) {
    uint32_t seed=1234567,i;u16 t;u8 valid,raw;char base_display[2][17];s16 temp;
    reset();base_control_init();base_ticks=base_pump_left=0;base_PUMP=1;
    fast_phase=blink_phase=base_fast_phase=base_blink_phase=0;slow_phase=base_slow_phase=0;
    sound_pattern=led_pattern=base_sound_pattern=base_led_pattern=0;LED=BEEP=base_LED=base_BEEP=1;
    for(i=0;i<1000000;++i) {
        seed=seed*1664525u+1013904223u;timer2_isr();base_timer2_isr();t=ticks;
        tm_drain_cutoff();
        if(i%100==0) {
            temp=(s16)((seed>>16)%800)-200;valid=(u8)((seed&31)!=0);
            temp_raw=temp;control_temp(valid,temp,t);base_control_temp(valid,temp,t);
            raw=(u8)(seed>>24);valid=(u8)((seed&63)!=1);
            control_soil(valid,raw,t);base_control_soil(valid,raw,t);
        }
        control_poll(t);base_control_poll(t);
        if(c.pump && !pump_left && !c.start) {tm_reason(12);control_stop(t);}
        if(base_c.pump && !base_pump_left && !base_c.start) base_control_stop(t);
        if((seed&16383)==0) {key_event(1,t);base_key_event(1,t);}
        if((seed&65535)==2) {key_event(6,t);base_key_event(6,t);}
        if(i%16001==0) {key_event(5,t);base_key_event(5,t);}
        if(i%16001==1) {key_event(3,t);base_key_event(3,t);}
        if(i%16001==2) {key_event(1,t);base_key_event(1,t);}
        if(i%16001==3) {key_event(3,t);base_key_event(3,t);}
        if(i%16001==4) {key_event(4,t);base_key_event(4,t);}
        if(i%100==0) {clock_second();base_clock_second();}
        outputs_apply();base_outputs_apply();
        TI=(u8)(i%4==0);telemetry_poll(t);
        assert(sizeof(c)==sizeof(base_c) && !memcmp(&c,&base_c,sizeof(c)));
        assert(ticks==base_ticks && pump_left==base_pump_left && PUMP==base_PUMP && LED==base_LED && BEEP==base_BEEP);
        assert(sound_pattern==base_sound_pattern && led_pattern==base_led_pattern);
        assert(screen==base_screen && item==base_item && draft==base_draft && detail==base_detail && notice==base_notice);
        assert(hour==base_hour && minute==base_minute && second==base_second && mute_left==base_mute_left);
        if(i%20==0) {base_render();memcpy(base_display,display,sizeof(display));render();assert(!memcmp(base_display,display,sizeof(display)));}
    }
    puts("1,000,000 actual original/derived control + UI + ISR ticks: every c byte, clock/mute/menu, PUMP/LED/BEEP and LCD identical PASS");
}
static void flooding(void) {
    unsigned i,types[5]={0};FILE *f;unsigned last_status=0,max_gap=0;
    ready();telemetry_init();temp_raw=-880;tm_hi=0x1234;tm_seq=254;
    f=fopen("host_uart.bin","wb");assert(f);
    for(i=0;i<40000;++i) {
        ticks=(u16)(i/2);if(i%4==0) TI=1;
        tm_event(32,(u8)i);telemetry_poll(ticks);
        if(!TI && i%4==0) {
            fputc(SBUF,f);
            if(tm_pos==1) {
                ++types[tm_tx[0]];
                if(tm_tx[0]==1) {unsigned gap=ticks-last_status;if(gap>max_gap)max_gap=gap;last_status=ticks;}
            }
        }
    }
    /* Deliberately only 50 bytes/s: slower than the target group budget. Even
       overloaded, group/event/dirty-param arbitration must remain bounded. */
    fclose(f);assert(types[1]>100 && types[2]>=10 && types[3]>100 && types[4]==types[1]);assert(max_gap<=230);
    printf("continuous event flood: status=%u progress=%u parameter=%u event=%u max status opportunity gap=%u ticks PASS\n",types[1],types[4],types[2],types[3],max_gap);
}
int main(void) { scenarios();differential();flooding();return 0; }
