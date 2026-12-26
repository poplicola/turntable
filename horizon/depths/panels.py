"""Build the title over the actual first pose, and the skyline beyond the arch."""

import random
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from .lens import quantize


def _star(d, x, y, r, color):
    d.line((x - r, y, x + r, y), color)
    d.line((x, y - r, x, y + r), color)
    if r > 2:
        d.rectangle((x - 1, y - 1, x + 1, y + 1), color)


def plaque(name):
    image = Image.new("L", (160, 32), 255)
    d = ImageDraw.Draw(image)
    alphabet = (Path(__file__).resolve().parents[1] / "runtime/glyphs.h").read_text()
    table = dict(
        zip(
            " ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890",
            re.findall(r"\{([0-9,]+)\}", alphabet),
            strict=True,
        )
    )
    width = len(name) * 12 - 2
    l, r = (160 - width) // 2 - 4, (160 + width) // 2 + 3
    d.polygon([(l - 4, 14), (l, 5), (r, 5), (r + 4, 14), (r, 26), (l, 26)], 0)
    for y in (4, 26):
        d.line((l + 6, y, r - 6, y), 18)
        d.line((l + 11, y, r - 11, y), 19)
        d.line((70, y, 89, y), 22)
        for x in (l + 5, r - 5, 74, 85):
            _star(d, x, y, 1, 23)
        d.polygon([(76, y), (80, y - 3), (83, y), (80, y + 3)], 0)
        d.polygon([(78, y), (80, y - 2), (81, y), (80, y + 2)], 23)
    for x in (l - 4, r + 4):
        d.polygon([(x - 4, 15), (x, 8), (x + 4, 15), (x, 22)], 0)
        d.polygon([(x - 3, 15), (x, 10), (x + 3, 15), (x, 20)], 22)
        _star(d, x, 15, 2, 23)
    for i, c in enumerate(name):
        x = (160 - width) // 2 + 12 * i
        for j, row in enumerate(table[c].split(",")):
            y = 9 + j * 2
            for bit in range(5):
                if int(row) & (16 >> bit):
                    u = x + 2 * bit
                    d.rectangle((u, y, u + 1, y + 2), 17)
                    d.rectangle((u, y, u + 1, y + 1), 23 if j < 4 else 22)
                    if j in (0, 4):
                        d.point((u, y), 23)
    return np.asarray(image)


def title(frame, name):
    raw = np.frombuffer(frame, dtype=np.uint8)
    planes = np.unpackbits(raw[:1280]).reshape(80, 8, 2, 8)
    original = planes[:, :, 0] + (planes[:, :, 1] * 2) + 4 * raw[3840:3920, None, None]
    curtain = plaque(name)
    area = original.reshape(4, 20, 8, 8).transpose(0, 2, 1, 3).reshape(32, 160)
    shade = np.where(curtain == 255, area + 32 * 3, curtain + 32 * 6).astype(np.uint8)
    page = quantize(np.pad(shade, ((0, 64), (0, 0))))
    return page[:1280] + frame[1280:3840] + page[3840:3920] + frame[3920:]


def _tower(d, x, base, height, width, shade, rng):
    y = base - height
    w = width // 2
    d.rectangle((x - w, y, x + w, base), shade)
    d.polygon([(x - w - 1, y), (x, y - width - 1), (x + w + 1, y)], shade)
    d.line((x, y - width - 2, x, y - width - 5), shade)
    d.rectangle((x - w - 1, y + 1, x + w + 1, y + 3), shade)
    for j in range(y + 4, base - 1, 4):
        for u in range(x - w + 1, x + w, 3):
            if rng.randrange(5) < 2:
                d.line((u, j, u, j + 1), 22)


