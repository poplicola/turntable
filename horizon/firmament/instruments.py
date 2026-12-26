"""Six-row instrument lettering and a handful of cockpit symbols."""

import numpy as np

from .land import encode


# Each number is a row of five pixels. Keep one pixel free above and below
# the counters so the two instrument lines don't run together.
LETTERS = [
    (0, 0, 0, 0, 0, 0),
    (14, 17, 17, 31, 17, 17),  # A
    (30, 17, 30, 17, 17, 30),
    (15, 16, 16, 16, 16, 15),
    (30, 17, 17, 17, 17, 30),
    (31, 16, 30, 16, 16, 31),
    (31, 16, 30, 16, 16, 16),
    (15, 16, 16, 23, 17, 15),
    (17, 17, 31, 17, 17, 17),
    (14, 4, 4, 4, 4, 14),
    (7, 2, 2, 2, 18, 12),
    (17, 18, 28, 18, 17, 17),
    (16, 16, 16, 16, 16, 31),
    (17, 27, 21, 17, 17, 17),
    (17, 25, 21, 19, 17, 17),
    (14, 17, 17, 17, 17, 14),
    (30, 17, 17, 30, 16, 16),
    (14, 17, 17, 21, 18, 13),
    (30, 17, 17, 30, 18, 17),
    (15, 16, 14, 1, 1, 30),
    (31, 4, 4, 4, 4, 4),
    (17, 17, 17, 17, 17, 14),
    (17, 17, 17, 17, 10, 4),
    (17, 17, 17, 21, 27, 17),
    (17, 10, 4, 4, 10, 17),
    (17, 17, 10, 4, 4, 4),
    (31, 1, 6, 8, 16, 31),
    (4, 12, 4, 4, 4, 14),  # 1
    (30, 1, 2, 12, 16, 31),
    (30, 1, 14, 1, 1, 30),
    (2, 6, 10, 18, 31, 2),
    (31, 16, 30, 1, 1, 30),
    (14, 16, 30, 17, 17, 14),
    (31, 1, 2, 4, 4, 4),
    (14, 17, 14, 17, 17, 14),
    (14, 17, 17, 15, 1, 14),
    (14, 17, 19, 25, 17, 14),  # 0
    (1, 2, 2, 4, 8, 16),  # /
    (4, 14, 31, 31, 14, 4),
    (4, 12, 31, 31, 12, 4),
    (4, 6, 31, 31, 6, 4),
    (14, 27, 17, 17, 27, 14),
    (0, 0, 31, 31, 0, 0),
    (0, 1, 2, 20, 8, 0),
    (15, 15, 15, 30, 30, 30),
    (15, 9, 9, 18, 18, 30),
]


def panel_font():
    art = np.ones((46, 8, 8), np.uint8)
    for i, rows in enumerate(LETTERS):
        for j, bits in enumerate(rows, 1):
            for k in range(5):
                if bits & (16 >> k):
                    art[i, j, k + 1] = 3 if i < 27 or j == 1 and i < 45 else 2
    return encode(art)


def masthead():
    """Twelve-pixel display capitals. Draw the lower bevel one row deeper."""
    cells = []
    for i, rows in enumerate(LETTERS[:37]):
        pixels = np.zeros((16, 8), np.uint8)
        for j, bits in enumerate(rows):
            for k in range(5):
                if bits & (16 >> k):
                    x = k + (2 if j < 2 else 1 if j < 5 else 0)
                    pixels[1 + 2 * j : 3 + 2 * j, x : x + 2] = 1
        if i == 23:  # Separate the three upright strokes of W.
            pixels[:] = 0
            for j, bits in enumerate((33, 33, 33, 33, 33, 33, 45, 45, 45, 45, 55, 18)):
                for k in range(6):
                    if bits & (32 >> k):
                        pixels[1 + j, k + (2 if j < 4 else 1 if j < 10 else 0)] = 1
        bevel = np.pad(pixels, 2)
        out = pixels.copy()
        for y in (0, 1, -1, -2):
            for x in (0, 1, -1):
                out |= bevel[2 + y : 18 + y, 2 + x : 10 + x]
        out[pixels > 0] = 2
        out[:7][pixels[:7] > 0] = 3
        out[10][pixels[10] > 0] = 3
        cells.append(encode(out))
    return b"".join(cells)
