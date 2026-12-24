"""Specialize the stock Journey linker without changing the stable kernels."""

import base64
import os
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def specialize(s, dense=False):
    def cut(start, end, replacement=""):
        nonlocal s
        i = s.index(start)
        s = s[:i] + replacement + s[s.index(end, i) :]

    def swap(a, b):
        nonlocal s
        if s.count(a) != 1:
            raise ValueError(a)
        s = s.replace(a, b)

    cut("static void start_prompt", "static void speech")
    cut(
        "static void receiver",
        "static uint8_t clip_bottom;",
        """
#include "quest.h"
#define SHORT_HUD ((scene==PLAY && !radio && !dial && !panel) || scene==OPENING)
#define HUD_TOP (SHORT_HUD ? 128:112)
""",
    )
    cut(
        "    char sofar[]",
        "    for (i=0;i<rows;++i) {",
        """
    clip_bottom=rows==2 ? 128:112;
    for (i=0;i<rows;i++) write_at(i,0,"                    ");
    quest_text(chapter,total,guide_key,blocked,bridge_hint,airborne,turn);
    for (i=0;i<rows;i++) center(i,lines[i]);
    if (scene==SPAWN && *PAGE(0)) speech(0,0);
    if (radio) speech(radio,1);
""",
    )
    swap("WY_REG=*PAGE(0)?112:120;", "WY_REG=112;")
    swap("#define OBJECTS 12", "#define OBJECTS 24")
    swap(
        "if (ghost && (scene==PLAY || scene==HELP)) specter();",
        """if (ghost && (scene==PLAY || scene==HELP) && hp) specter();
    if (scene==PLAY || scene==HELP) {
        for(i=0;i<4;i++) if(props[i]){
            p=point(props[i]);
            int16_t x=(int16_t)p[0]-cam_x-4,y=(int16_t)p[1]-cam_y-12;
            if (i==0) y-=((tick>>4)&1);
            if (i==1) {
                if (pushed) {
                    const uint8_t *old=point(oldpos);
                    x+=((int16_t)old[0]-p[0])*pushed/10;
                    y+=((int16_t)old[1]-p[1])*pushed/10;
                }
                pair(x+4,y+12,56+4*(((bearing+turn)>>1)&3),9);
                continue;
            }
            if (i==3) {
                pair(x+4,y+16-lift,72+4*((tick>>3)%3),9);
                continue;
            }
            obj(x,y,44+i*2,i==0?11:9);
        }
        if (nspan && !airborne) {
            uint8_t front=((uint8_t)(bearing+turn+4)>>3)&3;
            for(i=0;i<nspan;i++) {
                uint8_t loc=spans[i];
                if (cell==loc || heights[loc]!=4+front) continue;
                p=point(loc);
                int16_t x=(int16_t)p[0]-cam_x,y=(int16_t)p[1]-cam_y;
                obj(x-4,y-15-((tick>>3)&1),MARK,3);
                obj(x-4,y-3,38,11);
            }
        }
        if (flash) {
            obj((int16_t)px-cam_x-14,(int16_t)py-cam_y-14,52,9);
            obj((int16_t)px-cam_x+6,(int16_t)py-cam_y-14,52,9|S_FLIPX);
        }
        if (bolt && hp) {
            const uint8_t *a=point(attacker),*b=point(aim);
            uint8_t t=bolt>30?bolt-31:0;
            obj((int16_t)b[0]-cam_x-4,(int16_t)b[1]-cam_y-7,38,15);
            if (t || (bolt&4))
                obj((int16_t)a[0]-cam_x-4+(((int16_t)b[0]-a[0])*t>>5),
                    (int16_t)a[1]-cam_y-11+(((int16_t)b[1]-a[1])*t>>5),8,7);
        }
        if (shot && hp) {
            const uint8_t *a=point(origin),*b=point(ghost);
            obj((int16_t)a[0]-cam_x-4+(((int16_t)b[0]-a[0])*shot>>4),
                (int16_t)a[1]-cam_y-19+(((int16_t)b[1]-a[1]+8)*shot>>4),8,1);
        }
        if (weather) for (i=0;i<5;i++)
            obj(((i*37+tick)%160),(uint8_t)(i*29+tick*2)&127,54,13);
    }""",
    )
    swap(
        "prepare_film(HERO,ITEM,SPACE_THEME);",
        """prepare_film(HERO,ITEM,SPACE_THEME);
    quest_init(chapter);""",
    )
    swap(
        "if (CODE[0]) dial=1;",
        """if (unready) {panel=4;dirty=1;}
        else if (CODE[0]) dial=1;""",
    )
    swap("if (there==255 || locked(to) ||", "if (there==255 || locked(to) || obstruct(to,face) ||")
    swap(
        "chapter=racing=0;\n#endif\n    DISPLAY_OFF;",
        "chapter=racing=0;\n    chapter=load_game();\n#endif\n    DISPLAY_OFF;",
    )
    cut(
        "            if ((press&J_SELECT) && RACE_LIMIT)",
        "            if (press&(J_START|J_A))",
        """            if (press&J_SELECT) { panel=(!panel && keys==J_SELECT)?5:0;dirty=1; }
            else if (panel==5) {
                if (keys&J_B) {panel=0;dirty=1;}
                else if ((press&(J_START|J_A)) && keys==(J_START|J_A)) {
                    clear_game();chapter=0;restart();continue;
                }
            } else
#endif
""",
    )
    swap(
        "if (scene==SPAWN && *PAGE(0)) speech(0,0);",
        "if (scene==SPAWN && !panel && *PAGE(0)) speech(0,0);",
    )
    swap(
        "if (++chapter>=itinerary[9]) chapter=racing=0;",
        """if (++chapter>=itinerary[9]) chapter=racing=0;
                save_game(chapter);""",
    )
    swap(
        "} else if (scene==HELP) {\n            if (press",
        """} else if (panel) {
            if (answer(press)) {dirty=1;hold_a=keys&J_A;route();}
        } else if (scene==HELP) {
            if (press""",
    )
    swap(
        "if (pending) {\n                    pending=0;",
        """if (!airborne && !(keys&J_B) && (press&J_A) && !dial && interact(ghost)) {
                    dirty=1; hold_a=J_A;
                } else if (pending) {
                    pending=0;""",
    )
    swap(
        "uint8_t danger_was=danger;",
        """uint8_t danger_was=danger;
            if (!turn && advance()) dirty=1;""",
    )
    swap("if (ghost && !turn && !dial", "if (hp && ghost && !turn && !dial && !panel")
    swap(
        "haunt(step>5?departure:cell) && !airborne)",
        "haunt(step>5?departure:cell) && !airborne && !flash)",
    )
    swap("step=blocked=0;\n                hold_a", "hurt();step=blocked=0;\n                hold_a")
    swap(
        """    if (scene==SPAWN) {
        cam_x=48;""",
        """    if (scene==SPAWN) {
        cam_x=48;""",
    )
    cut("        if (!(tick&32)) {\n#ifdef TT_JOURNEY", "    }\n#ifdef TT_CAMERA\n    if (airborne)")
    # Tile DMA and map DMA need different packing densities. Switch ONLY
    # after the final tile burst and before starting the attribute transfer.
    cut(
        "    if (postcard>=6) {\n        /* Four pairs",
        "    VBK_REG=page;",
        """
    static const uint16_t tiles_at[]={0x4000,0x4f00,0x5e00,0x6d00};
    uint16_t tile_addr=tiles_at[bank&3];
    uint8_t tile_bank=1+30*chapter+(bank>>2);
    SWITCH_ROM_MBC5(tile_bank);
#endif
""",
    )
    for a, b in [
        ("0x4000+view_offset", "tile_addr"),
        ("0x4200+view_offset", "tile_addr+512"),
        ("0x4a00+view_offset", "tile_addr+2560"),
    ]:
        swap("dma(" + a + ",", "dma(" + b + ",")
    # Hide division and modulo inside the 128-line HBlank transfer. The
    # tile bank stays selected until all three tile bursts have completed.
    swap(
        "    if (active) {\n        drain();",
        """    uint8_t map_bank=MAP_BASE+20*chapter+bank/6;
    view_offset=2544u*(bank%6)-0x0f00u;
    if (active) {
        drain();""",
    )
    swap("    VBK_REG=1;dma(0x5280", "    SWITCH_ROM_MBC5(map_bank);\n    VBK_REG=1;dma(0x5280")
    swap("(0x58e3+view_offset)", "(0x7ba0)")
    cut(
        "    first_bank=1+chapter",
        "    if (racing) ((uint8_t *)config)",
        """
    uint8_t area_bank=META_BASE+(chapter>=3);
    SWITCH_ROM_MBC5(area_bank);
    memcpy((void *)0xc700,(const void *)(0x4000u+(chapter%3)*0x1400u),0x1400);
""",
    )
    swap(
        "    if (film_length && *SKY_KEYS==0x71) expose(0);",
        "    if (film_length && *SKY_KEYS==0x71) expose(0);",
    )
    swap(
        "        vsync();\n        present();\n    }\n}",
        """        vsync();
        present();
        if (scene==PLAY && night) expose(3);
        else if (scene==PLAY && weather && !radio && !panel) {
            uint8_t shade=(tick>>3)&15;
            expose(9+((tick&128)?(15-shade):shade)/2);
        }
    }
}""",
    )
    swap(
        "    report_x=cam_x;",
        """    *((volatile uint8_t *)0xc520)=panel;
    *((volatile uint8_t *)0xc521)=hp;
    *((volatile uint8_t *)0xc522)=props[1];
    *((volatile uint8_t *)0xc523)=unready;
    *((volatile uint8_t *)0xc524)=bolt;
    *((volatile uint8_t *)0xc525)=aim;
    *((volatile uint8_t *)0xc526)=shot;
    report_x=cam_x;""",
    )
    # The variable tile bursts have different LY cutoffs. Start the first
    # view at VBlank so a direct handoff accepts input on the same frame.
    swap(
        "    upload(0);\n    /* The title",
        "    if (LCDC_REG&0x80) vsync();\n    upload(0);\n    /* The title",
    )
    # Match trio's lighting load before the first HUD. The masthead has
    # released its scratch buffer and bearing zero holds the chapter keys.
    if not dense:
        swap("(0x7ba0)", "(0xdb00u)")
        swap(
            "    route();hud();anchor();actors();",
            """    const uint8_t *keys=(const uint8_t *)0x7ba0u;
    if (*keys==0x71) memcpy((void *)0xdb00,keys,897u);
    else *((uint8_t *)0xdb00)=0;
    route();hud();anchor();actors();""",
        )
    swap(
        "    cover();",
        """    if (direct && chapter && (LCDC_REG&0x80) && !film_length) {
        scene=PLAY;hold_a=prev&J_A;
    } else cover();""",
    )
    swap(
        "    if (film_length && *SKY_KEYS==0x71) expose(0);",
        "    if (night) expose(3);else if (film_length && *SKY_KEYS==0x71) expose(0);",
    )
    swap(
        "if (!airborne && !(keys&J_B) && (press&J_A)",
        """if (airborne && airbattle && (press&J_A) && !(keys&J_B)) {
                    launch();dirty=1;
                } else if (!airborne && !(keys&J_B) && (press&J_A)""",
    )
    swap(
        "haunt(step>5?departure:cell) && !airborne && !flash)",
        "((haunt(step>5?departure:cell) && !airborne && !flash) || impact))",
    )
    swap(
        "            if (step) {\n                const uint8_t *p=point(cell);",
        "            if (panel) dirty=1;\n            if (step) {\n                const uint8_t *p=point(cell);",
    )
    swap("(turn || tick<50 || HERO_TILE>=42)", "(turn || HERO_TILE>=42)")
    swap("                    launch();dirty=1;", "                    launch();dirty=1;")
    swap(
        "    if (scene==SPAWN && !panel && *PAGE(0)) speech(0,0);",
        "    if (scene==SPAWN && !panel && *PAGE(0)) speech(0,0);",
    )
    swap("    if (airborne) {\n        int16_t x=", "    if (airborne) {\n        int16_t x=")
    if not dense:
        swap("static void upload(", '#include "sky.h"\nstatic void upload(')
        swap("    film_angle=flight_hint", "    sky_pending=0;\n    film_angle=flight_hint")
        swap("    bearing=next;\n    present();", "    bearing=next;\n    present();sky_prefetch();")
        swap(
            "    upload(next);",
            """    if (sky_pending && sky_pending==64+next && grade==8) sky_upload(next);
    else upload(next);
    sky_pending=0;""",
        )
    return s


