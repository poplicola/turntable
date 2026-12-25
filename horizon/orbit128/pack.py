"""Palette fit, pattern reuse and reconstruction for CGB backgrounds."""

from collections import Counter
from functools import lru_cache

import numpy as np
from PIL import ImageChops

from .cartridge import bank_data
from .render import _colors, colorize, indexed_render, palettes


def _flip(tiles, mode):
    return tiles[:, :: -1 if mode & 2 else 1, :: -1 if mode & 1 else 1]


@lru_cache(maxsize=32)
def _swatches(source, target):
    """Price the fixed source colors once per palette, across all bearings."""
    colors = np.frombuffer(source, np.uint8).reshape(-1, 1, 1, 3).astype(np.int32)
    pal = np.frombuffer(target, np.uint8).reshape(-1, 4, 3)
    errors = (((colors - pal) ** 2) * [3, 4, 2]).sum(axis=-1)
    return errors.argmin(axis=-1).astype(np.uint8), errors.min(axis=2).astype(np.int32)


def _fit(pixels, colors, pal):
    closest, losses = _swatches(colors.tobytes(), pal.tobytes())
    tiles = pixels.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    # Count each ink per cell, then price all seven palettes in one pass.
    # 64 pixels times 9*255**2 comfortably fits in a signed 32-bit sum.
    key = tiles + len(colors) * np.arange(len(tiles), dtype=np.int32)[:, None]
    counts = np.bincount(key.ravel(), minlength=len(tiles) * len(colors))
    costs = counts.reshape(len(tiles), -1).astype(np.int32) @ losses
    choices = costs.argmin(axis=1)
    # Flatten the (palette, ink) lookup to a single byte per pixel.
    offsets = (choices * len(colors)).astype(np.uint8)
    indices = tiles + offsets[:, None]
    return np.take(closest.T.ravel(), indices, mode="clip").reshape(-1, 8, 8), choices


def _reuse(tiles):
    # The lexicographically smallest flip is a canonical 128-bit tile key.
    keys = []
    for mode in range(4):
        t = _flip(tiles, mode).reshape(-1, 16, 4).astype(np.uint8)
        keys.append(
            (t[:, :, 0] << 6) | (t[:, :, 1] << 4) | (t[:, :, 2] << 2) | t[:, :, 3]
        )
    data = np.stack(keys, axis=1)
    consecutive = np.ascontiguousarray(data).view(">u8").reshape(-1, 4, 2)
    modes = np.lexsort((consecutive[:, :, 1], consecutive[:, :, 0]), axis=1)[:, 0]
    canonical = data[np.arange(len(tiles)), modes]
    unique, inv, counts = np.unique(
        canonical.view("V16").reshape(-1), return_inverse=True, return_counts=True
    )
    patterns = ((unique.view(np.uint8).reshape(-1, 16, 1) >> [6, 4, 2, 0]) & 3).astype(
        np.uint8
    )
    return patterns.reshape(-1, 8, 8), inv.reshape(-1), modes, counts


def project(world, index, actors=None, lens=0, *, originals=None):
    pixels, xy = indexed_render(world, index, actors, lens)
    from .refit import visible, crop_ink

    if originals is not None:
        pixels = crop_ink(pixels, visible(world, index, lens, xy))
        originals.append(pixels if index % 32 else None)
    colors = _colors(world)
    raw = colorize(pixels, colors)
    # Nearest RGB555 value, saturating at 31 instead of wrapping white.
    pal = (np.minimum(palettes(world), 248) + 4) & 248
    tiles, choices = _fit(pixels, colors, pal)
    patterns, ids, modes, counts = _reuse(tiles)
    return raw, xy, pal, patterns, ids, modes, counts, choices


