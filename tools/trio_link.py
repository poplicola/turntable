"""Trim sky rows never visible, keep the sprite anchor table intact."""


def trio(s, dual=False):
    start = s.index("    static const uint16_t tiles_at[]")
    end = s.index("    VBK_REG=page;", start)
    s = (
        s[:start]
        + """
    const uint8_t *slot=record_table+((uint16_t)bank<<3)-bank;
    uint16_t tile_addr=*((const uint16_t *)(slot+1));
    uint8_t count=slot[3];
    uint8_t tb=slot[0];
    SWITCH_ROM_MBC5(tb);
#endif
"""
        + s[end:]
    )
    start = s.index("    dma(tile_addr,0x8800")
    end = s.index("\n}", start)
    s = (
        s[:start]
        + """
    dma(tile_addr,0x8800,16,0);
    dma(tile_addr+256,0x8900,count<144?count-16:128,active);
    uint8_t mb=slot[4];
    uint16_t base=*((const uint16_t *)(slot+5));
    uint8_t trim=bank>64 && bank<96?4:bank>=108?(bank-104)>>2:0;
    uint8_t blocks=56-6*trim;
    map+=32*trim;
    view_offset=base+32u*blocks-0x5600u;
    if(active) {drain();vsync();}
    if (count>144) dma(tile_addr+2304,0x9100,count-144,0);
    SWITCH_ROM_MBC5(mb);
    VBK_REG=1;dma(base+16u*blocks,map,blocks,active);
    if (active) drain();
    VBK_REG=0;dma(base,map,blocks,active);
"""
        + s[end:]
    )
    s = s.replace(
        "static void upload(uint8_t angle) {",
        """const uint8_t directory[2528]={'T','T','D','E','N','S','E','1'};
static void upload(uint8_t angle) {""",
    )
    s = s.replace("    uint8_t area_bank=META_BASE+(chapter>=3);", "    uint8_t area_bank=124;")
    # The masthead is finished with its scratch area at this point.
    s = s.replace("(0x7ba0)", "(0xdb00u)")
    s = s.replace(
        "    route();hud();anchor();actors();",
        """    uint8_t oldbank=CURRENT_BANK;
    SWITCH_ROM_MBC5(123);
    const uint8_t *keys=(const uint8_t *)(0x4000u+chapter*1024u);
    if (*keys==0x71) memcpy((void *)0xdb00,keys,897u);
    else *((uint8_t *)0xdb00)=0;
    SWITCH_ROM_MBC5(oldbank);
    route();hud();anchor();actors();""",
    )
    a = s.index("static void countdown(")
    b = s.index("void main(void)", a)
    s = s[:a] + s[b:]
    s = s.replace("if (TIME_LIMIT) countdown();", "")
    s = s.replace(
        "const uint8_t directory[2528]",
        "static const uint8_t *record_table;\nconst uint8_t directory[2528]",
    )
    s = s.replace(
        "    uint8_t area_bank=124;",
        "    record_table=directory+8+840u*chapter;\n    uint8_t area_bank=124;",
    )
    # A 16-block VBlank burst leaves extra time to look up each variable page.
    s = s.replace("LY_REG>150", "LY_REG>151")
    if dual:
        s = s.replace("directory[2528]", "directory[2168]").replace("'E','1'}", "'E','2'}")
        s = s.replace("840u*chapter", "720u*chapter").replace("((uint16_t)bank<<3)-bank", "6u*bank")
        s = s.replace("*((const uint16_t *)(slot+5))", "((uint16_t)slot[5]<<8)|(uint8_t)(slot[1]<<4)")
        s = s.replace("static void upload(", '#include "dual.h"\nstatic void upload(')
        s = s.replace(
            "    uint8_t tb=slot[0];", "    uint8_t tb=slot[0];if(tb&128){count=240;tb&=127;}"
        )
        s = s.replace("    film_angle=flight_hint", "    sky_slot=0;\n    film_angle=flight_hint")
        s = s.replace(
            "    bearing=next;\n    present();", "    bearing=next;\n    present();sky_prefetch();"
        )
        s = s.replace(
            "    upload(next);", "    if(sky_slot) sky_upload(next);else upload(next);sky_slot=0;"
        )
    return s
