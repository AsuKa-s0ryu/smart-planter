/* Included after mechanically adapted real firmware; no alternative control model. */
typedef struct {
    Control control;
    TimeEditor edit;
    u8 rtc7[7],hw_rtc[7],ee[256],buf[15],best[15];
    u8 scr,it,dr,ep,ev,rs,ls,st,sp,nl,na,ns,pu,fail;
    u16 left;
} Snapshot;
static void take(Snapshot *s)
{
    memset(s,0,sizeof(*s));s->control=c;s->edit=editor;
    memcpy(s->rtc7,rtc,7);memcpy(s->hw_rtc,fake_rtc,7);memcpy(s->ee,fake_eeprom,256);
    memcpy(s->buf,nv_buf,15);memcpy(s->best,nv_best,15);
    s->scr=screen;s->it=item;s->dr=draft;s->ep=ee_state;s->ev=ee_value;
    s->rs=rtc_status;s->ls=last_sec;s->st=still;s->sp=save_pending;s->nl=notice_left;
    s->na=nv_active;s->ns=nv_state;s->pu=PUMP;s->left=pump_left;s->fail=fake_fail;
}
static void restore(const Snapshot *s)
{
    c=s->control;editor=s->edit;
    memcpy(rtc,s->rtc7,7);memcpy(fake_rtc,s->hw_rtc,7);memcpy(fake_eeprom,s->ee,256);
    memcpy(nv_buf,s->buf,15);memcpy(nv_best,s->best,15);
    screen=s->scr;item=s->it;draft=s->dr;ee_state=s->ep;ee_value=s->ev;
    rtc_status=s->rs;last_sec=s->ls;still=s->st;save_pending=s->sp;notice_left=s->nl;
    nv_active=s->na;nv_state=s->ns;PUMP=s->pu;pump_left=s->left;fake_fail=s->fail;
}
static uint32_t digest=2166136261u;
static void hash_state(void)
{
    Snapshot s;const unsigned char *p;unsigned i;
    take(&s);p=(const unsigned char *)&s;
    for(i=0;i<sizeof(s);i++) digest=(digest^p[i])*16777619u;
}
static void reset_case(void)
{
    control_init();memset(&editor,0,sizeof(editor));screen=item=draft=ee_state=ee_value=0;
    fake_fail=save_pending=notice_left=still=nv_active=nv_state=0;
    memset(fake_eeprom,0xff,256);memset(nv_buf,0,15);memset(nv_best,0,15);
    fake_rtc[0]=0x30;fake_rtc[1]=0x59;fake_rtc[2]=0x23;fake_rtc[3]=1;fake_rtc[4]=1;fake_rtc[5]=1;fake_rtc[6]=0x26;
    memcpy(rtc,fake_rtc,7);rtc_status=3;last_sec=0x29;PUMP=1;pump_left=0;
}
#if TEST_REMOTE
static u8 seq_counter=0;
static void uart_byte(u8 v) { SBUF=v;RI=1;serial_isr();assert(!RI); }
static void enqueue(u8 seq,u8 key,u8 ctx,u8 corrupt)
{
    u8 crc=crc8_byte(crc8_byte(crc8_byte(0,seq),key),ctx);
    uart_byte(0xc6);uart_byte(seq);uart_byte(key);uart_byte(ctx);uart_byte((u8)(crc^corrupt));
}
static void finish_ack(u8 key,u8 result)
{
    u8 packet[7],i,crc=0;
    assert(rx_lock && ack_pos==1);
    for(i=0;i<7;i++) { remote_tx();packet[i]=SBUF; }
    assert(packet[0]==0xd6 && (packet[2]&7)==key && (packet[2]>>3)==result);
    for(i=1;i<6;i++) crc=crc8_byte(crc,packet[i]);
    assert(crc==packet[6] && !rx_lock && rx_head==rx_tail);
}
static void equivalent(u8 key)
{
    Snapshot before,expected,actual;u8 ctx;
    take(&before);ctx=remote_context();key_event(key);outputs_apply();take(&expected);
    restore(&before);rx_head=rx_tail=0;rx_lock=rx_overflow=0;
    enqueue(++seq_counter,key,ctx,0);remote_before(0);outputs_apply();remote_after();take(&actual);
    assert(!memcmp(&expected,&actual,sizeof(expected)));
    finish_ack(key,0);
}
#else
static void equivalent(u8 key) { key_event(key);outputs_apply(); }
#endif
static void common_regression(void)
{
    unsigned scenario,i;uint32_t rnd=0x12345678u;
    for(scenario=0;scenario<10;scenario++) {
        reset_case();
        /* Every menu and both editor confirmation/cancel phases. */
        equivalent(4);for(i=0;i<scenario;i++) equivalent(1);
        equivalent(3);
        for(i=0;i<260;i++) equivalent(1);
        for(i=0;i<260;i++) equivalent(2);
        equivalent(3);equivalent(1);equivalent(3);equivalent(4);
        if(save_pending && !c.pump) { save_pending=0;assert(nv_save());nv_load(); }
        hash_state();
        for(i=0;i<4000;i++) {
            rnd=rnd*1664525u+1013904223u;
            if(i%31==0) {control_sample((u8)((rnd>>16)&1),(u8)rnd);control_second();}
            if(i%67==0) {control_alarm_start();}
            if(i%11==0 && c.pump) {pump_left=0;PUMP=1;control_finished();}
            equivalent((u8)(1+((rnd>>24)&3)));
            if(save_pending && !c.pump) {save_pending=0;nv_save();}
            if(i%43==0) {fake_fail=(u8)(!fake_fail);nv_save();nv_load();}
            hash_state();
        }
    }
    printf("foreground trace %08lx; 45300 local/remote key comparisons\n",(unsigned long)digest);
}
#if TEST_REMOTE
static void protocol_regression(void)
{
    u8 saved,ctx,i,out[64];unsigned n;
    reset_case();ticks=0;telemetry_init();assert(SCON==0x50 && PT0 && ES && !TI && tx_ready);
    ctx=remote_context();enqueue(17,3,ctx,1);remote_before(0);assert(!rx_lock && !c.mute);
    rx_head=rx_tail=0;enqueue(17,3,ctx,0);remote_before(0);outputs_apply();remote_after();assert(c.mute);finish_ack(3,0);
    enqueue(17,0,0xff,0);remote_before(0);remote_after();finish_ack(0,0);assert(action_seq==17);
    enqueue(17,3,remote_context(),0);remote_before(0);remote_after();assert(c.mute);finish_ack(3,3);
    enqueue(18,1,ctx,0);remote_before(0);remote_after();assert(PUMP);finish_ack(1,1);
    enqueue(18,1,remote_context(),0);remote_before(8);remote_after();assert(PUMP);finish_ack(1,2);
    enqueue(18,1,remote_context(),0);remote_before(0);outputs_apply();remote_after();assert(!PUMP && pump_left==100);finish_ack(1,0);
    /* Physical Timer0 cutoff changes context, rejecting a delayed old press. */
    saved=remote_context();pump_left=1;timer0_isr();assert(PUMP && !pump_left);
    enqueue(19,1,saved,0);remote_before(0);remote_after();assert(PUMP);finish_ack(1,1);
    rx_head=rx_tail=0;uart_byte(0xc6);uart_byte(23);remote_before(0);assert(!rx_lock);
    ticks+=26;remote_before(0);assert(rx_head==rx_tail);
    for(i=0;i<32;i++) uart_byte(i);remote_before(0);assert(!rx_lock && rx_head==rx_tail && !rx_overflow);
    /* All exact context states/flags; no alternate state formula. */
    for(i=0;i<22;i++) {
        if(!i) {screen=0;item=0;}else if(i<11){screen=1;item=i-1;}
        else if(i<15){screen=2;item=(i-11)/2;editor.phase=(i-11)&1;}
        else if(i<21){screen=2;item=i-13;}else screen=3;
        c.mode=1;c.mute=1;PUMP=0;assert(remote_context()==(u8)((i<<3)|7));
    }
    /* Backpressure keeps both frozen status and frozen ACK unchanged. */
    reset_case();telemetry_init();ticks=100;telemetry_poll(100);out[0]=SBUF;
    enqueue(39,4,remote_context(),0);remote_before(0);outputs_apply();remote_after();saved=rx[2];
    uart_byte(0xc6);uart_byte(0);assert(rx[2]==saved);
    n=1;for(i=0;i<60;i++) {TI=1;serial_isr();telemetry_poll(100);if(n<49)out[n++]=SBUF;}
    assert(n==49 && out[0]==0xa5 && out[42]==0xd6 && !rx_lock);
    /* A one-second deadline crossing may not insert status in a partial ACK. */
    tm_pos=TM_FRAME;tm_when=100;ticks=199;
    enqueue(44,0,0,0);remote_before(0);remote_after();tx_ready=1;
    telemetry_poll(199);out[0]=SBUF;assert(out[0]==0xd6);
    for(i=1;i<7;i++) {TI=1;serial_isr();telemetry_poll(200);out[i]=SBUF;}
    assert(out[1]==44 && crc8_byte(crc8_byte(crc8_byte(crc8_byte(crc8_byte(0,out[1]),out[2]),out[3]),out[4]),out[5])==out[6]);
    TI=1;serial_isr();telemetry_poll(200);assert(SBUF==0xa5);
    tm_pos=TM_FRAME;tm_when=100;
    /* Pending ACK cannot starve a due one-second status frame. */
    enqueue(40,0,0,0);remote_before(0);remote_after();ticks=200;tx_ready=1;telemetry_poll(200);assert(SBUF==0xa5 && tm_pos==1);
    puts("protocol CRC/partial/timeout/duplicate/query/stale/local priority/flood/frozen ACK/status fairness PASS");
}
#endif
int main(void)
{
    common_regression();
#if TEST_REMOTE
    protocol_regression();
#endif
    return 0;
}
