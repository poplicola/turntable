"""Small 2 bpp icons sharing the HUD palette."""

from pathlib import Path
from chart import nums, pattern
from PIL import Image


def icon(rows):
    pixels = Image.new("L", (8, 8))
    for j, row in enumerate(rows.split("/")):
        for i, c in enumerate(row):
            pixels.putpixel((i, j), ".+ox".index(c))
    return pattern(pixels)


ART = [
    "",  # water
    "......../......../......../..xx..../....xx../........",
    "xxxxxxxx/xxxxxxxx/xx....xx/xx....xx/xx....xx/xx....xx/xxxxxxxx/xxxxxxxx",  # clear
    "xxxxxxxx/xxxxxxxx/xxxxxxxx/xxxxxxxx/xxxxxxxx/xxxxxxxx/xxxxxxxx/xxxxxxxx",
    "...x..../..xxx.../.xxxxx../..xxx.../.xxxxx../xxxxxxx./...x..../........",
    "..xxx.../..x+x.../..xxx.../..xxx.../.xxxxx../.x+x+x../.xxxxx../........",
    "...+..../..+++.../..x+x.../.xxxxx../.x..xx../xx...xx./........",
    "....ooo./...o++o./...o+.o./...ooo../..o...../.ooo..../.o......",  # available
    "....xxx./...x..x./...x..x./...xxx../..x...../.xx...../.x......",
    "..+++.../.+ooo+../+o+++o+./+o+.+o+./+o+.+o+./+o+.+o+./+++.+++.",
    "...o..../..ooo.../.ooooo../ooo+ooo./.oo+oo../..ooo.../...o....",  # waypoint
    "........ /..+..+../..+..+../..+..+../..+..+../..+..+../..+..+..".replace(" ", ""),
    "......../.o...o../..o.o.../...o..../..o.o.../.o...o../........",
    "....+.../..++++../..+oo+../.++++++./..o..o../..oooo../...++...",  # player
    "..ooo.../.o+++o../o+...+o./o+...+o./o+...+o./.o+++o../..ooo...",
    "..+++.../..+o+.../.+++++../.+.o.+../.+.o.+../.+++++../..o.o...",
    "...o..../...o..../..ooo.../.o...o../.ooooo../..o.o...",
    "..ooo.../.ooooo../.o.o.o../.ooooo../.ooooo../.o.o.o..",
    "........ /...x..../........".replace(" ", ""),
    "xxxxxxxx/xx....xx/xx.oo.xx/xx.oo.xx/xx....xx/xxxxxxxx/xxxxxxxx/xxxxxxxx",
]
if __name__ == "__main__":
    buf = b"".join(icon(s) for s in ART)
    Path("runtime/mapicons.h").write_text(
        "/* Generated with mapicons.py */\nstatic const uint8_t pins[]={\n"
        + nums(buf)
        + "};\n"
    )
