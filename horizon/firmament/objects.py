"""Flightway's hardware objects. One object is a vertical pair of 8 × 8 tiles."""

from math import hypot
import struct

import numpy as np
from PIL import Image, ImageDraw

from .land import encode, rgb555

PENS = """
    000000 131634 fd3a32 fffce0
    000000 131634 f94241 ffdf5c
    000000 273462 25d2fd fffddb
    000000 461740 ff9716 fffdb9
    000000 142659 06efd4 ffefb0
    000000 202053 d4573f ffe1a0
    000000 1a2550 36799f 80edbc
    000000 1a2850 224a7a b5ffea
"""
INKS = np.asarray([list(bytes.fromhex(col)) for col in PENS.split()], np.uint8)


def column_pens(light):
    # The towers catch the prevailing light. Keep the gold target, white
    # wing tips and directional markers at full contrast in every setting.
    tints = {
        "ember": "221238 9d3359 ffff72 231651 6b3288 ffbc86 2e193f 563466 b5ffea",
        "moon": "100e30 5066ce b5ffff 101431 314592 60eed7 08082a 0f1d53 b5ffea",
    }
    if light == "sun":
        return rgb555(INKS[20:])
    rgb = np.asarray([list(bytes.fromhex(c)) for c in tints[light].split()], np.uint8)
    rows = INKS[20:].reshape(3, 4, 3).copy()
    rows[:, 1:] = rgb.reshape(3, 3, 3)
    return rgb555(rows.reshape(-1, 3))


def _jet(bank):
    # The silhouette and wing stripes are wider than a scanline's motion at
    # full throttle, so they stay legible on the little LCD.
    # Shape the wings and separate the two red wingtips from their stripes.
    half = [
        "            ",
        "           X",
        "          Xo",
        "         Xo.",
        "         X.X",
        "       XX.XX",
        "XX  XXXoo.X.",
        "X.XXoo...X..",
        " X..ooXXX...",
        " X.XXX  X.XX",
        " XX    X.Xoo",
        "      XooX..",
        "       XXX..",
        "          XX",
        "            ",
        "            ",
    ]
    rows = [row + row[::-1] for row in half]
    buf = np.zeros((16, 24), np.uint8)
    for y, row in enumerate(rows):
        for x, mark in enumerate(row):
            if mark == " ":
                continue
            pitch = 0
            if bank == 3 and (x < 8 or x >= 16):
                pitch = 1
            if bank == 4 and (x < 8 or x >= 16):
                pitch = -1
            roll = round((x - 11.5) * 0.21 * bank) if bank < 3 else 0
            # Perspective shortens the wing span as the aircraft rolls.
            sx = round(11.5 + (x - 11.5) * (0.88 if bank == 2 else 0.97)) if bank in (1, 2) else x
            buf[max(0, min(15, y + roll + pitch)), sx] = " X.o".index(mark)
    return buf


def _exhaust(phase):
    lightning = Image.new("L", (8, 16))
    d = ImageDraw.Draw(lightning)
    h = [8, 6, 15, 13][phase]
    d.polygon([(0, 2), (1, 0), (6, 0), (7, 2), (4, h), (2, h - 3)], 2)
    d.polygon([(2, 0), (5, 0), (4, h - 4), (3, h - 4)], 3)
    d.point((5, h - 1), 3)
    d.point((1, h), 2)
    return np.asarray(lightning)


def _shade(length):
    art = Image.new("L", (16, 16))
    d = ImageDraw.Draw(art)
    d.polygon(
        [
            (8, 6), (9, 8), (8 + length, 9), (8 + length, 10),
            (10, 10), (9, 12), (7, 12), (6, 10), (8 - length, 10), (8 - length, 9),
            (7, 8),
        ], 1,
    )
    d.line((8 - length, 8, 7 + length, 8), 1)
    d.line((7, 5, 8, 12), 1, width=2)
    d.line((5, 12, 10, 12), 1)
    d.line((5, 10, 10, 10), 2)
    return np.asarray(art)


def _cue(arrow):
    icon = Image.new("L", (8, 16))
    d = ImageDraw.Draw(icon)
    if arrow == 4:
        d.ellipse((0, 4, 7, 11), 1)
        d.line((1, 7, 3, 9, 6, 6), 2, 2)
    else:
        # Right, left, up, down. The center dot leaves a one-pixel outline.
        d.polygon([(0, 5), (3, 5), (3, 3), (7, 7), (3, 11), (3, 9), (0, 9)], 1)
        d.polygon([(1, 6), (4, 6), (4, 5), (6, 7), (4, 9), (4, 8), (1, 8)], 3)
        if arrow == 1:
            icon = icon.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        elif arrow in (2, 3):
            icon = icon.rotate(90 if arrow == 2 else -90)
    return np.asarray(icon)


