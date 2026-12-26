"""Alternate atlas and end cards for the seven pitch adventures.

The stock cartridge reserves these tile maps and colors already. We reuse
its bank sizes, sprite anchors and motion. No change to the player's save ID.
"""

import itertools
import json
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw

import chart

# Ink, sky, distant buildings, foreground, shade, warm light, highlights.
PALETTES = {
    "rail": "100e29 292452 51418a 68cacc b369a5 ffb24c fff9bd",
    "post": "28345b 5995d4 85bef1 83daca dd6378 fbc560 fffbdf",
    "garden": "202637 649f9c 8fcb94 56c062 e04974 f8c14b fffacb",
    "case": "191a39 615b9a 9085b3 bbd9ed c85a4c ffae4f f8f5eb",
    "frost": "0c2546 195986 408bb7 67e0ce b7ddee ff9b42 fcffec",
    "forge": "200e29 67304b b04440 f0713c 814163 ffaf45 fff3b5",
}
HEADLINES = {
    "rail": ("THE LINE REOPENS", "HOME AGAIN", "LAST STOP"),
    "post": ("THE MAIL ARRIVES", "MAIL CALL", "MAIL DELIVERED"),
    "garden": ("THE HIVES HUM", "SPRINGTIME", "ORCHARD CLEAR"),
    "case": ("THE TRAIL IS WARM", "CASE CLOSED", "TRAIL COMPLETE"),
    "frost": ("THE RADIO CALLS", "ALL SAFE", "RESCUE COMPLETE"),
    "forge": ("THE FURNACE COOLS", "SHIFT OVER", "SHIFT COMPLETE"),
    "beacon": ("THE CITY CALLS", "LIGHTS HOME", "FINAL BEACON LIT"),
}
# The two-line endings themselves live in the editable story field.
CAPTIONS = {
    "THE FLEET RETURNS": 0,
    "DAWN BREAKS": 1,
    "FINAL BEACON LIT": 2,
    "ALL ISLANDS CLEAR": "ALL STOPS CLEAR",
    "BOTH VOYAGES CLEAR": "ALL ROUTES CLEAR",
    "NIGHT VOYAGE OPEN": "NIGHT ROUTE OPEN",
    "START TO SAIL": "START FOR MAP",
    "START TO LAND": "START TO PLAY",
}

# Index 0 is transparent. The accent follows the hero's palette.
ACTORS = {
    "rail": (
        "....ooo.........",
        "..oo+++ooooo....",
        ".oxxxxxxxx+oo...",
        "oxoooooooooxxo..",
        "oo++oo++oo++oxo.",
        "oo++oo++oo++oo+.",
        "oxxxxxxxxxxx+oo.",
        "o+++++++++++++o.",
        ".oxxxxxxxxxxxo..",
        "..ooo+oooo+oo...",
        "...oo......oo...",
    ),
    "post": (
        "..oooooooooooo..",
        "..o+xxxxxxxx+o..",
        "ooox+xxxxxx+xooo",
        "o+oxx+xxxx+xxo+o",
        ".ooxxx++++xxxoo.",
        "..oxx+xxxx+xxo..",
        "..ox+xxxxxx+xo..",
        "..o+xxxxxxxx+o..",
        "..oooooooooooo..",
    ),
    "case": (
        ".......o...o....",
        "......o+ooo+o...",
        "......o+++++o...",
        ".oo...o+o+o+o...",
        "oxxo..o++x++oo..",
        "ox++ooo+xxxooo..",
        ".o++++++xxxo....",
        "..oo++++++o.....",
        "....oo++oo......",
        "....ooxo.oo.....",
        "....oo...oo.....",
    ),
    "frost": (
        "......oooo......",
        ".......oo.......",
        "....oooooooo....",
        "...o++++++++o...",
        "..ooxooxxoxxoo..",
        "..oxxxoxxoxxxo..",
        "..oxxxoxxoxxxo..",
        "..o++++++++++o..",
        "...o+xxxxx+oo...",
        "....ooooooo.....",
    ),
    "garden": (
        "....oo..oo......",
        "...oxxooxxo.....",
        "...oxxooxxo.....",
        "....oooooooo....",
        "...o+oo+oxxoo...",
        "..o++oo+oxoxo...",
        "ooo++oo+oxxxo...",
        "...o+oo+oxxo....",
        "....ooooooo.....",
    ),
    "forge": (
        "......oo........",
        "......oxoo......",
        "...ooooooooo....",
        "..o+++++++++o...",
        "..oooxxoxxxoo...",
        "..o+o++o+o+oo...",
        "..o+ooooooo+o...",
        ".ooxxxxxxxxoo...",
        ".o++++++++++o...",
        "..oooooooooo....",
        "...oxo..oxo.....",
        "...ooo..ooo.....",
    ),
}


