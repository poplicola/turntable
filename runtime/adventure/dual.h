/* Bit 7 marks a 240-pattern sky page. Its count is the hot prefix.
 * The first step primes the other VRAM bank before prefetch can run.
 * DMA ignores the low source nibble, which stores map address bits 4-7. */
static const uint8_t *sky_slot;
static void sky_prefetch(void) {
    if (!turn || grade!=8) return;
    uint8_t next=(bearing+turn)&31;
    const uint8_t *s=record_table+384+6u*next;
    if (!(s[0]&128)) return;
    uint8_t old=CURRENT_BANK;
    SWITCH_ROM_MBC5(s[0]&127);
    VBK_REG=next&1;
    uint8_t n=s[3];
    uint16_t src=*((const uint16_t *)(s+1));
    if (LY_REG>=144 && LY_REG<=147) {
        dma(src,0x8800,n<64?n:64,0);
        sky_slot=s;
    }
    VBK_REG=0;
    SWITCH_ROM_MBC5(old);
}
static void sky_upload(uint8_t angle) {
    const uint8_t *s=sky_slot;
    display_page=angle&1;
    uint16_t map=display_page?0x9d00:0x9900;
    uint8_t n=s[3];
    if (n>64) {
        SWITCH_ROM_MBC5(s[0]&127);
        VBK_REG=display_page;
        dma(*((const uint16_t *)(s+1))+1024,0x8c00,n-64,1);
    }
    uint16_t base=((uint16_t)s[5]<<8)|(uint8_t)(s[1]<<4);
    uint16_t attrs=base+512;
    view_offset=base-0x5200u;
    /* Bearing zero doubles as a full-width opening frame. */
    if (!angle) { view_offset=base-0x4f00u;attrs=base+1024;base+=128; }
    drain();
    SWITCH_ROM_MBC5(s[4]);
    VBK_REG=1;dma(attrs,map,32,1);
    drain();
    VBK_REG=0;dma(base,map,32,1);
}
