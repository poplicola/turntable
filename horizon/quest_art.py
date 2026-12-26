"""Original 16-pixel actors for the connected campaign. Run before relinking."""

from pathlib import Path
from monsters import tiles
from chart import nums

SKIPPER = """
......####......
....##oooo##....
...#ooo++ooo#...
..#ooo++++ooo#..
..##oooooooo##..
.##############.
...#++#++#++#...
...#++#++#++#...
...#++++++++#...
..#o##++++##o#..
..#ooo####ooo#..
..#+#oo++oo#+#..
..#+#oo##oo#+#..
...##########...
....#oo##oo#....
....####.###....
"""
HARE = """
...##......##...
..#++#....#++#..
..#+o#....#o+#..
..#+o#....#o+#..
...#+######+#...
...#++++++++#...
..#+++#++#+++#..
..#+++#++#+++#..
..#++o+##+o++#..
...#++++++++#...
..#o########o#..
..#+#oooooo#+#..
..#+#oo++oo#+#..
...##oooooo##...
....###..###....
...#++#..#++#...
"""
GULL = """
.....##..##.....
....#++##++#....
...#++++++++#...
..#++++++++++#..
..#+++#++#+++#..
..#+++#++#+++#..
..#++++oo++++#..
...#++oooo++#...
..#o##oooo##o#..
.#oooo####oooo#.
#++#oooooooo#++#
#+#o########o#+#
##.#o++++++o#.##
...#o++++++o#...
....########....
...#oo#..#oo#...
"""
CLAW = """
#..#........#..#
+##+#......#+##+
#oo+#......#+oo#
#ooo#.#..#.#ooo#
.###.#o##o#.###.
.#o##oooooo##o#.
..##o++++++o##..
.##o++#++#++o##.
#o#o++#++#++o#o#
.#oo+oooooo+oo#.
.#o#oooooooo#o#.
#o#.#oo##oo#.#o#
.#..#o#..#o#..#.
...#o#....#o#...
...##......##...
................
"""
MOTH = """
.###........###.
#oo+#.#..#.#+oo#
#ooo+##..##+ooo#
#o++o+#..#+o++o#
#o++oo####oo++o#
.#ooo#++++#ooo#.
..#o#+#++#+#o#..
...##+#++#+##...
..#oo#++++#oo#..
.#o+oo#oo#oo+o#.
#o++o#o++o#o++o#
#ooo#.#oo#.#ooo#
#oo#..#++#..#oo#
.##....##....##.
................
................
"""
SLOTS = ((0, SKIPPER), (80, CLAW), (92, MOTH), (106, HARE), (120, GULL))


WINGS = (
    (4, """
..##
.#o#.
.#oo###.
.#oo+#+#
#oo+++##
.#####
"""),
    (36, """
....###.
..##+#+#
##oo++##
.#ooo##
..#oo#
...##
"""),
    (96, """
.#...#.
#o#.#o#.
#oo#oo#.
.#oo+#+#
#ooo++##
..####
"""),
    (110, """
....##.
..##oo##
##oo+#++
.#ooo+##
.#o##o#
..#..#.
"""),
)


# The two poses share one contact ring at ground level. Bank 1 slots
# 124 to 127 survive both the atlas tiles and the low tunnel poses.
BEACONS = (
    """
...##...
..#oo#..
..#++#..
..#++#..
###++###
#oo++oo#
.#o++o#.
..#oo#..
...##...
........
........
..####..
.#oooo#.
..####..
""",
    """
........
........
...##...
..#oo#..
..#oo#..
###oo###
#++oo++#
.#+oo+#.
..#++#..
...##...
........
.######.
#oo++oo#
.######.
""",
)


def header():
    chunks = [
        "/* Generated with quest_art.py. Keep tunnel, clock and atlas tiles intact. */",
        "static const uint8_t trail_sprites[]={",
        nums(b"".join(tiles(art, 8, 16) for art in BEACONS)),
        "};",
        "static const uint8_t quest_sprites[]={",
        nums(b"".join(tiles(art, 16, 16) for _, art in SLOTS) +
             b"".join(tiles(art, 8, 16) for _, art in WINGS)),
        "};",
        "static void install_crew(void) {",
    ]
    for i, (slot, _) in enumerate(SLOTS):
        chunks.append(f"    set_sprite_data({slot},4,quest_sprites+{64*i});")
    for i, (slot, _) in enumerate(WINGS):
        chunks.append(f"    set_sprite_data({slot},2,quest_sprites+{64*len(SLOTS)+32*i});")
    return "\n".join(chunks + ["}", ""])


if __name__ == "__main__":
    Path("runtime/quest_tiles.h").write_text(header(), encoding="ascii")
