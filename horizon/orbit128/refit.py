"""Reassign lossy cells to the closest *resident* (palette, CHR, flip) triplet."""

from functools import lru_cache

import numpy as np

from .render import _PATH, _ROOF, _SURF, _WOOD

# Four 2-bit indices make a byte. Each lookup expands four
# palette positions at once, reducing table traffic in the three fits.
_ONE_HOT = np.eye(4, dtype=np.float32)[
    (np.arange(256)[:, None] >> [6, 4, 2, 0]) & 3
].reshape(256, 16)


def tile_keys(indices):
    """Pack consecutive quartets [a,b,c,d] as 64a+16b+4c+d."""
    # Little-endian words times bytes [1,4,16,64]. Because every index
    # is at most 3, the lower three products cannot carry into byte 3.
    words = np.ascontiguousarray(indices, dtype=np.uint8).view("<u4")
    return (words * np.uint32(0x40100401)) >> 24


def basis(variants):
    return np.take(_ONE_HOT, tile_keys(variants), axis=0, mode="clip").reshape(-1, 256)


@lru_cache(maxsize=64)
def _pricing(source, target):
    rgb = np.frombuffer(source, np.uint8).astype(np.int32).reshape(-1, 1, 1, 3) // 8
    palette = np.frombuffer(target, np.uint8).astype(np.int32).reshape(1, 7, 4, 3) // 8
    delta = np.abs(rgb - palette)
    # Exact 5-bit arithmetic. Reward preserving thin routes and roofs,
    # and penalize imitations of the path color on unrelated terrain.
    cost = ((delta**2 + 16 * delta) * [3, 4, 2]).sum(axis=3)
    cost[_PATH] += cost[_PATH] * 9 // 10
    cost += (cost * 4 // 10) * (rgb[_PATH] == palette).all(axis=3)
    cost[_ROOF] += cost[_ROOF] * 9 // 10
    return cost


def refine(
    source, colors, pal, patterns, ids, modes, choices, *, cost=None, votes=None
):
    if cost is None:
        cost = _pricing(
            np.asarray(colors, np.uint8).tobytes(), np.asarray(pal, np.uint8).tobytes()
        )
    ink = _tiles(source)
    variants = _variants(patterns)
    n = len(patterns)
    shown = variants[ids + modes * n]
    # A packed (palette, ink, CHR color) index needs at most 7*15*4 slots.
    offsets = (choices * len(cost)).astype(np.uint16)
    address = (ink + offsets[:, None]) * 4 + shown
    price = cost.transpose(1, 0, 2).ravel()[address]
    if votes is not None:
        price *= votes
    price = price.sum(axis=1)
    # Reject an entire palette whenever even its unconstrained minimum
    # would fail to improve the tile. Most cells skip the search entirely.
    # An exact match has zero cost. No palette can improve it.
    active = np.flatnonzero(price)
    if not len(active):
        return ids, modes, choices
    counts = np.bincount(
        (ink[active] + np.arange(len(active))[:, None] * len(cost)).ravel(),
        weights=votes[active].ravel() if votes is not None else None,
        minlength=len(active) * len(cost),
    ).reshape(len(active), -1)
    lower = counts @ cost.min(axis=2)
    rows, pals = np.nonzero(lower < price[active, None])
    rows = active[rows]
    if not len(rows):
        return ids, modes, choices
    # Ground views use the same votes on both sides of the lower bound.
    query = (
        np.take(cost.reshape(-1, 4), ink[rows] * 7 + pals[:, None], axis=0, mode="clip")
        .reshape(-1, 256)
        .astype(np.float32)
    )
    if votes is not None:
        query.reshape(-1, 64, 4)[:] *= votes[rows, :, None]
    keys = basis(variants)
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


def ground_points(world):
    """All possible centers for a moving ground view, including the film."""
    from .world import WALK, cells

    points = [i for i, mark in enumerate(cells(world)) if mark in WALK]
    points.extend((52, 108, 172, 116, 112))
    points.extend(
        s["z"] * 15 + s["x"] for s in world.get("cinema", {}).get("shots", [])
    )
    return points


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
    points = np.array(xy, dtype=int)[ground_points(world)]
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


def select(distance, free, prefix, counts, batch):
    """Remove the least expensive local tiles. Keep all resident tiles."""
    rows = np.arange(len(distance))
    n = distance.shape[1]
    # A formerly cheap substitute might now cover several other cells.
    # Its removal costs the difference to each cell's next-best choice.
    keep = np.ones(n, dtype=bool)
    # Trim cheap patterns in batches, refreshing only rows that
    # lost one of their two best candidates. Break ties in slot order.
    best = distance.argmin(axis=1)
    first = distance[rows, best]
    distance[rows, best] = np.inf
    second = distance.argmin(axis=1)
    penalty = distance[rows, second] - first
    distance[rows, best] = first
    remaining = free - prefix
    while remaining:
        impact = np.bincount(best, weights=penalty * counts, minlength=n)
        impact[~keep] = np.inf
        count = min(batch, remaining)
        # Only the set of removed slots matters. When the cutoff is tied,
        # remove lower-numbered slots first, as a stable sort would.
        candidates = impact[:free]
        threshold = np.partition(candidates, count - 1)[count - 1]
        drop = np.flatnonzero(candidates <= threshold)
        if len(drop) > count:
            drop = drop[np.argsort(candidates[drop], kind="stable")[:count]]
        keep[drop] = False
        distance[:, drop] = np.inf
        remaining -= count
        affected = np.flatnonzero(~keep[best] | ~keep[second])
        if len(affected):
            near = distance[affected]
            k = np.arange(len(affected))
            winner = near.argmin(axis=1)
            best[affected] = winner
            first = near[k, winner]
            near[k, winner] = np.inf
            alternative = near.argmin(axis=1)
            second[affected] = alternative
            penalty[affected] = near[k, alternative] - first

    return keep, best


def _distance(rgb, palette):
    delta = np.abs(rgb - palette)
    # A large change on just one channel can flash even when brightness
    # barely moves. Preserve local contrast, especially on paths and roofs.
    peak = delta.max(axis=3)
    cost = (delta * (delta + 40)).sum(axis=3) + peak**2
    cost += np.clip((peak - 6) * 120, 0, 540)
    return cost


@lru_cache(maxsize=32)
def moving_colors(source, target):
    """Price 5-bit colors once for both passes of the ground compressor."""
    rgb = np.frombuffer(source, np.uint8).astype(np.int32).reshape(-1, 1, 1, 3)
    rgb = (np.minimum(rgb, 248) + 4) // 8
    palette = np.frombuffer(target, np.uint8).astype(np.int32).reshape(1, 7, 4, 3) // 8
    cost = _distance(rgb, palette)
    # Preserve both faces of a pitched roof and the narrow lip of the shore.
    cost[_ROOF] = cost[_ROOF] * 12 // 5
    cost[_WOOD] = cost[_WOOD] * 7 // 5
    cost[_PATH] = cost[_PATH] * 11 // 5
    cost[_SURF] = cost[_SURF] * 13 // 10
    cost += (cost * 4 // 10) * (rgb[_PATH] == palette).all(axis=3)
    cost = cost.astype(np.int32)
    return cost.argmin(axis=2).astype(np.uint8), cost.min(axis=2), cost


def residents(patterns, palettes, uses, capacity):
    """Keep patterns whose loss would be expensive across all 124 turns."""
    n = len(patterns)
    rgb = palettes.astype(np.int32) // 8
    cost = _distance(rgb[:, :, None, :], rgb[:, None, :, :])
    counts = uses.sum(axis=1)
    # Each candidate can serve several palettes. Price its substitutes under
    # that mix, keeping integer averages for reproducibility across hosts.
    average = (uses @ cost.reshape(7, 16) + counts[:, None] // 2) // counts[:, None]
    prices = average.reshape(n, 4, 4)[np.arange(n)[:, None], patterns.reshape(n, 64)]
    query = prices.reshape(n, 256).astype(np.float32)
    variants = _variants(patterns)
    distance = (query @ basis(variants).T).reshape(n, 4, n).min(axis=1)
    keep, _ = select(distance, n, capacity, counts, 8)
    return keep


def _tiles(source):
    return source.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)


def _variants(patterns):
    return np.concatenate(
        [patterns, patterns[:, :, ::-1], patterns[:, ::-1, :], patterns[:, ::-1, ::-1]]
    ).reshape(-1, 64)


def _redraw(ink, patterns, ids, modes, choices, prefix, weights, cost, votes):
    """For a merged tile, choose the best ink at each of its 64 positions."""
    hot = np.flatnonzero(ids < prefix)
    uses = np.bincount(ids[hot], minlength=prefix)
    shared = np.flatnonzero(uses > 1)
    if not len(shared):
        return
    rows = hot[uses[ids[hot]] > 1]
    source = ink[rows].reshape(-1, 8, 8)
    importance = votes[rows].reshape(-1, 8, 8)
    for mode, axis in ((1, 2), (2, 1)):
        flipped = (modes[rows] & mode) != 0
        source[flipped] = np.flip(source[flipped], axis=axis)
        importance[flipped] = np.flip(importance[flipped], axis=axis)
    prices = cost[source.reshape(-1, 64), choices[rows, None]]
    prices *= importance.reshape(-1, 64, 1)
    sums = np.zeros((prefix, 64, 4), np.int64)
    np.add.at(sums, ids[rows], prices * weights[rows, None, None])
    patterns[shared] = sums[shared].argmin(axis=2).reshape(-1, 8, 8)


def _support(samples, scroll):
    """Protect colors steady on the panorama and under a following camera."""
    prior, source, following = samples
    votes = 2 + (source == prior).astype(np.uint8)
    votes += source == following
    if scroll is not None:
        for neighbor, position in zip((prior, following), (scroll[0], scroll[2])):
            dx, dy = position - scroll[1]
            u, v = max(0, -dx), max(0, -dy)
            right = min(source.shape[1], source.shape[1] - dx)
            bottom = min(source.shape[0], source.shape[0] - dy)
            votes[v:bottom, u:right] += (
                source[v:bottom, u:right]
                == neighbor[v + dy : bottom + dy, u + dx : right + dx]
            )
    return _tiles(votes)


def ground_fit(
    samples,
    colors,
    pal,
    patterns,
    ids,
    modes,
    choices,
    pinned,
    prefix,
    weights,
    *,
    scroll=None,
):
    """Jointly choose local tiles, flips and palettes for one ground heading.

    The two adjacent views are compile-time references. Every packed view
    still works in either direction with the same number of DMA blocks.
    """
    source = samples[1]
    votes = _support(samples, scroll)
    n = len(patterns)
    free = n - pinned
    _, lower, cost = moving_colors(colors.tobytes(), pal.tobytes())
    if free > prefix:
        # Only cells using local tiles compete for transfer slots. Existing
        # dictionary matches remain candidates for every cell.
        hot = np.flatnonzero(ids < free)
        ink = _tiles(source)
        local = ink[hot]
        # Protect quiet surfaces without suppressing a genuinely moving edge.
        importance = votes[hot]
        rows = np.arange(len(hot))
        counts = np.bincount(
            (local + rows[:, None] * len(cost)).ravel(),
            weights=importance.ravel(),
            minlength=len(hot) * len(cost),
        ).reshape(len(hot), -1)
        # A second palette may fit the remaining patterns better once a
        # tile has been merged. Price both before making any removals.
        minimum = counts @ lower
        minimum[rows, choices[hot]] = np.inf
        palettes = np.stack((choices[hot], minimum.argmin(axis=1)))
        lookup = cost.reshape(-1, 4).astype(np.float32)
        query = np.take(lookup, local * 7 + palettes[:, :, None], axis=0, mode="clip")
        query *= importance[:, :, None]
        variants = _variants(patterns)
        # Integer dot products stay exact in float32. The largest color
        # penalty is below 8200 * 3.4, and 64 * 8200 * 3.4 * 6 < 2**24.
        scores = (query.reshape(-1, 256) @ basis(variants).T).reshape(
            2, len(local), 4, n
        )
        distance = scores.min(axis=(0, 2))
        keep, best = select(distance, free, prefix, weights[hot], 8)
        poses = scores.transpose(1, 0, 2, 3)[rows, :, :, best].reshape(len(rows), 8)
        pose = poses.argmin(axis=1)
        choices[hot] = palettes[pose // 4, rows]
        modes[hot] = pose % 4
        ids[ids >= free] -= free - prefix
        ids[hot] = (np.cumsum(keep) - 1)[best]
        patterns = patterns[keep]
        _redraw(ink, patterns, ids, modes, choices, prefix, weights, cost, votes)
    ids, modes, choices = refine(
        source, colors, pal, patterns, ids, modes, choices, cost=cost, votes=votes
    )
    return patterns, ids, modes, choices