def colors(arc, dawn=False):
    table = PALETTES[arc].split()
    if dawn:
        # A warmer second visit without changing the silhouettes or the white text.
        table[1], table[2], table[5] = table[2], table[3], "ffd769"
    ink, sky, mid, leaf, fruit, warm, white = table
    return [
        [ink, sky, m, l]
        for m, l in [
            (mid, white),
            (leaf, white),
            (fruit, white),
            (mid, warm),
            (leaf, warm),
            (fruit, warm),
            (mid, leaf),
        ]
    ]


def palette(arc, dawn=False):
    data = bytearray()
    for swatch in colors(arc, dawn):
        for color in swatch:
            r, g, b = bytes.fromhex(color)
            data.extend(((r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)).to_bytes(2, "little"))
    return bytes(data)


def icon(arc):
    im = Image.new("L", (16, 16))
    rows = ACTORS[arc]
    for y, row in enumerate(rows, 14 - len(rows)):
        for x, c in enumerate(row):
            im.putpixel((x, y), ".ox+".index(c))
    return b"".join(chart.pattern(im.crop((x, 0, x + 8, 16))) for x in (0, 8))


def blank():
    # A repeating sky keeps most of the tile budget available for landmarks.
    im = Image.new("L", (160, 112), 1)
    sky = ImageDraw.Draw(im)
    for y in range(14):
        for x in range(20):
            phase = (x * 7 + y * 9 + x * y) % 19
            a = x * 8 + 3
            b = y * 8 + 4
            if not phase:
                sky.line((a - 1, b, a + 1, b), 3)
                sky.line((a, b - 1, a, b + 1), 3)
            elif phase in (1, 2, 8):
                sky.point((a, b), 2 if phase == 1 else 3)
    return im, Image.new("L", (20, 14), 0)


def hub(d, x, y, index, arc):
    # A station at each existing chart anchor. The marker and medal need the
    # sky immediately above it and the lane underneath.
    d.polygon([(x - 12, y - 2), (x + 12, y - 2), (x + 10, y + 4), (x, y + 9), (x - 10, y + 4)], 0)
    d.line((x - 8, y + 3, x + 8, y + 3), 2)
    d.rectangle((x - 11, y - 2, x + 11, y + 1), 2)
    d.line((x - 11, y - 2, x + 11, y - 2), 3)
    if arc == "rail":
        d.rectangle((x - 8, y - 8, x + 8, y - 3), 0)
        for i in (-6, -2, 2, 6):
            d.line((x + i, y - 6, x + i, y - 4), 3)
        d.line((x - 10, y - 9, x + 10, y - 9), 2)
        d.line((x - 6, y - 11, x + 6, y - 11), 3)
        d.line((x + 5, y - 14, x + 5, y - 12), 0)
    elif arc in ("case", "frost"):
        d.polygon([(x - 10, y - 3), (x, y - 15), (x + 10, y - 3)], 0)
        d.polygon(
            [
                (x - 6, y - 9),
                (x, y - 15),
                (x + 6, y - 9),
                (x + 1, y - 10),
                (x, y - 7),
                (x - 2, y - 10),
            ],
            3,
        )
        d.polygon([(x - 5, y - 3), (x - 2, y - 7), (x + 2, y - 3)], 2)
    elif arc == "garden":
        d.rectangle((x - 2, y - 9, x + 2, y - 2), 0)
        d.ellipse((x - 8, y - 16, x + 8, y - 6), 2, 0)
        for i, j in ((-4, -11), (0, -13), (4, -9)):
            d.rectangle((x + i, y + j, x + i + 1, y + j + 1), 3)
    elif arc == "post":
        d.ellipse((x - 12, y - 7, x - 3, y + 1), 3, 0)
        d.ellipse((x + 3, y - 7, x + 12, y + 1), 3, 0)
        d.rectangle((x - 5, y - 12, x + 5, y - 2), 0)
        d.rectangle((x - 4, y - 10, x + 4, y - 3), 2)
        d.line((x - 3, y - 8, x + 3, y - 8), 0)
    else:
        d.rectangle((x - 8, y - 9, x + 8, y - 3), 0)
        for i in (-5, 2):
            d.rectangle((x + i, y - 14, x + i + 3, y - 7), 0)
            d.line((x + i, y - 13, x + i + 3, y - 13), 3)
        d.line((x - 5, y - 6, x + 5, y - 6), 2)
    d.point((x + 9, y), 3)


