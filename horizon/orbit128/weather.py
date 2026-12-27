"""Eight frames in the spare tails of the intermediate camera views.

The runtime swaps slots 84..87 for one banner or visible waterfall pixels,
and 88..95 for waves. Motion runs only at settled ground compass views.
Leave the resident dictionary above the 96-tile prefix untouched.
"""

from functools import lru_cache

import numpy as np

from .pack import _swatches
from .render import _ABYSS, _ROOF, _WATER, _SURF, _LIGHT, _colors, palettes

RESERVED = 12
OFFSET = 7808
MARKER = 0x57


@lru_cache(maxsize=8)
def crests(phase, style=None):
    """Eight synchronized CHRs. Flip flags give each one four silhouettes."""
    if style == "swell":
        return swells(phase)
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


@lru_cache(maxsize=8)
def swells(phase):
    """Traveling diagonal wavefronts, with two perspective sizes per depth."""
    sea = np.empty((8, 8, 8), np.uint8)
    for i, tile in enumerate(sea):
        floor, kind = divmod(i, 4)
        tile.fill(floor)
        near = kind >= 2
        length = 5 if near else 2
        glint = 3 if floor else 1
        # Long flat crests advect sideways. Their trailing edge is lower,
        # but the whole wave never jumps vertically between tile rows.
        offset = (phase + (kind & 1) * 4) & 7
        for dx in range(length):
            x = (offset + dx) & 7
            tile[3 + (dx >= length - 2), x] = glint
        if near:
            tile[7, (offset + 2) & 7] = glint
    return np.packbits(np.stack((sea & 1, sea >> 1), axis=2), axis=3).tobytes()


