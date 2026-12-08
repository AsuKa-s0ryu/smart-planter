/* Elderly-only C7/D7 protocol. UART ISR buffers bytes; foreground executes keys.
 * One six-byte request at a time, then the same buffer holds a frozen ACK.
 * Never retries an action; local keys and unchanged key_event() own behavior. */
#ifndef ELDERLY_REMOTE_H
#define ELDERLY_REMOTE_H
#ifndef RX_TIMEOUT_POINT
#define RX_TIMEOUT_POINT()
#endif
#ifdef __SDCC
#define RBIT __bit
#else
#define RBIT u8
#endif
static volatile TMEM u8 rx[6];
static volatile u8 rx_n,rx_at;
static u8 action_seq;
#define ack_pos (rx_n>=7u)
static volatile RBIT tx_ready;
static RBIT action_seen;

#ifdef __SDCC
/* Leaf ABI: ACC/B/DPL/PSW only; build declares --callee-saves crc8_byte. */
static u8 crc8_byte(u8 crc,u8 value) __naked
{
    crc;value;
    __asm
        mov a,dpl
        xrl a,_crc8_byte_PARM_2
        mov b,#8
    crc_loop$:
        add a,acc
        jnc crc_skip$
        xrl a,#7
    crc_skip$:
        djnz b,crc_loop$
        mov dpl,a
        ret
    __endasm;
}
#else
static u8 crc8_byte(u8 crc,u8 value)
{
    u8 i;
    crc^=value;
    for(i=0;i<8u;i++) crc=(u8)((crc<<1)^((crc&128u)?7u:0u));
    return crc;
}
#endif

void serial_isr(void) ISR(4)
{
    u8 v;
    if(TI) { TI=0;tx_ready=1; }
    if(RI) {
        v=SBUF;RI=0;
        if(rx_n<6u) {
            if(rx_n) { rx[(u8)(rx_n-1u)]=v;++rx_n; }
            else if(v==0xc7u) rx_n=1;
            rx_at=(u8)ticks;
        }
    }
}

static u8 remote_context(void)
{
    u8 state=screen ? (u8)(item+(screen==1u ? 2u:11u)):detail;
    return (u8)((state<<3)|((mute_left!=0)<<1)|(!PUMP));
}

static u8 remote_value(void) { return screen==2u ? draft:0u; }

static void remote_before(u8 local_busy)
{
    u8 i,crc=0,key;
    volatile u8 at;
    if(ack_pos) return;
    at=rx_at;RX_TIMEOUT_POINT();
    if((u8)((u8)ticks-at)>25u && at==rx_at) { rx_n=0;return; }
    if(rx_n!=6u) return;
    for(i=0;i<4u;i++) crc=crc8_byte(crc,rx[i]);
    key=rx[1];
    if(crc!=rx[4] || key>6u) { rx_n=0;return; }
    if(key) {
        if(action_seen && rx[0]==action_seq) key|=24u;
        else if(local_busy) key|=16u;
        else if(rx[2]!=remote_context() || rx[3]!=remote_value()) key|=8u;
        else { action_seq=rx[0];action_seen=1;key_event(key,now()); }
    }
    rx[1]=key;
    rx_n=7u; /* Await outputs_apply() before freezing physical context. */
}

static void remote_after(void)
{
    u8 i,crc=0;
    if(rx_n!=7u) return;
    rx[2]=remote_context();rx[3]=remote_value();rx[4]=0x25u;
    for(i=0;i<5u;i++) crc=crc8_byte(crc,rx[i]);
    rx[5]=crc;rx_n=8u;
}

static void remote_tx(void)
{
    SBUF=rx_n==8u ? 0xd7u:rx[(u8)(rx_n-9u)];
    tx_ready=0;
    if(++rx_n==15u) rx_n=0;
}
#endif