def _halo(radius):
    # Reflection makes all four quadrants share a pair of hardware cells.
    width = 16 if radius <= 8 else 32
    height = width
    pat = np.zeros((height, width), np.uint8)
    for y in range(height):
        for x in range(width):
            u, v = abs(x + 0.5 - width / 2), abs(y + 0.5 - height / 2)
            a = radius - hypot(u, v)
            band = 2.2 if radius < 6 else 3.1 if radius < 10 else 4.25
            if 0 <= a <= band:
                color = 1 if a < 0.75 or a > band - 0.72 else 2 if a < 1.42 and radius > 5 else 3
                if radius >= 9 and abs(u - v) <= 1.1:
                    color = 1 if a < 1.1 or a > band - 1.1 else 3
                if min(u, v) < 1.1:
                    color = 2 if a < 1.2 else 3
                pat[y, x] = color
    return pat


def _spire(width):
    # Keep the illuminated tower, sail and vegetation on different sprite
    # rows. The shaded basalt carries the green roof on its own palette.
    height = width * 2
    cols = (width + 7) // 8
    rows = (height + 15) // 16
    art = Image.new("L", (cols * 8, rows * 16))
    d = ImageDraw.Draw(art)
    cx, top = cols * 4, (rows * 16 - height) // 2

    def xy(u, v):
        return cx + round((u - 16) * width / 32), top + round(v * width / 32)

    def box(x, y, xx, yy, tone):
        d.rectangle((xy(x, y), xy(xx, yy)), tone)

    def line(seq, tone):
        d.line([xy(x, y) for x, y in seq], tone)

    def poly(seq, tone):
        d.polygon([xy(x, y) for x, y in seq], tone)

    # Copper mast and trailing pennant.
    poly([(16, 1), (23, 0), (29, 2), (25, 5), (21, 4), (16, 5)], 2)
    line([(16, 0), (16, 12)], 1)
    # Tower on a spur of floating basalt with a sunlight-side bevel.
    poly([(10, 14), (21, 14), (24, 42), (6, 42)], 1)
    poly([(11, 15), (19, 15), (21, 39), (8, 39)], 2)
    poly([(11, 16), (15, 16), (16, 39), (9, 39)], 3)
    box(8, 11, 23, 20, 1)
    box(10, 12, 21, 17, 3)
    box(17, 15, 22, 17, 2)
    if width > 14:
        line([(13, 13), (13, 17)], 1)
        line([(18, 13), (18, 17)], 1)
        line([(11, 23), (11, 26)], 1)
        line([(18, 23), (18, 27)], 1)
        box(13, 32, 16, 39, 1)
    box(6, 18, 25, 20, 1)
    line([(7, 18), (20, 18)], 3)
    poly([(5, 13), (16, 4), (26, 13)], 1)
    poly([(9, 11), (16, 6), (22, 11)], 2)
    line([(10, 11), (15, 7)], 3)
    # Shadowed hanging garden.
    poly([(0, 40), (7, 35), (25, 35), (31, 39), (27, 49), (23, 47), (22, 54),
          (16, 63), (13, 56), (10, 57), (7, 48), (4, 48)], 1)
    poly([(1, 41), (10, 44), (14, 56), (10, 51), (8, 46), (5, 47)], 2)
    poly([(23, 41), (28, 41), (26, 45), (23, 47)], 2)
    poly([(14, 45), (18, 44), (17, 58)], 2)
    poly([(0, 39), (7, 35), (25, 35), (31, 39), (20, 43), (7, 42)], 2)
    line([(2, 39), (8, 41), (21, 42), (28, 40)], 3)
    line([(5, 37), (9, 36), (15, 37), (23, 36)], 3)
    for x, y in [(6, 26), (25, 23), (28, 30)]:
        poly([(x - 3, 36), (x, y), (x + 3, 36)], 1)
        line([(x - 2, 34), (x, y + 1)], 2)
    return np.asarray(art)


def _star(phase):
    icon = Image.new("L", (8, 16))
    d = ImageDraw.Draw(icon)
    sz = [3, 2, 1][phase]
    d.line((3 - sz, 8, 3 + sz, 8), 3)
    d.line((3, 8 - sz - 1, 3, 8 + sz), 3)
    d.point((3, 8), 2)
    return np.asarray(icon)


