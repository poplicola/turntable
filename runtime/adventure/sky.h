/* Only grade 8 in PLAY has a fixed crop (48,32) through (207,159).
 * The compiler gives the two tile pages independent dictionary suffixes.
 * Each complete grade-8 upload primes one page, including on a lens change.
 * Full maps stay available for opening shots, which can pan anywhere. */
static const uint16_t tiles_at[]={0x4000,0x4f00,0x5e00,0x6d00};
static uint8_t sky_pending;

/* The main loop normally reaches upload around LY 150. Borrow the earlier
 * VBlank just after presenting the previous angle. Never touch the live page.
 * A held turn cannot change direction until the next quarter stop. */
static void sky_prefetch(void) {
    if (!turn || grade!=8) return;
    uint8_t next=(bearing+turn)&31,page=next&1;
    /* The first turn step always takes the full path. With a turn still
     * active, both pages now hold grade 8 in this chapter. No other camera
     * (including zoom and opening shots) can enter this code. */
    uint8_t old=CURRENT_BANK;
    SWITCH_ROM_MBC5(17+30*chapter+(next>>2));
    uint8_t count=*((const uint8_t *)0x7c00+(next&3));
    if (count && count<=120) {
        uint16_t src=tiles_at[next&3];
        VBK_REG=page;
        /* Even at the end of LY 147 there are 2736 dots before line 0.
         * Leave 688 for setup after the 2048-dot worst-case transfer. */
        if (LY_REG>=144 && LY_REG<=147) {
            dma(src,0x8800,count<64 ? count:64,0);
            sky_pending=64+next;
        }
        VBK_REG=0;
    }
    SWITCH_ROM_MBC5(old);
}

/* At most 56 remaining patterns, then two 32-block maps. Match upload's
 * return contract: VBK=0, map ROM selected, final DMA drained by actors(). */
static void sky_upload(uint8_t angle) {
    display_page=angle&1;
    uint16_t map=display_page ? 0x9d00 : 0x9900;
    SWITCH_ROM_MBC5(17+30*chapter+(angle>>2));
    uint8_t count=*((const uint8_t *)0x7c00+(angle&3));
    VBK_REG=display_page;
    if (count>64) dma(tiles_at[angle&3]+1024,0x8c00,count-64,1);
    uint8_t bank=64+angle;
    uint8_t mb=MAP_BASE+20*chapter+bank/6;
    view_offset=2544u*(bank%6)-0x0f00u;
    drain();
    SWITCH_ROM_MBC5(mb);
    VBK_REG=1;dma(0x5300+view_offset,map,32,1);
    drain();
    VBK_REG=0;dma(0x4f80+view_offset,map,32,1);
}
