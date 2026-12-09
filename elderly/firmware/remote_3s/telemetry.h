/* Elderly 0x21 (V1.0.4 telemetry). Foreground only, one byte/poll. Elderly V1.0.5 RX/ACK extension. */
#ifndef ELDERLY_TELEMETRY_H
#define ELDERLY_TELEMETRY_H
#ifdef __SDCC
#define TMEM __idata
#define TCODE __code
#else
#define TMEM
#define TCODE
#endif
#ifndef TM_CAPTURE_POINT
#define TM_CAPTURE_POINT(p)
#endif
#if FOSC == 11059200UL
#define TM_RELOAD 0xf4 /* Same configured HC-05 UART: 2400 exactly, 12T/SMOD0. */
#define TM_PROFILE 2
#elif FOSC == 12000000UL
#define TM_RELOAD 0xf3
#define TM_PROFILE 0
#else
#error Unsupported UART clock
#endif
/* E-06: 2-slot circular FIFO (each 8B: time4, seq2, code_source, value) + 1B packed head/count.
 * tm_q low bit = read head (0..1); upper nibble (tm_q >> 4) = count (0..2). */
static TMEM u8 tm_tx[32],tm_slot[2][8],tm_q;
#define TM_Q_HAS() (tm_q&0xf0u)
#define TM_Q_FULL() (tm_q>=0x20u)
#define TM_Q_RD() (tm_q&1u)
#define TM_Q_WR() ((u8)((tm_q+(tm_q>>4))&1u))
/* SDCC does not split DSEG around bit RAM. The verified 21-byte gap after
 * bank0/OSEG and before bit RAM is reserved explicitly. build.py + verify_assembly.py
 * audit linker .map s_OSEG+l_OSEG <= 0x0B and every overlay/register bank. */
typedef struct {
    volatile u16 hi,cut_lo,cut_hi;
    volatile u8 guard,cutcode,cause;
    u16 event_seq,lost,when;
    u8 pos,len,seq,crc,revision,flags;
} TM_State;
#ifdef __SDCC
static __data __at(0x0b) TM_State tm_state;
typedef char tm_state_size[(sizeof(TM_State)==21)?1:-1];
#else
static TM_State tm_state;
#endif
#define tm_hi tm_state.hi
#define tm_cut_lo tm_state.cut_lo
#define tm_cut_hi tm_state.cut_hi
#define tm_guard tm_state.guard
#define tm_cutcode tm_state.cutcode
#define tm_cause tm_state.cause
#define tm_event_seq tm_state.event_seq
#define tm_lost tm_state.lost
#define tm_when tm_state.when
#define tm_pos tm_state.pos
#define tm_len tm_state.len
#define tm_seq tm_state.seq
#define tm_crc tm_state.crc
#define tm_revision tm_state.revision
#define tm_flags tm_state.flags
static void tm_reason(u8 reason);
static void tm_start(u8 source);
static u8 tm_allowance(void);
static void tm_event(u8 code,u8 value);
static void tm_drain_cutoff(void);
static void tm_edge(u8 on);
/* Only four timestamp bytes are copied beside the physical PUMP assignment. */
#define TM_EDGE_STAMP() do { u8 tm_w=TM_Q_WR();tm_slot[tm_w][0]=(u8)ticks;tm_slot[tm_w][1]=(u8)(ticks>>8);tm_slot[tm_w][2]=(u8)tm_hi;tm_slot[tm_w][3]=(u8)(tm_hi>>8); } while(0)
#endif

#ifdef TELEMETRY_IMPLEMENTATION
#undef TELEMETRY_IMPLEMENTATION
/* FW-NEW-04: index 0 = 0 (no stop yet since boot); index 12 = 23 (unattributed physical stop). */
static const TCODE u8 tm_reasons[]={0,3,4,5,6,7,8,9,10,11,12,13,23,2};
/* Boolean fields in wire bit order: health8, progress5. */
static const TCODE u8 tm_bitindex[]={7,8,9,12,16,15,18,19,12,16,15,7,8};
static const TCODE u8 tm_eventindex[]={6,7,4,5,0,1,2,3};
static const TCODE u8 tm_constants[]={
    (u8)E_FRESH,(u8)(E_FRESH>>8),(u8)E_CONFIRM,(u8)(E_CONFIRM>>8),
    (u8)E_DRY_CONFIRM,(u8)(E_DRY_CONFIRM>>8),E_RETRY_MAX,3,32,1,0,6,TM_PROFILE,0};
