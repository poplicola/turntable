"""Wakebreak object sheets. Indexed sprites use only three visible inks."""

from PIL import Image, ImageDraw
from .scenery import tiles

PENS = [
    ["000000", "0f1731", "f64032", "ffdc65"],
    ["000000", "0a1735", "2fb769", "ffee6f"],
    ["000000", "111731", "ff3644", "ffffef"],
    ["000000", "111731", "ffc733", "fffce0"],
    ["000000", "1373aa", "60d9dc", "fffcea"],
    ["000000", "15122c", "ed7829", "ffea72"],
    ["000000", "0f102e", "f04f53", "ffcc78"],
    ["000000", "101630", "3686b7", "effff3"],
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
        if not bank:
            straight = boat.copy()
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
    for i, pixels in enumerate(
        (
            (
                "..11....",
                ".1331...",
                ".12231..",
                "..12231.",
                "..12231.",
                ".12231..",
                ".1331...",
                "..11....",
            ),
            (
                ".....11.",
                "....1331",
                "...1331.",
                ".11331..",
                "13331...",
                ".131....",
                "..1.....",
                "........",
            ),
        )
    ):
        im = Image.new("L", (8, 8))
        for y, line in enumerate(pixels):
            for x, pixel in enumerate(line):
                im.putpixel((x, y), int(pixel.replace(".", "0")))
        add("CHECK" if i else "ARROW", im)
    for j in range(4):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.polygon([(1, 7), (3, 1), (7, 0), (4, 6)], 2)
        p.line((2, 6 - j, 4, 2 - j // 2), 3)
        p.point((1 + j, 2), 3)
        p.point((6, 7 - j), 2)
        add("SPRAY" + str(j), im)
    for j in range(4):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.polygon([(0, 7), (0, 3), (5, 0), (7, 0), (6, 4), (2, 7)], 2)
        p.line((1, 4, 5, 1), 3, 2)
        p.line((2, 7 - j, 6, 4 - j), 3)
        p.point((j % 3, 1), 2)
        p.point((5 + j // 2, 6), 2)
        add("TURBO" + str(j), im)
    for j in range(2):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.polygon([(0, 0), (7, 0), (5, 7), (4, 5), (2, 7)], 2)
        p.line((1, 0, 2, 4 - j), 3, 2)
        p.line((5, 0, 4, 3 + j), 3)
        p.point((5, 7 - j), 3)
        add("JET" + str(j), im)
    for j in range(4):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.line((3 - j, 4, 4 + j, 4), 3)
        if j > 1:
            p.line((4, 5 - j, 4, 3 + j), 2)
        add("STAR" + str(j), im)
    # Scaled racing hulls keep traffic recognizable as it approaches.
    for size in (8, 12, 16):
        w, h = (8, 8) if size == 8 else (16, 16)
        im = Image.new("L", (w, h))
        hull = straight.resize((size, size), Image.Resampling.NEAREST)
        im.paste(hull, ((w-size)//2, h-size))
        add("RIVAL" + str(size), im)
    return atlas, b"".join(frames)


def shoreline():
    """One 16-tile page per course, projected in five sizes."""
    sheet = bytearray()
    for style in range(3):
        for w, h, height in (
            (8, 8, 5),
            (8, 8, 8),
            (8, 16, 12),
            (16, 16, 16),
            (16, 32, 32),
        ):
            im = Image.new("L", (w, h))
            p = ImageDraw.Draw(im)
            base = h - 1
            tip = h - height
            x = w // 2
            z = height // 4
            width = min(x - 1, 1 + height // 3)
            # Ground contact and trunk, always rooted on the bank.
            p.line((x - width // 2, base, x + width // 2, base), 1)
            p.line((x, base, x, tip + 1), 1, max(1, height // 7))
            if style == 0:
                if w == 16:
                    # Exposed edges catch the sunset, shadows face the shore.
                    p.polygon([(6, base), (7, tip + 5), (9, tip + 5), (11, base)], 1)
                    p.line((9, base - 2, 8, tip + 6), 2)
                    for y in range(tip + 9, base - 1, 4):
                        p.line((8, y, 9, y), 3)
                    for points in [
                        [(8, 5), (4, 4), (0, 6), (3, 2), (6, 2)],
                        [(8, 5), (4, 9), (3, 12), (2, 8), (4, 5)],
                        [(8, 5), (8, 0), (10, 0), (11, 1)],
                        [(8, 5), (11, 2), (14, 2), (15, 5), (12, 4)],
                        [(8, 5), (13, 5), (15, 10), (12, 8), (10, 9)],
                        [(8, 5), (11, 9), (10, 12), (9, 10)],
                    ]:
                        pts = [(u, v + tip) for u, v in points]
                        p.polygon(pts, 1)
                        p.line(pts[:3], 2)
                        p.point(pts[1], 3)
                    p.line((6, tip + 6, 9, tip + 6), 3)
                else:
                    p.line((x, base - 1, x, tip + 3), 2)
                    p.line(
                        [(0, tip + 3), (2, tip + 1), (6, tip + 1), (7, tip + 3)], 2, 2
                    )
                    p.line([(1, tip + 5), (3, tip + 2), (5, tip + 2), (6, tip + 5)], 1)
                    p.point((3, tip + 1), 3)
            elif style == 1:
                # Snow crests alternate with blue shadows.
                for i in range(3):
                    y = tip + i * max(1, height // 5)
                    r = max(1, width * (i + 2) // 4)
                    end = min(base - 1, y + height // 3 + 1)
                    p.polygon([(x - r, end), (x, y), (x + r, end)], 2, 1)
                    p.line(
                        [(x - r + 1, end - 2), (x, y), (x + max(1, r // 2), y + 2)], 3
                    )
                    if r > 4:
                        p.line(
                            [(x - r + 2, end - 2), (x - 1, y + 2), (x + 1, y + 3)], 3
                        )
                        p.line((x + 1, y + 5, x + 3, end - 1), 1)
            else:
                # Lanterns hung on the shrine approach.
                upper = tip + z
                lower = tip + 3 * z
                p.rectangle((x - width + 1, upper, x + width - 1, lower), 2, 1)
                p.line((x, upper, x, lower), 3, 1 + z // 2)
                p.polygon([(x - width, upper), (x, tip), (x + width, upper)], 1)
                p.line((x - width, upper, x + width, upper), 3)
                p.line((x - width, lower, x + width, lower), 1)
                if w == 16:
                    p.line((x - width + 2, upper + 1, x - width + 2, lower - 1), 1)
                    p.line((x + width - 2, upper + 1, x + width - 2, lower - 1), 1)
                    p.line((x - width + 2, lower + 1, x + width - 2, lower + 1), 2)
                    p.line((x - width // 2, base - 1, x + width // 2, base - 1), 2)
                    p.line((x - 3, tip + 1, x + 3, tip + 1), 2)
                    p.line((x, tip, x, tip + 1), 3)
            # Widen the contact shadow as the post comes into view.
            if w == 16:
                p.line((0, base, w - 3, base), 1)
                p.line((3, base - 1, x, base - 1), 1)
                p.point((x + 1, base - 1), 2)
            for y in range(0, h, 8):
                for u in range(0, w, 8):
                    sheet += tiles(im.crop((u, y, u + 8, y + 8)))
    assert len(sheet) == 3 * 256
    return sheet


def meter():
    data = bytearray()
    for level in range(5):
        im = Image.new("L", (8, 8))
        p = ImageDraw.Draw(im)
        p.rectangle((0, 1, 6, 5), 1)
        if level:
            p.rectangle((0, 1, level * 2 - 2, 5), 2)
            p.line((0, 1, level * 2 - 2, 1), 3)
        data += tiles(im)
    return data