def _reduce(patterns, ids, modes, counts, choices, pal, limit=240, pinned=0):
    """Merge least costly patterns first, never based on tile order alone."""
    n = len(patterns)
    if n <= limit:
        return patterns, ids, modes
    # Use the actual color error of the palettes that reference a pattern.
    # An int32 dot product avoids BLAS rounding differences across machines.
    deltas = pal[:, :, None, :].astype(np.int32) - pal[:, None, :, :]
    costs = ((deltas**2) * [3, 4, 2]).sum(axis=3).astype(np.int32)
    # Reduce matrix cost by finding the nearest candidates in Hamming space.
    # XOR both bit planes. A mismatch on either plane costs one pixel.
    if hasattr(np, "bitwise_count"):

        def plane(bit):
            packed = np.packbits(patterns.reshape(n, 64) & bit, axis=1)
            return packed.view(np.uint64).reshape(n)

        low, high = plane(1), plane(2)
        mismatches = (low[:, None] ^ low) | (high[:, None] ^ high)
        distance = np.bitwise_count(mismatches)
    else:
        distance = np.zeros((n, n), dtype=np.uint8)
        for k in range(64):
            col = patterns.reshape(n, -1)[:, k]
            distance += col[:, None] != col[None, :]
    np.fill_diagonal(distance, 64)
    rows = np.arange(n)
    shortlist = np.argsort(distance, axis=1, kind="stable")[:, :8]
    # A shared tile can appear under more than one palette.
    usage = np.bincount(ids * len(pal) + choices, minlength=n * len(pal))
    weight = usage.reshape(n, -1).astype(np.int64) @ costs.reshape(len(pal), 16)
    # Address each pair of colors in the 4 x 4 error table for its pattern.
    source = rows[:, None] * 16 + patterns.reshape(n, 64) * 4
    pairs = source[:, None, :] + patterns.reshape(n, 64)[shortlist]
    losses = np.take(weight, pairs, mode="clip").sum(axis=2)
    best = np.lexsort((shortlist, losses), axis=1)
    keep = np.ones(n, dtype=bool)
    lock = np.zeros(n, dtype=bool)
    lock[n - pinned :] = True
    order = np.argsort(losses.min(axis=1), kind="stable")
    remaining = n
    for i in order:
        if remaining <= limit:
            break
        if lock[i]:
            continue
        for target in shortlist[i, best[i]]:
            if keep[target]:
                keep[i] = False
                lock[target] = True
                remaining -= 1
                break
    if remaining > limit:
        # Extremely dense worlds can exhaust the shortlist. Preserve the
        # most referenced survivors, then refit all discarded patterns.
        candidates = np.flatnonzero(keep[: n - pinned])
        discard = np.argsort(counts[candidates], kind="stable")[: remaining - limit]
        keep[candidates[discard]] = False
    subset = patterns[keep]
    missing = ~keep[ids]
    remap = np.cumsum(keep) - 1
    mapped = remap[ids]
    flat = patterns[ids[missing]].reshape(-1, 64)
    groups = choices[missing]
    variants = np.concatenate([_flip(subset, i) for i in range(4)]).reshape(-1, 64)
    # Rank candidates by overlap for the final fit, then compare colors.
    candidate = np.eye(4, dtype=np.float32)[variants].reshape(len(variants), -1)
    for start in range(0, len(flat), 64):
        sl = slice(start, start + 64)
        source = flat[sl]
        matrix = (
            costs[groups[sl, None], source].reshape(len(source), -1).astype(np.float32)
        )
        # All RGB components are multiples of 8, so 1/64 scaling keeps sums
        # within the exact integer range of a 32-bit float.
        nearest = ((matrix / 64) @ candidate.T).argmin(axis=1)
        index = np.flatnonzero(missing)[sl]
        mapped[index] = nearest % limit
        modes[index] ^= nearest // limit
    return subset, mapped, modes


def pack_view(world, index, lens=0, *, originals=None):
    actors = bytearray(225)
    raw, xy, pal, patterns, ids, modes, counts, choices = project(
        world, index, actors, lens, originals=originals
    )
    before = len(patterns)
    patterns, ids, modes = _reduce(patterns, ids, modes, counts, choices, pal)
    attrs = choices | (modes << 5)
    page = index if lens in (0, 1, 2) else int(lens * 4)
    if world.get("cinema", {}).get("dive") and lens * 4 != int(lens * 4):
        from .cinema import DIVE_PAGE

        page = DIVE_PAGE[lens]
    data = bank_data(page, patterns, ids, attrs, xy, pal.reshape(-1, 3)) + actors
    # Decode from the binary payload, including CGB flip flags, before
    # computing metrics. The inspector sees the same tiles as the handheld.
    image = decode(data)
    error = np.asarray(ImageChops.difference(raw, image)).mean()
    stats = {"tiles": len(patterns), "unique": before, "error": round(float(error), 3)}
    return data, (image, xy), stats