def wave_cells(pixels, style=None):
    """Only animate complete ocean cells. Never repaint a shore or a sprite."""

    cells = pixels.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    y, x = np.divmod(np.arange(len(cells)), 32)
    deep = (cells == _ABYSS).all(axis=1)
    water = (cells == _WATER).all(axis=1)
    seed = (x * 31 + y * 17 + (x + 3) * (y + 2) * 23) % 113
    if style == "swell":
        at = (y >= 9) & (deep | water) & (seed % 5 < 2)
        animation = ((x + y) & 1) + 2 * (y >= 13) + 4 * water
        return at, animation[at], np.zeros(int(at.sum()), np.uint8)
    at = (y >= 10) & (deep | water) & (seed % 5 < 2)
    animation = (seed % 4) + 4 * water
    return at, animation[at], ((seed[at] // 4) & 3) << 5


def pennant(world, page, pixels, flags):
    """Repaint at most four cells around one unobstructed tower pennant.
    Simulate eight phases of a travelling wave and fit one stable hardware
    palette per cell. The mast and scenery never move with the cloth.
    """

    out = np.frombuffer(page, np.uint8)
    for x, y, span in sorted((f for f in flags if not isinstance(f, dict)), key=lambda p: (abs(p[0] - 128), -p[2])):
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


def waterfall(world, page, pixels, flags):
    """Flow down visible spillway pixels in four existing animation slots.

    The depth-tested renderer supplies a mask after foreground occlusion.
    Every unmasked pixel stays fixed across all eight frames. This reuses
    the pennant payload and native DMA budget without adding ROM banks.
    """
    masks = [np.frombuffer(f["waterfall"], np.bool_).reshape(224, 256)
             for f in flags if isinstance(f, dict)]
    if not masks:
        return None
    mask = np.logical_or.reduce(masks)
    # The compressor removes permanently unreachable image margins.
    mask &= np.isin(pixels, (_WATER, _SURF, _LIGHT))
    cells = mask.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
    scores = cells.sum(axis=(1, 2))
    slots = np.argsort(-scores, kind="stable")[:4]
    slots = slots[scores[slots] >= 3]
    if len(world.get("waterfalls", ())) > 1 and len(slots):
        # Multiple falls can spend every slot outside a playable viewport.
        # Keep the dense original selection unless balancing camera coverage
        # reduces the number of views whose visible falls are all static.
        from .refit import ground_points
        xy = np.frombuffer(page[5632:6082], np.uint8).reshape(225, 2)
        points = xy[ground_points(world)].astype(int)
        left = (points[:, 0] - 80).clip(0, 96)
        top = (points[:, 1] - 72).clip(0, 96)
        py, px = np.indices((224, 256))
        visible = ((px[None] >= left[:, None, None]) &
                   (px[None] < left[:, None, None] + 160) &
                   (py[None] >= top[:, None, None]) &
                   (py[None] < top[:, None, None] + 128))
        exposure = (visible & mask[None]).reshape(len(points),28,8,32,8).sum(axis=(2,4)).reshape(len(points),896)
        has_fall = exposure.sum(axis=1) > 0
        starved = has_fall & (exposure[:, slots].sum(axis=1) == 0)
        if starved.any():
            covered = np.zeros(len(points), float)
            eligible = scores >= 3
            chosen = []
            for _ in range(min(4, int(eligible.sum()))):
                gain = (np.minimum(exposure, 24) / (1 + covered[:,None] / 24)).sum(axis=0)
                gain[~eligible] = -1
                if gain.max() <= 0:
                    gain = np.where(eligible, scores, -1)
                slot = int(gain.argmax())
                chosen.append(slot)
                eligible[slot] = False
                covered += exposure[:,slot]
            if np.count_nonzero(has_fall & (covered == 0)) < np.count_nonzero(starved):
                slots = np.asarray(chosen, dtype=int)
    if not len(slots):
        return None
    source = pixels.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)[slots]
    frames = np.repeat(source[None], 8, axis=0)
    yy, xx = np.indices((8, 8))
    for i, slot in enumerate(slots):
        y, x = divmod(int(slot), 32)
        # Unequal strand lengths give falling water a downward motion,
        # while sideways phase offsets prevent a blinking horizontal bar.
        for phase in range(8):
            flow = (yy + y * 8 - phase * 2 + (xx + x * 8) * 5) & 15
            ink = np.where(flow < 2, _LIGHT, np.where(flow < 9, _SURF, _WATER))
            frames[phase, i][cells[slot]] = ink[cells[slot]]
    colors = _colors(world)
    pal = (np.minimum(palettes(world), 248) + 4) & 248
    lookup, losses = _swatches(colors.tobytes(), pal.tobytes())
    # Keep the already packed hardware palette and every static pixel.
    # Re-fitting a mixed shore cell could recolor its cliff or bridge.
    out = np.frombuffer(page, np.uint8)
    selected = out[4736:5632][slots] & 7
    result = np.zeros((8, 4, 8, 8), np.uint8)
    result[:, :len(slots)] = lookup[frames, selected[None, :, None, None]]
    from .pack import _decode_patterns
    for i, slot in enumerate(slots):
        tile = int(out[3840 + slot]) ^ 128
        static = _decode_patterns(bytes(out[tile * 16:tile * 16 + 16]))[0]
        flip = int(out[4736 + slot])
        if flip & 32:
            static = static[:, ::-1]
        if flip & 64:
            static = static[::-1]
        result[:, i, ~cells[slot]] = static[~cells[slot]]
    out[3840:4736][slots] = (84 + np.arange(len(slots))) ^ 128
    out[4736:5632][slots] = selected
    return np.packbits(np.stack((result & 1, result >> 1), axis=3), axis=4).reshape(8, 64)


def animate(world, page, pixels, flags):
    """Return the static first frame and all eight local pennant poses."""
    block = bytearray(page)
    where, waveset, flip = wave_cells(pixels, world.get("water_motion"))
    cells = np.frombuffer(block, dtype=np.uint8)
    assert not any(84 <= (k ^ 128) < 96 for k in block[3840:4736])
    cells[3840:4736][where] = (waveset + 88) ^ 128
    cells[4736:5632][where] = flip
    # Preserve an authored tower flag when visible; spillways borrow only
    # the otherwise unused banner slots.
    banner = pennant(world, block, pixels, flags)
    if not banner.any():
        falling = waterfall(world, block, pixels, flags)
        if falling is not None:
            banner = falling
    block[1344:1408] = banner[0].tobytes()
    block[1408:1536] = crests(0, world.get("water_motion"))
    return bytes(block), banner
