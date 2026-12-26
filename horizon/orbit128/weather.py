"""Eight frames in the spare tails of the intermediate camera views.

The runtime swaps slots 84..87 for one banner and 88..95 for waves.
Leave the resident dictionary above the 96-tile prefix untouched.
"""

from functools import lru_cache

import numpy as np

from .pack import _swatches
from .render import _ABYSS, _ROOF, _WATER, _colors, palettes

RESERVED = 12
OFFSET = 7808
MARKER = 0x57


@lru_cache(maxsize=8)
def crests(phase):
    """Eight synchronized CHRs. Flip flags give each one four silhouettes."""
    sea = np.empty((8, 8, 8), np.uint8)
    for i, tile in enumerate(sea):
        # Each pair of ripples uses a different water depth or reflection.
        floor, glint = [(0, 1), (0, 3), (1, 3), (1, 2)][i // 2]
        tile.fill(floor)
        n = (phase + i * 3) & 7
        y = 3 + (n >= 4)
        # Wind pushes the crest along before the next small wave rises.
        x = (1, 1, 1, 2, 3, 5, 6, 7)[n]
        length = (0, 1, 3, 4, 3, 2, 1, 0)[n]
        tile[y, x : x + length] = glint
        if i & 1 and n in (3, 4, 5):
            tile[y + 1, x - 1 : x + 1] = glint
        if i in (3, 7) and n == 3:
            tile[y - 1, x + 1] = tile[y + 1, x + 1] = 2
    return np.packbits(np.stack((sea & 1, sea >> 1), axis=2), axis=3).tobytes()


def wave_cells(pixels):
    """Only animate complete ocean cells. Never repaint a shore or a sprite."""

    cells = pixels.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    y, x = np.divmod(np.arange(len(cells)), 32)
    deep = (cells == _ABYSS).all(axis=1)
    water = (cells == _WATER).all(axis=1)
    seed = (x * 31 + y * 17 + (x + 3) * (y + 2) * 23) % 113
    at = (y >= 10) & (deep | water) & (seed % 5 < 2)
    animation = (seed % 4) + 4 * water
    return at, animation[at], ((seed[at] // 4) & 3) << 5


def pennant(world, page, pixels, flags):
    """Repaint at most four cells around one unobstructed tower pennant.
    Simulate eight phases of a travelling wave and fit one stable hardware
    palette per cell. The mast and scenery never move with the cloth.
    """

    out = np.frombuffer(page, np.uint8)
    for x, y, span in sorted(flags, key=lambda p: (abs(p[0] - 128), -p[2])):
        if y <= 0 or y + span >= 223 or x < 0 or x + span >= 256:
            continue
        columns = []
        for col in range(x + 1, x + span + 1):
            r = np.flatnonzero(pixels[y : y + 2 * span // 3 + 1, col] == _ROOF) + y
            if not len(r) or len(r) != r[-1] - r[0] + 1:
                break
            if pixels[r[0] - 1, col] == _ROOF or pixels[r[-1] + 1, col] == _ROOF:
                break
            columns.append((col, r[0], r[-1]))
        if len(columns) != span:
            continue
        # A one-pixel vertical stroke, with a delay that grows away
        # from the mast, gives the impression of wind blowing across.
        left = (x + 1) & ~7
        top = (y - 1) & ~7
        width = ((x + span - left) // 8 + 1) * 8
        height = ((y + 2 * span // 3 + 1 - top) // 8 + 1) * 8
        if width * height > 256:
            continue
        slots = [
            (j // 8) * 32 + i // 8
            for j in range(top, top + height, 8)
            for i in range(left, left + width, 8)
        ]
        frames = np.repeat(
            pixels[None, top : top + height, left : left + width], 8, axis=0
        )
        for i, (col, a, b) in enumerate(columns):
            if i < 2:
                continue
            for phase in range(1, 8):
                shift = (0, 1, 1, 0, 0, -1, -1, 0)[(phase - i // 3) & 7]
                if shift > 0:
                    frames[phase, a - top, col - left] = pixels[a - 1, col]
                    frames[phase, b + 1 - top, col - left] = _ROOF
                elif shift < 0:
                    frames[phase, b - top, col - left] = pixels[b + 1, col]
                    frames[phase, a - 1 - top, col - left] = _ROOF
        colors = _colors(world)
        pal = (np.minimum(palettes(world), 248) + 4) & 248
        lookup, losses = _swatches(colors.tobytes(), pal.tobytes())
        cells = (
            frames.reshape(8, height // 8, 8, width // 8, 8)
            .transpose(0, 1, 3, 2, 4)
            .reshape(8, -1, 8, 8)
        )
        # The cloth is only a few pixels. Prefer a distinguishable
        # highlight if matching the sky would make the banner disappear.
        costs = losses[cells].sum(axis=(0, 2, 3))
        motion = cells.max(axis=0) != cells.min(axis=0)
        indexed = lookup[cells]
        invisible = indexed.max(axis=0) == indexed.min(axis=0)
        costs += 12_000_000 * (invisible & motion[..., None]).sum(axis=(1, 2))
        selected = costs.argmin(axis=1)
        result = np.zeros((8, 4, 8, 8), np.uint8)
        result[:, : len(slots)] = lookup[cells, selected[None, :, None, None]]
        out[3840:4736][slots] = (84 + np.arange(len(slots))) ^ 128
        out[4736:5632][slots] = selected
        return np.packbits(np.stack((result & 1, result >> 1), axis=3), axis=4).reshape(
            8, 64
        )
    return np.zeros((8, 64), np.uint8)


def animate(world, page, pixels, flags):
    """Return the static first frame and all eight local pennant poses."""
    block = bytearray(page)
    where, waveset, flip = wave_cells(pixels)
    cells = np.frombuffer(block, dtype=np.uint8)
    assert not any(84 <= (k ^ 128) < 96 for k in block[3840:4736])
    cells[3840:4736][where] = (waveset + 88) ^ 128
    cells[4736:5632][where] = flip
    banner = pennant(world, block, pixels, flags)
    block[1344:1408] = banner[0].tobytes()
    block[1408:1536] = crests(0)
    return bytes(block), banner