def _footprint(span):
    a = Image.new("L", (8 if span == 3 else 16, 16))
    d = ImageDraw.Draw(a)
    c = a.width // 2
    d.ellipse((c - span, 7, c + span - 1, 9 if span == 3 else 11), 1)
    d.line((c - span + 1, 8, c + span - 2, 8), 2)
    return np.asarray(a)


def art():
    """OAM order and swatches for every full object, before screen clipping."""
    records = []
    for level in range(5):
        records.append((_jet(level), [0, 1, 0]))
    for p in range(4):
        records.append((_exhaust(p), [2]))
    for q in [8, 6, 4]:
        records.append((_shade(q), [7, 7]))
    for a in range(5):
        records.append((_cue(a), [4 if a == 4 else 3]))
    for p in range(3):
        records.append((_star(p), [2]))
    for r in range(4, 17):
        raw = _halo(r)
        records.append((raw, [3] * (raw.size // 128)))
    for width in [7, 9, 12, 15, 17, 20, 23, 26, 30]:
        raw = _spire(width)
        rows, cols = raw.shape[0] // 16, raw.shape[1] // 8
        inks = [5 if i < (rows + 1) // 2 else 6 for i in range(rows) for _ in range(cols)]
        records.append((raw, inks))
    for bank in (1, 2):
        records.append((_jet(bank)[:, ::-1], [0, 1, 0]))
    return records


def pack(*, rescue=False):
    """Encode OAM records and reuse symmetric cells in either VRAM bank."""
    patterns = {}
    found = {}
    records = []
    poses = art()
    if rescue:
        from .rescue_art import equip

        equip(poses)
    for pose in range(len(poses) + 6):
        gap = max(0, pose - len(poses) + 1)
        if gap > 4:
            # Rescue never draws ring-race ground footprints. Alias them to
            # an existing sparkle, leaving two cells for its moving passenger.
            if rescue:
                # Rescue never sets shadow_y: these footprint poses are spare.
                # Reuse an exact tower cell, without consuming atlas patterns.
                bitmap = poses[40][0][16:32,8:16]
                if pose == 48:
                    bitmap = np.concatenate((bitmap, bitmap[:,::-1]), axis=1)
                    inks = [6,6]
                else:
                    inks = [6]
            else:
                bitmap, inks = _footprint(3 if gap == 5 else 8), [7,7]
            gap = 0
        else:
            bitmap, inks = poses[32 if gap else pose]
        entries = bytearray()
        h, w = bitmap.shape
        for j in range(0, h, 16):
            for i in range(0, w, 8):
                ink = inks[j // 16 * (w // 8) + i // 8]
                block = bitmap[j : j + 16, i : i + 8]
                if not block.any():
                    continue
                raw = encode(block)
                if raw not in found:
                    idx = len(patterns)
                    if idx >= 128:
                        raise ValueError(f"Object atlas overflow at pose {len(records)}, cell {idx}")
                    patterns[raw] = idx
                    for flip, tile in [
                        (96, block[::-1, ::-1]), (64, block[::-1]),
                        (32, block[:, ::-1]), (0, block),
                    ]:
                        found[encode(tile)] = (idx, flip)
                idx, flip = found[raw]
                x = i + 8 - w // 2 + (gap if i >= 16 else -gap)
                y = j + 16 - h // 2 + (gap if j >= 16 else -gap)
                entries += bytes((y & 255, x & 255, (idx % 64) * 2, (idx // 64) * 8 | flip | ink))
        records.append(bytes((w // 8, h // 2 + gap, len(entries))) + entries)
    # The last twelve pairs of cells can alternate between the title and
    # the route maker's artwork. Their frame offsets never change.
    from .world import SIZES

    if len(patterns) > 116:
        raise ValueError("Keep twelve sprite cells clear for the landmark")
    slot = 104
    for width in SIZES:
        w, h = (width + 7) & ~7, (width + 15) & ~15
        entries = bytearray()
        for y in range(0, h, 16):
            for x in range(0, w, 8):
                entries += bytes(((y + 16 - h // 2) & 255, (x + 8 - w // 2) & 255, slot, 13))
                slot += 2
        records.append(bytes((w // 8, h // 2, len(entries))) + entries)
    tables = bytearray()
    ptr = 0x6000 + 2 * len(records)
    for obj in records:
        tables += struct.pack("<H", ptr)
        ptr += len(obj)
    return b"".join(patterns), bytes(tables) + b"".join(records), rgb555(INKS)
