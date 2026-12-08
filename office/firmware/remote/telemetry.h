/* V0.2.7: unchanged Office 0x11 snapshots and frame-boundary key ACKs. */
#ifndef OFFICE_TELEMETRY_H
#define OFFICE_TELEMETRY_H
#include <stddef.h>
#ifdef __SDCC
#define TMEM __idata
#define TCODE __code
#define TDATA_AT_0B __data __at(0x0b)
#else
#define TMEM
#define TCODE
#define TDATA_AT_0B
#endif
#define TM_PAYLOAD 36u
#define TM_FRAME 42u
#define TM_LO_LEN 16u
#define TM_HI_LEN (TM_PAYLOAD - TM_LO_LEN)
#if FOSC == 11059200UL
#define TM_RELOAD 0xfdu /* 9600 exactly, 12T/SMOD0. */
#elif FOSC == 12000000UL
#define TM_RELOAD 0xf3u /* 2403.846 baud, +0.1603% from 2400. */
#else
#error Unsupported crystal for telemetry.
#endif

/* Test hooks for host-side Timer0 ISR preemption injection; zero cost on 8052. */
#ifndef TM_READ_PUMP
#define TM_READ_PUMP() ((u8)PUMP)
#endif
#ifndef TM_READ_PUMP_LEFT
#define TM_READ_PUMP_LEFT() (pump_left)
#endif

/* These five-byte groups must remain contiguous; preserve the original core. */
typedef char tm_settings_layout[(offsetof(Control,high_dry)-offsetof(Control,seconds)==4)?1:-1];
typedef char tm_alarm_layout[(offsetof(Control,round)-offsetof(Control,alarm_on)==4)?1:-1];

/* Pack 5B telemetry state + low 16B frozen snapshot into unused 0x0B..0x1F DATA gap.
 * Linker map audit enforces s_OSEG + l_OSEG <= 0x0B and sizeof(TM_State) == 21. */
typedef struct {
    u8 pos;
    u8 seq;
    u8 crc;
    volatile u8 rx_head,rx_tail;
    u8 lo[TM_LO_LEN];
} TM_State;

#ifdef __SDCC
typedef char tm_state_size_check[(sizeof(TM_State)==21u)?1:-1];
#endif

static TDATA_AT_0B TM_State tm_st;
static TMEM u8 tm_hi[TM_HI_LEN];
static TCODE const u8 tm_hdr[4]={0xa5u,0x5au,0x11u,TM_PAYLOAD};

#define tm_pos (tm_st.pos)
#define tm_seq (tm_st.seq)
#define tm_crc (tm_st.crc)
#define tm_when (*((TMEM u16 *)&tm_hi[18]))
#define rx_head (tm_st.rx_head)
#define rx_tail (tm_st.rx_tail)

#include "remote.h"

static void telemetry_init(void)
{
    /* Preserve Timer0 mode, enable RX and serial IRQ; Timer0 has higher priority.
     * Timer2 remains the original short-delay clock. No frame masks EA. */
    tm_st.pos=TM_FRAME;
    tm_st.seq=255u;
    tm_when=0u; rx_head=0u; rx_tail=0u;
    TMOD=(u8)((TMOD&0x0fu)|0x20u);
    PCON&=0x7f; SCON=0x50;
    TH1=TM_RELOAD;TL1=TM_RELOAD;TF1=0;ET1=0;PT0=1;ES=1;TR1=1;TI=0;
    tx_ready=1;
}

static void telemetry_snapshot(u16 t)
{
    u8 i,p1,p2,tries;
    u16 remain,remain2;
    /* Bounded lock-free atomic snapshot of physical PUMP and volatile pump_left.
     * No EA masking is introduced; Timer0 ISR can only transition PUMP 0->1 while
     * decrementing pump_left to 0, so p1==p2 && remain==remain2 linearizes both
     * fields to a single consistent instant. Worst-case bounded to 3 attempts. */
    p2=1u; remain=0u;
    for(tries=0u;tries<3u;tries++) {
        p1=TM_READ_PUMP();
        remain=TM_READ_PUMP_LEFT();
        p2=TM_READ_PUMP();
        remain2=TM_READ_PUMP_LEFT();
        if(p1==p2 && remain==remain2) break;
    }
    if(p2 || remain==0u) { p2=1u; remain=0u; }

    tm_st.lo[0]=temp_status;
    tm_st.lo[1]=(u8)temp_raw;tm_st.lo[2]=(u8)(temp_raw>>8);
    tm_st.lo[3]=adc_valid;tm_st.lo[4]=adc_raw;tm_st.lo[5]=c.soil;
    tm_st.lo[6]=rtc_status;
    for(i=0u;i<7u;i++) tm_st.lo[7u+i]=rtc[i];
    tm_st.lo[14]=c.mode;
    tm_st.lo[15]=(u8)((p2?0u:1u)|(c.auto_pump<<1)|(c.mute<<2)|(screen?8u:0u));

    tm_hi[0]=c.count;
    tm_hi[1]=(u8)remain;tm_hi[2]=(u8)(remain>>8);
    tm_hi[3]=(u8)c.cooldown;tm_hi[4]=(u8)(c.cooldown>>8);
    for(i=0u;i<5u;i++) {
        tm_hi[5u+i]=((TMEM u8 *)&c.seconds)[i];
        tm_hi[10u+i]=((TMEM u8 *)&c.alarm_on)[i];
    }
    tm_hi[15]=(u8)c.phase_left;tm_hi[16]=(u8)(c.phase_left>>8);
    tm_hi[17]=nv_state;
    tm_hi[18]=(u8)t;tm_hi[19]=(u8)(t>>8);
}

static void telemetry_poll(u16 t)
{
    u8 value,pos;
    pos=tm_st.pos;
    if(pos==TM_FRAME) {
        /* Once the ACK marker is sent, finish its frame across a status deadline. */
        if((u16)(t-tm_when)<100u || (rx_lock && ack_pos>1u)) {
            if(rx_lock && tx_ready) remote_tx();
            return;
        }
        tm_when=t;telemetry_snapshot(t);pos=0u;tm_st.pos=0u;tm_st.crc=0u;++tm_st.seq;
    }
    if(!tx_ready) return; /* Never wait for a byte; foreground and pump ISR continue. */
    if(pos<4u) value=tm_hdr[pos];
    else if(pos==4u) value=tm_st.seq;
    else if(pos==TM_FRAME-1u) value=tm_st.crc;
    else if(pos<(u8)(5u+TM_LO_LEN)) value=tm_st.lo[(u8)(pos-5u)];
    else value=tm_hi[(u8)(pos-(5u+TM_LO_LEN))];
    if(pos>=2u && pos<TM_FRAME-1u) {
        tm_st.crc=crc8_byte(tm_st.crc,value);
    }
    tx_ready=0;SBUF=value;tm_st.pos=(u8)(pos+1u);
}
#endif