def decode(data):
    p = np.frombuffer(data, dtype=np.uint8)
    planes = np.unpackbits(p[:3840].reshape(240, 8, 2, 1), axis=3)
    patterns = planes[:, :, 0] + 2 * planes[:, :, 1]
    ids = p[3840:4736] ^ 128
    attrs = p[4736:5632]
    pixels = patterns[ids]
    for mode in (1, 2):
        mask = (attrs & (mode << 5)) != 0
        pixels[mask] = _flip(pixels[mask], mode)
    indices = pixels + 4 * (attrs[:, None, None] & 7)
    palette = np.frombuffer(data[6082:6146], dtype="<u2")
    rgb = (((palette[:, None] >> [0, 5, 10]) & 31) * 8).astype("uint8")
    canvas = indices.reshape(28, 32, 8, 8).transpose(0, 2, 1, 3).reshape(224, 256)
    return colorize(canvas, rgb)


def _moving_fit(patterns, ids, modes, choices, pal, pinned, prefix):
    """Spend the prefix transferable slots where losing one costs the most."""
    n = len(patterns)
    free = n - pinned
    if free <= prefix:
        return patterns, ids, modes

    # Price every substitute, including all hardware flips. Charge a small
    # amount per changed pixel so low-contrast textures and edges survive.
    rgb = pal.astype(np.int32) // 8
    delta = abs(rgb[:, :, None, :] - rgb[:, None, :, :])
    costs = ((delta**2 + 3 * delta) * [3, 4, 2]).sum(axis=3) + 200 * delta.any(axis=3)
    # A bright pinprick on a dark cliff is costlier than the reverse.
    luma = rgb @ [3, 6, 1]
    rise = np.maximum(0, luma[:, None, :] - luma[:, :, None])
    costs += rise**2 // 16
    hot = ids < free
    uses, inverse, counts = np.unique(
        ids[hot] * 7 + choices[hot], return_inverse=True, return_counts=True
    )
    variants = np.concatenate([_flip(patterns, f) for f in range(4)]).reshape(-1, 64)
    pixels = variants[uses // 7]
    matrix = costs[uses[:, None] % 7, pixels].reshape(-1, 256).astype(np.float32)
    targets = np.eye(4, dtype=np.float32)[variants].reshape(-1, 256)
    # Each dot is <= 64 * (9 * (31**2 + 3*31) + 200 + 310**2//16), exact in float32.
    errors = (matrix @ targets.T).reshape(len(uses), 4, n)
    distance = errors.min(axis=1)
    # Count isolated pixels (at least three unlike neighbors). This score
    # is invariant under flipping. Discourage adding flecks to a quiet tile.
    edges = np.zeros_like(patterns)
    for axis in (1, 2):
        a = patterns.swapaxes(1, axis)
        b = edges.swapaxes(1, axis)
        changes = a[:, 1:] != a[:, :-1]
        b[:, 1:] += changes
        b[:, :-1] += changes
    flecks = (edges >= 3).sum(axis=(1, 2))
    distance += 900 * np.maximum(0, flecks - flecks[uses // 7, None])
    rows = np.arange(len(uses))

    # A formerly cheap substitute might now cover several other cells.
    # Its removal costs the difference to each cell's next-best choice.
    keep = np.ones(n, dtype=bool)
    # Only rows that lost one of their two best patterns need another
    # nearest-neighbor scan. Preserve first-index tie breaks throughout.
    best = distance.argmin(axis=1)
    first = distance[rows, best]
    distance[rows, best] = np.inf
    second = distance.argmin(axis=1)
    penalty = distance[rows, second] - first
    distance[rows, best] = first
    for _ in range(free - prefix):
        impact = np.bincount(best, weights=penalty * counts, minlength=n)
        impact[~keep] = np.inf
        drop = impact[:free].argmin()
        keep[drop] = False
        distance[:, drop] = np.inf
        affected = np.flatnonzero((best == drop) | (second == drop))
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

    flips = errors[rows, :, best].argmin(axis=1)
    mapped = np.cumsum(keep) - 1
    ids[hot] = mapped[best][inverse.reshape(-1)]
    modes[hot] ^= flips[inverse.reshape(-1)]
    ids[~hot] -= free - prefix
    return patterns[keep], ids, modes


def _common_patterns(counts, group, prefix, count):
    # Cardinal views transfer all 240 patterns. Every pinned pattern they
    # don't already use must fit into an unused slot at that stop.
    quarter = count // 4
    stops = [set(cells) for i, cells in group if not i % quarter]
    space = [240 - len(s) for s in stops]
    pins = []
    for tile in sorted(counts, key=lambda t: (-counts[t], t)):
        if all(room or tile in s for s, room in zip(stops, space)):
            pins.append(tile)
            for j, s in enumerate(stops):
                space[j] -= tile not in s
            if len(pins) == (240 - prefix):
                break
    # Every cardinal stop reloads the even page. Remaining slots can hold
    # tiles shared only by the two ends of a quarter turn. Both directions
    # must find the same bytes, even if an intermediate upload ran in full.
    slots = {tile: 239 - j for j, tile in enumerate(pins)}
    if stops and len(slots) < (240 - prefix):
        adjacent = set.union(*(stops[j - 1] & stops[j] for j in range(4)))
        for tile in sorted(adjacent - slots.keys(), key=lambda t: (-counts[t], t)):
            slots[tile] = 239 - len(slots)
            if len(slots) == (240 - prefix):
                break
    for i, cells in group:
        active = set(pins)
        if stops:
            j = (i % count) // quarter
            common = stops[j] if i % quarter == 0 else stops[j] & stops[(j + 1) % 4]
            active.update(common & slots.keys())
        fixed = sorted(active)
        yield i, cells, fixed, [slots[tile] for tile in fixed]


def smooth_turns(
    world,
    data,
    frames,
    stats,
    *,
    starts=(0, 128, 256),
    originals=None,
    count=128,
    prefix=124,
):
    """Accelerate follow-camera turns while preserving every cardinal view.

    Both VRAM pages keep a suffix of common patterns through a turn. The even
    page must fit every stop losslessly. The odd page is primed with the first
    step. Only the prefix-pattern prefix of a moving view needs to be transferred.
    """
    from .render import render

    quarter = count // 4
    result, images = list(data), list(frames)
    for start in starts:
        for parity in (0, 1):
            group, counts = [], Counter()
            for i in range(start + parity, start + count, 2):
                p = data[i]
                tiles = [p[k : k + 16] for k in range(0, 3840, 16)]
                cells = [tiles[k ^ 128] for k in p[3840:4736]]
                counts.update(set(cells))
                group.append((i, cells))
            for i, cells, pins, fixed in _common_patterns(counts, group, prefix, count):
                p = data[i]
                free = sorted(set(cells).difference(pins))
                slots = free + pins
                ids = {t: k for k, t in enumerate(slots)}
                ids = np.array([ids[t] for t in cells])
                bits = np.frombuffer(b"".join(slots), np.uint8).reshape(-1, 8, 2, 1)
                planes = np.unpackbits(bits, axis=3)
                patterns = planes[:, :, 0] + 2 * planes[:, :, 1]
                attrs = np.frombuffer(p[4736:5632], dtype=np.uint8)
                choices, modes = attrs & 7, ((attrs >> 5) & 3).astype(np.int64)
                ink = np.frombuffer(p[6082:6138], dtype="<u2")
                pal = (((ink[:, None] >> [0, 5, 10]) & 31) * 8).reshape(7, 4, 3)
                if i % quarter:
                    patterns, ids, modes = _moving_fit(
                        patterns, ids, modes, choices, pal, len(pins), prefix
                    )
                    if originals is not None:
                        from .refit import refine

                        ids, modes, choices = refine(
                            originals[i],
                            _colors(world),
                            pal,
                            patterns,
                            ids,
                            modes,
                            choices,
                        )
                # All moving cells outside the prefix-tile prefix must land
                # in their exact resident slot. Stops can fill any gaps.
                hot = len(patterns) - len(pins)
                available = sorted(set(range(240)).difference(fixed))
                order = np.array(available[:hot] + fixed)
                page = np.zeros((240, 8, 8), dtype=np.uint8)
                page[order] = patterns
                ids = order[ids]
                xy = frames[i][1]
                block = bytearray(
                    bank_data(
                        i, page, ids, choices | modes << 5, xy, pal.reshape(-1, 3)
                    )
                )
                if i % quarter:
                    block[4736] |= 16
                result[i] = bytes(block) + p[6146:]
                if i % quarter:
                    image = decode(result[i])
                    images[i] = image, xy
                    if originals is None:
                        raw, _ = render(world, i % count, lens=start // 128)
                    else:
                        raw = colorize(originals[i], _colors(world))
                    error = np.asarray(ImageChops.difference(raw, image)).mean()
                    stats[i].update(tiles=len(set(ids)), error=round(float(error), 3))
    return result, images
