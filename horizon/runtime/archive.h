/* The upper twenty banks hold camera cuts, code and mission records.
 * Two islands fit below these records on a 128-bank cartridge. */
#ifdef TT_SMALL
#define TAIL_BANK(n) ((n)-128)
#else
#define TAIL_BANK(n) (n)
#endif
/* A lens stores four 4 KiB camera views per bank. The first 96 tiles
 * in a view change every tick. The remaining 144 live in one dictionary
 * bank per lens. Even frames may use the shared slots of either bounding
 * compass stop. Odd frames always use the same slots in a full turn. */
static uint8_t archive_bank, ready;
static uint8_t increment(void) {
    return grade ? 4 : 1;
}
static void latch_start(void) {
    if (scene==PLAY) pending|=joypad()&~prev&J_START;
}
static void sky_prefetch(void) {
    if (!turn || grade) return;
    uint8_t next=(bearing+turn)&127;
    if (!(next&31)) return;
    uint8_t old=CURRENT_BANK;
    SWITCH_ROM_MBC5(archive_bank+(next>>2));
    if (LY_REG>=144 && LY_REG<=148) {
        VBK_REG=next&1;
        dma(0x4000u+(uint16_t)(next&3)*3584u,0x8800,48,0);
        VBK_REG=0;
        ready=1;
    }
    SWITCH_ROM_MBC5(old);
}
/* The Sky camera always sees the same sixteen map rows. A 2 KiB
 * record in each Ground bank holds those rows, all 225 flight anchors
 * and 21 new tiles. 43 more tiles use gaps in the other lens banks.
 * No decompressor or RAM staging is needed during a turn. */
static void sky_load(uint8_t slot,uint8_t active) {
    uint8_t page=slot&1;
    uint16_t map=page?0x9d00:0x9900;
    uint16_t dict=page?0x6c00:0x4000u+(uint16_t)(slot>>3)*2816u;
    static const uint8_t offsets[]={40,40,40,40,40,40,40,41,41,41,41,41,41,41,42,42,43,43,43,43,44,44,44,44,45,45,45,45,46,46,46,46};
    static const uint16_t tails[]={0x6d00,0x6fb0,0x7260,0x7510,0x77c0,0x7a70,0x7d20,0x6d00,0x6fb0,0x7260,0x7510,0x77c0,0x7a70,0x7d20,0x7700,0x79b0,0x5900,0x5bb0,0x7900,0x7bb0,0x5900,0x5bb0,0x7900,0x7bb0,0x5900,0x5bb0,0x7900,0x7bb0,0x5900,0x5bb0,0x7900,0x7bb0};
    uint8_t bank=archive_bank+offsets[slot];
    uint16_t tail=tails[slot];
    view_offset=0x2750;actor_base=(const uint8_t *)0x7f12;
    display_page=page;
    SWITCH_ROM_MBC5(archive_bank+slot);VBK_REG=page;
    if(active && (LY_REG<144 || LY_REG>149)) {latch_start();vsync();}
    dma(0x7800,0x8800,21,0);
    SWITCH_ROM_MBC5(bank);
    dma(tail,0x8950,16,0);
    dma(tail+256,0x8a50,27,active);
    if(active)drain();
    SWITCH_ROM_MBC5(archive_bank+42);
    dma(dict,0x8c00,96,active);
    if(active){drain();latch_start();vsync();}
    dma(dict+1536,0x9200,80,0);
    SWITCH_ROM_MBC5(archive_bank+slot);
    latch_start();
    VBK_REG=1;dma(0x7b50,map,32,active);
    if (active)drain();
    VBK_REG=0;dma(0x7950,map,32,active);
}
static void upload(uint8_t angle) {
    uint8_t page,bank,slot,layer=grade>>2;
    uint8_t active=LCDC_REG&0x80;
    uint16_t src,base,dict=0;
    sparse=0;
    if(grade==8){sky_load(angle>>2,active);return;}
    if (!grade && angle<128 && !(angle&31)) {
        /* Compass stops are always the first record of an even bank.
         * Skip the multiply and page selection before the DMA deadline. */
        sparse=1;page=0;src=0x4000;
        view_offset=0xf700;
        bank=archive_bank+(angle>>2);
        dict=0x4000u+((uint16_t)(angle>>5)*0x900u);
    } else if (angle>=128 || (grade&3)) {
        /* The opening's 21 dive and four intermediate north views, and
         * eight per-island intermediate lens views, use full tiles. */
        if (angle>=128) {
            slot=angle-128;bank=TAIL_BANK(238)+(slot>>1);page=(angle&1)^1;
        } else if (grade&1) {
            slot=grade>>1;bank=TAIL_BANK(236)+(slot>>1);page=1;
        } else {
            slot=(grade&4)+(angle>>5);
            bank=archive_bank+43+(slot>>1);
            if (scene==OPENING) {bank=TAIL_BANK(249);slot=grade>>2;}
            page=(scene==OPENING)?0:1;
        }
        view_offset=(slot&1)?0x2000:0;
        src=0x4000+view_offset;
    } else {
        sparse=!grade;slot=grade?128+(angle>>2):angle;
        page=slot&1;
        bank=archive_bank+(slot>>2);
        src=0x4000u+(uint16_t)(slot&3)*(grade?4096u:3584u);
        view_offset=src-0x4900u;
        dict=page?0x6400:0x4000u+((uint16_t)(angle>>5)*0x900u);
    }
    actor_base=LOOK+(sparse?170:514);
    display_page=page;
    uint16_t map=page ? 0x9c80 : 0x9880;
    SWITCH_ROM_MBC5(bank);
    VBK_REG=page;
    base=0x4f00+view_offset;
    if (ready) {
        ready=0;
        dma(src+768,0x8b00,48,1);
        const uint8_t *p=LOOK+(uint16_t)SLOT(cell)*2;
        uint8_t foot=FOOT_Y(p);
        uint8_t focus=battle?92:72;
        uint16_t row=foot<=focus?0:foot>=focus+96?352:((foot-focus)&0xf8)<<2;
        drain();
        VBK_REG=1;dma(base+896+row,map+row,34,1);
        drain();
        VBK_REG=0;dma(base+row,map+row,34,1);
        return;
    }
    if (active && (LY_REG<144 || LY_REG>150)) {
        latch_start();vsync();
    }
    dma(src,0x8800,32,0);
    dma(src+512,0x8a00,64,active);
    if (active) drain();
    if (dict) SWITCH_ROM_MBC5(archive_bank+40+layer);
    else dict=src+1536;
    dma(dict,0x8e00,64,active);
    if (active) {
        drain();latch_start();vsync();
    }
    dma(dict+1024,0x9200,80,0);
    SWITCH_ROM_MBC5(bank);
    latch_start();
    VBK_REG=1;dma(base+896,map,56,active);
    if (active) drain();
    VBK_REG=0;dma(base,map,56,active);
}