def route(arc, count):
    im, attr = blank()
    d = ImageDraw.Draw(im)
    a = ImageDraw.Draw(attr)
    centers = chart.PORTS[count]
    for (x, y), (u, v) in itertools.pairwise(centers):
        if arc == "rail":
            d.line((x, y + 3, u, v + 3), 0)
            d.line((x, y + 5, u, v + 5), 3)
        else:
            for i in range(2, 10):
                left = x + round((u - x) * i / 10)
                top = y + round((v - y) * i / 10)
                d.rectangle((left, top, left + 1, top + 1), 3)
    for i, (x, y) in enumerate(centers):
        a.rectangle(
            ((x - 12) // 8, (y - 16) // 8, (x + 12) // 8, (y + 8) // 8), (1, 4, 2, 3, 5)[i]
        )
        hub(d, x, y, i, arc)
    return im, attr


def peaks(d, base):
    for x, h in [(-10, 33), (24, 42), (57, 30), (89, 39), (120, 29), (150, 44)]:
        d.polygon([(x - 40, base), (x, base - h), (x + 35, base)], 2, 0)
        d.polygon(
            [
                (x - 10, base - h + 11),
                (x, base - h),
                (x + 10, base - h + 12),
                (x + 4, base - h + 9),
                (x, base - h + 14),
                (x - 4, base - h + 9),
            ],
            3,
        )
        d.line((x + 1, base - h + 3, x + 19, base - 1), 0)


def tree(d, x, y):
    d.rectangle((x - 1, y - 10, x + 1, y), 0)
    for i in range(3):
        w = 11 - i * 2
        b = y - 4 - 7 * i
        d.polygon([(x - w, b), (x, b - 13), (x + w, b)], 0)
        d.line((x - w + 3, b - 2, x, b - 12), 2)


def end(arc):
    im, attr = blank()
    d = ImageDraw.Draw(im)
    a = ImageDraw.Draw(attr)
    # Separate a luminous sky from the playable foreground. Three sprites
    # cross between x=54..133 on lanes y=56,66,76.
    a.rectangle((7, 0, 13, 6), 3)
    d.ellipse((61, 9, 99, 47), 3)
    if arc == "rail":
        d.ellipse((65, 12, 95, 44), 2)
        d.polygon([(68, 22), (77, 15), (84, 19), (80, 26), (89, 31), (85, 38), (72, 35)], 3)
        d.line((50, 28, 107, 28), 0)
        d.line((53, 29, 103, 29), 3)
        a.rectangle((0, 6, 19, 13), 1)
        for i, h in enumerate(
            [11, 28, 7, 19, 16, 9, 14, 5, 8, 4, 9, 14, 9, 3, 14, 9, 18, 11, 19, 23]
        ):
            x = i * 8
            d.rectangle((x, 57 - h, x + 6, 70), 0)
            d.line((x, 57 - h, x + 6, 57 - h), 2)
            for y in range(60 - h, 67, 6):
                d.line((x + 2, y, x + 4, y), 3)
        for y in (70, 80, 90):
            d.rectangle((0, y, 159, y + 2), 0)
            d.line((0, y, 159, y), 2)
        for x in range(0, 160, 16):
            d.rectangle((x, 92, x + 6, 111), 0)
            d.line((x + 6, 93, x + 6, 111), 2)
            d.line((x + 7, 101, x + 15, 93), 0)
        for x in (5, 144):
            d.rectangle((x, 19, x + 10, 93), 0)
            d.line((x + 9, 20, x + 9, 89), 2)
            for y in range(22, 88, 8):
                d.rectangle((x + 2, y, x + 5, y + 3), 3)
    elif arc in ("case", "frost"):
        peaks(d, 64)
        a.rectangle((0, 7, 19, 13), 1)
        d.rectangle((0, 63, 159, 111), 2)
        for y in (69, 79, 89):
            d.line((0, y, 159, y), 3)
            if arc == "frost":
                d.line((0, y - 11, 159, y - 11), 0)
        for x, y in ((8, 73), (35, 67), (151, 73), (15, 93), (42, 98), (135, 103), (148, 93)):
            tree(d, x, y)
        d.rectangle((43, 44, 61, 61), 0)
        d.polygon([(38, 46), (52, 32), (66, 46)], 0)
        d.line((38, 45, 52, 31, 66, 45), 3, width=2)
        d.rectangle((48, 49, 51, 53), 3)
        d.rectangle((55, 49, 58, 53), 3)
        a.rectangle((5, 6, 7, 6), 3)
        for x in range(6, 158, 16):
            d.line((x, 103, x + 6, 103), 0)
            d.line((x + 7, 105, x + 11, 105), 3)
    elif arc == "forge":
        a.rectangle((0, 3, 19, 13), 5)
        d.polygon([(10, 70), (60, 27), (93, 27), (140, 70)], 0)
        d.line((50, 38, 66, 29, 76, 37, 89, 28, 107, 42), 3, width=3)
        d.line((66, 32, 59, 48, 71, 46, 76, 64), 2, width=3)
        d.line((88, 29, 94, 46, 86, 54), 3, width=2)
        for x in (1, 17, 35, 125, 141):
            d.rectangle((x, 40 - (x % 19), x + 13, 105), 0)
            for y in range(44, 90, 8):
                d.rectangle((x + 4, y, x + 9, y + 3), 3)
        d.rectangle((0, 66, 159, 111), 2)
        for y in (70, 80, 90):
            d.rectangle((0, y, 159, y + 2), 0)
            d.line((0, y, 159, y), 3)
        for x in range(0, 160, 8):
            d.rectangle((x, 96, x + 5, 111), 0)
            d.line((x + 3, 98, x + 3, 108), 3)
    else:
        a.rectangle((0, 6, 19, 13), 1)
        for x, y in ((8, 46), (49, 65), (93, 47), (140, 64)):
            d.ellipse((x - 25, y - 10, x + 25, y + 10), 3)
            d.ellipse((x - 10, y - 17, x + 10, y + 6), 3)
        d.rectangle((0, 57, 159, 111), 2)
        if arc == "post":
            a.rectangle((1, 4, 5, 12), 2)
            d.rectangle((16, 39, 39, 95), 0)
            d.rectangle((18, 41, 37, 93), 2)
            d.rectangle((21, 49, 34, 53), 0)
            d.rectangle((24, 60, 32, 69), 3)
            d.rectangle((14, 35, 41, 40), 0)
            d.line((18, 37, 37, 37), 3)
            for x in range(-5, 170, 24):
                d.ellipse((x - 18, 88 + x % 6, x + 18, 130), 3)
        else:
            d.rectangle((0, 85, 159, 111), 0)
            for x, h in ((5, 15), (26, 20), (46, 14), (138, 18), (159, 26)):
                d.rectangle((x - 3, 49, x + 3, 91), 0)
                d.ellipse((x - h, 49 - h, x + h, 76), 0)
                d.ellipse((x - h + 2, 49 - h + 2, x + h - 2, 73), 2)
                for i in range(-8, 12, 8):
                    d.ellipse((x + i, 40 + i % 7, x + i + 3, 43 + i % 7), 3)
            for x in range(4, 160, 8):
                d.line((x, 98, x + 3, 98), 2)
    return im, attr


@lru_cache(maxsize=1)
def originals():
    linked = {}
    for name in ("atlas.h", "harbor.h"):
        header = (Path(__file__).parent / "runtime" / name).read_text()
        for kind, key, raw in re.findall(r"(uint8_t|palette_color_t) (\w+)\[\]=\{([^}]*)", header):
            width = 1 if kind == "uint8_t" else 2
            linked[key] = b"".join(
                int(number).to_bytes(width, "little") for number in raw.split(",")
            )
    return linked


def artwork(arc, n):
    old = originals()
    cards = {
        "mooring": bytes(v for xy in chart.PORTS[n] for v in xy),
        "voyage_sprites": icon(arc) + old["voyage_sprites"][64:],
        "dawn_colors": palette(arc, True),
    }
    for screen, (im, attr) in (("atlas", route(arc, n)), ("harbor", end(arc))):
        tiles, ids = chart.compress(im)
        cards.update(
            {
                screen + "_tiles": tiles,
                screen + "_ids": ids,
                screen + "_attrs": attr.tobytes(),
                screen + "_colors": palette(arc),
            }
        )
    return cards


def install(rom, bank, boards):
    """Use existing menu slots for authored pitches only. Return False for the stock chart."""
    path = boards[0].parent.parent / "brief.json"
    if not path.is_file():
        return False
    try:
        brief = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if (
        not isinstance(brief, dict)
        or not {"arc", "missions", "islands", "voyages", "boss"} <= brief.keys()
    ):
        return False
    arc = brief["arc"]
    if not isinstance(arc, str) or arc not in HEADLINES:
        return False
    # Read addresses before any writes. Reject a template change instead of writing
    # into an ambiguous slot or letting a long string run into the next record.
    menu = rom[250 * bank : 251 * bank]
    hud = rom[251 * bank : 252 * bank]

    def replace(key, old, new, driver=False):
        data = hud if driver else menu
        if data.count(old) != 1 or len(new) > len(old):
            raise ValueError(f"Relink the menu for {key}. Check the reserved size.")
        start = (251 if driver else 250) * bank + data.index(old)
        rom[start : start + len(old)] = new.ljust(len(old), b"\0")

    for label, target in CAPTIONS.items():
        text = HEADLINES[arc][target] if isinstance(target, int) else target
        replace(
            label,
            label.encode("ascii") + b"\0",
            text.encode("ascii") + b"\0",
            label in {"START TO SAIL", "FINAL BEACON LIT"},
        )
    if arc == "beacon":
        return False
    for key, new in artwork(arc, len(boards)).items():
        replace(key, originals()[key], new)
    return True