def link(small=False, dense=False, dual=False):
    banks = 128 if small else 256
    from quest_shapes import header

    with tempfile.TemporaryDirectory() as d:
        dest = Path(d)
        (dest / "models.h").write_text(header())
        for folder in (ROOT / "runtime", ROOT / "runtime/adventure"):
            for f in folder.glob("*.[ch]"):
                shutil.copyfile(f, dest / f.name)
        code = specialize((dest / "main.c").read_text(), dense)
        if dense:
            from trio_link import trio

            code = trio(code, dual)
        (dest / "main.c").write_text(code)
        cover = dest / "cover.h"
        cover.write_text(cover.read_text().replace("*)0x4f00", "*)(0x4f00u+view_offset)", 1))
        if small:
            for name in ("director.c", "quest.c"):
                src = dest / name
                src.write_text(
                    src.read_text().replace("bank 254", "bank 126").replace("bank 253", "bank 125")
                )
        subprocess.run(
            [
                str(Path(os.environ["GBDK_HOME"]) / "bin/lcc"),
                "-DTT_TEMPLATE",
                "-DTT_CAMERA",
                "-DTT_JOURNEY",
                "-DVIEWS=32",
                f"-Wm-yo{banks}",
                f"-DMAP_BASE={61 if small else 151}",
                f"-DMETA_BASE={101 if small else 251}",
                "-Wm-yC",
                "-Wm-yt0x1B",
                "-Wm-ya1",
                "-Wm-ynADVENTURE",
                "-Wl-m",
                "-o",
                "core.gbc",
                "main.c",
                "director.c",
                "quest.c",
            ],
            cwd=d,
            check=True,
        )
        data = (dest / "core.gbc").read_bytes()
        blocks = []
        for i in range(banks):
            b = data[i * 16384 : (i + 1) * 16384]
            if i in (0, banks - 3, banks - 2):
                print(i, len(b.rstrip(b"\xff\0")))
                blocks.append(b)
            elif set(b) - {0, 255}:
                raise ValueError("bank overflow " + str(i))
        (
            ROOT
            / (
                "turntable/dual.b64"
                if dual
                else "turntable/trio.b64"
                if dense
                else "turntable/compact.b64"
                if small
                else "turntable/adventure.b64"
            )
        ).write_bytes(base64.b64encode(zlib.compress(b"".join(blocks), 9)))


if __name__ == "__main__":
    link()
    link(True)
    link(True, True)
    link(True, True, True)
