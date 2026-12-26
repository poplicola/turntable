"""Original atlas, ship, and pennants for the campaign menu.
Run this when changing the art, before linking the cartridge runtime."""

from PIL import Image, ImageDraw
from pathlib import Path
import math, re

CENTERS = ((23, 74), (54, 37), (81, 76), (111, 37), (137, 74))
SWATCH = [
    "101830 185078 3088a8 88d8d8",
    "101830 185078 78c860 f8d880",
    "101830 185078 48c898 f8f0a8",
    "101830 185078 6898e8 e8f8ff",
    "101830 185078 8870b8 ffd870",
    "101830 185078 e85838 ffe068",
    "101830 185078 d09048 fff0b0",
]
DARK, WATER, FILL, LIT = 0, 1, 2, 3

PORTS = {
    1: ((80, 56),),
    2: ((38, 73), (121, 40)),
    3: ((26, 75), (79, 37), (132, 74)),
    4: ((22, 74), (60, 37), (99, 75), (137, 37)),
    5: CENTERS,
}
ICONS = ("aerie", "garden", "glacier", "tempest", "caldera")


def chart(centers=CENTERS, icons=range(5)):
    im = Image.new("L", (160, 112), 1)
    pen = ImageDraw.Draw(im)
    attrs = Image.new("L", (20, 14), 0)
    pal = ImageDraw.Draw(attrs)
    # A few repeating motifs reserve the tile budget for the five reliefs.
    for z in range(1, 13):
        for x in range(1, 19):
            ix = x * 8
            iz = z * 8
            n = (x * x + z * 3 + x * z) % 9
            if n < 4:
                pen.line((ix + 2, iz + 4, ix + 5, iz + 4), 2)
                if n == 1:
                    pen.line((ix + 4, iz + 6, ix + 6, iz + 6), 2)
            if n == 6:
                pen.line((ix + 2, iz + 2, ix + 3, iz + 2), 0)
    for j in range(len(centers) - 1):
        x1, y1 = centers[j]
        x2, y2 = centers[j + 1]
        for k in range(1, 14):
            f = k / 14
            u = round(
                x1 + (x2 - x1) * f + (-1 if j % 2 else 1) * math.sin(f * math.pi) * 7
            )
            v = round(y1 + (y2 - y1) * f + 3)
            pen.rectangle((u, v, u + 1, v + 1), 3)
    for i, (x, y) in zip(icons, centers, strict=True):
        l = (x - 17) // 8
        r = (x + 17) // 8
        t = (y - 22) // 8
        d = (y + 12) // 8
        pal.rectangle((l, t, r, d), i + 1)

        def poly(points, fill, edge=0):
            pen.polygon([(x + a, y + b) for a, b in points], fill, edge)

        def line(a, b, c, d, k):
            pen.line((x + a, y + b, x + c, y + d), k)

        def box(a, b, c, d, k, o=None):
            pen.rectangle((x + a, y + b, x + c, y + d), k, o)

        def dot(a, b, k):
            pen.point((x + a, y + b), k)

        def hill(a, b, h):
            poly([(a - 7, b), (a, b - h), (a + 8, b)], 1)
            poly([(a - 6, b - 1), (a, b - h + 1), (a - 1, b - 1)], 2, None)
            poly(
                [
                    (a - 3, b - h + 6),
                    (a, b - h + 1),
                    (a + 3, b - h + 6),
                    (a, b - h + 4),
                ],
                3,
                None,
            )
            line(a + 1, b - h + 6, a + 4, b - 2, 0)

        def tree(a, b):
            line(a, b - 4, a, b, 0)
            poly([(a - 2, b - 2), (a, b - 7), (a + 2, b - 2)], 2)
            dot(a, b - 5, 3)

        pts = [
            (-16, 4),
            (-13, 1),
            (-13, -2),
            (-6, -5),
            (4, -5),
            (7, -2),
            (13, -2),
            (15, 2),
            (13, 4),
            (16, 5),
            (12, 7),
            (4, 7),
            (0, 10),
            (-9, 9),
            (-9, 7),
            (-14, 7),
        ]
        poly([(a, b + 2) for a, b in pts], 1)
        poly(pts, 3)
        poly([(int(a * 0.9), int(b * 0.85) - 1) for a, b in pts], 2, 2)
        line(-16, 10, -12, 10, 2)
        line(7, 10, 13, 10, 2)
        if i == 0:
            tree(-9, 3)
            tree(9, 4)
            box(-4, -9, 4, 2, 3, 0)
            box(-1, -2, 1, 2, 0)
            box(-5, -12, 5, -8, 0)
            box(-4, -11, 4, -10, 3)
            line(0, -11, 0, -10, 0)
            poly([(-6, -12), (0, -17), (6, -12)], 2)
            line(0, -17, 0, -21, 0)
            line(1, -21, 5, -21, 3)
            line(1, -20, 3, -20, 3)
            line(-2, -6, -2, -5, 0)
            line(2, -6, 2, -5, 0)
            line(0, 3, 4, 6, 3)
        if i == 1:
            tree(-10, 2)
            tree(11, 0)
            for x0, h in [(-6, 10), (0, 14), (6, 10)]:
                box(x0 - 2, -h, x0 + 2, 3, 3, 0)
                line(x0, -h + 1, x0, 2, 2)
                line(x0 - 3, -h, x0 + 3, -h, 0)
            box(-8, -8, 8, -5, 3, 0)
            line(-6, -6, 7, -6, 2)
            poly([(-3, -14), (0, -19), (4, -14)], 2)
            line(-1, 1, -1, 5, 1)
            line(1, 1, 1, 5, 1)
        if i == 2:
            hill(6, 2, 14)
            hill(-3, 3, 21)
            hill(5, 6, 12)
            tree(-11, 4)
        if i == 3:
            box(-5, -10, 5, 3, 0)
            box(-4, -8, 4, -6, 3)
            line(0, -8, 0, -6, 0)
            box(-3, -4, 3, 1, 2)
            line(0, -3, 0, 1, 0)
            poly(
                [
                    (-13, -11),
                    (-10, -15),
                    (-4, -15),
                    (-1, -19),
                    (7, -18),
                    (9, -15),
                    (12, -15),
                    (14, -11),
                ],
                2,
            )
            for n in (-9, 9):
                line(n, -10, n - 2, -6, 3)
                line(n - 2, -6, n + 1, -6, 3)
                line(n + 1, -6, n - 2, -1, 3)
        if i == 4:
            poly([(-12, 4), (-5, -10), (5, -10), (13, 4)], 0)
            for k in (-4, 0, 4):
                line(k, -8, k * 2, 2, 2)
            box(-5, -11, 5, -9, 3, 0)
            line(-3, -7, -1, -4, 3)
            line(-1, -4, -4, 2, 3)
            pen.ellipse((x - 6, y - 22, x + 6, y - 10), 3, 0)
            pen.ellipse((x - 4, y - 20, x + 4, y - 12), 0)
    # Compass rose and gold corner lines.
    pal.rectangle((0, 0, 3, 4), 6)
    x, y = 15, 20
    pen.ellipse((x - 8, y - 8, x + 8, y + 8), 1, 0)
    for dx, dy in ((0, -1), (-1, 0), (0, 1), (1, 0)):
        pen.polygon([(x + dx * 11, y + dy * 11), (x + dy * 2, y - dx * 2), (x, y)], 3)
        pen.polygon([(x + dx * 11, y + dy * 11), (x - dy * 2, y + dx * 2), (x, y)], 2)
    pen.rectangle((14, 19, 16, 21), 0)
    pen.point((15, 20), 3)
    for i in (0, 13):
        pal.line((0, i, 19, i), 6)
    pen.rectangle((0, 0, 159, 111), outline=0, width=2)
    for y in (3, 108):
        pen.line((4, y, 155, y), 2)
        for x in range(6, 155, 8):
            pen.point((x, y), 3)
    for i in (0, 1):
        for j in (0, 1):
            x = 4 + 151 * i
            y = 4 + 103 * j
            pen.line((x, y, x, y + (-9 if j else 9)), 3)
            pen.line((x, y, x + (-9 if i else 9), y), 3)
    return im, attrs


