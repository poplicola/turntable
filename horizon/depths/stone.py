"""Original pixel materials for Mothlight. Pixel values are swatches, not RGB."""

import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

# Shared shadows keep an eight-pixel tile seam from changing the outline.
SCHEMES = {
    "dusk": """
        080c22 192146 303263 524883    101032 322d62 6e5b9e b19dd1
        101731 1b4261 2d817f 64bd9c    0b1838 196a85 37d9c3 c4ffe7
        150f28 64334e bf6343 f0b45b    21102c a43744 ff9236 fff3b3
        130d32 542f67 c34a79 f2a497    090d22 326578 f0b24c fff4d3
    """,
    "tide": """
        070a1f 101938 192b50 334b7b    090e29 1e3056 466f99 83b8df
        081535 174367 277896 63bddd    071935 135986 24bcda c1ffff
        0a0d29 40355e 985478 e28d8c    160c32 9e3871 fe7787 fff3c7
        0f1532 363a87 9466ca f59acf    090e26 356680 ffa565 f7fadd
    """,
    "dawn": """
        151128 271b3d 472c55 774578    231839 55335c a75a78 e79b89
        171938 304762 468986 81cb92    151636 33767b 6ad18d ecffc1
        211028 77334e d46041 fbae48    411333 ad3f3a ffab3d fffbb7
        270e2d 76325c ef5d71 ffac91    110e25 3f746f fcb54a fff1c5
    """,
}


def colors(light):
    return np.array([list(bytes.fromhex(s)) for s in SCHEMES[light].split()], dtype=np.uint8)


def hardware(rgb):
    r, g, b = (np.asarray(rgb, dtype=np.uint16) >> 3).T
    return (r | g << 5 | b << 10).astype("<u2").tobytes()


def _brickwork(d, rng):
    # Stagger the stone joints and chip the light-facing edge.
    for row, y in enumerate(range(-4, 94, 13)):
        x = -14 if row % 2 else 0
        while x < 144:
            w = rng.randint(23, 30)
            base = rng.choice((2, 2, 3, 3, 3, 3, 6))
            d.rounded_rectangle((x, y, x + w - 1, y + 12), radius=2, fill=1)
            d.rounded_rectangle((x + 1, y + 1, x + w - 1, y + 10), radius=2, fill=base)
            d.line((x + 3, y + 1, x + w - 4, y + 1), 6 if base != 6 else 7)
            d.line((x + 1, y + 3, x + 1, y + 9), 3)
            d.line((x + w - 2, y + 4, x + w - 2, y + 10), 2)
            sx = x + rng.randint(3, w - 8)
            d.line((sx, y + 2, sx + 3, y + 2), 6)
            for _ in range(4):
                tx, ty = x + rng.randrange(3, w - 4), y + rng.randrange(4, 11)
                d.line((tx, ty, tx + rng.randrange(3), ty), rng.choice((2, 3, base)))
            if rng.randrange(4) == 1:
                d.line((sx, y + 1, sx + 2, y + 3, sx, y + 5, sx + 3, y + 7), 1)
            x += w


def _arch(d, x, top, radius, bottom, color):
    # The shoulder of the arch is nearly vertical at its spring line.
    points = [(x - radius, bottom)]
    for dx in range(-radius, radius + 1):
        height = math.sqrt(4 * radius * radius - (abs(dx) + radius) ** 2)
        points.append((x + dx, top + int(1.36 * radius - height * 0.785)))
    d.polygon([*points, (x + radius, bottom)], color)


