"""Palette fit, pattern reuse and reconstruction for CGB backgrounds."""

from collections import Counter
from functools import lru_cache
from typing import NamedTuple

import numpy as np
from PIL import ImageChops

from .cartridge import bank_data
from .refit import (
    _tiles,
    basis,
    ground_fit,
    ground_points,
    moving_colors,
    residents,
    select,
    tile_keys,
)
from .render import _colors, colorize, indexed_render, palettes
from .world import cells as world_cells


def _flip(tiles, mode):
    return tiles[:, :: -1 if mode & 2 else 1, :: -1 if mode & 1 else 1]


@lru_cache(maxsize=32)
def _swatches(source, target):
    """Price the fixed source colors once per palette, across all bearings."""
    colors = np.frombuffer(source, np.uint8).reshape(-1, 1, 1, 3).astype(np.int32)
    pal = np.frombuffer(target, np.uint8).reshape(-1, 4, 3)
    errors = (((colors - pal) ** 2) * [3, 4, 2]).sum(axis=-1)
    return errors.argmin(axis=-1).astype(np.uint8), errors.min(axis=2).astype(np.int32)


def _fit(pixels, colors, pal, moving=False):
    tiles = _tiles(pixels) if pixels.shape == (224, 256) else pixels
    if moving:
        closest, losses, _ = moving_colors(colors.tobytes(), pal.tobytes())
    else:
        closest, losses = _swatches(colors.tobytes(), pal.tobytes())
    # Count each ink per cell, then price all seven palettes in one pass.
    # 64 pixels times 9*255**2 comfortably fits in a signed 32-bit sum.
    key = tiles + len(colors) * np.arange(len(tiles), dtype=np.int32)[:, None]
    counts = np.bincount(key.ravel(), minlength=len(tiles) * len(colors))
    costs = counts.reshape(len(tiles), -1).astype(np.int32) @ losses
    choices = costs.argmin(axis=1)
    # Flatten the (palette, ink) lookup to a single byte per pixel.
    offsets = (choices * len(colors)).astype(np.uint8)
    indices = tiles + offsets[:, None]
    return closest.T.ravel()[indices].reshape(-1, 8, 8), choices


_QUARTETS = ((np.arange(256, dtype=np.uint8)[:, None] >> [6, 4, 2, 0]) & 3).astype(
    np.uint8
)


def _reuse(tiles, repeat=None):
    # The lexicographically smallest flip is a canonical 128-bit tile key.
    keys = [tile_keys(_flip(tiles, mode)).reshape(-1, 16) for mode in range(4)]
    data = np.stack(keys, axis=1).astype(np.uint8)
    consecutive = np.ascontiguousarray(data).view(">u8").reshape(-1, 4, 2)
    modes = np.lexsort((consecutive[:, :, 1], consecutive[:, :, 0]), axis=1)[:, 0]
    canonical = data[np.arange(len(tiles)), modes]
    unique, inv = np.unique(canonical.view("V16").reshape(-1), return_inverse=True)
    patterns = np.take(_QUARTETS, unique.view(np.uint8), axis=0, mode="clip")
    ids = inv.reshape(-1)
    if repeat is not None:
        ids, modes = ids[repeat], modes[repeat]
    return patterns.reshape(-1, 8, 8), ids, modes, np.bincount(ids)


def project(
    world,
    index,
    actors=None,
    lens=0,
    *,
    originals=None,
    flags=None,
    defer=False,
    moving=False,
):
    pixels, xy = indexed_render(world, index, actors, lens, flags=flags)
    from .refit import crop_ink, visible

    if originals is not None:
        pixels = crop_ink(pixels, visible(world, index, lens, xy))
        originals.append(pixels if index % 32 or not lens else None)
    colors = _colors(world)
    raw = None if defer else colorize(pixels, colors)
    # Nearest RGB555 value, saturating at 31 instead of wrapping white.
    pal = (np.minimum(palettes(world, colors), 248) + 4) & 248
    # Sky, waves and unseen map cells repeat many identical 8x8 ink blocks.
    # Fit and orient each distinct block once, then restore map order before
    # counting references. Different ink blocks can become the same CHR.
    cells = _tiles(pixels)
    inks, inverse = np.unique(cells.view("V64").reshape(-1), return_inverse=True)
    inverse = inverse.reshape(-1)
    tiles, choices = _fit(inks.view(np.uint8).reshape(-1, 64), colors, pal, moving)
    patterns, ids, modes, counts = _reuse(tiles, inverse)
    choices = choices[inverse]
    return raw, xy, pal, patterns, ids, modes, counts, choices