def pattern(im):
    buf = bytearray()
    for y in range(im.height):
        for b in [0, 1]:
            buf.append(
                sum(((im.getpixel((x, y)) >> b) & 1) << (7 - x) for x in range(8))
            )
    return bytes(buf)


def nums(data):
    return ",\n".join(
        ",".join(str(v) for v in data[i : i + 24]) for i in range(0, len(data), 24)
    )


def colors():
    return [[tuple(bytes.fromhex(s)) for s in p.split()] for p in SWATCH]


def compress(im):
    import numpy as np

    # Match pattern()'s scanline order, with the low bitplane first.
    pixels = np.asarray(im.crop((0, 0, 160, 112)), np.uint8)
    cells = pixels.reshape(14, 8, 20, 8).transpose(0, 2, 1, 3)
    planes = np.packbits(np.stack((cells & 1, cells & 2), axis=3), axis=4)
    tiles = {}
    ids = []
    for data in planes.reshape(-1, 16).view("V16").ravel().tolist():
        ids.append(128 ^ tiles.setdefault(data, len(tiles)))
    if len(tiles) > 240:
        raise ValueError("Chart exceeds the background tile budget")
    return b"".join(tiles), bytes(ids)


def adapt(rom, bank, scenes):
    # Fit shorter voyages into the same runtime, including moving the ship's anchors.#
    if len(scenes) == 5 and tuple(scenes) == ICONS:
        return
    centers = PORTS[len(scenes)]
    icons = [
        ICONS.index(scene) if scene in ICONS else i for i, scene in enumerate(scenes)
    ]
    im, attr = chart(centers, icons)
    tiles, ids = compress(im)
    header = (Path(__file__).parent / "runtime" / "atlas.h").read_text()
    replacement = dict(
        atlas_tiles=tiles,
        atlas_ids=ids,
        atlas_attrs=attr.tobytes(),
        mooring=bytes(v for xy in centers for v in xy),
    )
    start = 250 * bank
    data = rom[start : start + bank]
    for key, raw in re.findall(r"uint8_t (\w+)\[\]=\{([^}]*)", header):
        if key not in replacement:
            continue
        original = bytes(map(int, raw.split(",")))
        new = replacement.pop(key)
        if data.count(original) != 1:
            raise ValueError(f"Atlas record {key} is missing or ambiguous")
        if len(new) > len(original):
            raise ValueError(
                f"{key} exceeds the linked atlas space. Use the default island order."
            )
        pos = start + data.index(original)
        rom[pos : pos + len(original)] = new.ljust(len(original), b"\0")
    if replacement:
        raise ValueError("Relink the atlas with the supplied artwork")


