/* The upper twenty banks hold camera cuts, code and mission records.
 * Two islands fit below these records on a 128-bank cartridge. */
#ifdef TT_SMALL
#define TAIL_BANK(n) ((n)-128)
#else
#define TAIL_BANK(n) (n)
#endif
/* A lens stores four 4 KiB camera views per bank. A ground view
 * transfers 96 to 112 tiles per tick. Its suffix lives in a dictionary
 * bank per lens. Even frames may use the shared slots of either bounding
 * compass stop. Odd frames always use the same slots in a full turn. */
static uint8_t archive_bank, ready;
#ifdef TT_SOLO
/* Solo maps can choose a full view every other frame, or a
 * dictionary-backed view every frame, separately for each lens. */
const uint8_t upper_profile[11]={'T','T','U','P','P','E','R','5',1,1,0};
#define UPPER_STEP upper_profile[8]
#else
#define UPPER_STEP 4
static uint8_t increment(void) {
    return grade ? UPPER_STEP : 1;
}
#endif
static void latch_start(void) {
    if (scene==PLAY) pending|=joypad()&~prev&J_START;
}
#ifdef TT_SOLO
static uint8_t upper_bank(uint8_t angle) {
    return (grade==8 ? 72 : angle<32 ? 33 : 40)+(angle>>2);
}
#endif
static void sky_prefetch(void) {
#ifdef TT_SOLO
    if (!turn || (grade && actor_base)) return;
    /* Keep a crossing on screen for two frames while passing its exact
     * compass stop. Never show the deck in an unplayable direction. */
    if (grade && !(bearing&31) && (upper_profile[10]&(1<<(bearing>>5)))) return;
#else
    if (!turn || grade) return;
#endif
    uint8_t next=(bearing+turn)&127;
    if (!(next&31)) return;
    uint8_t old=CURRENT_BANK;
#ifdef TT_SOLO
    uint8_t bank=grade ? upper_bank(next) : archive_bank+(next>>2);
    SWITCH_ROM_MBC5(bank);
#else
    SWITCH_ROM_MBC5(archive_bank+(next>>2));
#endif
#ifdef TT_SOLO
    /* A moving upper view leaves 16 more tiles for the VBlank transfer.
     * Begin by line 147 to finish before the next frame starts. */
    if (LY_REG>=144 && LY_REG<=(grade?147:148)) {
#else
    if (LY_REG>=144 && LY_REG<=148) {
#endif
        VBK_REG=next&1;
#ifdef TT_SOLO
        if (grade) dma(0x4000u+(uint16_t)(next&3)*4096u,0x8800,80,0);
        else
#endif
        dma(0x4000u+(uint16_t)(next&3)*3584u,0x8800,64,0);
        VBK_REG=0;
        ready=1;
    }
    SWITCH_ROM_MBC5(old);
}
#ifndef TT_SOLO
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
#endif
static void upload(uint8_t angle) {
    uint8_t page,bank,slot,layer=grade>>2;
    uint8_t active=LCDC_REG&0x80;
    uint16_t src,base,dict=0;
    sparse=0;
#ifdef TT_SOLO
    uint8_t upper=0;
    /* The upper lenses have four 4 KiB records per ROM bank. */
    if (grade==4 || grade==8) {
        bank=upper_bank(angle);
        if (upper_profile[grade==4 ? 8 : 9]==2) {
            page=(angle>>1)&1;
            view_offset=page?0x2000:0;
            src=0x4000+view_offset;
        } else {
            page=angle&1;
            src=0x4000u+(uint16_t)(angle&3)*4096u;
            view_offset=src-0x4800u;
            upper=1;
            dict=page?0x6400:0x4000u+((uint16_t)(angle>>5)*0x900u);
        }
    } else
#else
    if(grade==8){sky_load(angle>>2,active);return;}
#endif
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
#ifdef TT_SOLO
        sparse=1;page=angle&1;
        bank=archive_bank+(angle>>2);
        src=0x4000u+(uint16_t)(angle&3)*3584u;
#else
        sparse=!grade;slot=grade?128+(angle>>2):angle;
        page=slot&1;
        bank=archive_bank+(slot>>2);
        src=0x4000u+(uint16_t)(slot&3)*(grade?4096u:3584u);
#endif
        view_offset=src-0x4900u;
        dict=page?0x6400:0x4000u+((uint16_t)(angle>>5)*0x900u);
    }
#ifdef TT_SOLO
    if (upper) actor_base=0;
    else
#endif
    actor_base=LOOK+(sparse?170:514);
    display_page=page;
    uint16_t map=page ? 0x9c80 : 0x9880;
    SWITCH_ROM_MBC5(bank);
    VBK_REG=page;
    /* Moving pages trade unused rows for four more tiles per row.
     * The final byte of the record is zero in legacy archives. */
    uint8_t extra=(sparse && (angle&31))?*(const uint8_t*)(src+3583):0;
    uint8_t gap=extra<<3;
    base=0x4f00+view_offset+gap;
#ifdef TT_SOLO
    if (upper) {
        if (grade==8 && (angle&31)) {
            /* Moving Sky uses only rows 4..19. Reuse the outer rows
             * for 16 additional local patterns, retaining all anchors. */
            extra=32;gap=128;
        } else extra=16;
    }
#endif
    if (ready) {
        ready=0;
#ifdef TT_SOLO
        if (grade) dma(src+1280,0x8d00,16+extra,1);
        else
#endif
        dma(src+1024,0x8c00,32+extra,1);
        const uint8_t *p=point(cell);
        uint8_t foot=FOOT_Y(p);
        uint8_t focus=battle?92:72;
        uint16_t row=foot<=focus?0:foot>=focus+96?352:((foot-focus)&0xf8)<<2;
#ifdef TT_SOLO
        uint8_t rows=34;
        if (grade==8) {row=128;rows=32;}
#else
        const uint8_t rows=34;
#endif
        drain();
        VBK_REG=1;dma(base+896+row,map+row,rows,1);
        drain();
        VBK_REG=0;dma(base+gap+row,map+row,rows,1);
        return;
    }
    if (active && (LY_REG<144 || LY_REG>150)) {
        latch_start();vsync();
    }
    dma(src,0x8800,32,0);
    dma(src+512,0x8a00,64+extra,active);
    if (active) drain();
    if (dict) SWITCH_ROM_MBC5(archive_bank+40+layer);
    else dict=src+1536;
    /* A packed moving view cannot reference dictionary slots 96..111,
     * even on angles whose camera needs a taller map. */
#ifdef TT_SOLO
    if (extra==32) dma(dict+512,0x9000,32,active);
    else
#endif
    if (extra) dma(dict+256,0x8f00,48,active);
    else dma(dict,0x8e00,64,active);
    if (active) {
        drain();latch_start();vsync();
    }
    dma(dict+1024,0x9200,80,0);
    SWITCH_ROM_MBC5(bank);
    latch_start();
#ifdef TT_SOLO
    uint8_t span=56-(gap>>4);
#else
    uint8_t span=56-(extra>>1);
#endif
    VBK_REG=1;dma(base+896,map,span,active);
    if (active) drain();
    VBK_REG=0;dma(base+gap,map,span,active);
}

/* Only a resting ground view can borrow tiles 84..95. The next turn
 * replaces the entire prefix. Old archives leave byte 3583 clear. */
static void ripple(void) {
    uint8_t pulse=battle==FALL ? countdown_ticks : tick;
    if ((pulse&7) || scene!=PLAY || journal || !sparse || (bearing&31)
        || *(const uint8_t*)0x4dff!=0x57 || LY_REG<144 || LY_REG>149) return;
    uint8_t old=CURRENT_BANK;
    SWITCH_ROM_MBC5(archive_bank+43+((pulse>>4)&3));
    uint16_t src=(pulse&8)?0x7e80:0x5e80;
    dma(src,0x8d80,8,0);
    dma(src+128+((uint16_t)bearing<<1),0x8d40,4,0);
    SWITCH_ROM_MBC5(old);
}
