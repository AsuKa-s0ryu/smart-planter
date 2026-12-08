/* Compact physical-key protocol. Commands are foreground-only; UART ISR never
 * touches controller, display, EEPROM or loads. At most one command in flight. */
#ifndef OFFICE_REMOTE_H
#define OFFICE_REMOTE_H
#ifdef __SDCC
#define RBIT __bit
#else
#define RBIT u8
#endif
static volatile TMEM u8 rx[8];
static volatile u8 rx_at;
static volatile RBIT tx_ready,rx_lock,rx_overflow;
static RBIT action_seen;
static u8 action_seq;
#define ack_pos rx_tail

void serial_isr(void) ISR(4)
{
    u8 n,v;
    if(TI) { TI=0; tx_ready=1; }
    if(RI) {
        v=SBUF; RI=0;
        if(!rx_lock) {
            n=(u8)((rx_head+1u)&7u);
            if(n==rx_tail) rx_overflow=1;
            else { rx[rx_head]=v; rx_head=n; rx_at=(u8)ticks; }
        }
    }
}

static u8 remote_context(void)
{
    u8 state=0;
    if(screen==1) state=(u8)(1u+item);
    else if(screen==2) state=item<2 ? (u8)(11u+2u*item+editor.phase):(u8)(13u+item);
    else if(screen==3) state=21u;
    state<<=3;
    if(c.mode) state|=4u;
    if(c.mute) state|=2u;
    if(!PUMP) state|=1u;
    return state;
}

/* rx[] becomes a frozen ACK after validation. While locked the ISR drops all
 * incoming bytes. PC waits for ACK and never retries an actuation command.
 * This bounded backpressure also prevents queued keys crossing reconnects. */
static void remote_before(u8 local_busy)
{
    u8 p,seq,key,ctx,crc;
    if(rx_lock) return;
    if(rx_overflow || (u8)((u8)ticks-rx_at)>25u) {
        rx_tail=rx_head; rx_overflow=0; return;
    }
    p=rx_tail;
    if((u8)((rx_head-p)&7u)<5u) return;
    rx_tail=(u8)((p+1u)&7u);
    if(rx[p]!=0xc6u) return;
    seq=rx[(u8)((p+1u)&7u)]; key=rx[(u8)((p+2u)&7u)]; ctx=rx[(u8)((p+3u)&7u)];
    crc=crc8_byte(0u,seq); crc=crc8_byte(crc,key); crc=crc8_byte(crc,ctx);
    if(key>4u || crc!=rx[(u8)((p+4u)&7u)]) return;
    rx_lock=1;
    rx[0]=seq;
    if(key) {
        if(action_seen && seq==action_seq) key|=24u;
        else if(local_busy) key|=16u;
        else if(ctx!=remote_context()) key|=8u;
        else { action_seen=1; action_seq=seq; key_event(key); }
    }
    rx[1]=key;
    ack_pos=0;
}

/* Called after original outputs_apply: physical pump/mode/mute are post-key. */
static void remote_after(void)
{
    u8 i,crc=0;
    if(!rx_lock || ack_pos) return;
    rx[2]=remote_context(); rx[3]=0; rx[4]=0;
    if(screen==2) {
        if(item<2) { rx[3]=editor.hour; rx[4]=editor.minute; }
        else rx[3]=draft;
    }
    for(i=0;i<5u;i++) crc=crc8_byte(crc,rx[i]);
    rx[5]=crc;
    ack_pos=1;
}

/* The current 0x11 frame always finishes before ACK; following ACK status gets
 * first scheduling opportunity. No frame masks interrupts or spins on UART. */
static void remote_tx(void)
{
    u8 p;
    if(!ack_pos) return;
    p=ack_pos;
    SBUF=p==1u ? 0xd6u:rx[(u8)(p-2u)];
    tx_ready=0;
    if(p==7u) { rx_head=0; rx_tail=0; rx_lock=0; }
    else ack_pos=(u8)(p+1u);
}
#endif
