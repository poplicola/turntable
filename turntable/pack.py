"""Palette fit, pattern reuse and reconstruction for CGB backgrounds."""

import numpy as np
from PIL import Image

from .cartridge import bank_data
from .render import palettes, render


def _flip(tiles, mode):
    return tiles[:, :: -1 if mode & 2 else 1, :: -1 if mode & 1 else 1]


def _fit(rgb, pal):
    # Rendering uses a compact set of colors. Price each swatch once and
    # aggregate error for an entire cell before picking its single palette.
    flat = rgb.astype(np.uint32)
    codes = (flat[:, :, 0] << 16) | (flat[:, :, 1] << 8) | flat[:, :, 2]
    keys, idx = np.unique(codes, return_inverse=True)
    colors = ((keys[:, None] >> [16, 8, 0]) & 255).astype(np.int32)
    tiles = idx.reshape(28, 8, 32, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    diff = colors[:, None, None, :] - pal.astype(np.int32)
    errors = ((diff**2) * [3, 4, 2]).sum(axis=-1)
    closest = errors.argmin(axis=-1)
    # A small area of a high-contrast accent carries more information than
    # another patch of midtone. Squared error protects those accents.
    costs = errors.min(axis=2)[tiles].sum(axis=1)
    choices = costs.argmin(axis=1)
    return closest[tiles, choices[:, None]].astype(np.uint8).reshape(-1, 8, 8), choices


def _reuse(tiles):
    # The lexicographically smallest flip is a canonical 128-bit tile key.
    keys = []
    for mode in range(4):
        t = _flip(tiles, mode).reshape(-1, 16, 4).astype(np.uint8)
        keys.append((t[:, :, 0] << 6) | (t[:, :, 1] << 4) | (t[:, :, 2] << 2) | t[:, :, 3])
    data = np.stack(keys, axis=1)
    consecutive = np.ascontiguousarray(data).view(">u8").reshape(-1, 4, 2)
    modes = np.lexsort((consecutive[:, :, 1], consecutive[:, :, 0]), axis=1)[:, 0]
    canonical = data[np.arange(len(tiles)), modes]
    unique, inv, counts = np.unique(
        canonical.view("V16").reshape(-1), return_inverse=True, return_counts=True
    )
    patterns = ((unique.view(np.uint8).reshape(-1, 16, 1) >> [6, 4, 2, 0]) & 3).astype(np.uint8)
    return patterns.reshape(-1, 8, 8), inv.reshape(-1), modes, counts


def project(world, index, actors=None, lens=0):
    raw, xy = render(world, index, actors, lens) if lens else render(world, index, actors)
    pal = np.asarray(palettes(world), dtype=np.uint8) & 248
    tiles, choices = _fit(np.asarray(raw), pal)
    patterns, ids, modes, counts = _reuse(tiles)
    return raw, xy, pal, patterns, ids, modes, counts, choices


def _reduce(patterns, ids, modes, counts, choices, pal, limit=240):
    """Merge least costly patterns first, never based on tile order alone."""
    n = len(patterns)
    if n <= limit:
        return patterns, ids, modes
    # Use the actual color error of the palettes that reference a pattern.
    # An int32 dot product avoids BLAS rounding differences across machines.
    deltas = pal[:, :, None, :].astype(np.int32) - pal[:, None, :, :]
    costs = ((deltas**2) * [3, 4, 2]).sum(axis=3).astype(np.int32)
    # Reduce matrix cost by finding the nearest candidates in Hamming space.
    # Four uint64 masks encode the 64 positions of each color in a pattern.
    masks = np.packbits(patterns.reshape(n, 1, 64) == np.arange(4)[None, :, None], axis=2)
    masks = masks.view(np.uint64).reshape(n, 4)
    equal = np.zeros((n, n), dtype=np.uint8)
    if hasattr(np, "bitwise_count"):
        for k in range(4):
            equal += np.bitwise_count(masks[:, None, k] & masks[None, :, k])
    else:
        for k in range(64):
            col = patterns.reshape(n, -1)[:, k]
            equal += col[:, None] == col[None, :]
    np.fill_diagonal(equal, 0)
    rows = np.arange(n)
    shortlist = np.argsort(-equal.astype(np.int16), axis=1, kind="stable")[:, :8]
    # A shared tile can appear under more than one palette.
    weight = np.zeros((n, 4, 4), dtype=np.int64)
    np.add.at(weight, ids, costs[choices])
    losses = weight[
        rows[:, None, None],
        patterns.reshape(n, 1, 64),
        patterns[shortlist].reshape(n, 8, 64),
    ].sum(axis=2)
    best = np.lexsort((shortlist, losses), axis=1)
    keep = np.ones(n, dtype=bool)
    lock = np.zeros(n, dtype=bool)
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
        keep[np.flatnonzero(keep)[np.argsort(counts[keep], kind="stable")[: remaining - limit]]] = (
            False
        )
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
        matrix = costs[groups[sl, None], source].reshape(len(source), -1).astype(np.float32)
        # All RGB components are multiples of 8, so 1/64 scaling keeps sums
        # within the exact integer range of a 32-bit float.
        nearest = ((matrix / 64) @ candidate.T).argmin(axis=1)
        index = np.flatnonzero(missing)[sl]
        mapped[index] = nearest % limit
        modes[index] ^= nearest // limit
    return subset, mapped, modes


def pack_view(world, index, lens=0):
    actors = bytearray(225)
    raw, xy, pal, patterns, ids, modes, counts, choices = project(world, index, actors, lens)
    before = len(patterns)
    patterns, ids, modes = _reduce(patterns, ids, modes, counts, choices, pal)
    attrs = choices | (modes << 5)
    page = index if lens in (0, 1, 2) else int(lens * 4)
    data = bank_data(page, patterns, ids, attrs, xy, pal.reshape(-1, 3)) + actors
    # Decode from the binary payload, including CGB flip flags, before
    # computing metrics. The inspector sees the same tiles as the handheld.
    image = decode(data)
    error = np.abs(np.asarray(raw).astype(np.int16) - np.asarray(image)).mean()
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
    canvas = rgb[indices.reshape(28, 32, 8, 8).transpose(0, 2, 1, 3).reshape(224, 256)]
    return Image.fromarray(canvas)