def _glass(d, rng):
    for offset, color in enumerate((0, 1, 6, 3, 6, 2, 1, 19, 0, 0, 13)):
        _arch(d, 72, 5 + offset, 36 - offset, 82 - offset // 2, color)
    # Dawn behind a row of cypresses, viewed through three lancets.
    d.rectangle((46, 49, 98, 77), 14)
    d.rectangle((46, 58, 98, 75), 15)
    d.polygon([(76, 32), (81, 32), (57, 76), (48, 76)], 14)
    d.polygon([(85, 35), (89, 37), (70, 76), (66, 76)], 14)
    d.ellipse((64, 27, 80, 43), fill=15)
    d.ellipse((69, 25, 81, 37), fill=13)
    for x, y in ((60, 35), (84, 40), (72, 23), (55, 43), (74, 33)):
        d.line((x - 1, y, x + 1, y), 15)
        d.line((x, y - 1, x, y + 1), 15)
    for x in range(46, 99, 3):
        h = rng.randint(3, 11) + abs(72 - x) // 3
        d.polygon([(x - 2, 76), (x, 76 - h), (x + 2, 76)], 13 if x % 2 else 9)
    for x in (62, 82):
        d.line((x, 49, x, 76), 0, width=3)
        d.line((x + 1, 50, x + 1, 76), 11)
        d.line((x, 49, x - 10, 39), 0, width=2)
        d.line((x, 49, x + 10, 39), 0, width=2)
    d.line((47, 51, 97, 51), 0, width=2)
    d.line((47, 52, 97, 52), 10)
    d.line((72, 39, 72, 46), 0, width=2)
    for e in (-1, 1):
        d.line((72, 46, 72 + 5 * e, 51, 72, 56), 0, width=2)
    d.polygon([(72, 47), (75, 51), (72, 54), (69, 51)], 19)
    for x in (42, 102):
        d.rectangle((x - 4, 54, x + 4, 76), 2, outline=0)
        d.line((x + 1, 55, x + 1, 75), 6, width=2)
    d.rectangle((35, 76, 109, 82), 3, outline=0)
    d.line((36, 77, 108, 77), 11, width=2)
    d.line((40, 79, 104, 79), 10)


def _lamp(d):
    # Cast iron rose and a glowing glass pendant.
    for offset, color in enumerate((0, 3, 6, 3, 2, 0, 1, 1, 17)):
        _arch(d, 72, 6 + offset, 31 - offset, 77 - offset // 2, color)
    for x in (49, 95):
        d.line((x, 44, x, 73), 18)
        d.line((x + 1, 50, x + 1, 71), 19)
    for r, color in ((23, 1), (21, 18), (20, 0), (19, 17), (15, 21)):
        d.ellipse((72 - r, 48 - r, 72 + r, 48 + r), color)
    for j in range(12):
        a = j * math.pi / 6
        d.line(
            (
                72 + 12 * math.cos(a),
                48 + 12 * math.sin(a),
                72 + 19 * math.cos(a),
                48 + 19 * math.sin(a),
            ),
            18,
            width=2,
        )
    d.ellipse((61, 37, 83, 59), 22)
    d.line((72, 18, 72, 32), 0, width=3)
    d.ellipse((68, 25, 76, 33), outline=19, width=2)
    d.polygon([(72, 30), (84, 42), (79, 58), (72, 65), (65, 58), (60, 42)], 0)
    d.polygon([(72, 33), (81, 41), (63, 41)], 18)
    d.polygon([(72, 33), (76, 40), (71, 39)], 19)
    d.polygon([(63, 43), (81, 43), (77, 56), (67, 56)], 22)
    d.polygon([(72, 38), (77, 49), (72, 58), (67, 49)], 23)
    d.line((66, 58, 78, 58), 18)
    d.polygon([(72, 61), (76, 68), (72, 72), (68, 68)], 19)
    d.rectangle((40, 73, 104, 77), 0)
    d.line((42, 74, 102, 74), 18)
    d.line((53, 74, 91, 74), 19)


def _vine(d, rng, x, y, length):
    for k in range(length):
        x += rng.choice((-1, 0, 0, 1))
        d.line((x, y, x + 1, y + 3), 0)
        if k % 3 == 0:
            sign = -1 if k % 2 else 1
            tone = rng.choice((9, 10, 10, 13))
            d.polygon(
                [(x, y + 1), (x + sign * 4, y - 1), (x + sign * 3, y + 3), (x + sign, y + 4)],
                tone,
                outline=9,
            )
            d.line((x + sign * 3, y, x + sign * 1, y + 2), 11)
        y += 1


def _relief(d):
    for size, tone in (
        (24, 0),
        (22, 3),
        (21, 6),
        (19, 2),
        (16, 0),
        (15, 9),
        (12, 10),
        (11, 9),
        (7, 0),
        (5, 14),
    ):
        d.polygon([(72 - size, 46), (72, 46 - size), (72 + size, 46), (72, 46 + size)], tone)
    d.line((72, 25, 72, 67), 14)
    d.line((64, 46, 80, 46), 14)
    d.polygon([(72, 42), (75, 46), (72, 50), (69, 46)], 15)
    for s in (-1, 1):
        x = 72 + s * 26
        d.line((x - s * 6, 52, x + s * 5, 42, x + s * 8, 45), 0, width=3)
        d.line((x - s * 6, 52, x + s * 5, 42, x + s * 8, 45), 6)


def _wall(kind):
    rng = random.Random(kind)
    image = Image.new("L", (144, 96))
    d = ImageDraw.Draw(image)
    _brickwork(d, rng)
    if kind == "W":
        _glass(d, rng)
    elif kind == "L":
        _lamp(d)
    elif kind == "V":
        _relief(d)
    elif kind == "R":
        _rosette(d)
    # Crown molding and kick plate.
    d.rectangle((0, 0, 143, 6), 1)
    d.line((0, 2, 143, 2), 6)
    d.line((0, 4, 143, 4), 3)
    d.rectangle((0, 83, 143, 95), 0)
    for y, c in ((84, 6), (85, 3), (86, 2), (87, 1), (89, 3), (90, 2), (91, 2), (92, 1)):
        d.line((0, y, 143, y), c)
    for side in (0, 120):
        x = side
        d.rectangle((x, 0, x + 23, 95), 0)
        for k, c in enumerate(
            (1, 2, 3, 6, 3, 3, 2, 1, 3, 6, 6, 3, 3, 3, 2, 1, 3, 6, 3, 3, 2, 2, 1, 0)
        ):
            d.line((x + k, 0, x + k, 93), c)
        for y in (0, 14, 69, 83):
            d.rectangle((x, y, x + 23, y + 8), 0)
            d.rectangle((x + 1, y + 1, x + 22, y + 5), 17)
            d.line((x + 1, y + 1, x + 22, y + 1), 18)
            d.line((x + 4, y + 2, x + 17, y + 2), 19)
            d.line((x + 5, y + 3, x + 11, y + 3), 18)
        d.polygon([(x + 11, 29), (x + 20, 43), (x + 11, 58), (x + 3, 43)], 0)
        d.polygon([(x + 11, 32), (x + 17, 43), (x + 11, 55), (x + 6, 43)], 18)
        d.polygon([(x + 11, 36), (x + 15, 43), (x + 11, 52), (x + 8, 43)], 0)
        d.line((x + 11, 39, x + 11, 47), 19, width=2)
        d.line((x + 23, 0, x + 23, 95), 0)
    for x in (26, 31, 37, 111, 119):
        _vine(d, rng, x, 3, rng.randint(6, 29))
    if kind in ("V", "#"):
        for x in (57, 63, 83, 88, 102):
            _vine(d, rng, x, 3, rng.randint(7, 25))
    return np.asarray(image)


def _paving(ceiling):
    p = Image.new("L", (128, 128))
    d = ImageDraw.Draw(p)
    rng = random.Random(17)
    for y in range(0, 128, 32):
        for x in range(0, 128, 32):
            d.rounded_rectangle((x + 1, y + 1, x + 31, y + 31), radius=3, fill=1)
            shade = 2 if ceiling else rng.choice((2, 2, 9))
            d.rounded_rectangle((x + 2, y + 2, x + 30, y + 30), radius=3, fill=shade)
            d.line((x + 4, y + 2, x + 27, y + 2), 3 if ceiling else 10)
            d.line((x + 2, y + 4, x + 2, y + 27), 3)
            for _ in range(4):
                u, v = x + rng.randrange(4, 23), y + rng.randrange(5, 26)
                d.line((u, v, u + rng.randrange(1, 6), v), rng.choice((shade, 1, 3)))
    # Concentric tile borders keep both turn and forward motion easy to see.
    for inset, c in (
        (1, 0),
        (4, 3),
        (7, 0),
        (8, 17 if ceiling else 9),
        (9, 18 if ceiling else 10),
        (11, 1),
    ):
        d.rectangle((inset, inset, 127 - inset, 127 - inset), outline=c)
    for r, c in ((29, 0), (26, 9), (24, 10), (22, 9), (19, 1)):
        if ceiling:
            d.ellipse((64 - r, 64 - r, 64 + r, 64 + r), c)
        else:
            d.polygon([(64 - r, 64), (64, 64 - r), (64 + r, 64), (64, 64 + r)], c)
    for i in range(8):
        a = i * math.pi / 4
        r = 21 if i % 2 == 0 else 9
        d.polygon(
            [
                (64, 64),
                (64 + math.cos(a + 0.7) * 5, 64 + math.sin(a + 0.7) * 5),
                (64 + math.cos(a) * r, 64 + math.sin(a) * r),
                (64 + math.cos(a - 0.7) * 5, 64 + math.sin(a - 0.7) * 5),
            ],
            19 if ceiling else 10,
        )
    d.ellipse((61, 61, 67, 67), 23 if ceiling else 11)
    return np.asarray(p)


@lru_cache(maxsize=1)
def materials():
    return np.stack([_wall(k) for k in "#WLVR"]), _paving(False), _paving(True)


def _rosette(d):
    for size, tone in ((32, 0), (30, 6), (28, 1), (26, 18), (25, 1), (23, 25)):
        d.ellipse((72 - size, 45 - size, 72 + size, 45 + size), tone)
    for i in range(8):
        angle = i * math.pi / 4
        petal = []
        for offset, r in ((-0.3, 13), (0, 23), (0.3, 13), (0, 6)):
            petal.append((72 + math.cos(angle + offset) * r, 45 + math.sin(angle + offset) * r))
        d.polygon(petal, 26 if i % 2 else 27, outline=0)
    d.ellipse((63, 36, 81, 54), 0, outline=19)
    d.polygon([(72, 39), (78, 45), (72, 51), (66, 45)], 27)
    d.ellipse((70, 43, 74, 47), 23)


@lru_cache(maxsize=1)
def arch():
    # Openwork above the spring line. Values of 255 are clear space.
    panel = Image.new("L", (144, 96), 255)
    d = ImageDraw.Draw(panel)

    def curve(inset):
        return [(x, 8 + int(27 * (abs(x - 71.5) / 72) ** 3.4) - inset) for x in range(144)]

    d.polygon([(0, 0), *curve(0), (143, 0)], 1)
    for i, tone in ((0, 0), (1, 1), (3, 3), (4, 6), (5, 3), (7, 2), (8, 0), (10, 17), (11, 18)):
        d.line(curve(i), tone)
    for x in (4, 10, 18, 29, 46, 98, 115, 126, 134, 140):
        y = curve(3)[x][1]
        d.line((x, 0, x + (1 if x < 72 else -1) * 3, y), 1)
    d.polygon([(64, 0), (79, 0), (77, 8), (72, 13), (66, 8)], 0)
    d.polygon([(66, 0), (77, 0), (76, 7), (72, 11), (68, 7)], 18)
    d.polygon([(68, 0), (75, 0), (72, 8)], 19)
    d.line((72, 1, 72, 5), 23)
    return np.asarray(panel)
