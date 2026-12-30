"""Original 160x96 backgrounds and 8x16 objects for the lamp gates."""

import random

import numpy as np
from PIL import Image, ImageDraw


def rgb(s):
    return tuple(bytes.fromhex(s))


def hardware(colors):
    r, g, b = np.asarray(colors, dtype=np.uint16).reshape(-1, 3).T >> 3
    return (r | g << 5 | b << 10).astype("<u2").tobytes()


def tiles(pixels):
    """Signed background tile indices increase down the screen, then across."""
    h, w = pixels.shape
    stripes = pixels.reshape(h // 8, 8, w // 8, 8).transpose(2, 0, 1, 3)
    return np.packbits(np.stack([stripes & 1, stripes >> 1], -2), axis=-1).tobytes()


def jewel(t):
    im = Image.new("L", (16, 16))
    d = ImageDraw.Draw(im)
    if t < 2:
        d.polygon([(8, 0), (15, 7), (15, 9), (8, 15), (7, 15), (0, 9), (0, 7), (7, 0)], 1)
        d.polygon([(7, 1), (14, 7), (8, 14), (1, 8)], 2)
        d.polygon([(7, 3), (12, 8), (8, 12), (3, 8)], 3 if t else 1)
        if t:
            d.line((7, 0, 7, 15), 3)
            d.line((0, 7, 15, 7), 3)
            d.rectangle((6, 6, 9, 9), 2)
        else:
            d.line((4, 5, 7, 2), 3)
            d.line((6, 8, 9, 8), 2)
    else:
        # Two frames of the same little silk moth.
        for y, row in enumerate(
            [
                "        ",
                "     2  ",
                " 33   2 ",
                " 233   3",
                " 22333 3",
                "  212332",
                "  322233",
                "   32223",
                "    1332",
                "   32223",
                "   21232",
                "  2233 2",
                "  23   1",
                "  3     ",
            ]
        ):
            for x, val in enumerate(row):
                if val == " ":
                    continue
                if t == 3 and x < 7:
                    x = 4 + x // 2
                    v = y - 1
                else:
                    v = y
                d.point((x, v), int(val))
                d.point((15 - x, v), int(val))
    return tiles(np.array(im))


def panel(n):
    im = Image.new("RGB", (160, 96))
    d = ImageDraw.Draw(im)
    rnd = random.Random(n)
    sea = ("122440", "235069", "46a6ad", "aef5d0")
    gold = ("301d38", "884352", "df8853", "ffe0a1")
    rose = ("261940", "623870", "ae5592", "ffbc96")
    jewel_tone = (gold, sea, rose, sea, gold)[n]
    diagonal, orthogonal = n >= 3, n != 3
    n = min(n, 2)
    ink, mid, bright, glint = map(rgb, jewel_tone)
    night, line = map(rgb, ("0b1025", "262646"))
    d.rectangle((0, 0, 159, 95), night)
    # Carved inner doors, brass rails, fluted columns and star inlays.
    for x in range(0, 160, 8):
        d.line((x, 0, x, 95), line)
        for _ in range(16):
            u, v = rnd.randrange(8) + x, rnd.randrange(96)
            d.line((u, v, u, v + rnd.randrange(4)), ink)
    for y in (2, 93):
        d.line((0, y, 159, y), bright)
        d.line((0, y + (-1 if y == 93 else 1), 159, y + (-1 if y == 93 else 1)), mid)
        for x in range(8, 160, 8):
            d.point((x, y), glint)
    for x in (11, 148):
        d.rectangle((x - 7, 4, x + 7, 91), ink, mid)
        for t in range(-6, 7, 4):
            d.line((x + t, 5, x + t, 90), mid)
            d.line((x + t + 1, 5, x + t + 1, 90), bright)
        for y in (7, 13, 82, 88):
            d.rectangle((x - 8, y - 2, x + 8, y + 2), mid, ink)
            d.line((x - 7, y - 1, x + 7, y - 1), glint)
        for y in (32, 48, 64):
            d.polygon([(x, y - 7), (x + 5, y), (x, y + 7), (x - 5, y)], ink, bright)
            d.line((x, y - 2, x, y + 2), glint)
    for r in (25, 28, 40, 43, 55):
        d.ellipse((80 - r, 48 - r, 80 + r, 48 + r), outline=line)
    cols, rows = [(40, 80, 120), (60, 100), (40, 80, 120)][n], [(48,), (32, 64), (20, 48, 76)][n]
    if diagonal:
        for x in cols[:-1]:
            for y in rows[:-1]:
                d.line((x, y, x + 40, y + 28), bright)
                d.line((x, y + 28, x + 40, y), bright)
    if orthogonal:
        for y in rows:
            d.line((cols[0], y - 1, cols[-1], y - 1), mid)
            d.line((cols[0], y, cols[-1], y), bright)
        for x in cols:
            d.line((x - 1, rows[0], x - 1, rows[-1]), mid)
            d.line((x, rows[0], x, rows[-1]), bright)
    for x in cols:
        for y in rows:
            d.ellipse((x - 12, y - 12, x + 11, y + 11), ink, mid)
            d.ellipse((x - 10, y - 10, x + 9, y + 9), night, bright)
            for dx, dy in ((0, -11), (0, 10), (-11, 0), (10, 0)):
                d.point((x + dx, y + dy), glint)
    for x in (26, 53, 80, 107, 134):
        for y in (17, 79) if n == 0 else (10, 85):
            if any(abs(x - c) < 13 and abs(y - r) < 13 for c in cols for r in rows):
                continue
            d.line((x - 2, y, x + 2, y), bright)
            d.line((x, y - 3, x, y + 3), glint)
    return im, [
        jewel_tone,
        ("0b1025", "262646", jewel_tone[1], jewel_tone[2]),
        ("0b1025", *jewel_tone[1:]),
        ("0b1025", "262646", "65608c", "fff5ce"),
        ("0b1025", "262646", jewel_tone[0], jewel_tone[1]),
        ("0b1025", jewel_tone[0], jewel_tone[2], jewel_tone[3]),
    ]


def ending(n):
    rnd = random.Random(51 + n)
    sky = [
        "090e28 162858 225184 3193a9 71d9c7 c6fff1 fff9c7",
        "100d25 271a44 562456 963460 d25a59 faaa63 ffe7ae",
        "372054 763769 be5061 e67c50 ffba58 ffe682 fffadb",
    ][n].split()
    dark = "090d21"
    c = list(map(rgb, [dark] + sky))
    im = Image.new("RGB", (160, 96))
    d = ImageDraw.Draw(im)
    for y in range(72):
        k = 1 + y // 14
        d.line((0, y, 159, y), c[k])
        for x in range(y % 2, 160, 2):
            if rnd.randrange(18) < y % 14 - 5:
                d.point((x, y), c[k + 1])
    if n == 2:
        for x in range(-200, 360, 38):
            d.polygon([(80, 65), (x, 0), (x + 9, 0)], c[3])
        d.ellipse((45, 26, 115, 96), c[4])
        d.ellipse((52, 33, 108, 89), c[5])
        d.ellipse((57, 38, 103, 84), c[7])
    else:
        x, y = (80, 38) if n else (104, 27)
        for r in range(17, 13, -1):
            d.ellipse((x - r, y - r, x + r, y + r), c[5 if r == 17 else 7])
        if n == 0:
            d.ellipse((x - 9, y - 19, x + 17, y + 7), c[2])
    for _ in range(44):
        x, y = rnd.randrange(160), rnd.randrange(43)
        d.point((x, y), c[7])
        if rnd.randrange(6) == 0:
            d.line((x - 1, y, x + 1, y), c[6])
            d.line((x, y - 2, x, y + 2), c[7])
    for _ in range(21):
        x, y = rnd.randrange(160), rnd.randrange(32, 65)
        d.line((x, y, x + rnd.randrange(5, 30), y), c[6 if n == 2 else 4])
    for k in (3, 2):
        pts = [(0, 75)]
        for x in range(0, 170, 8):
            rise = abs(x - 80) // 4
            pts.append((x, 75 - rise - rnd.randrange(4, 19) + (3 - k) * 8))
        d.polygon(pts + [(160, 75)], c[k])
    d.rectangle((0, 70, 159, 95), c[2])
    for y in range(70, 96):
        x = 80 if n else 104
        for _ in range(3):
            u = x + rnd.randint(-15, 15)
            d.line((u, y, u + rnd.randint(2, 15), y), c[rnd.choice([4, 5, 7])])
        for _ in range(6):
            u = rnd.randrange(160)
            d.line((u, y, u + rnd.randrange(2, 15), y), c[rnd.choice([1, 3])])

    def tower(x, y, r):
        d.rectangle((x - r, y, x + r, 86), c[0])
        d.polygon([(x - r - 2, y + 1), (x, y - 3 * r), (x + r + 2, y + 1)], c[0])
        d.line((x, y - 3 * r - 3, x, y), c[0])
        for t in range(y + 4, 77, 9):
            d.line((x, t, x, t + 2), c[6])

    if n == 1:
        # The watchtower frames the moon behind a barred gate.
        d.ellipse((53, 21, 107, 75), c[0])
        d.ellipse((60, 28, 100, 68), c[6])
        d.rectangle((60, 48, 100, 72), c[4])
        for x in range(62, 100, 6):
            d.line((x, 29, x, 70), c[0], 2)
        for x in (55, 105):
            tower(x, 26, 7)
        d.rectangle((44, 70, 116, 95), c[0])
        for y in range(74, 96, 4):
            w = y - 59
            d.line((80 - w, y, 80 + w, y), c[2])
    for side in (1, -1):
        x = 0 if side == 1 else 159
        d.polygon([(x, 50), (x + side * 70, 95), (x, 95)], c[0])
        for u in range(0, 50, 4):
            v = x + side * u
            y = 45 + u - rnd.randrange(18)
            for k in (0, 5, 10):
                d.polygon([(v, y + k), (v - 5, y + k + 13), (v + 5, y + k + 13)], c[0])
            d.line((v, y, v, 95), c[0])
        if n != 1:
            tower(x + side * 37, 52 if n else 43, 5)
            tower(x + side * 46, 62, 3)
    return im, [
        (dark, sky[0], sky[1], sky[5]),
        tuple(sky[i] for i in (0, 1, 2, 6)),
        tuple(sky[i] for i in (1, 2, 3, 6)),
        tuple(sky[i] for i in (2, 3, 4, 6)),
        (dark, sky[1], sky[3], sky[6]),
        tuple(sky[i] for i in (3, 4, 5, 6)),
    ]


def beacons(crown):
    """Six shrine lanterns at the end of the watch, or the nine-wing crest."""
    rng = random.Random(930 + crown)
    dusk = ("070e23", "191d48", "433266", "865582", "ef936e", "ffda75", "fff5cd")
    dawn = ("0b0f29", "14244d", "134865", "238c8f", "5acdb2", "faac56", "fff3bc")
    p = dawn if crown else dusk
    colors = list(map(rgb, p))
    night, deep, far, haze, glow, sun, white = colors
    im = Image.new("RGB", (160, 96), night)
    d = ImageDraw.Draw(im)
    for y in range(80):
        k = min(4, y // 16)
        d.line((0, y, 159, y), colors[k])
        if k < 4 and y % 16 >= 11:
            for x in range(y % 2, 160, 2):
                if rng.randrange(7) < y % 16 - 10:
                    d.point((x, y), colors[k + 1])
    for _ in range(57):
        x, y = rng.randrange(160), rng.randrange(54)
        d.point((x, y), white)
        if rng.randrange(7) == 0:
            d.line((x - 1, y, x + 1, y), glow)
            d.line((x, y - 2, x, y + 2), white)
    if not crown:
        d.ellipse((60, 24, 99, 64), glow)
        d.ellipse((64, 28, 95, 60), white)
        d.ellipse((61, 24, 90, 55), far)
    for h, ink in [(47, far), (55, deep)]:
        points = (
            [(0, 83)]
            + [(x, h + int(14 - abs(x - 80) * 0.34) - rng.randrange(12)) for x in range(0, 169, 8)]
            + [(159, 83)]
        )
        d.polygon(points, ink)
    for y in range(76, 96):
        d.line((0, y, 159, y), deep if y < 87 else night)
        for _ in range(16):
            x = rng.randrange(160)
            d.line((x, y, x + rng.randrange(1, 8), y), haze if 56 < x < 95 else far)
    if crown:
        for r in (34, 38):
            d.ellipse((80 - r, 44 - r, 80 + r, 44 + r), outline=glow)
        for side in (-1, 1):

            def wing(points, fill, edge, side=side):
                d.polygon([(80 + x * side, y) for x, y in points], fill, edge)

            wing([(2, 46), (18, 24), (45, 14), (37, 39), (15, 49), (2, 49)], deep, sun)
            wing([(4, 46), (21, 27), (40, 19), (29, 35)], glow, white)
            wing([(4, 49), (27, 43), (34, 54), (21, 74), (16, 59)], far, sun)
            wing([(9, 50), (25, 48), (28, 55), (21, 65)], glow, white)
            d.line((80, 41, 80 + side * 9, 27), white)
        d.ellipse((77, 37, 83, 58), sun, white)
        for x in range(24, 137, 14):
            d.polygon([(x, 76), (x + 3, 81), (x, 86), (x - 3, 81)], white, sun)
    else:
        for x, y in [(10, 23), (31, 37), (51, 49), (108, 49), (128, 37), (149, 23)]:
            d.rectangle((x - 6, y + 13, x + 6, 75), night)
            d.line((x - 3, y + 17, x - 3, 73), far)
            d.polygon([(x - 9, y + 3), (x, y - 5), (x + 9, y + 3)], night)
            d.rectangle((x - 6, y + 3, x + 6, y + 13), sun, night)
            d.rectangle((x - 2, y + 5, x + 2, y + 11), white)
            d.rectangle((x - 8, y + 13, x + 8, y + 15), night)
            for j in range(78, 96, 3):
                r = rng.randrange(1, 6)
                d.line((x - r, j, x + r, j), sun if j < 88 else glow)
    return im, [
        tuple(p[i] for i in a)
        for a in [(0, 1, 2, 6), (0, 1, 3, 4), (0, 2, 5, 6), (1, 2, 3, 4), (0, 3, 4, 6), (1, 2, 4, 5)]
    ]


def scene(index):
    im, palettes = (
        beacons(index == 9) if index >= 8 else ending(index) if index < 3 else panel(index - 3)
    )
    palettes += [("0b1025", "52425e", "ffd584", "fff1c8"), ("0b1025", "374762", "71e6cc", "ebf2ff")]
    colors = np.array([list(map(rgb, p)) for p in palettes])
    blocks = np.array(im).reshape(12, 8, 20, 8, 3).transpose(0, 2, 1, 3, 4)
    distances = ((blocks[:, :, None, :, :, None, :] - colors[:, None, None, :, :]) ** 2).sum(-1)
    best = distances.min(-1).sum((3, 4)).argmin(2)
    pixels = distances.argmin(-1)[np.arange(12)[:, None], np.arange(20), best]
    bg = tiles(pixels.transpose(0, 2, 1, 3).reshape(96, 160))
    attrs = np.pad(best.astype("u1"), ((0, 0), (0, 12))).tobytes()
    objects = [
        "000000 101028 60769c a8c0dc",
        "000000 ad481e ffd441 fffff1",
        "000000 b25345 ffbb5a fffcd8",
        "000000 ff6361 6afff2 fffff4",
    ]
    obj = hardware([rgb(x) for s in objects for x in s.split()]).ljust(64, b"\0")
    sprites = b"".join(jewel(i) for i in range(4)).ljust(512, b"\0")
    data = bg + attrs + hardware(colors) + obj + sprites
    assert len(data) == 0x1300
    return data