static u8 tm_bits(u8 end,u8 count)
{
    u8 v=0;while(count--) { v<<=1;if(((TMEM u8 *)&c)[tm_bitindex[--end]]) v|=1; }return v;
}
static void tm_reason(u8 reason)
{
    if(!PUMP && !(tm_cause&240)) tm_cause|=(u8)(reason<<4);
}
static void tm_start(u8 source) { tm_cause=(u8)((tm_cause&243)|(source<<2)); }
static u8 tm_allowance(void)
{
    u8 health=tm_bits(8,8);
    return (u8)(((~health)&7u)|((health&128u)?16u:0u)|((health&64u)?32u:0u)|
        (c.temp_mode==E_LOW ? 8u:0u)|(c.cooldown ? 64u:0u)|(control_allowed() ? 128u:0u));
}
static void tm_loss(void) { if(tm_lost!=65535u) ++tm_lost; }
static void tm_record(u8 code,u8 value)
{
    if(TM_Q_FULL()) tm_loss();
    else {
        u8 w=TM_Q_WR();
        tm_slot[w][4]=(u8)tm_event_seq;tm_slot[w][5]=(u8)(tm_event_seq>>8);
        tm_slot[w][7]=value;tm_slot[w][6]=code;
        tm_q=(u8)(tm_q+0x10u);
    }
    ++tm_event_seq;
}
/* FW-NEW-01: volatile local g prevents SDCC 4.6.5 from rematerializing tm_guard after _ticks reads. */
static void tm_event(u8 code,u8 value)
{
    volatile u8 g;
    u8 n,w;
    if(!TM_Q_FULL()) {
        w=TM_Q_WR();
        for(n=0;n<2;++n) {
            g=tm_guard;TM_CAPTURE_POINT(0);
            tm_slot[w][0]=(u8)ticks;TM_CAPTURE_POINT(1);
            tm_slot[w][1]=(u8)(ticks>>8);TM_CAPTURE_POINT(2);
            tm_slot[w][2]=(u8)tm_hi;TM_CAPTURE_POINT(3);
            tm_slot[w][3]=(u8)(tm_hi>>8);TM_CAPTURE_POINT(4);
            if(g==tm_guard) { tm_record(code,value);return; }
        }
        ++tm_event_seq;tm_loss();return;
    }
    tm_record(code,value);
}
static void tm_drain_cutoff(void)
{
    if(tm_cutcode) {
        if(!TM_Q_FULL()) {
            u8 w=TM_Q_WR();
            tm_slot[w][0]=(u8)tm_cut_lo;tm_slot[w][1]=(u8)(tm_cut_lo>>8);
            tm_slot[w][2]=(u8)tm_cut_hi;tm_slot[w][3]=(u8)(tm_cut_hi>>8);
        }
        tm_record(tm_cutcode,0);
        tm_cause=(u8)((tm_cause&12u)|208u);tm_cutcode=0;
    }
}
static void tm_edge(u8 on)
{
    u8 code,value=0,source;
    if(on) {
        source=(u8)((tm_cause>>2)&3u);if(!source) source=3u;
        tm_cause=source;code=1u;value=c.pulse_seconds;
    } else {
        source=(u8)(tm_cause&3u);if(!source) source=3u;
        code=tm_reasons[tm_cause>>4];
        if(!code) { code=23u;tm_cause=(u8)((tm_cause&15u)|192u); }
        if(code==3u || code==4u) value=c.attempts;
        if(code==5u || code==7u) value=c.raw;
        if(code==6u) value=temp_status;
        tm_cause&=240u;
    }
    tm_record((u8)(code|(source<<6)),value);
}
/* Snapshot uses TX only while idle. ISR updates guard last; two attempts max. */
static u8 tm_capture(void)
{
    volatile u8 g;
    u8 n;
    for(n=0;n<2;++n) {
        g=tm_guard;TM_CAPTURE_POINT(0);
        tm_tx[18]=(u8)ticks;TM_CAPTURE_POINT(1);
        tm_tx[19]=(u8)(ticks>>8);TM_CAPTURE_POINT(2);
        tm_tx[20]=(u8)tm_hi;TM_CAPTURE_POINT(3);
        tm_tx[21]=(u8)(tm_hi>>8);TM_CAPTURE_POINT(4);
        tm_tx[14]=(u8)pump_left;TM_CAPTURE_POINT(5);
        tm_tx[15]=(u8)(pump_left>>8);TM_CAPTURE_POINT(6);
        tm_tx[2]=(u8)((PUMP ? 0:1)|(tm_cutcode ? 128:0));TM_CAPTURE_POINT(7);
        if(g==tm_guard) {
            if(!(tm_tx[2]&1)) tm_tx[14]=tm_tx[15]=0;
            return 1;
        }
    }
    return 0;
}
#ifdef __SDCC
static void tm_put16(u8 at,u16 value) __naked
{
    at;value;
    __asm
        push ar0
        mov a,dpl
        add a,#_tm_tx
        mov r0,a
        mov a,_tm_put16_PARM_2
        mov @r0,a
        inc r0
        mov a,(_tm_put16_PARM_2+1)
        mov @r0,a
        pop ar0
        ret
    __endasm;
}
#else
static void tm_put16(u8 at,u16 value)
{
    tm_tx[at]=(u8)value;tm_tx[(u8)(at+1u)]=(u8)(value>>8);
}
#endif
#define tm_u16(at,value) tm_put16(at,value)
static void tm_time(u8 at)
{
    u8 i;for(i=0;i<4;++i) tm_tx[at+i]=tm_tx[18+i];
}
static u8 tm_build(u8 type)
{
    u8 i,rd;
    u16 t,age,elapsed;
    tm_tx[0]=type;
    if(type==3) {
        rd=TM_Q_RD();
        for(i=0;i<8;++i) tm_tx[1+i]=tm_slot[rd][tm_eventindex[i]];
        tm_u16(9,tm_lost);
        tm_q=(u8)(((tm_q-0x10u)&0xf0u)|((tm_q^1u)&1u));
        tm_len=11;
    } else {
        if(!tm_capture()) return 0;
        if(type==1) {
            tm_len=32;
            tm_tx[1]=tm_bits(8,8);
            i=0;
            if(c.pump) i|=2u;
            if(c.start) i|=4u;
            if(c.stop) i|=8u;
            if(mute_left) i|=16u;
            if(detail) i|=32u;
            if(screen) i|=64u;
            tm_tx[2]|=i;
            tm_tx[3]=temp_status;tm_u16(4,(u16)temp_raw);
            tm_tx[6]=c.raw;tm_tx[7]=c.soil;tm_tx[8]=c.temp_mode;tm_tx[9]=c.temp_target;
            tm_tx[10]=(tm_tx[2]&1) ? (u8)(tm_cause&3):0;
            if((tm_tx[2]&1) && !tm_tx[10]) tm_tx[10]=3;
            tm_tx[11]=(tm_tx[2]&1) ? 0:(tm_tx[2]&128) ? 2:tm_reasons[tm_cause>>4];
            tm_tx[12]=c.attempts;tm_tx[13]=tm_allowance();tm_u16(16,c.cooldown);
            tm_u16(22,tm_lost);tm_tx[24]=tm_revision;
            tm_tx[25]=hour;tm_tx[26]=minute;tm_tx[27]=second;tm_u16(28,mute_left);
            tm_tx[30]=c.pulse_seconds;
            t=(u16)((u16)tm_tx[19]<<8)|tm_tx[18];
            tm_tx[31]=(u8)((TM_Q_HAS()!=0)|((tm_lost==65535u)<<1)|(temp_pending<<2)|
                (((u16)(t-c.temp_at)>E_FRESH)<<3)|(((u16)(t-c.soil_at)>E_FRESH)<<4));
        } else if(type==2) {
            tm_len=27;tm_time(23);tm_tx[1]=tm_revision;
            for(i=0;i<7;++i) tm_tx[2+i]=((TMEM u8 *)&c)[i];
            for(i=0;i<14;++i) tm_tx[9+i]=tm_constants[i];
        } else {
            tm_len=19;tm_time(3);tm_tx[2]=tm_revision;
            tm_tx[1]=tm_bits(13,5);
            t=(u16)((u16)tm_tx[4]<<8)|tm_tx[3];
            age=(u16)(t-c.temp_at);tm_u16(7,age);if(age>E_FRESH) tm_tx[1]|=32;
            age=(u16)(t-c.soil_at);tm_u16(9,age);if(age>E_FRESH) tm_tx[1]|=64;
            elapsed=(u16)(t-c.confirm_at);if(elapsed>E_CONFIRM) elapsed=E_CONFIRM;
            tm_u16(11,c.temp_pending ? elapsed:65535u);tm_u16(13,c.temp_pending ? E_CONFIRM-elapsed:65535u);
            elapsed=(u16)(t-c.dry_at);if(elapsed>E_DRY_CONFIRM) elapsed=E_DRY_CONFIRM;
            tm_u16(15,c.dry_pending ? elapsed:65535u);tm_u16(17,c.dry_pending ? E_DRY_CONFIRM-elapsed:65535u);
        }
    }
    return 1;
}
static void telemetry_init(void)
{
    TMOD=(u8)((TMOD&15)|32);PCON&=127;SCON=0x50;
    TH1=TM_RELOAD;TL1=TM_RELOAD;TF1=0;ET1=0;PT2=1;ES=1;TR1=1;TI=0;tx_ready=1;
    tm_pos=255;tm_seq=255;tm_flags=1;tm_q=0;
    /* FW-NEW-03: read 16-bit ticks atomically via now() because EA is already enabled. */
    tm_when=(u16)(now()-100u);
}
static void telemetry_poll(u16 t)
{
    u8 type,value,end;
    /* Even after CRC was written, wait for TI before replacing a frozen frame. */
    if(!tx_ready) return;
    end=(u8)(tm_len+5u);
    if(tm_pos==255u || tm_pos==(u8)(end+1u)) {
        if(ack_pos) { remote_tx();return; }
        if(tm_flags&2u) type=4u;
        else if((tm_flags&8u) && !(tm_flags&4u) && TM_Q_HAS()) type=3u;
        else if((tm_flags&8u) && (tm_flags&1u)) type=2u;
        else if((u16)(t-tm_when)>=100u) type=1u;
        else if((tm_flags&4u) && (tm_flags&1u)) type=2u;
        else if(TM_Q_HAS()) type=3u;
        else if(tm_flags&1u) type=2u;
        else return;
        if(!tm_build(type)) return;
        end=(u8)(tm_len+5u);
        if(type==1u) {
            tm_when=t;tm_flags=(u8)((tm_flags&243u)|2u);
            tm_flags+=16u;if(tm_flags>=160u) tm_flags=(u8)((tm_flags&15u)|1u);
        } else if(type==4u) tm_flags=(u8)((tm_flags&249u)|8u);
        else if(type==3u) tm_flags|=4u;
        else tm_flags&=(u8)~13u;
        tm_pos=0;tm_crc=0;++tm_seq;
    }
    switch(tm_pos) {
    case 0:value=0xa5u;break;case 1:value=0x5au;break;case 2:value=0x21u;break;
    case 3:value=tm_len;break;case 4:value=tm_seq;break;
    default:value=(tm_pos==end) ? tm_crc:tm_tx[(u8)(tm_pos-5u)];break;
    }
    if(tm_pos>=2u && tm_pos<end) {
        tm_crc=crc8_byte(tm_crc,value);
    }
    tx_ready=0;SBUF=value;++tm_pos;
}
#endif
