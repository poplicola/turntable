"""The fleet returns at sunset and at first light."""

import sys, random
from pathlib import Path
from PIL import Image, ImageDraw
import chart

DUSK = [
    "180f38 3b2465 723669 ffc878",
    "180f38 733268 eb6961 ffe7a1",
    "180f38 883756 f49450 fff1ab",
    "180f38 522751 ac4c4c ffb259",
    "100e31 25204b 923f5c ffd178",
    "100e31 282053 613064 ffab6c",
    "100e31 372050 b94f44 ffe9a0",
]
DAWN = [
    "111b48 244374 5f85bc ffe2ba",
    "111b48 59669d f39582 ffedc7",
    "111b48 9c6178 f6af7d fff3c5",
    "111b48 3b4e79 a7727c ffa877",
    "101838 25476e 7185a7 ffe5a9",
    "101838 234065 488cb0 ffb583",
    "101838 37385c ce5858 fff3d0",
]


def scene():
    im = Image.new("L", (160, 112), 1)
    attr = Image.new("L", (20, 14), 0)
    a = ImageDraw.Draw(attr)
    d = ImageDraw.Draw(im)
    for j, c in enumerate([0, 0, 0, 1, 1, 2, 2, 3, 4, 4, 5, 5, 5, 5]):
        a.line((0, j, 19, j), c)
    d.rectangle((0, 18, 159, 57), 2)
    d.ellipse((85, 26, 123, 64), 3)
    # Long high cloud shelves
    for x, y, w, c in [
        (6, 9, 37, 2),
        (50, 18, 30, 1),
        (134, 20, 32, 1),
        (0, 32, 21, 1),
        (70, 37, 18, 2),
        (99, 34, 46, 2),
        (108, 45, 39, 2),
        (75, 41, 23, 2),
    ]:
        d.polygon(
            [
                (x, y),
                (x + 5, y - 1),
                (x + w // 2, y - 1),
                (x + w * 2 // 3, y - 3),
                (x + w - 7, y - 3),
                (x + w - 4, y - 1),
                (x + w, y),
            ],
            c,
        )
    for x, y in [
        (9, 15),
        (79, 5),
        (125, 11),
        (140, 7),
        (96, 14),
        (58, 8),
        (71, 11),
        (116, 5),
        (102, 8),
        (152, 16),
        (47, 14),
    ]:
        d.point((x, y), 3)
    for x, y in [(89, 16), (150, 8), (21, 5)]:
        d.line((x - 1, y, x + 1, y), 3)
        d.line((x, y - 1, x, y + 1), 3)
    # Distant headlands, clear channel into the setting sun
    d.polygon(
        [
            (0, 46),
            (14, 40),
            (28, 45),
            (52, 36),
            (70, 49),
            (81, 43),
            (90, 53),
            (101, 56),
            (0, 57),
        ],
        1,
    )
    d.polygon(
        [(112, 56), (127, 47), (132, 50), (145, 38), (155, 44), (159, 41), (159, 58)], 1
    )
    d.polygon(
        [(0, 56), (24, 42), (36, 50), (54, 46), (69, 55), (82, 55), (87, 58), (0, 58)],
        0,
    )
    d.polygon([(124, 58), (138, 53), (143, 53), (154, 46), (159, 47), (159, 59)], 0)
    for x, y in [
        (49, 46),
        (57, 47),
        (62, 51),
        (50, 43),
        (138, 54),
        (145, 52),
        (148, 50),
        (151, 47),
        (157, 48),
    ]:
        d.polygon([(x - 2, y + 3), (x, y - 5), (x + 2, y + 3)], 0)
    for x, y in [(69, 25), (74, 22), (61, 28), (126, 27), (132, 24)]:
        d.line([(x - 2, y - 1), (x, y), (x + 2, y - 1)], 0)
    rng = random.Random(53)
    for j in range(57, 112):
        width = round(8 + (j - 57) * 0.39)
        for t in range(2):
            x = rng.randint(104 - width, 104 + width)
            if j % 4:
                d.line((x - 5, j, x + rng.randrange(1, 7), j), 3 if j % 5 else 2)
        if j % 3:
            x = rng.randrange(0, 159)
            d.line((x, j, x + rng.randrange(2, 14), j), 2)
    d.line((78, 59, 126, 59), 3)
    # Cliff
    d.polygon(
        [
            (0, 65),
            (9, 61),
            (20, 58),
            (46, 60),
            (50, 65),
            (57, 68),
            (61, 76),
            (68, 78),
            (71, 85),
            (0, 84),
        ],
        0,
    )
    for x, y in [(49, 66), (56, 70), (61, 79), (39, 65), (29, 64)]:
        d.polygon([(x, y), (x + 3, y + 1), (x + 4, y + 7)], 1)
    d.line((0, 85, 75, 85), 2)
    d.line((48, 87, 64, 87), 2)
    # Lighthouse, lantern, rail, roof and lead windows
    a.rectangle((3, 2, 5, 7), 6)
    d.polygon([(25, 63), (29, 29), (40, 29), (44, 63)], 3, 0)
    d.polygon([(25, 63), (29, 29), (33, 29), (31, 63)], 1)
    for y in (33, 48):
        r = (y - 29) // 6
        d.polygon([(29 - r, y), (40 + r, y), (41 + r, y + 6), (28 - r, y + 6)], 2)
        d.line((29 - r, y, 28 - r, y + 6), 0)
    d.rectangle((33, 56, 37, 63), 0)
    d.rectangle((35, 57, 36, 60), 2)
    for y in (40, 52):
        d.rectangle((36, y, 37, y + 3), 0)
    d.rectangle((25, 27, 44, 30), 0)
    d.line((25, 28, 44, 28), 2)
    d.line((34, 10, 34, 19), 0)
    d.polygon([(35, 10), (44, 12), (35, 13)], 2)
    d.polygon([(26, 19), (34, 13), (43, 19)], 0)
    d.line((34, 15, 40, 18), 2)
    d.rectangle((28, 19, 41, 26), 3, 0)
    for x in (31, 38):
        d.line((x, 19, x, 26), 1)
    d.line((25, 24, 44, 24), 0)
    for x in range(25, 45, 3):
        d.line((x, 24, x, 27), 0)
    d.polygon([(41, 20), (76, 16), (69, 21), (41, 23)], 3)
    d.rectangle((7, 55, 24, 64), 1, 0)
    d.polygon([(4, 55), (13, 49), (24, 50), (28, 55)], 0)
    for x in (10, 14, 20):
        d.rectangle((x, 57, x + 1, 60), 3)
    # Foreground twin headlands
    for x, side, y in [(0, 1, 91), (159, -1, 95)]:
        d.polygon(
            [
                (x, y - 6),
                (x + side * 6, y - 10),
                (x + side * 12, y - 3),
                (x + side * 24, y),
                (x + side * 30, y + 8),
                (x + side * 52, 111),
                (x, 111),
            ],
            0,
        )
        for a0, level, h in [(3, -7, 19), (10, -3, 13), (16, 0, 11), (23, 4, 8)]:
            v = x + a0 * side
            z = y + level
            for i in range(3):
                u = z - h + i * (h // 4)
                d.polygon(
                    [(v, u), (v - i - 2, u + h // 2 + 2), (v + i + 2, u + h // 2 + 2)],
                    0,
                )
    return im, attr


def generate():
    im, attrs = scene()
    header = ""
    for label, swatches in [("dusk", DUSK), ("dawn", DAWN)]:
        chart.SWATCH = swatches
        display, h = chart.encode(im, attrs)
        if label == "dusk":
            header = (
                h[: h.index("static const uint8_t mooring")]
                .replace("atlas_", "harbor_")
                .replace("chart.py", "finale.py")
            )
        else:
            header += h[
                h.index("static const palette") : h.index("static const uint8_t")
            ].replace("atlas_colors", "dawn_colors")
        if len(sys.argv) > 1:
            display.resize((640, 448), Image.Resampling.NEAREST).save(
                Path(sys.argv[1]) / (label + ".png")
            )
    Path("runtime/harbor.h").write_text(header)


if __name__ == "__main__":
    generate()