class _Ground(NamedTuple):
    cells: list[bytes]
    modes: np.ndarray
    choices: np.ndarray
    pal: np.ndarray
    actors: bytes


def prepare_ground(world, index, originals):
    """Defer the first lossy merge until the resident dictionary is known."""
    actors = bytearray(225)
    _, xy, pal, patterns, ids, modes, _, choices = project(
        world, index, actors, originals=originals, defer=True, moving=True
    )
    planes = np.packbits(np.stack((patterns & 1, patterns >> 1), axis=2), axis=3)
    keys = planes.reshape(-1, 16).view("V16").ravel().tolist()
    cells = [keys[k] for k in ids.tolist()]
    draft = _Ground(cells, modes, choices, pal, bytes(actors))
    return draft, (None, xy), {"unique": len(patterns)}


@lru_cache(maxsize=1)
def _focus():
    # The 160x128 center is visible from the greatest number of anchors.
    # Still price every cell, including the edges of the free-pan survey.
    weights = np.ones((28, 32), np.int32)
    weights[4:20, 6:26] = 3
    return weights.ravel()


def _reduce(
    patterns,
    ids,
    modes,
    counts,
    choices,
    pal,
    limit=240,
    pinned=0,
    *,
    weights=None,
    shortlist_size=8,
):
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
    shortlist = np.argsort(distance, axis=1, kind="stable")[:, :shortlist_size]
    # A shared tile can appear under more than one palette.
    usage = np.bincount(
        ids * len(pal) + choices, weights=weights, minlength=n * len(pal)
    )
    weight = usage.reshape(n, -1).astype(np.int64) @ costs.reshape(len(pal), 16)
    # Address each pair of colors in the 4 x 4 error table for its pattern.
    source = rows[:, None] * 16 + patterns.reshape(n, 64) * 4
    pairs = source[:, None, :] + patterns.reshape(n, 64)[shortlist]
    losses = weight.ravel()[pairs].sum(axis=2)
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
    candidate = basis(variants)
    # All RGB components are multiples of 8. Scale the palette once to
    # keep sums within the exact integer range of a 32-bit float.
    lookup = costs.astype(np.float32) / 64
    indexes = np.flatnonzero(missing)
    for start in range(0, len(flat), 64):
        sl = slice(start, start + 64)
        source = flat[sl]
        matrix = lookup[groups[sl, None], source].reshape(len(source), -1)
        nearest = (matrix @ candidate.T).argmin(axis=1)
        index = indexes[sl]
        mapped[index] = nearest % limit
        modes[index] ^= nearest // limit
    return subset, mapped, modes


def pack_view(
    world, index, lens=0, *, originals=None, reserve=0, flags=None, defer=False
):
    actors = bytearray(225)
    raw, xy, pal, patterns, ids, modes, counts, choices = project(
        world, index, actors, lens, originals=originals, flags=flags, defer=defer
    )
    # A moving frame gets a second full-color fit after pinning, so
    # the cheap first pass can use a shorter neighbor list.
    priority = (
        _window(world, xy) if defer and not lens and len(patterns) > 240 else _focus()
    )
    before = len(patterns)
    patterns, ids, modes = _reduce(
        patterns,
        ids,
        modes,
        counts,
        choices,
        pal,
        240 - reserve,
        weights=priority,
        shortlist_size=3 if defer else 8,
    )
    attrs = choices | (modes << 5)
    page = index if lens in (0, 1, 2) else int(lens * 4)
    if world.get("cinema", {}).get("dive") and lens * 4 != int(lens * 4):
        from .cinema import DIVE_PAGE

        page = DIVE_PAGE[lens]
    data = bank_data(page, patterns, ids, attrs, xy, pal.reshape(-1, 3)) + actors
    if defer:
        # smooth_turns computes the preview and final statistics after it
        # assigns resident tiles. Avoid rendering the intermediate page.
        return data, (None, xy), {"unique": before}
    # Decode from the binary payload, including CGB flip flags, before
    # computing metrics. The inspector sees the same tiles as the handheld.
    image = decode(data)
    stats = {"tiles": len(patterns), "unique": before, "error": _error(raw, image)}
    return data, (image, xy), stats


