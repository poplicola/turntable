"""Render tiny perspective stages. Every angle is quantized before it goes into ROM."""

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from orbit128.pack import _flip, _reduce, _reuse, _swatches

# horizon, far landscape, sea, foundation, floor, alternate, detail
INK = {
    "vault": [
        "140f28 342452 533d79 ffc983",
        "140f28 211936 4d355e ad6379",
        "140f28 201f42 3f4376 7f6b9f",
        "140f28 352848 694565 ad6379",
        "221733 675478 a28aa0 e0c2b8",
        "221733 38576e 5f8697 9cded6",
        "140f28 654064 af6b71 f7c886",
    ],
    "golf": [
        "3078a5 6eb3d3 b9e0d7 fff2cc",
        "2b5879 3f8ba9 77baad bde4bb",
        "244459 387e98 50b7be 98e2d7",
        "26334b 814451 c16e52 f0b866",
        "224651 3d7c55 77b952 c9e86c",
        "224651 4c965a 99cf54 e3f484",
        "30334b 7e5349 e2ad64 f8df91",
    ],
    "flight": [
        "4a3f91 bd6096 fa9074 ffd990",
        "4e4078 805698 d67196 ffc286",
        "345389 4a80b6 79b9d4 f9e5bf",
        "2e284f 764069 ac5e79 e69477",
        "234663 4e8676 88c87f f1da86",
        "234663 77917b c69c78 f7cf85",
        "3d2a5b 634d82 a38aca f7dbba",
    ],
    "tactics": [
        "2c1c40 95394e e96c44 ffc763",
        "291c3d 52243a a84a45 e89b56",
        "271b39 632438 d04c2f fcb647",
        "231930 45253a 81394e c95b49",
        "231930 613445 a96159 f29867",
        "231930 583049 934960 b6797a",
        "231930 a8504d ef9a5e fce999",
    ],
    "slide": [
        "143156 22557e 4193b2 7bebcf",
        "132b54 385486 5c99be c4f3ef",
        "142b57 24507b 3988a5 8dd8d5",
        "1d2c55 37547f 467fb5 7ac3d1",
        "213b62 557bb1 9badcb cfdce5",
        "18496f 3b98bf 8adee9 f1fff7",
        "182e54 714970 e47f60 ffc076",
    ],
}
STEPS = 64


