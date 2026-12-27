"""Native 8 by 16 object shapes and the engraved chart under the view."""

import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .stone import hardware

PENS = """
000000 3f102d ffd24e fffff1
000000 370c2a b7264c ff8883
000000 160f30 387f91 e3faff
000000 152034 21c89c c2ffcf
000000 1c0e26 e17830 fff29e
000000 20162f 67ecdc ffffff
000000 0b0d27 85cbff ffffff
000000 47233c 8b3c4e ca784b
"""


def pack(canvas):
    a = np.asarray(canvas, dtype=np.uint8)
    rows, cols = a.shape
    tiles = a.reshape(rows // 8, 8, cols // 8, 8).transpose(0, 2, 1, 3)
    planes = np.stack((tiles & 1, tiles >> 1), axis=-2)
    return np.packbits(planes, axis=-1).tobytes()


def _moth(d, resting):
    d.polygon([(10, 6), (10, 3), (14, 7), (15, 11), (13, 10)], 1)
    d.line((11, 4, 14, 8), 3)
    if resting:
        d.polygon(
            [
                (15, 13),
                (8, 10),
                (7, 6),
                (3, 3),
                (5, 12),
                (10, 18),
                (8, 21),
                (9, 27),
                (14, 20),
            ],
            1,
        )
        d.polygon([(14, 13), (8, 11), (5, 7), (8, 15), (14, 17)], 3)
        d.polygon([(12, 17), (9, 21), (10, 24), (14, 18)], 2)
    else:
        d.polygon(
            [
                (15, 14),
                (11, 9),
                (1, 5),
                (0, 10),
                (3, 16),
                (6, 18),
                (4, 21),
                (6, 24),
                (8, 28),
                (11, 22),
                (15, 20),
            ],
            1,
        )
        d.polygon([(14, 15), (10, 10), (2, 7), (2, 11), (5, 16), (14, 17)], 2)
        d.polygon([(14, 15), (7, 11), (4, 10), (8, 15), (14, 16)], 3)
        d.polygon([(4, 8), (5, 11), (3, 10)], 3)
        d.polygon([(13, 18), (8, 18), (6, 21), (8, 25), (10, 21)], 2)
        d.ellipse((7, 19, 9, 21), 3)
        d.point((7, 26), 3)
    d.ellipse((13, 11, 18, 15), 1)
    d.line((15, 12, 15, 22), 1, width=3)
    d.line((15, 12, 15, 15), 3)
    d.point((14, 13), 2)
    d.line((15, 17, 15, 20), 2)


def _briar(d):
    # Thorns branch from the central knot. Pale edges face the lamp.
    d.polygon(
        [
            (15, 31),
            (9, 25),
            (7, 19),
            (3, 13),
            (4, 3),
            (6, 11),
            (10, 16),
            (9, 10),
            (13, 3),
            (12, 11),
            (15, 13),
        ],
        1,
    )
    d.polygon(
        [
            (15, 29),
            (11, 24),
            (8, 17),
            (4, 12),
            (5, 9),
            (7, 13),
            (11, 16),
            (10, 10),
            (12, 8),
            (12, 13),
            (15, 15),
        ],
        2,
    )
    d.polygon([(0, 13), (10, 20), (5, 20), (0, 24), (2, 19), (0, 17)], 2)
    d.polygon([(3, 31), (5, 26), (3, 21), (9, 24), (15, 25), (13, 31)], 1)
    d.line((2, 16, 7, 18), 3)
    d.line((4, 11, 10, 17), 3)
    d.line((5, 24, 10, 26, 12, 30), 2, width=2)
    d.polygon([(15, 12), (9, 17), (15, 23)], 1)
    d.polygon([(15, 14), (11, 17), (15, 20)], 3)
    d.line((15, 16, 15, 19), 1)


def _arch(d):
    d.polygon(
        [(0, 31), (1, 26), (3, 24), (3, 14), (1, 11), (5, 9), (15, 0), (16, 31)], 1
    )
    d.line((3, 12, 7, 7, 15, 2), 2, width=3)
    d.line((5, 12, 8, 8, 15, 3), 3, width=1)
    d.line((5, 13, 5, 26), 2, width=4)
    d.line((6, 13, 6, 25), 3)
    d.polygon([(2, 27), (4, 25), (7, 25), (9, 28), (9, 30), (2, 30)], 2)
    d.line((3, 28, 8, 28), 3)
    d.line((8, 24, 8, 12, 15, 6), 2)
    d.polygon([(15, 9), (10, 15), (10, 25), (15, 24)], 2)
    d.polygon([(15, 11), (12, 16), (15, 22)], 3)
    d.line((10, 27, 15, 27), 3)
    d.line((9, 30, 15, 30), 3)


def _lantern():
    canvas = Image.new("L", (24, 48))
    d = ImageDraw.Draw(canvas)
    d.ellipse((7, 2, 16, 12), outline=1, width=3)
    d.arc((8, 3, 15, 11), 200, 345, fill=3)
    d.line((15, 6, 15, 9), 2)
    d.polygon(
        [
            (1, 19),
            (4, 13),
            (7, 12),
            (10, 8),
            (13, 8),
            (16, 12),
            (20, 14),
            (23, 20),
            (20, 21),
            (18, 33),
            (21, 38),
            (16, 40),
            (14, 46),
            (9, 46),
            (7, 40),
            (2, 37),
            (5, 33),
            (3, 21),
        ],
        1,
    )
    d.polygon([(3, 18), (8, 13), (11, 10), (13, 10), (15, 13), (20, 18)], 2)
    d.line((5, 17, 10, 12), 3)
    d.line((3, 19, 20, 19), 2)
    d.line((5, 19, 13, 19), 3)
    d.polygon([(6, 21), (17, 21), (15, 32), (8, 32)], 2)
    d.polygon([(11, 20), (15, 26), (11, 33), (8, 27)], 3)
    d.line((5, 21, 7, 31), 3)
    d.line((18, 21, 16, 31), 2)
    d.line((8, 34, 16, 34), 2)
    d.line((5, 36, 18, 36), 2)
    d.line((6, 36, 10, 36), 3)
    d.polygon([(8, 38), (15, 38), (12, 44)], 2)
    d.line((10, 39, 12, 41), 3)
    d.point((14, 22), 3)
    return canvas


def sprites():
    raw = bytearray()

    def object_tiles(image):
        for y in range(0, image.height, 16):
            for x in range(0, image.width, 8):
                raw.extend(pack(image.crop((x, y, x + 8, y + 16))))

    for kind in range(4):
        # A mirror flag supplies the right wing or half arch for free.
        original = Image.new("L", (32, 32))
        d = ImageDraw.Draw(original)
        if kind < 2:
            _moth(d, kind == 1)
        elif kind == 2:
            _briar(d)
        else:
            _arch(d)
        original.paste(
            original.crop((0, 0, 16, 32)).transpose(Image.Transpose.FLIP_LEFT_RIGHT),
            (16, 0),
        )
        for size in (8, 16, 24, 32):
            image = Image.new("L", (8 if size < 24 else 16, 16 if size < 24 else 32))
            # Rebuild a one-pixel keyline *after* resampling. Otherwise a
            # folded wing can lose its dark border against moonlit windows.
            pixels = np.asarray(
                original.resize((size, size), Image.Resampling.NEAREST)
            ).copy()
            if kind < 2:
                mask = np.pad(pixels != 0, 1)
                edge = (
                    mask[1:-1, 2:] | mask[1:-1, :-2] | mask[2:, 1:-1] | mask[:-2, 1:-1]
                )
                pixels[(pixels == 0) & edge] = 1
            image.paste(Image.fromarray(pixels), (0, (image.height - size) // 2))
            object_tiles(image)
    object_tiles(_lantern())  # 80
    for shape in (
        (".1.", ".3.", ".2."),  # 98
        (
            "...1...",
            "..131..",
            "..131..",
            ".13331.",
            ".13231.",
            "131.131",
            "11...11",
        ),  # 100
        (
            "11.....",
            "1311...",
            "132311.",
            "1323331",
            "132311.",
            "1311...",
            "11.....",
        ),  # 102
        (
            "1111111",
            ".133321",
            ".123331",
            "..12331",
            "...1231",
            "..1..11",
            "......1",
        ),  # 104
        ("1...1", "32323", ".232.", ".3.3."),  # 106
        (".1.1.", "23232", ".222.", "21.12"),  # 108
        ("..3..", ".323.", "3...3", "3.2.3", "33233"),  # 110
        (
            "...2...",
            "...3...",
            "..232..",
            "2333332",
            "..232..",
            "...3...",
            "...2...",
        ),  # 112
        ("..2..", ".232.", "23332", ".232.", "..2.."),  # 114
        (".3.", "333", ".3."),  # 116
        ("3",),  # 118
    ):
        image = Image.new("L", (8, 16))
        for y, line in enumerate(shape):
            for x, c in enumerate(line):
                if c != ".":
                    image.putpixel(
                        (x + (8 - len(line)) // 2, y + (16 - len(shape)) // 2), int(c)
                    )
        object_tiles(image)
    # Mirror a 24x16 half-glow vertically. The final pair holds the
    # left half of a smaller glow for moths at the end of a long hall.
    for width in (24, 8):
        halo = Image.new("L", (width, 16))
        for i in range(width):
            for j in range(16):
                x = (i - 11.5) / 12 if width == 24 else (i - 7.5) / 8
                y = (j - 15.5) / 11.6 if width == 24 else (j - 7.5) / 8
                # Let the silhouette of the wings carry the light.
                # Leave negative space above the antennae and below the tail.
                edge = abs(x) - 0.48
                r = (edge**2 + (y + 0.42 * abs(x))**2)**0.5
                tone = 3 if r < 0.22 else 2 if r < 0.44 else 1 if r < 0.58 else 0
                if (i + j) % 2:
                    tone = max(0, tone - 1)
                halo.putpixel((i, j), tone)
        object_tiles(halo)
    if len(raw) != 128 * 16:
        raise ValueError("Mothlight sprite allocation changed")
    palette = np.array([list(bytes.fromhex(s)) for s in PENS.split()])
    return bytes(raw), hardware(palette)


def chart(maze):
    """96 × 8-by-8 words of type, ornaments and the drawn floor plan."""
    tiles = [bytes(16)] * 128
    glyphs = (Path(__file__).resolve().parents[1] / "runtime/glyphs.h").read_text()
    for i, row in enumerate(re.findall(r"\{([0-9,]+)\}", glyphs)):
        glyph = np.zeros((8, 8), dtype=np.uint8)
        for y, bits in enumerate(row.split(",")):
            for j in range(5):
                if int(bits) & (16 >> j):
                    glyph[y, 1 + j] = 3
        tiles[i] = pack(glyph)
    for i, rows in enumerate(
        (
            (1, 1, 2, 4, 8, 16, 16),
            (0, 0, 4, 0, 0, 4, 0),
            (4, 4, 4, 4, 4, 0, 4),
            (14, 17, 1, 2, 4, 0, 4),
            (0, 4, 14, 31, 14, 4, 0),
            (4, 14, 21, 4, 4, 4, 0),
            (4, 4, 4, 21, 14, 4, 0),
            (0, 4, 8, 31, 8, 4, 0),
            (0, 4, 2, 31, 2, 4, 0),
            (0, 0, 0, 31, 0, 0, 0),
            (0, 0, 0, 0, 0, 4, 0),
        ),
        37,
    ):
        glyph = np.zeros((8, 8), dtype=np.uint8)
        for y, bits in enumerate(rows):
            for j in range(5):
                if bits & (16 >> j):
                    glyph[y, 1 + j] = 3
        tiles[i] = pack(glyph)
    # A separate brass shoe picks out the action counter.
    shoe = np.zeros((8, 8), dtype=np.uint8)
    shoe[1:6, 2:5] = 2
    shoe[4:7, 2:7] = 2
    shoe[1, 1:6] = shoe[6, 1:7] = 3
    tiles[48] = pack(shoe)
    map_image = Image.new("L", (48, 48))
    d = ImageDraw.Draw(map_image)
    d.rounded_rectangle((0, 0, 47, 47), radius=7, outline=2)
    d.rounded_rectangle((2, 2, 45, 45), radius=5, outline=1)
    for x, y in ((3, 3), (3, 44), (44, 3), (44, 44)):
        d.line((x - 1, y, x + 1, y), 2)
        d.line((x, y - 1, x, y + 1), 3)
    for x, y in maze.cells:
        d.rectangle((1 + 5 * x, 1 + 5 * y, 5 + 5 * x, 5 + 5 * y), 1)
    for x, y in maze.cells:
        d.point((3 + 5 * x, 3 + 5 * y), 0)
    raw = pack(map_image)
    for i in range(36):
        tiles[64 + i] = raw[16 * i : 16 * i + 16]
    trim = Image.new("L", (112, 8))
    d = ImageDraw.Draw(trim)
    d.line((3, 3, 108, 3), 1)
    d.line((8, 4, 103, 4), 2)
    for x, r in ((5, 1), (12, 2), (49, 1), (55, 3), (61, 1), (98, 2), (105, 1)):
        d.polygon([(x - r, 4), (x, 4 - r), (x + r, 4), (x, 4 + r)], 3 if r != 2 else 2)
    raw = pack(trim)
    for i in range(14):
        tiles[100 + i] = raw[i * 16 : i * 16 + 16]
    return b"".join(tiles)
