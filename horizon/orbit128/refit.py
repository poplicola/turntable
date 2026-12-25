"""Reassign lossy cells to the closest *resident* (palette, CHR, flip) triplet."""

from functools import lru_cache
import numpy as np


@lru_cache(maxsize=64)
def _pricing(source, target):
    rgb = np.frombuffer(source, np.uint8).astype(np.int32).reshape(-1, 1, 1, 3) // 8
    palette = np.frombuffer(target, np.uint8).astype(np.int32).reshape(1, 7, 4, 3) // 8
    delta = np.abs(rgb - palette)
    # Exact 5-bit channel arithmetic. Include L1 for edges and a small penalty
    # for introducing isolated colors where the original ink was available.
    return ((delta * delta + 3 * delta) * [3, 4, 2]).sum(axis=3) + 200 * delta.any(
        axis=3
    )


def refine(source, colors, pal, patterns, ids, modes, choices):
    cost = _pricing(
        np.asarray(colors, np.uint8).tobytes(), np.asarray(pal, np.uint8).tobytes()
    )
    ink = source.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    variants = np.concatenate(
        [patterns, patterns[:, :, ::-1], patterns[:, ::-1, :], patterns[:, ::-1, ::-1]]
    ).reshape(-1, 64)
    n = len(patterns)
    shown = variants[ids + modes * n]
    price = cost[ink, choices[:, None], shown].sum(axis=1)
    # Reject an entire palette whenever even its unconstrained minimum
    # would fail to improve the tile. Most cells skip the search entirely.
    counts = np.bincount(
        (ink + np.arange(len(ink))[:, None] * len(cost)).ravel(),
        minlength=len(ink) * len(cost),
    ).reshape(len(ink), -1)
    lower = counts @ cost.min(axis=2)
    rows, pals = np.nonzero(lower < price[:, None])
    if not len(rows):
        return ids, modes, choices
    # At most 64 * (9*(31^2+3*31)+200), exactly representable in float32.
    query = cost[ink[rows], pals[:, None]].reshape(-1, 256).astype(np.float32)
    keys = np.eye(4, dtype=np.float32)[variants].reshape(-1, 256)
    scores = query @ keys.T
    winners = scores.argmin(axis=1)
    best = scores[np.arange(len(winners)), winners].astype(np.int32)
    ids = ids.copy()
    modes = modes.copy()
    choices = choices.copy()
    for j in np.flatnonzero(best < price[rows]):
        r = rows[j]
        if best[j] >= price[r]:
            continue
        price[r] = best[j]
        choices[r] = pals[j]
        ids[r] = winners[j] % n
        modes[r] = winners[j] // n
    return ids, modes, choices


def visible(world, index, lens, xy):
    """A conservative envelope for all positions, including film and duel.
    Returns tile-aligned screen bounds. Cardinal stops keep every pixel.
    """
    if index % 32 == 0 or lens not in (0, 1, 2):
        return None
    if lens == 2:
        return 48, 32, 208, 160
    # Sky trials can fly beyond walking anchors on every island.
    if lens == 1:
        return None
    from .world import cells, WALK

    anchors = [i for i, c in enumerate(cells(world)) if c in WALK]
    anchors.append(112)
    points = np.array(xy, dtype=int)[anchors]
    xs = (points[:, 0] - 80).clip(0, 96)
    ys = (points[:, 1] - 72).clip(0, 96)
    # Interpolated film shots, bridge decks, and the Wyrm arena may raise
    # the camera. Cover the full range of supported center offsets.
    low = max(0, min(int(ys.min()), 32) - 24)
    x = min(48, int(xs.min()))
    right = max(48, int(xs.max())) + 160
    bottom = max(32, int(ys.max())) + 128
    return x & ~7, low & ~7, (right + 7) & ~7, (bottom + 7) & ~7


def crop_ink(pixels, box):
    if box is None:
        return pixels
    x, y, right, bottom = box
    # One flat pattern replaces every tile the LCD can never reach.
    out = np.full_like(pixels, pixels[0, 0])
    out[y:bottom, x:right] = pixels[y:bottom, x:right]
    return out