def palette(mode, stage, place=None):
    from .places import INK as places
    pal = np.array(
        [
            [[int(col[j : j + 2], 16) for j in (0, 2, 4)] for col in row.split()]
            for row in (places[place] if place else INK[mode])
        ],
        int,
    )
    if stage:
        weights = ([1, 0.94, 0.91], [0.85, 0.86, 1.04])[stage % 2]
        pal = (pal * weights).astype(int)
    return np.clip((pal + 4) // 8, 0, 31).astype(np.uint8) * 8


def sky(d, mode, n):
    d.rectangle((0, 0, 159, 111), fill=9)
    d.rectangle((0, 0, 159, 22), fill=1 if mode in ("flight", "golf") else 0)
    shift = n * 5
    for j in range(40):
        x = (j * 73 - shift // 2) % 160
        y = (j * j * 23 + 5 * j + 1) % 20
        if mode in ("vault", "slide", "tactics"):
            d.point((x, y), 3 if j % 3 == 0 else 2)
        elif j % 5 == 0:
            d.line((x, y, x + j % 13 + 4, y), 2)
    if mode == "slide":
        for x in range(160):
            y = round(5 + 3 * math.sin((x + shift) * math.pi / 40))
            d.line((x, y, x, y + 3), 1)
            if x % 4:
                d.line((x, y + 3, x, y + 4), 2)
    x = (120 - shift + 10) % 160 - 10
    d.ellipse((x - 6, 3, x + 6, 15), 3)
    if mode in ("vault", "slide"):
        d.ellipse((x - 9, 1, x + 2, 12), 0)
    for j in range(13):
        x = (j * 27 - shift) % 320 - 12
        h = 5 + j * 11 % 12
        d.polygon(((x - 17, 22), (x - 5, 22 - h // 2), (x, 22 - h), (x + 14, 22)), 6)
        d.polygon(((x, 22 - h), (x + 15, 22), (x + 4, 22)), 5)
        if mode in ("golf", "slide"):
            d.polygon(((x - 4, 26 - h), (x, 22 - h), (x + 5, 28 - h), (x, 26 - h)), 7)
    if mode in ("vault", "tactics"):
        for j in range(20):
            x = (j * 31 - shift * 2) % 320 - 6
            y = 10 + j * 7 % 10
            d.rectangle((x, y, x + 6, 22), 4)
            d.polygon(((x - 1, y), (x + 3, y - 6), (x + 7, y)), 5)
            d.line((x + 2, y + 3, x + 2, y + 5), 7)
    d.line((0, 22, 159, 22), 10)
    for j in range(48):
        x = (j * 97 - shift * 2) % 160
        y = 25 + (j * j * 7 + 41 * j) % 86
        d.line((x, y, x + 2 + j % 7, y), 11 if j % 8 == 0 else 10)
    if mode == "vault":
        for j in range(22):
            x = (j * 47 - shift * 2) % 160
            y = 24 + j * 29 % 86
            d.point((x, y), 11)


@lru_cache(maxsize=STEPS)
def _backdrop(mode, n, place=None):
    from .places import draw
    canvas = Image.new("L", (160, 112))
    if place:
        draw(ImageDraw.Draw(canvas), place, n)
    else:
        sky(ImageDraw.Draw(canvas), mode, n)
    return canvas


@lru_cache(maxsize=STEPS)
def _angle(n):
    angle = n * 2 * math.pi / STEPS
    c, t = math.cos(angle), math.sin(angle)

    def project(x, z, y):
        u = x * c - z * t
        v = x * t + z * c
        k = 1 / (1 - v * 0.029)
        return round(80 + u * 16.35 * k), round(54 + (v * 9.55 - y * 5) * k)

    # At most 49 cells at a handful of heights. Bound this per angle.
    @lru_cache(maxsize=384)
    def ring(x, z, h, r=0.5):
        return (
            project(x - r, z - r, h),
            project(x + r, z - r, h),
            project(x + r, z + r, h),
            project(x - r, z + r, h),
        )

    # Preserve tie breaks by x then z, including cardinal views.
    order = sorted((x * t + z * c, x, z) for x in range(-3, 4) for z in range(-3, 4))
    sides = [
        (j, dx, dz)
        for j, (dx, dz) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0)))
        if dx * t + dz * c > 1e-7
    ]
    return project, ring, order, sides


@lru_cache(maxsize=16)
def _levels(grid):
    # The extra column and row are the off-board neighbors in both
    # directions: index -1 and index 7 refer to the same border.
    return [
        [
            2.3 if ch == "#" else -4 if ch == "~" else int(ch) if ch.isdigit() else 0
            for ch in row
        ]
        + [-4]
        for row in grid
    ] + [[-4] * 8]


def scene(mode, st, s, n):
    canvas = _backdrop(mode, n, s.get("place")).copy()
    d = ImageDraw.Draw(canvas)
    project, ring, order, sides = _angle(n)
    grid = s["terrain"]
    levels = _levels(tuple(grid))
    xy = []
    for z in range(7):
        for x in range(7):
            xy.extend(project(x - 3, z - 3, max(levels[z][x], 0)))
    for _, u, v in order:
        x, z = u + 3, v + 3
        ch = grid[z][x]
        h = levels[z][x]
        if ch == "~":
            continue
        top = ring(u, v, h)
        for j, dx, dz in sides:
            adj = levels[z + dz][x + dx]
            if adj >= h:
                continue
            h2 = max(adj, -2.3)
            low = ring(u, v, h2)
            k = (j + 1) % 4
            tint = 13 + (1 if j in (0, 3) else 0)
            d.polygon((top[j], top[k], low[k], low[j]), tint, 12)
            if h - h2 > 1.7:
                cut = ring(u, v, h - 0.9)
                d.line((cut[j], cut[k]), 12)
                d.line((low[j], low[k]), 12)
                d.line((cut[j], low[j]), 12)
                if s.get("place")=="haunted" and j in (0,3):
                    d.line((top[j],cut[j]),15)
                if (x + z) % 2:
                    d.point(((low[j][0] + low[k][0]) // 2, low[j][1] - 2), 15)
        base = 20 if ch == "=" or (mode != "slide" and (x + z) % 2) else 16
        d.polygon(top, base + 2, base + 1)
        d.line((top[3], top[0], top[1]), base + 3)
        if ch == "#":
            d.polygon(top, 25, 24)
            d.polygon(ring(u, v, h + 0.15, 0.32), 26, 24)
            d.line((top[3], top[0], top[1]), 27)
        elif ch == "=":
            d.line((project(u - 0.22, v + 0.18, h), project(u + 0.14, v - 0.18, h)), 23)
            d.line((project(u + 0.07, v + 0.22, h), project(u + 0.27, v + 0.02, h)), 23)
        elif (x * 5 + z) % 3 == 1:
            d.line(
                (project(u - 0.21, v + 0.18, h), project(u - 0.05, v + 0.18, h)),
                base + 1,
            )
            d.point(project(u + 0.09, v + 0.09, h), base + 3)
    return np.asarray(canvas), bytes(xy)


# Only the 20 visible columns travel. Static tiles reside once in VRAM
# bank 1 and both background maps refer to them. Bank 0 holds the font.
LOCAL = 214
COMMON = 42


def quantize(pixels, pal):
    colors = pal.reshape(-1, 3)
    closest, losses = _swatches(colors.tobytes(), pal.tobytes())
    tiles = pixels.reshape(14, 8, 20, 8).transpose(0, 2, 1, 3).reshape(280, 64)
    # Sum the 28 ink counts per cell instead of expanding seven costs
    # per pixel. Even 64 * 9 * 255**2 fits in a signed int32.
    keys = tiles + len(colors) * np.arange(280, dtype=np.int32)[:, None]
    counts = np.bincount(keys.ravel(), minlength=280 * len(colors))
    costs = counts.reshape(280, -1).astype(np.int32) @ losses
    which = costs.argmin(axis=1)
    offsets = (which * len(colors)).astype(np.uint8)
    ink = np.take(closest.T.ravel(), tiles + offsets[:, None], mode="clip").reshape(
        -1, 8, 8
    )
    pats, ids, flips, counts = _reuse(ink)
    return pats, ids, flips, counts, which


def planes(pats):
    return np.packbits(np.stack([pats & 1, pats >> 1], axis=2), axis=3).tobytes()


def _keys(pats):
    # Opaque 64-byte records preserve trailing zeroes and the exact
    # encounter order needed to break ties in the shared dictionary.
    return pats.reshape(-1, 64).view("V64").ravel().tolist()


def encode(view, pal, n, xy, atlas, keys=None):
    pats, ids, flips, counts, which = view
    if keys is None:
        keys = _keys(pats)
    shared = np.array([atlas.get(key, -1) for key in keys])
    unique = shared < 0
    constant = shared[ids]
    local = constant < 0
    loc = pats[unique]
    excess = max(0, len(loc) - LOCAL)
    alias = np.cumsum(unique) - 1
    # Most views fit. Only make copies for the over-budget merge.
    if not excess:
        names = np.where(local, alias[ids], constant + LOCAL)
        orient = flips
    else:
        # Preserve common tiles, merge only uncommon patterns.
        loc, pick, modes = _reduce(
            loc,
            alias[ids[local]],
            flips[local],
            counts[unique],
            which[local],
            pal,
            limit=LOCAL,
        )
        names = np.where(local, 0, constant + LOCAL)
        names[local] = pick
        orient = flips.copy()
        orient[local] = modes
    attrs = which | (orient << 5) | (np.where(local, n & 1, 1) << 3)
    data = (
        planes(loc).ljust(LOCAL * 16, b"\0")
        + np.uint8(names ^ 128).tobytes()
        + np.uint8(attrs).tobytes()
        + xy.ljust(110, b"\0")
        + bytes([len(loc), 0])
    )
    assert len(data) == 4096
    return data, excess


def pack_stage(mode, k, board):
    from collections import Counter

    pal = palette(mode, k, board.get("place"))
    views = []
    freq = Counter()
    for n in range(STEPS):
        pix, xy = scene(mode, k, board, n)
        q = quantize(pix, pal)
        keys = _keys(q[0])
        views.append((q, xy, keys))
        freq.update(keys)
    atlas = {key: i for i, (key, _) in enumerate(freq.most_common(COMMON))}
    shared = planes(np.frombuffer(b"".join(atlas), np.uint8).reshape(-1, 8, 8)).ljust(
        16 * COMMON, b"\0"
    )
    payload = bytearray(shared)
    for n, (q, xy, keys) in enumerate(views):
        data, _ = encode(q, pal, n, xy, atlas, keys)
        payload.extend(data)
    return bytes(payload)


def decode(data, pal, shared):
    raw = np.frombuffer(data, np.uint8)
    f = np.unpackbits(
        np.frombuffer(data[:3424] + shared, np.uint8).reshape(256, 8, 2, 1), axis=3
    )
    ids = raw[3424:3704] ^ 128
    attrs = raw[3704:3984]
    tiles = f[ids, :, 0] + 2 * f[ids, :, 1]
    for j in (1, 2):
        mask = (attrs & (j << 5)) != 0
        tiles[mask] = _flip(tiles[mask], j)
    indices = tiles + (attrs[:, None, None] & 7) * 4
    return Image.fromarray(
        pal.reshape(-1, 3)[
            indices.reshape(14, 20, 8, 8).transpose(0, 2, 1, 3).reshape(112, 160)
        ]
    )
