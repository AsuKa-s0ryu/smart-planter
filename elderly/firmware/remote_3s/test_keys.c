static void rx_timeout_point(void) {
    if(rx_timeout_inject) {
        rx_timeout_inject=0;SBUF=0;RI=1;serial_isr();
    }
}
static void request(u8 seq,u8 key,u8 ctx,u8 value,u8 local) {
    u8 i,body[6]={0xc7,seq,key,ctx,value,0},crc=0;
    for(i=1;i<5;i++) crc=crc8_byte(crc,body[i]);
    body[5]=crc;
    TI=0;for(i=0;i<6;i++) { SBUF=body[i];RI=1;serial_isr(); }
    assert(rx_n==6);remote_before(local);outputs_apply();remote_after();
    assert(rx_n==8);
}
static void finish_ack(void) {
    u8 i,crc=0,out[7];
    for(i=0;i<7;i++) { remote_tx();out[i]=SBUF; }
    assert(!rx_n && out[0]==0xd7 && out[5]==0x25);
    for(i=1;i<6;i++) crc=crc8_byte(crc,out[i]);
    assert(crc==out[6]);
}
static void remote_keys(void) {
    unsigned count=0;u8 s,k,v;
    ready();request(1,0,0,0,0);assert(rx[1]==0 && rx[2]==0);finish_ack();
    request(2,2,0,0,0);assert(detail && rx[2]==8);finish_ack();
    request(3,3,8,0,0);assert(mute_left==300 && rx[2]==10);finish_ack();
    request(4,5,10,0,0);assert(screen==1 && c.setup && rx[2]==18);finish_ack();
    request(5,3,18,0,0);assert(screen==2 && draft==12 && rx[2]==90 && rx[3]==12);finish_ack();
    request(6,1,90,12,0);assert(draft==13 && rx[3]==13);finish_ack();
    request(7,3,90,12,0);assert(rx[1]==11 && draft==13);finish_ack(); /* stale draft rejected */
    request(8,3,90,13,1);assert(rx[1]==19 && screen==2);finish_ack(); /* local key priority */
    request(9,3,90,13,0);assert(c.low==13 && screen==1);finish_ack();
    request(9,1,18,0,0);assert(rx[1]==25 && item==0);finish_ack(); /* duplicate seq */
    request(10,4,18,0,0);assert(!screen && !c.setup);finish_ack();
    c.retry_lock=1;c.attempts=3;c.cooldown=123;
    request(11,6,remote_context(),0,0);assert(!c.retry_lock && !c.attempts && c.cooldown==123);finish_ack();
    /* Protected manual request is accepted as a key, never as guaranteed pumping. */
    request(12,1,remote_context(),0,0);assert(PUMP && !c.pump);finish_ack();
    ready();request(1,1,0,0,0);assert(!PUMP && c.pump);finish_ack();
    request(2,1,1,0,0);assert(PUMP && !c.pump && c.cooldown==600);finish_ack();
    /* Reject bad CRC, wrong-product markers, incomplete frames, and recover. */
    ready();SBUF=0xc6;RI=1;serial_isr();assert(!rx_n);
    rx_n=6;memset((void *)rx,0,sizeof(rx));rx[4]=1;remote_before(0);assert(!rx_n);
    rx_n=3;rx_at=0;ticks=26;remote_before(0);assert(!rx_n);
    /* A complete command held by a blocked foreground also expires. */
    rx[0]=1;rx[1]=1;rx[2]=0;rx[3]=0;
    rx[4]=crc8_byte(crc8_byte(crc8_byte(crc8_byte(0,1),1),0),0);
    rx_n=6;rx_at=0;remote_before(0);assert(!rx_n && PUMP);
    /* A byte arriving after the cached timestamp must defeat old timeout. */
    rx_n=3;rx_at=0;rx_timeout_inject=1;remote_before(0);
    assert(rx_n==4 && rx_at==26);
    /* Differential every screen/item and all key events, each min/max draft. */
    for(s=0;s<3;s++) for(v=0;v<9;v++) for(k=1;k<=6;k++) {
        u8 step;
        for(step=0;step<3;step++) {
            ready();base_control_init();base_control_temp(1,400,0);base_control_soil(1,150,0);
            base_PUMP=PUMP;base_pump_left=pump_left;
            screen=base_screen=s;item=base_item=v;
            detail=base_detail=0;notice=base_notice=0;mute_left=base_mute_left=0;
            hour=base_hour=12;minute=base_minute=0;second=base_second=0;
            c.setup=base_c.setup=(u8)(s!=0);
            draft=base_draft=step==0 ? setting_min[v]:step==1 ? setting_max[v]:setting_get();
            /* Original draft may be temporarily beyond a dynamic soil bound,
             * but both real key handlers must still behave identically. */
            request(1,k,remote_context(),remote_value(),0);base_key_event(k,0);base_outputs_apply();
            assert(rx[1]==k);
            assert(!memcmp(&c,&base_c,sizeof(c)));
            assert(screen==base_screen && item==base_item && draft==base_draft && detail==base_detail);
            assert(PUMP==base_PUMP && pump_left==base_pump_left && mute_left==base_mute_left);
            finish_ack();++count;
        }
    }
    /* Every cooldown and every decimal byte at each valid LCD position. */
    for(count=0;count<=7200;count++) {
        ready();screen=0;c.cooldown=(u16)count;memcpy(&base_c,&c,sizeof(c));
        base_screen=0;base_detail=detail;base_notice=notice;base_hour=hour;base_minute=minute;base_second=second;
        base_render();char expected[2][17];memcpy(expected,display,sizeof(expected));
        render();assert(!memcmp(expected,display,sizeof(expected)));
    }
    puts("RX/ACK, all six keys, 486 baseline/local/remote comparisons, menu commit/cancel, duplicate/stale/busy, cooldown 0..7200 PASS");
}
static void three_second_limit(void) {
    unsigned automatic,i;
    for(automatic=0;automatic<2;automatic++) {
        ready();assert(c.seconds==3);
        if(automatic) { c.demand=1;control_poll(0); }
        else key_event(1,0);
        outputs_apply();assert(c.pulse_seconds==3 && pump_left==300 && !PUMP);
        /* No foreground progress: the real Timer2 function still cuts off. */
        for(i=0;i<299;i++) timer2_isr();
        assert(!PUMP && pump_left==1);
        timer2_isr();assert(PUMP && !pump_left && tm_cutcode);
    }
    ready();c.seconds=5;key_event(1,0);outputs_apply();
    assert(c.pulse_seconds==3 && pump_left==300); /* defensive clamp */
    ready();screen=2;item=2;draft=3;key_event(1,0);assert(draft==3);
    key_event(3,0);assert(c.seconds==3);
    assert(tm_build(2) && tm_tx[4]==3 && tm_tx[16]==3 && tm_tx[20]==6);
    puts("3-second manual/auto limit: on at tick299, off at tick300 with blocked foreground; menu cap and >3 clamp PASS");
}
int main(void) { scenarios();differential();flooding();remote_keys();three_second_limit();return 0; }
