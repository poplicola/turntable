"""Convert indexed terrain into CGB pattern data and banked GBDK source."""

from pathlib import Path

import numpy as np


HUD = [[16, 24, 48], [255, 248, 220], [255, 191, 64], [96, 216, 232]]

BANK = 16384
DATA_SIZE = 3840 + 896 * 2 + 450 + 64 + 225
NOTICE = (
    Path(__file__).with_name("LICENSE.txt").read_bytes().replace(b"\r\n", b"\n")
    + b"\nTurntable / https://jaymargalus.com/\nBuilt with GBDK 2020 and SDCC.\n"
)


def bank_data(index, patterns, ids, attrs, positions, palettes):
    patterns = np.asarray(patterns, dtype=np.uint8).reshape(-1, 8, 8)
    if len(patterns) > 240 or np.max(patterns) > 3:
        raise ValueError("Invalid pattern data")
    # Interleave the two bitplanes by scanline, MSB first.
    tiles = np.packbits(np.stack((patterns & 1, patterns >> 1), axis=2), axis=3)
    ids = np.asarray(ids, dtype=np.uint8)
    attrs = np.asarray(attrs, dtype=np.uint8)
    if (
        ids.size != 896
        or attrs.size != 896
        or ids.max() >= len(patterns)
        or (attrs & 0x98).any()
    ):
        raise ValueError("Invalid background map")
    xy = np.asarray(positions)
    if xy.shape != (225, 2) or xy.min() < 0 or xy.max() > 255:
        raise ValueError("Actor anchor out of range")
    pal = np.vstack((palettes, HUD)).astype(np.uint16) >> 3
    rgb555 = pal[:, 0] + (pal[:, 1] << 5) + (pal[:, 2] << 10)
    payload = (
        tiles.tobytes().ljust(3840, b"\0")
        + (ids ^ 128).tobytes()
        + (attrs | (8 * (index & 1))).tobytes()
        + xy.astype(np.uint8).tobytes()
        + rgb555.astype("<u2").tobytes()
    )
    if len(payload) != DATA_SIZE - 225:
        raise ValueError("Bad payload size")
    return payload


def resources(folder):
    return Path(__file__).resolve().parent.parent / folder
