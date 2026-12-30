"""Decode a Skyway background exactly as its signed tile map and CGB flags specify."""

import numpy as np

GRAPHICS = 3968


def indices(page):
    if len(page) < GRAPHICS:
        raise ValueError("Truncated Skyway background")
    pat = np.frombuffer(page[:2816], "u1").reshape(176, 8, 2, 1)
    bits = pat >> np.arange(7, -1, -1, dtype="u1") & 1
    ind = np.frombuffer(page[2816:3392], "u1").reshape(18, 32)[:, :20] ^ 128
    flags = np.frombuffer(page[3392:3968], "u1").reshape(18, 32)[:, :20]
    if np.any(ind >= 176) or np.any(flags & 0x90):
        raise ValueError("Unsupported pattern or attribute in Skyway background")
    tiles = (bits[:, :, 0] + 2 * bits[:, :, 1])[ind]
    # Flip each 8x8 cell independently. Bit 3 selects the active bank on hardware.
    tiles = np.where((flags & 32)[:, :, None, None], tiles[:, :, :, ::-1], tiles)
    tiles = np.where((flags & 64)[:, :, None, None], tiles[:, :, ::-1, :], tiles)
    pixels = tiles + (flags & 7)[:, :, None, None] * 4
    return pixels.transpose(0, 2, 1, 3).reshape(144, 160)


def view(page, colors):
    rgb = ((np.frombuffer(colors, "<u2")[:, None] >> [0, 5, 10] & 31) * 8).astype("u1")
    return rgb[indices(page)]
