"""Decode the actual 2bpp pages, including palette choices and tile loss."""

import numpy as np


def view(page, colors):
    pat = np.frombuffer(page[:2816], "u1").reshape(176, 8, 2, 1)
    bits = pat >> np.arange(7, -1, -1, dtype="u1") & 1
    ind = np.frombuffer(page[2816:3392], "u1").reshape(18, 32)[:, :20] ^ 128
    pal = np.frombuffer(page[3392:3968], "u1").reshape(18, 32)[:, :20] & 7
    data = (bits[:, :, 0] + 2 * bits[:, :, 1])[ind] + pal[:, :, None, None] * 4
    rgb = ((np.frombuffer(colors, "<u2")[:, None] >> [0, 5, 10] & 31) * 8).astype("u1")
    return rgb[data.transpose(0, 2, 1, 3).reshape(144, 160)]