def outside(light):
    # The only camera not on the floor grid. The rescued moths fly out over
    # the river. The sky, the river reflection and all spires are tile art.
    rng = random.Random(light)
    image = Image.new("L", (160, 96))
    d = ImageDraw.Draw(image)
    sunset = light == "dawn"
    track = [1, 2, 3, 6, 25, 26, 27, 22] if sunset else [1, 2, 2, 3, 6, 25, 26, 27]
    for j, t in enumerate(track):
        d.rectangle((0, j * 8, 159, j * 8 + 7), t)
        if j:
            for x in range(0, 160, 2):
                d.point((x, j * 8), track[j - 1])
                if x % 4 == 0:
                    d.point((x + 1, j * 8 - 1), t)
    for i in range(52):
        x, y = rng.randrange(160), rng.randrange(34)
        _star(d, x, y, 1 if not i % 11 else 0, 7 if i % 3 else 23)
    sun = 102 if sunset else 95
    d.ellipse((sun - 16, 23, sun + 16, 55), 22 if sunset else 26)
    d.ellipse((sun - 12, 27, sun + 12, 51), 23)
    if not sunset:
        d.ellipse((sun - 8, 24, sun + 14, 45), 26)
    for _ in range(13):
        y = rng.choice((25, 34, 40, 45, 48))
        x = rng.randrange(-16, 155)
        w = rng.randrange(7, 25)
        d.line((x, y, x + w, y), 27)
        d.line((x + 6, y - 1, x + w - 4, y - 1), 26)
    hills = [(0, 64)]
    for i in range(-1, 165, 10):
        hills.append((i, 53 + rng.randrange(-7, 4)))
    d.polygon([*hills, (160, 64)], 6)
    for x in range(0, 160, 5):
        d.rectangle((x, 57 - rng.randrange(8), x + 5, 64), 3)
    for x in (18, 43, 57, 130, 139):
        _tower(d, x, 64, rng.randrange(8, 19), 5, 3, rng)
    d.rectangle((0, 63, 159, 95), 9)
    for y in range(63, 96):
        radius = (y - 63) // 3
        x = sun + (y - 63) // 8 + rng.randrange(-4, 4)
        d.line((x - radius, y, x + radius, y), 22 if y % 3 else 27)
        if y % 3 == 0:
            d.line((x - radius // 2 - 1, y, x + radius // 2 + 1, y), 23)
        for i in range(3):
            u = rng.randrange(160)
            d.line((u, y, u + rng.randrange(3, 22), y), 10 if i % 2 else 13)
    for x in (28, 50, 64, 129, 149):
        _tower(d, x, 67, rng.randrange(10, 23), rng.choice((5, 7)), 1, rng)
    _tower(d, 40, 69, 29, 11, 1, rng)
    d.line((40, 23, 46, 25, 40, 27), 22)
    # A viaduct descends into the far bank.
    d.line((5, 60, 83, 62), 0, width=3)
    for x in range(9, 86, 9):
        d.polygon([(x - 4, 61), (x + 4, 61), (x + 1, 65), (x + 1, 69), (x - 1, 69), (x - 1, 65)], 0)
    # Foliage and the dark rim of the arch.
    d.polygon([(0, 0), (56, 0), (35, 6), (20, 15), (11, 33), (8, 67), (0, 73)], 0)
    d.polygon([(160, 0), (110, 0), (136, 10), (149, 23), (156, 46), (155, 63), (160, 76)], 0)
    d.polygon(
        [
            (0, 62),
            (26, 67),
            (51, 71),
            (78, 85),
            (106, 91),
            (135, 86),
            (160, 64),
            (160, 96),
            (0, 96),
        ],
        0,
    )
    for i in range(80):
        x = rng.choice((rng.randrange(71), rng.randrange(124, 160)))
        y = rng.randrange(67, 96)
        if x < 80:
            y += x // 5
        else:
            y += (160 - x) // 5
        height = rng.randrange(3, 15)
        tone = rng.choice((1, 1, 9, 10))
        d.line((x, y, x - rng.randrange(-3, 4), y - height), tone)
        if not i % 4:
            d.point((x, y - height - 1), 22)
    for i in range(28):
        x = rng.choice((rng.randrange(31), rng.randrange(140, 160)))
        y = rng.randrange(3, 19)
        d.line((x, 0, x, y), 1)
        for j in range(1, y, 3):
            d.line((x, j, x + (-2 if j % 2 else 2), j + 1), 9)
    return quantize(np.asarray(image) + 32 * 6) + bytes(16)
