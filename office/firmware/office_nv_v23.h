/* A/B settings journal. nv_read/nv_write return 1 on successful I/O.
 * EEPROM ranges 0x20..0x2e and 0x40..0x4e are reserved for this firmware.
 * Invalidate destination first; commit marker last. Keep old slot intact.
 */
#ifndef OFFICE_NV_V23_H
#define OFFICE_NV_V23_H
#define NV_SIZE 15
#ifdef __SDCC
static __idata uint8_t nv_buf[NV_SIZE],nv_best[NV_SIZE];
#else
static uint8_t nv_buf[NV_SIZE],nv_best[NV_SIZE];
#endif
static uint8_t nv_active,nv_state;
static uint8_t nv_crc(void)
{
    uint8_t i,j,x=0;
    for(i=1;i<14;i++) {
        x^=nv_buf[i];
        for(j=0;j<8;j++) x=(uint8_t)((x<<1)^((x&128)?7:0));
    }
    return x;
}
static uint8_t nv_valid(void)
{
    return (uint8_t)(nv_buf[0]==0xc7 && nv_buf[1]==1 && nv_buf[14]==nv_crc() &&
        nv_buf[3]<2 && nv_buf[4]>=1 && nv_buf[4]<=5 &&
        nv_buf[5]>=1 && nv_buf[5]<=120 && nv_buf[6]>nv_buf[7] &&
        nv_buf[8]<2 && nv_buf[9]<2 && nv_buf[10]<24 && nv_buf[11]<60);
}
static void nv_pack(void)
{
    nv_buf[3]=0; /* reserved: ignore legacy mute, do not persist UI sound */ nv_buf[4]=c.seconds; nv_buf[5]=c.gap;
    nv_buf[6]=c.dry_limit; nv_buf[7]=c.wet_limit; nv_buf[8]=c.high_dry;
    nv_buf[9]=c.alarm_on; nv_buf[10]=c.ah; nv_buf[11]=c.am;
    nv_buf[12]=(uint8_t)c.last_day; nv_buf[13]=(uint8_t)(c.last_day>>8);
}
static void nv_unpack(void)
{
    c.seconds=nv_best[4]; c.gap=nv_best[5];
    c.dry_limit=nv_best[6]; c.wet_limit=nv_best[7]; c.high_dry=nv_best[8];
    c.alarm_on=nv_best[9]; c.ah=nv_best[10]; c.am=nv_best[11];
    c.last_day=(uint16_t)(nv_best[12]|((uint16_t)nv_best[13]<<8));
}
static void nv_load(void)
{
    uint8_t addr,i,ok,readable=0;
    nv_active=0;
    for(addr=0x20;addr<=0x40;addr+=0x20) {
        ok=1;
        for(i=0;i<NV_SIZE;i++) if(!nv_read((uint8_t)(addr+i),&nv_buf[i])) { ok=0; break; }
        if(!ok) continue;
        readable=1;
        if(nv_valid() && (!nv_active || (uint8_t)(nv_buf[2]-nv_best[2])<128)) {
            for(i=0;i<NV_SIZE;i++) nv_best[i]=nv_buf[i];
            nv_active=addr;
        }
    }
    nv_state=readable?1:2;
    if(nv_active) { nv_unpack(); nv_state=0; }
}
static uint8_t nv_put(uint8_t addr,uint8_t value)
{
    uint8_t actual;
    return (uint8_t)(nv_write(addr,value) && nv_read(addr,&actual) && actual==value);
}
static uint8_t nv_save(void)
{
    uint8_t i,target,same=1;
    nv_pack();
    if(nv_active) {
        for(i=4;i<14;i++) if(nv_buf[i]!=nv_best[i]) same=0;
        if(same) { nv_state=0; return 1; }
    }
    nv_buf[0]=0xc7; nv_buf[1]=1;
    nv_buf[2]=nv_active?(uint8_t)(nv_best[2]+1):0;
    nv_buf[14]=nv_crc(); target=nv_active==0x20 ? 0x40:0x20;
    nv_state=3;
    if(!nv_put(target,0)) return 0;
    for(i=1;i<NV_SIZE;i++) if(!nv_put((uint8_t)(target+i),nv_buf[i])) return 0;
    if(!nv_put(target,0xc7)) return 0;
    for(i=0;i<NV_SIZE;i++) nv_best[i]=nv_buf[i];
    nv_active=target; nv_state=0; return 1;
}
#endif