def encode(im, attrs):
    tiles, ids = compress(im)
    display = Image.new("RGB", im.size)
    palette = colors()
    for j in range(14):
        for i in range(20):
            tile = im.crop((i * 8, j * 8, i * 8 + 8, j * 8 + 8))
            for v in range(8):
                for u in range(8):
                    display.putpixel(
                        (i * 8 + u, j * 8 + v),
                        palette[attrs.getpixel((i, j))][tile.getpixel((u, v))],
                    )
    print(len(tiles) // 16, "chart tiles")
    header = "/* Generated with chart.py. */\n"
    bgr = [
        (a >> 3) | ((b >> 3) << 5) | ((c >> 3) << 10)
        for row in palette
        for a, b, c in row
    ]
    header += "static const palette_color_t atlas_colors[]={" + nums(bgr) + "};\n"
    for name, data in [
        ("atlas_tiles", tiles),
        ("atlas_ids", ids),
        ("atlas_attrs", attrs.tobytes()),
        ("mooring", [v for p in CENTERS for v in p]),
    ]:
        header += "static const uint8_t " + name + "[]={\n" + nums(data) + "};\n"
    return display, header


if __name__ == "__main__":
    import sys

    display, h = encode(*chart())
    display.resize((640, 448), Image.Resampling.NEAREST).save(sys.argv[1])
    Path("runtime/atlas.h").write_text(h)


def obj_data():
    objects = [
        """
........x.......
........xx......
.......oxx......
......o+ox......
.....o++oxx.....
....o+++ox+x....
...o++++ox++x...
..o+++++ox+++x..
.o++++++ox++++x.
..oooooooxooo...
........o.......
oooooooooooooooo
.oxxxxxxxxxxxxo.
..oo++++++++oo..
....oooooooo....
................""",
        """
.oooooo.
oxxxxxxo
oxxxxxxo
oxxxoooo
oxxo....
oo......
oo......
oo......
oo......
oo......""",
        """
...oo...
...oo...
..oxxo..
.ooxxoo.
oxx++xxo
.oxxxxo.
.oxxxxo.
oxxooxxo
.oo..oo.""",
        """
..oooo..
.oxxxxo.
.oxxxxo.
.ox++xo.
.ox++xo.
.ox++xo.
o++++++o
.oxxxxo.
..oxxo..
...oo...""",
    ]
    buf = bytearray()
    for entry in objects:
        rows = entry.strip().splitlines()
        im = Image.new("L", (len(rows[0]), 16))
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                im.putpixel((x, y), ".o+x".index(c))
        for x in range(0, im.width, 8):
            buf.extend(pattern(im.crop((x, 0, x + 8, 16))))
    return "static const uint8_t voyage_sprites[]={\n" + nums(buf) + "};\n"


if __name__ == "__main__":
    with Path("runtime/atlas.h").open("a") as f:
        f.write(obj_data())