def _error(raw, image):
    # Count every RGB byte. Even a full white/black difference sums to
    # 256 * 224 * 3 * 255, well within the exact range of uint32.
    delta = ImageChops.difference(raw, image).tobytes()
    total = np.frombuffer(delta, np.uint8).sum(dtype=np.uint32)
    return round(int(total) / len(delta), 3)


def packed_error(world, source, data):
    """Price the final displayed map, including reserved animated cells."""
    return _error(colorize(source, _colors(world)), decode(data))


def decode(data):
    p = np.frombuffer(data, dtype=np.uint8)
    patterns = _decode_patterns(p[:3840]).reshape(240, 8, 8)
    ids = p[3840:4736] ^ 128
    attrs = p[4736:5632]
    # Keep tile and flip as separate indices. A bad tile ID must still
    # fail rather than accidentally selecting the next row of variants.
    variants = np.stack([_flip(patterns, k) for k in range(4)])
    pixels = variants[(attrs >> 5) & 3, ids]
    indices = pixels + 4 * (attrs[:, None, None] & 7)
    palette = np.frombuffer(data[6082:6146], dtype="<u2")
    rgb = (((palette[:, None] >> [0, 5, 10]) & 31) * 8).astype("uint8")
    canvas = indices.reshape(28, 32, 8, 8).transpose(0, 2, 1, 3).reshape(224, 256)
    return colorize(canvas, rgb)


