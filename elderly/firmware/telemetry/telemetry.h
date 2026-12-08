/* Elderly 0x21. Foreground only, one byte/poll. No receive or UART ISR. */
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
#define TM_RELOAD 0xfd
#define TM_PROFILE 1
#elif FOSC == 12000000UL
#define TM_RELOAD 0xf3
#define TM_PROFILE 0
#else
#error Unsupported UART clock
#endif
static TMEM u8 tm_tx[32],tm_slot[8]; /* slot: time4, seq2, code_source, value */
/* SDCC does not split DSEG around bit RAM. The verified 21-byte gap after
 * bank0/OSEG and before bit RAM is reserved explicitly. build.py audits both
 * maps against this allocation, including every overlay and register bank. */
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
/* Only these four bytes are copied beside the physical PUMP assignment. */
#define TM_EDGE_STAMP() do { tm_slot[0]=(u8)ticks;tm_slot[1]=(u8)(ticks>>8);tm_slot[2]=(u8)tm_hi;tm_slot[3]=(u8)(tm_hi>>8); } while(0)
#endif

#ifdef TELEMETRY_IMPLEMENTATION
#undef TELEMETRY_IMPLEMENTATION
static const TCODE u8 tm_reasons[]={23,3,4,5,6,7,8,9,10,11,12,13,23,2};
/* Boolean fields in wire bit order: health8, progress5. */
static const TCODE u8 tm_bitindex[]={7,8,9,12,16,15,18,19,12,16,15,7,8};
static const TCODE u8 tm_eventindex[]={6,7,4,5,0,1,2,3};
static const TCODE u8 tm_constants[]={
    (u8)E_FRESH,(u8)(E_FRESH>>8),(u8)E_CONFIRM,(u8)(E_CONFIRM>>8),
    (u8)E_DRY_CONFIRM,(u8)(E_DRY_CONFIRM>>8),E_RETRY_MAX,5,32,1,0,3,TM_PROFILE,0};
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
    return (u8)(((~health)&7)|((health&128)>>3)|((health&64)>>1)|
        (c.temp_mode==E_LOW ? 8:0)|(c.cooldown ? 64:0)|(control_allowed() ? 128:0));
}
static void tm_loss(void) { if(tm_lost!=65535u) ++tm_lost; }
static void tm_record(u8 code,u8 value)
{
    if(tm_slot[6]) tm_loss();
    else {
        tm_slot[4]=(u8)tm_event_seq;tm_slot[5]=(u8)(tm_event_seq>>8);
        tm_slot[7]=value;tm_slot[6]=code;
    }
    ++tm_event_seq;
}
static void tm_event(u8 code,u8 value)
{
    u8 g,n;
    if(!tm_slot[6]) {
        for(n=0;n<2;++n) {
            g=tm_guard;TM_CAPTURE_POINT(0);
            tm_slot[0]=(u8)ticks;TM_CAPTURE_POINT(1);
            tm_slot[1]=(u8)(ticks>>8);TM_CAPTURE_POINT(2);
            tm_slot[2]=(u8)tm_hi;TM_CAPTURE_POINT(3);
            tm_slot[3]=(u8)(tm_hi>>8);TM_CAPTURE_POINT(4);
            if(g==tm_guard) { tm_record(code,value);return; }
        }
        ++tm_event_seq;tm_loss();return;
    }
    tm_record(code,value);
}
static void tm_drain_cutoff(void)
{
    if(tm_cutcode) {
        if(!tm_slot[6]) {
            tm_slot[0]=(u8)tm_cut_lo;tm_slot[1]=(u8)(tm_cut_lo>>8);
            tm_slot[2]=(u8)tm_cut_hi;tm_slot[3]=(u8)(tm_cut_hi>>8);
        }
        tm_record(tm_cutcode,0);
        tm_cause=(u8)((tm_cause&12)|208);tm_cutcode=0;
    }
}
static void tm_edge(u8 on)
{
    u8 code,value=0,source;
    if(on) {
        source=(u8)((tm_cause>>2)&3);if(!source) source=3;
        tm_cause=source;code=1;value=c.pulse_seconds;
    } else {
        source=(u8)(tm_cause&3);if(!source) source=3;
        code=tm_reasons[tm_cause>>4];
        if(code==3 || code==4) value=c.attempts;
        if(code==5 || code==7) value=c.raw;
        if(code==6) value=temp_status;
        tm_cause&=240;
    }
    tm_record((u8)(code|(source<<6)),value);
}
/* Snapshot uses TX only while idle. ISR updates guard last; two attempts max. */
static u8 tm_capture(void)
{
    u8 g,n;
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
#define tm_u16(at,value) do { u16 tm_v=(value);tm_tx[(at)]=(u8)tm_v;tm_tx[(at)+1]=(u8)(tm_v>>8); } while(0)
static void tm_time(u8 at)
{
    u8 i;for(i=0;i<4;++i) tm_tx[at+i]=tm_tx[18+i];
}
static u8 tm_build(u8 type)
{
    u8 i;
    u16 t,age,elapsed;
    tm_tx[0]=type;
    if(type==3) {
        for(i=0;i<8;++i) tm_tx[1+i]=tm_slot[tm_eventindex[i]];
        tm_u16(9,tm_lost);tm_slot[6]=0;tm_len=11;
    } else {
        if(!tm_capture()) return 0;
        if(type==1) {
            tm_len=32;
            tm_tx[1]=tm_bits(8,8);
            tm_tx[2]|=(u8)((c.pump<<1)|(c.start<<2)|(c.stop<<3)|((mute_left!=0)<<4)|(detail<<5)|((screen!=0)<<6));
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
            tm_tx[31]=(u8)((tm_slot[6]!=0)|((tm_lost==65535u)<<1)|(temp_pending<<2)|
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
    TMOD=(u8)((TMOD&15)|32);PCON&=127;SCON=64;
    TH1=TM_RELOAD;TL1=TM_RELOAD;TF1=0;ET1=0;ES=0;TR1=1;TI=1;
    tm_pos=255;tm_seq=255;tm_flags=1;
    tm_when=(u16)(ticks-100u);
}
static void telemetry_poll(u16 t)
{
    u8 type,value,i;
    /* Even after CRC was written, wait for TI before replacing a frozen frame. */
    if(!TI) return;
    if(tm_pos==255 || tm_pos==tm_len+6) {
        if(tm_flags&2) type=4;
        else if((tm_flags&8) && !(tm_flags&4) && tm_slot[6]) type=3;
        else if((tm_flags&8) && (tm_flags&1)) type=2;
        else if((u16)(t-tm_when)>=100u) type=1;
        else if((tm_flags&4) && (tm_flags&1)) type=2;
        else if(tm_slot[6]) type=3;
        else if(tm_flags&1) type=2;
        else return;
        if(!tm_build(type)) return;
        if(type==1) {
            tm_when=t;tm_flags=(u8)((tm_flags&243)|2);
            tm_flags+=16;if(tm_flags>=160) tm_flags=(u8)((tm_flags&15)|1);
        } else if(type==4) tm_flags=(u8)((tm_flags&249)|8);
        else if(type==3) tm_flags|=4;
        else tm_flags&=(u8)~13;
        tm_pos=0;tm_crc=0;++tm_seq;
    }
    switch(tm_pos) {
    case 0:value=0xa5;break;case 1:value=0x5a;break;case 2:value=0x21;break;
    case 3:value=tm_len;break;case 4:value=tm_seq;break;
    default:value=(tm_pos==tm_len+5) ? tm_crc:tm_tx[tm_pos-5];break;
    }
    if(tm_pos>=2 && tm_pos<tm_len+5) {
        tm_crc^=value;for(i=0;i<8;++i) tm_crc=(u8)((tm_crc<<1)^((tm_crc&128) ? 7:0));
    }
    TI=0;SBUF=value;++tm_pos;
}
#endif
