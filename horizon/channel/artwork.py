"""Wakebreak object sheets. Indexed sprites use only three visible inks."""

from PIL import Image, ImageDraw
from .scenery import tiles

PENS = [
    ["000000", "0f1731", "f64032", "ffdc65"],
    ["000000", "131933", "3b8eb9", "e7ffed"],
    ["000000", "111731", "ff3644", "ffffef"],
    ["000000", "111731", "ffc733", "fffce0"],
    ["000000", "1373aa", "60d9dc", "fffcea"],
    ["000000", "15122c", "ed7829", "ffea72"],
    ["000000", "191430", "884858", "f79255"],
    ["000000", "101630", "38adb7", "fbfaef"],
]


def art():
    frames = []
    atlas = {}

    def add(name, im):
        atlas[name] = 180 + len(frames)
        for y in range(0, im.height, 8):
            for x in range(0, im.width, 8):
                frames.append(tiles(im.crop((x, y, x + 8, y + 8))))

    for bank in (0, 1):
        boat = Image.new("L", (24, 24))
        p = ImageDraw.Draw(boat)

        def poly(a, c=2, b=1):
            p.polygon(a, c, b)

        def box(a, c, b=None):
            p.rectangle(a, c, b)

        # Tapered racing hull, life jacket and windscreen.
        u = bank * 3
        poly(
            [
                (11 + u, 3),
                (14 + u, 4),
                (22, 17 - u),
                (20, 21 - u // 2),
                (4, 21),
                (1, 17),
                (9 + u, 4),
            ]
        )
        poly(
            [
                (3, 17),
                (9 + u, 7),
                (13 + u, 6),
                (18 + u, 11),
                (20, 16 - u // 2),
                (17, 15),
                (14 + u, 12),
                (8 + u, 14),
            ],
            3,
            None,
        )
        poly([(6 + u, 13), (7 + u, 8), (15 + u, 8), (17 + u, 12), (14, 16), (9, 16)], 1)
        box((9 + u, 4, 14 + u, 10), 2, 1)
        box((10 + u, 4, 13 + u, 5), 3)
        box((10 + u, 7, 13 + u, 8), 1)
        box((9 + u, 10, 14 + u, 13), 3, 1)
        box((8, 15, 15, 19), 2, 1)
        box((10, 16, 13, 17), 3)
        box((9, 19, 14, 23), 1)
        for i in (4, 17):
            box(
                (
                    i,
                    18 - (u // 2 if i == 17 else 0),
                    i + 2,
                    19 - (u // 2 if i == 17 else 0),
                ),
                3,
            )
        p.line((11, 21, 12, 21), 3)
        add("BANKING" if bank else "HULL", boat)
    for j in range(6):
        im = Image.new("L", (8, 16))
        p = ImageDraw.Draw(im)
        h = [4, 6, 8, 12, 15, 16][j]
        p.line((3, 16 - h, 3, 15), 1)
        p.line((4, 16 - h, 4, 15), 3)
        p.polygon([(2, 16 - h), (7, 16 - h), (4, 18 - h), (2, 18 - h)], 2)
        if j >= 2:
            y = 16 - h
            p.polygon([(0, y), (7, y), (6, y + 4), (1, y + 4)], 2, 1)
            p.line((1, y + 1, 5, y + 1), 3)
            p.point((5, y + 2), 3)
            p.line((2, y + 4, 2, 13), 1)
            p.line((3, y + 4, 3, 13), 3)
        w = min(3, 1 + j // 2)
        p.rectangle((3 - w, 16 - h // 3, 4 + w, 15), 2, 1)
        p.line((3 - w, 14, 4 + w, 14), 3)
        p.point((3, 15), 2)
        add("FLAG" + str(j), im)
    for j in range(3):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.polygon([(3, j), (7 - j, 3), (4, 7 - j), (j, 4)], 2, 1)
        p.line((2, 3, 4, 1), 3)
        p.point((4, 3), 3)
        add("GOLD" + str(j), im)
    for j in range(4):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.polygon([(j, 7), (j + 1, 4), (7 - j, 2 + j // 2), (7, 7)], 2, 1)
        p.line((2 + j, 5, 6, 3 + j // 2), 3)
        add("ROCK" + str(j), im)
    for j in range(4):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        for k in range(3):
            x = (j + k * 2) % 4
            p.line((x, 7 - k * 2, x + 3, 3 - k), 2 + k % 2)
        p.point((7, j), 3)
        add("SPRAY" + str(j), im)
    for j in range(4):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.line((3 - j, 4, 4 + j, 4), 3)
        if j > 1:
            p.line((4, 5 - j, 4, 3 + j), 2)
        add("STAR" + str(j), im)
    return atlas, b"".join(frames)