def _window(world, xy):
    anchors = ground_points(world)
    # Add one clipped viewport per walkable center. Prefix sums count how
    # many centers can see each tile, even at the extremes of the map.
    points = np.asarray(xy)[anchors].astype(int)
    x = (points[:, 0] - 80).clip(0, 96)
    y = (points[:, 1] - 72).clip(0, 96)
    left = x // 8
    right = (x + 167) // 8
    top = y // 8
    bottom = (y + 135) // 8
    base = np.zeros((29, 33), np.int32)
    np.add.at(base, (top, left), 1)
    np.add.at(base, (top, right), -1)
    np.add.at(base, (bottom, left), -1)
    np.add.at(base, (bottom, right), 1)
    counts = base.cumsum(0).cumsum(1)
    weights = 1 + counts[:28, :32] * 7 // len(anchors)
    # A distant treetop can be cheaper to discard than one bright pixel
    # of cliff. Include the whole silhouette and the eaves of nearby roofs.
    extents = {"^": (7, 28, 8), "T": (10, 37, 3), "H": (10, 26, 3), "#": (7, 23, 1)}
    for k, mark in enumerate(world_cells(world)):
        if mark not in "^HT#@*>+":
            continue
        u, v = map(int, xy[k])
        radius, height, bonus = extents.get(mark, (7, 11, 2))
        weights[
            max(0, (v - height) // 8) : (v + 4) // 8 + 1,
            max(0, (u - radius) // 8) : (u + radius) // 8 + 1,
        ] += bonus
    return weights.ravel()


def _moving_fit(patterns, ids, modes, choices, pal, pinned, prefix, weights):
    """Spend the prefix transferable slots where losing one costs the most."""
    n = len(patterns)
    free = n - pinned
    if free <= prefix:
        return patterns, ids, modes

    # Price every substitute, including all hardware flips. Charge a small
    # amount per changed pixel so low-contrast textures and edges survive.
    rgb = pal.astype(np.int32) // 8
    delta = abs(rgb[:, :, None, :] - rgb[:, None, :, :])
    costs = ((delta**2 + 16 * delta) * [3, 4, 2]).sum(axis=3)
    # A bright pinprick on a dark cliff is costlier than the reverse.
    luma = rgb @ [3, 6, 1]
    rise = np.maximum(0, luma[:, None, :] - luma[:, :, None])
    costs += rise**2 // 32
    # Restrict bright warm accents (typical paths and rooftops) from
    # bleeding into dark areas. Custom palettes still use their own RGBs.
    costs += ((rgb[:, :, 0] > 27) & (rgb[:, :, 1] < 26))[:, :, None] * (costs // 2)
    hot = ids < free
    uses, inverse = np.unique(ids[hot] * 7 + choices[hot], return_inverse=True)
    counts = np.bincount(inverse.reshape(-1), weights=weights[hot])
    variants = np.concatenate([_flip(patterns, f) for f in range(4)]).reshape(-1, 64)
    pixels = variants[uses // 7]
    matrix = costs[uses[:, None] % 7, pixels].reshape(-1, 256).astype(np.float32)
    targets = basis(variants)
    # Each dot is below 64 * (9 * (31**2 + 16*31) + 310**2//32) * 2,
    # exactly representable in float32.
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
    distance += 1200 * np.maximum(0, flecks - flecks[uses // 7, None])
    rows = np.arange(len(uses))

    keep, best = select(distance, free, prefix, counts, 4)
    flips = errors[rows, :, best].argmin(axis=1)
    mapped = np.cumsum(keep) - 1
    ids[hot] = mapped[best][inverse.reshape(-1)]
    modes[hot] ^= flips[inverse.reshape(-1)]
    ids[~hot] -= free - prefix
    return patterns[keep], ids, modes


@lru_cache(maxsize=1)
def _scanlines():
    # Each scanline stores the low bitplane first and the most significant
    # pixel on the left. Keep an explicit byte order for all hosts.
    bits = np.unpackbits(np.arange(256, dtype=np.uint8)[:, None], axis=1)
    return (2 * bits[:, None, :] + bits[None, :, :]).reshape(-1, 8)


def _decode_patterns(data):
    packed = np.frombuffer(data, "<u2")
    return np.take(_scanlines(), packed, axis=0, mode="clip").reshape(-1, 8, 8)


def _unpack(slots):
    return _decode_patterns(b"".join(slots))


def _residents(counts, group, capacity, data, windows):
    """Price common shapes by the palettes and viewports that use them."""
    if len(counts) <= capacity:
        return counts
    # Bound the distance table at 448 x 4 x 448 floats (just over 3 MiB).
    # Keep the exact counts as a deterministic tie breaker in slot assignment.
    keys = sorted(counts, key=lambda t: (-counts[t], t))[:448]
    n = len(keys)
    rank = {tile: k for k, tile in enumerate(keys)}
    uses = np.zeros((n, 7), np.int64)
    for i, cells in group:
        ids = np.array([rank.get(tile, n) for tile in cells])
        mask = ids < n
        np.add.at(uses, (ids[mask], data[i].choices[mask]), windows[i][mask])
    keep = residents(_unpack(keys), data[group[0][0]].pal, uses, capacity)
    return {key: counts[key] for key, selected in zip(keys, keep) if selected}


def _common_patterns(counts, group, prefix, count, reserve):
    # Cardinal views transfer all 240 patterns. Every pinned pattern they
    # don't already use must fit into an unused slot at that stop.
    quarter = count // 4
    stops = [set(cells) for i, cells in group if not i % quarter]
    space = [240 - reserve - len(s) for s in stops]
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
    reserve=0,
    extra=None,
    share=False,
    keep_previews=True,
):
    """Accelerate follow-camera turns while preserving every cardinal view.

    The odd page is primed on the first step. During interactive ground
    turns both pages can then reference the same resident patterns in VRAM
    bank 1. Other cameras keep independent dictionaries. Hidden map rows
    can buy moving ground views up to 16 additional local slots.
    """
    from .render import render

    quarter = count // 4
    result, images = list(data), list(frames)
    if not keep_previews:
        images = [(None, xy) for _, xy in frames]
    windows = {}
    scroll = None
    if isinstance(data[1], _Ground):
        # The camera can start a turn anywhere. Keep the entire panorama
        # stable and use the arrival view as a second screen-space reference.
        center = world_cells(world).index("@")
        scroll = np.stack([xy[center] for _, xy in frames[:count]]).astype(int)
        scroll = (scroll - (80, 72)).clip(0, 96)
    for start in starts:
        for parity in (0, 1):
            group, counts = [], Counter()
            indices = range(start + parity, start + count, 2)
            if share:
                # Stops and moving views form separate groups. Only the
                # latter compete for common dictionary space.
                indices = [
                    i
                    for i in range(start, start + count)
                    if bool(i % quarter) == bool(parity)
                ]
            for i in indices:
                p = data[i]
                if isinstance(p, _Ground):
                    cells = p.cells
                    windows[i] = _window(world, frames[i][1])
                else:
                    tiles = [p[k : k + 16] for k in range(0, 3840, 16)]
                    cells = [tiles[k ^ 128] for k in p[3840:4736]]
                counts.update(set(cells))
                group.append((i, cells))
            # Do not park a resident tile where the longest transfer can
            # overwrite it, including when traversing a sector in reverse.
            width = prefix + 16 if extra and any(extra) else prefix
            if share and parity and windows:
                counts = _residents(counts, group, 240 - width, data, windows)
            for i, cells, pins, fixed in _common_patterns(
                counts, group, width, count, reserve
            ):
                p = data[i]
                free = sorted(set(cells).difference(pins))
                slots = free + pins
                ids = {t: k for k, t in enumerate(slots)}
                ids = np.array([ids[t] for t in cells])
                patterns = _unpack(slots)
                if isinstance(p, _Ground):
                    pal, actors = p.pal, p.actors
                    patterns, ids, modes, choices = ground_fit(
                        (originals[i - 1], originals[i], originals[(i + 1) % count]),
                        _colors(world),
                        pal,
                        patterns,
                        ids,
                        p.modes,
                        p.choices,
                        len(pins),
                        prefix + extra[i],
                        windows[i],
                        scroll=(scroll[i - 1], scroll[i], scroll[(i + 1) % count]),
                    )
                else:
                    actors = p[6146:]
                    attrs = np.frombuffer(p[4736:5632], dtype=np.uint8)
                    choices, modes = attrs & 7, ((attrs >> 5) & 3).astype(np.int64)
                    ink = np.frombuffer(p[6082:6138], dtype="<u2")
                    pal = (((ink[:, None] >> [0, 5, 10]) & 31) * 8).reshape(7, 4, 3)
                    if i % quarter:
                        patterns, ids, modes = _moving_fit(
                            patterns,
                            ids,
                            modes,
                            choices,
                            pal,
                            len(pins),
                            prefix + (extra[i] if extra else 0),
                            _window(world, frames[i][1]) if extra else _focus(),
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
                if reserve and not i % quarter:
                    # The moving frame overwrites these slots every time,
                    # leaving the resident dictionary intact in both directions.
                    available = [
                        k for k in available if not prefix - reserve <= k < prefix
                    ]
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
                    if share and not i % 2:
                        # Hardware attribute bit 3 picks VRAM bank 1. The odd
                        # page retains its common dictionary throughout a turn.
                        attr = np.frombuffer(block, np.uint8, 896, 4736)
                        attr[ids >= width] |= 8
                        attr[1] |= (
                            16  # Hardware ignores bit 4. The ROM inspector uses it.
                        )
                result[i] = bytes(block) + actors
                if i % quarter:
                    image = decode(result[i])
                    if keep_previews:
                        images[i] = image, xy
                    if originals is None:
                        raw, _ = render(world, i % count, lens=start // 128)
                    else:
                        raw = colorize(originals[i], _colors(world))
                    stats[i].update(tiles=len(set(ids)), error=_error(raw, image))
    return result, images
