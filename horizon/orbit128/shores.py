"""Three depth strips for the four outer islands. The X periods divide
the full turn exactly, including the join between west and north."""

from functools import lru_cache
from math import sin, pi
import numpy as np
from PIL import Image, ImageDraw
from .render import (
    _DEEP as D,
    _INK as I,
    _LIGHT as L,
    _WATER as W,
    _SURF as F,
    _ROCK as R,
    _PATH as P,
)


@lru_cache(4)
def layers(kind):
    sky = Image.new("L", (256, 76), D)
    horizon = Image.new("L", (128, 76), 255)
    shore = Image.new("L", (256, 76), 255)
    a, b, c = map(ImageDraw.Draw, [sky, horizon, shore])

    def disc(x, y, r, fill):
        a.ellipse((x - r, y - r, x + r, y + r), fill)

    def cloud(x, y, w, f):
        for i in range(w):
            depth = max(
                1,
                min(
                    i // 2 + 1,
                    (w - i) // 2 + 1,
                    3 + int(2 * sin(i * 0.57) + 2 * sin(i * 0.2)),
                ),
            )
            a.line((x + i, y - depth, x + i, y), f)
        a.line((x - 3, y + 2, x + w // 2, y + 2), f)

    def gleams():
        for i in range(44):
            x = (43 * i + 7) % 256
            y = (29 * i * i + 7 * i + 11) % 47
            a.point((x, y), F if i % 3 else L)
            if i % 12 == 1:
                a.line((x - 1, y, x + 1, y), L)
                a.line((x, y - 1, x, y + 1), L)

    def ridge(color, height, top, phase):
        for x in range(128):
            h = int(
                height
                * (
                    0.5
                    + 0.28 * sin((x * 3 + phase) * pi / 64)
                    + 0.18 * sin((x * 5 + phase) * pi / 64)
                )
            )
            b.line((x, top - h, x, 62), color)

    def crag(x, y, w, h, stone, face):
        b.polygon(
            [
                (x - w, y),
                (x - 2, y - h + 3),
                (x, y - h),
                (x + 4, y - h + 7),
                (x + w, y),
            ],
            stone,
        )
        b.polygon(
            [
                (x - w, y),
                (x, y - h),
                (x - 1, y - h + 6),
                (x + 1, y - h + 10),
                (x - 3, y - 7),
                (x - 4, y),
            ],
            face,
        )
        b.polygon(
            [
                (x - 6, y - h + 10),
                (x, y - h),
                (x + 5, y - h + 8),
                (x + 1, y - h + 6),
                (x - 1, y - h + 8),
                (x - 1, y - h + 6),
            ],
            L,
        )

    if kind == "garden":
        a.rectangle((0, 15, 255, 62), R)
        a.rectangle((0, 40, 255, 63), F)
        disc(117, 38, 9, L)
        for pos in [
            (20, 35, 25),
            (63, 26, 19),
            (129, 42, 36),
            (176, 29, 32),
            (215, 44, 20),
        ]:
            cloud(*pos, L)
        ridge(R, 16, 56, 12)
        ridge(D, 14, 62, 22)
        # A broken aqueduct silhouetted against the tidal lagoon.
        for start, count in [(14, 3), (98, 4), (195, 3)]:
            for j in range(count):
                x = start + j * 11
                c.rectangle((x, 45, x + 2, 62), I)
                c.rectangle((x, 45, x + 2, 47), P)
                if j:
                    c.rectangle((x - 9, 46, x, 48), I)
                    c.line((x - 9, 45, x, 45), L)
                    c.line((x - 9, 50, x - 7, 48), I, 2)
                    c.line((x - 2, 48, x, 50), I, 2)
            c.rectangle((start - 1, 42, start + 3, 44), D)
            c.rectangle((start, 39, start + 2, 43), I)
        for x in (54, 63, 158, 172):
            c.polygon([(x, 59), (x + 8, 59), (x + 6, 61), (x + 1, 61)], I)
            c.polygon([(x + 3, 52), (x + 3, 58), (x + 7, 58)], L)
    elif kind == "glacier":
        gleams()
        disc(119, 33, 10, L)
        disc(115, 29, 9, D)
        for x in range(256):
            y = int(21 + 5 * sin(x * pi / 32) + 7 * sin(x * pi / 64))
            a.line((x, y, x, y + 4 + x % 3), R)
            if x % 6 < 4:
                a.point((x, y + 6), F)
        ridge(R, 23, 58, 33)
        for x, h in [
            (11, 20),
            (24, 31),
            (42, 22),
            (66, 36),
            (87, 25),
            (101, 18),
            (118, 24),
        ]:
            crag(x, 62, 18, h, D, R)
        for x in range(0, 252, 6):
            h = 3 + (x * x // 4 + 3 * x) % 8
            c.polygon([(x - 3, 63), (x, 62 - h), (x + 3, 63)], I)
            c.line((x - 2, 63, x, 62 - h), D)
    elif kind == "tempest":
        a.rectangle((0, 0, 255, 45), I)
        for x in range(256):
            y = int(
                30 + 7 * sin(x * pi / 32) + 3 * sin(x * pi / 8) + 4 * sin(x * pi / 16)
            )
            a.line((x, y, x, 48), D)
            a.line((x, y, x, y + 1), R)
        for x, y in [(26, 32), (120, 29), (188, 35)]:
            a.line(
                [
                    (x, y),
                    (x - 6, y + 10),
                    (x, y + 9),
                    (x - 8, y + 20),
                    (x - 4, y + 19),
                    (x - 6, 57),
                ],
                L,
            )
        ridge(R, 15, 60, 2)
        ridge(I, 12, 63, 9)
        for x in [14, 54, 66, 147, 169, 221]:
            h = 32 if x % 3 else 42
            c.line((x, 62, x, h), I, 3)
            c.rectangle((x - 3, h - 2, x + 3, h + 4), I)
            c.rectangle((x - 2, h, x + 2, h + 2), P)
            c.line((x, h - 5, x, h - 2), I)
            c.line((x - 7, 62, x, 48), I)
            c.line((x + 7, 62, x, 48), I)
    else:
        a.rectangle((0, 0, 255, 22), I)
        a.rectangle((0, 32, 255, 62), R)
        a.rectangle((0, 46, 255, 62), P)
        disc(117, 38, 15, L)
        disc(117, 38, 12, I)
        for x in range(256):
            if x % 23 < 13:
                a.line((x, 53, x, 54), R)
        ridge(R, 18, 60, 5)
        for x, h in [(4, 24), (35, 30), (75, 21), (90, 27)]:
            b.polygon([(x - 19, 62), (x - 6, 62 - h), (x + 5, 62 - h), (x + 22, 62)], I)
            b.line([(x - 6, 62 - h), (x - 3, 68 - h), (x - 4, 74 - h), (x, 60)], P, 2)
            b.line((x - 6, 61 - h, x + 4, 61 - h), L, 2)
            b.line([(x, 60 - h), (x - 3, 55 - h), (x + 2, 50 - h)], R, 2)
        for x in (33, 48, 62, 172, 190, 235):
            c.polygon([(x - 5, 64), (x, 48 + x % 7), (x + 4, 64)], D)
    for x in range(128):
        b.line((x, 62, x, 75), W)
        if x % 19 < 9:
            b.point((x, 63), F)
        if x % 32 < 14:
            b.point((x, 69), D)
        if x % 17 < 5:
            b.point((x, 73), F)
    return tuple(np.asarray(im) for im in (sky, horizon, shore))


def panorama(kind, shift, lift):
    from .aerie import panorama as base

    p = base(shift, lift)
    x = np.arange(256)
    y = np.arange(76 - lift)
    row = np.maximum(0, y + lift - np.maximum(0, 64 - y) * lift // 16)
    for layer, offset in zip(layers(kind), (shift // 2, 3 * shift // 4, shift)):
        band = layer[row[:, None], (x - offset) % layer.shape[1]]
        np.copyto(p[: 76 - lift], band, where=band != 255)
    if kind in ("garden", "caldera"):
        for k in (0, 1, 4, 6, 9, 13):
            i = (x - shift // 2 - 117 + 128 + (k * 7) % 9 - 4) % 256 - 128
            p[63 + k - lift, abs(i) < 9 - k // 2] = L if k < 8 else F
    return p
