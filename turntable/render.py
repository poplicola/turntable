"""Orthographic and perspective terrain projection for the Turntable compiler.

The ground, coast, paths, and cast shadows all share a world-space texture.
Each height is a separate slice. The camera samples those slices back to
front, then draws solid landmarks and the sprite-like pines in depth order.
No raster assets or fonts are required.
"""

from functools import lru_cache
from math import cos, pi, sin
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageDraw

(
    _INK,
    _DEEP,
    _WATER,
    _SURF,
    _ROCK,
    _TREE,
    _SHADE,
    _GRASS,
    _SUN,
    _PATH,
    _LIGHT,
    _WOOD,
    _ROOF,
) = range(13)
_SWATCHES = {
    "orbit": "0c0d29 343566 0c0d29 5b6ba4 45457c 262650 656997 8992bf ffda97 63f7ed fbfbea ae456f ff825f",
    "meadow": (
        "172338 165592 208acd 70e4ed 636285 126165 43a554 93d34c e0f08a f0b45b fff2b1 9d4343 f86a3e"
    ),
    "frost": (
        "1f2049 343887 486bc0 62d8fc 665893 2d5990 789edb c1eefb fffff2 9994ca fff1c0 a23263 fa5773"
    ),
    "ember": (
        "27152e 9c2348 ee4624 ffd65e 544169 3b244b 77375f b26682 f0a684 ffb344 ffe9b4 12605f 4fe6a7"
    ),
}
_OVERRIDE = {
    "water": _WATER,
    "grass": _GRASS,
    "path": _PATH,
    "tree": _TREE,
    "rock": _ROCK,
    "roof": _ROOF,
}
# Palette groups fitted to the surface colors that share a tile across
# example maps. An outline in both roof groups keeps the towers readable
# as they pass from grass to water. The eighth palette belongs to the HUD.
_COMMON = [
    [_DEEP, _WATER, _SURF, _LIGHT],
    [_WATER, _SURF, _ROCK, _GRASS],
    [_INK, _TREE, _SHADE, _GRASS],
    [_INK, _ROCK, _GRASS, _PATH],
]
_GROUPS = {
    "orbit": [
        [_WATER, _WOOD, _ROOF, _SUN],
        [_WATER, _DEEP, _SURF, _LIGHT],
        [_WATER, _TREE, _ROCK, _GRASS],
        [_INK, _ROCK, _GRASS, _PATH],
        [_INK, _GRASS, _LIGHT, _ROOF],
        [_INK, _TREE, _SHADE, _GRASS],
        [_INK, _ROCK, _PATH, _LIGHT],
    ],
    "meadow": _COMMON
    + [
        [_INK, _GRASS, _LIGHT, _ROOF],
        [_INK, _WATER, _TREE, _GRASS],
        [_INK, _WATER, _WOOD, _ROOF],
    ],
    "frost": _COMMON
    + [
        [_INK, _WATER, _GRASS, _ROOF],
        [_INK, _WATER, _SURF, _GRASS],
        [_INK, _GRASS, _WOOD, _ROOF],
    ],
    "ember": _COMMON
    + [
        [_INK, _SHADE, _GRASS, _SUN],
        [_INK, _WATER, _SURF, _ROCK],
        [_INK, _WATER, _WOOD, _ROOF],
    ],
}


def _colors(world):
    colors = _SWATCHES[world["theme"]].split()
    for name, value in world.get("colors", {}).items():
        colors[_OVERRIDE[name]] = value.lstrip("#")
    return np.array([list(bytes.fromhex(s)) for s in colors], dtype=np.uint8)


def palettes(world):
    """Seven suggested CGB background palettes as RGB888."""
    groups = _GROUPS[world["theme"]]
    if world.get("camera") == "perspective" and world["theme"] != "orbit":
        groups = groups[:5] + [
            [_INK, _TREE, _DEEP, _LIGHT],
            [_INK, _WATER, _WOOD, _ROOF],
        ]
    return _colors(world)[groups]


# Rounded corners on exposed land, square corners where adjoining cells meet.
_UNIT = 24
_SIZE = 15 * _UNIT


def _patch(draw, x, z, reach, links, color):
    u, v = x * _UNIT + 12, z * _UNIT + 12
    draw.rounded_rectangle((u - reach, v - reach, u + reach, v + reach), reach // 2, color)
    north, east, south, west = links
    if north:
        draw.rectangle((u - reach, v - 12, u + reach, v), color)
    if east:
        draw.rectangle((u, v - reach, u + 12, v + reach), color)
    if south:
        draw.rectangle((u - reach, v, u + reach, v + 12), color)
    if west:
        draw.rectangle((u - 12, v - reach, u, v + reach), color)


def _value(grid, x, z):
    return grid[z][x] if 0 <= x < 15 and 0 <= z < 15 else "~"


def _adjacent(x, z):
    return ((x, z - 1), (x + 1, z), (x, z + 1), (x - 1, z))


@lru_cache(maxsize=4)
def _texture(grid, heights, theme):
    """Cache each texture and its squared radius. 255 means empty space."""
    upper = [[-1 if c in "~+" else int(h) for c, h in zip(row, hr)] for row, hr in zip(grid, heights)]
    surfaces = []
    for level in range(max(map(max, upper)) + 1):
        terrain = Image.new("L", (_SIZE, _SIZE), 255)
        paint = ImageDraw.Draw(terrain)
        radius2 = 0
        edge = 13 / _UNIT
        for z, row in enumerate(upper):
            for x, h in enumerate(row):
                if h < level:
                    continue
                # Bound each patch by its far corner plus one texture pixel
                # for rounding. This disk bounds the slice at every bearing.
                radius2 = max(radius2, (abs(x - 7) + edge) ** 2 + (abs(z - 7) + edge) ** 2)
                links = [
                    0 <= u < 15 and 0 <= v < 15 and upper[v][u] >= level for u, v in _adjacent(x, z)
                ]
                _patch(paint, x, z, 12, links, _GRASS)
        mask = terrain.copy()
        # Map-anchored tufts and daisies, fixed in map space across views.
        for z, row in enumerate(grid):
            for x, c in enumerate(row):
                u, v = x * _UNIT + 12, z * _UNIT + 12
                if c == ".":
                    seed = (x * 31 + z * 29 + x * z * 5 + (x + z) ** 2) % 17
                    u += seed - 8
                    v += (seed * 5) % 13 - 6
                    if theme == "orbit":
                        if seed < 10:
                            # Shallow craters on the lunar surface.
                            paint.ellipse((u - 8, v - 3, u + 8, v + 6), _SHADE)
                            paint.ellipse((u - 6, v - 3, u + 6, v + 5), _ROCK)
                            paint.rectangle((u + 6, v - 6, u + 8, v - 4), _SHADE)
                    elif theme == "ember":
                        if seed < 9:
                            paint.line(
                                [
                                    (u - 6, v - 4),
                                    (u, v),
                                    (u - 2, v + 4),
                                    (u + 4, v + 5),
                                ],
                                _SHADE,
                                2,
                            )
                            paint.line([(u + 2, v - 5), (u, v)], _SHADE, 2)
                            paint.rectangle((u - 3, v - 3, u, v), _SUN)
                        elif seed > 13:
                            paint.rectangle((u, v, u + 2, v + 2), _LIGHT)
                    elif theme == "frost":
                        if seed < 5:
                            paint.line((u - 4, v, u + 4, v), _SUN, 2)
                            paint.line((u, v - 5, u, v + 5), _SUN, 2)
                        elif seed <= 10:
                            paint.ellipse((u - 6, v - 1, u + 6, v + 2), _SHADE)
                            paint.ellipse((u - 4, v - 4, u + 6, v + 1), _SUN)
                    elif seed < 7:
                        paint.polygon(
                            [
                                (u - 5, v - 4),
                                (u, v - 1),
                                (u + 4, v - 6),
                                (u + 2, v + 2),
                                (u - 2, v + 2),
                            ],
                            _SHADE,
                        )
                        paint.rectangle((u - 1, v - 6, u + 2, v - 3), _LIGHT if seed <= 2 else _SUN)
                    elif seed < 13:
                        paint.ellipse((u - 6, v - 3, u + 5, v + 2), _SUN)
                        paint.rectangle((u + 6, v - 5, u + 9, v - 3), _SUN)
                elif c in "=@*>":
                    connections = "=+@*H>T" if c == "=" else "=+"
                    links = [_value(grid, a, b) in connections for a, b in _adjacent(x, z)]
                    if c != "=" and not any(links):
                        continue
                    _patch(paint, x, z, 8, links, _PATH)
                    if (3 * x + z) % 5 < 2:
                        paint.line((u - 5, v - 2, u - 2, v - 2), _LIGHT, 2)
                        paint.point((u + 4, v + 2), _LIGHT)
        for z, row in enumerate(grid):
            for x, c in enumerate(row):
                if c not in "^#TH" or upper[z][x] != level:
                    continue
                u, v = x * _UNIT + 12, z * _UNIT + 12
                extent = {"^": 19, "#": 13, "H": 22, "T": 26}[c]
                paint.ellipse((u - 9, v - 7, u + extent, v + 13), _SHADE)
        surfaces.append((np.where(np.asarray(mask) != 255, np.asarray(terrain), 255), radius2))
    return surfaces


def _enlarge(a):
    """One-screen-pixel neighbourhood without wraparound."""
    b = a.copy()
    b[1:] |= a[:-1]
    b[:-1] |= a[1:]
    b[:, 1:] |= a[:, :-1]
    b[:, :-1] |= a[:, 1:]
    return b


def _down(a, count):
    result = np.zeros_like(a)
    result[count:] = a[:-count]
    return result


class _Lens(NamedTuple):
    distance: float
    width: float
    depth: float
    rise: float
    baseline: float
    sky: float


# Ground, survey and sky. The camera pulls away, tilts down and sees more
# of the map. Frame the high view inside the 160 x 128 playfield at (48,32).
# Keep these projection parameters in sync with terrain.js.
_LENSES = (
    _Lens(18, 12, 6, 6, 94, 0),
    _Lens(25, 9, 5.75, 4.25, 96, 2),
    _Lens(36, 6.75, 4.875, 2.625, 97, 4),
)


def _lens(level):
    if not 0 <= level <= 2:
        raise ValueError("Lens must be between 0 and 2")
    i = int(level)
    if i == level:
        return _LENSES[i]
    # Interpolate the camera, then reproject terrain and landmarks for each
    # step of the approach. Interpolating finished pixels loses the parallax.
    return _Lens(*(a + (b - a) * (level - i) for a, b in zip(_LENSES[i], _LENSES[i + 1])))


def _ground(grid, heights, c, s, theme, perspective=False, shift=0, view=_LENSES[0]):
    yy, xx = np.indices((224, 256), dtype=np.int16)
    pixels = np.full(xx.shape, _WATER, np.uint8)
    # Sparse wavelets use a regular tile rhythm to save background patterns.
    col = (xx + (yy // 16) * 24) % 56
    row = yy % 16
    if theme == "orbit":
        _starfield(pixels, shift)
    elif theme == "ember":
        pixels[(row == 5) & (col < 7)] = _DEEP
        pixels[(row == 4) & (col < 4) & (col > 0)] = _DEEP
        pixels[(row == 6) & (col < 5)] = _SURF
        pixels[(row == 12) & (col == 36)] = _LIGHT
        pixels[(row == 13) & (col >= 33) & (col <= 37)] = _SURF
    elif theme == "frost":
        pixels[(row == 5) & (col < 7)] = _DEEP
        pixels[(row == 4) & (col < 5)] = _SURF
        pixels[(row == 3) & (col == 2)] = _LIGHT
        pixels[(row == 14) & (col == 35)] = _SURF
    else:
        pixels[(row == 5) & (col < 6)] = _DEEP
        pixels[(row == 6) & (col < 3)] = _SURF
        pixels[(yy % 32 == 13) & (col == 33)] = _SURF
    if perspective:
        if theme != "orbit":
            _horizon(pixels, shift, round(view.sky))
        return _relief(grid, heights, c, s, theme, pixels, xx, yy, view)
    across = (xx - 128) * 2
    for h, (texture, _) in enumerate(_texture(grid, heights, theme)):
        along = (yy - 112 + 4 * h) * 3
        u = np.rint(180 + c * across + s * along).astype(int)
        v = np.rint(180 - s * across + c * along).astype(int)
        top = texture[v.clip(0, _SIZE - 1), u.clip(0, _SIZE - 1)]
        land = (top != 255) & (u >= 0) & (v >= 0) & (u < _SIZE) & (v < _SIZE)
        face = _down(land, 1) | _down(land, 2)
        if h:
            face |= _down(land, 3) | _down(land, 4)
        elif theme == "orbit":
            _keels(pixels, land)
        else:
            # A two pixel seawall keeps narrow inlets open even at low angles.
            foam = _enlarge(land | face)
            pixels[foam] = _SURF
        pixels[face] = _ROCK
        # Stairs through a terrace, aligned to the trail.
        if h:
            steps = (top == _PATH) & np.roll(pixels == _PATH, -4, axis=0)
            pixels[face & ~_down(land, 1) & ~_down(land, 2)] = _INK
            for d in (1, 3):
                pixels[face & _down(steps, d)] = _PATH
        pixels[land] = top[land]
    return pixels


def _starfield(pixels, shift):
    # A distant sky repeats twice, two planets pass behind it, and near stars
    # complete two wraps per orbit. All three layers close at the seam.
    for j in range(14):
        for i in range(8):
            n = (i * 19 + j * 29 + i * j * 5) % 41
            x = (i * 16 + (n * 5) % 16 + shift // 4) % 128
            y = j * 16 + (n * 11) % 16
            pixels[y, x::128] = _SURF if n < 15 else _DEEP
    for j in range(30):
        x = (j * 99 + 53 + shift) % 256
        y = (j * 73 + 32) % 218 + 3
        if j % 5 == 0:
            pixels[y - 2 : y + 3, x] = _SURF
            pixels[y, [(x - 1) % 256, (x + 1) % 256]] = _SURF
        pixels[y, x] = _LIGHT

    # A ring passes behind the far hemisphere and over the near one.
    yy, xx = np.indices((53, 83))
    u, v = xx - 41, yy - 26
    radius = u * u + v * v
    lat = v + u // 5 + u * u // 135
    band = np.select(
        [lat < -13, lat < -9, lat < -6, lat < 0, lat < 4, lat < 10, lat < 13],
        [_SUN, _ROOF, _SUN, _ROOF, _WOOD, _ROOF, _SUN],
        _WOOD,
    )
    shade = (u + 9) ** 2 + (v + 7) ** 2 > 22**2
    body = np.where(shade, np.where(band == _SUN, _ROOF, _WOOD), band)
    tilt = 4 * v - u
    ring = u * u + tilt * tilt
    track = (ring >= 30**2) & (ring <= 39**2) & ((radius > 21**2) | (tilt >= 0))
    x = (xx + 86 + shift) % 512
    y = yy + 20
    valid = x < 256
    x, y, track, ring, radius, body = (a[valid] for a in (x, y, track, ring, radius, body))
    pixels[y, x] = np.where(
        track,
        np.where((ring >= 35**2) & (ring < 37**2), _WOOD, _SUN),
        np.where(radius <= 21**2, body, pixels[y, x]),
    )
    # The opposite hemisphere frames a second, cold moon.
    yy, xx = np.indices((35, 35))
    x = (xx + 360 + shift) % 512
    y = yy + 26
    u, v = xx - 17, yy - 17
    mask = (x < 256) & (u * u + v * v <= 16**2)
    crater = (
        ((u + 8) ** 2 + (v + 3) ** 2 <= 8)
        | ((u - 4) ** 2 + (v + 2) ** 2 <= 12)
        | ((u + 3) ** 2 + (v - 7) ** 2 <= 3)
    )
    shadow = (u - 5) ** 2 + (v - 4) ** 2 <= 15**2
    color = np.where(shadow, np.where(crater, _TREE, _DEEP), np.where(crater, _ROCK, _SURF))
    color[(~shadow) & (u * u + v * v > 13**2)] = _LIGHT
    pixels[y[mask], x[mask]] = color[mask]


def _keels(pixels, land):
    # Erode each projected scanline as the island descends into shadow.
    # This layer sits behind all walking surfaces and bridge spans.
    x = np.arange(256)
    hull = land.copy()
    for k in range(1, 18):
        if k >= 3:
            hull[:, 1:-1] &= hull[:, :-2] & hull[:, 2:]
            hull[:, 0] = hull[:, -1] = False
        mask = _down(hull, k)
        facet = ((x + k) // 12) % 2 == 0
        pixels[mask] = _TREE if k > 7 else _ROCK
        if k >= 6:
            pixels[mask & facet] = _DEEP if k <= 12 else _TREE


def _horizon(pixels, shift, lift):
    # The skyline is one continuous strip. Its parallax is independent of the orbit center.
    horizon = 48 - lift
    pixels[:horizon] = _INK
    for x in range(256):
        i = (x - shift // 2) % 256
        if i % 17 == 4 and (i * 31) % 35 + 3 >= lift:
            pixels[(i * 31) % 35 + 3 - lift, x] = _LIGHT
        if lift < 4 and (i - 109) ** 2 < 65:
            for y in range(20, 38):
                if (i - 109) ** 2 + (y - 29) ** 2 <= 64 and (i - 106) ** 2 + (y - 26) ** 2 > 54:
                    pixels[y - lift, x] = _LIGHT
        r = (x - shift) % 128
        ridge = max(1, 14 - abs(r - 22) // 2, 9 - abs(r - 40) // 2, 12 - abs(r - 96) // 3)
        pixels[horizon - ridge : horizon, x] = _DEEP
        hill = max(1, 7 - abs(r - 12) // 3, 5 - abs(r - 53) // 4, 8 - abs(r - 83) // 3)
        pixels[horizon - hill : horizon, x] = _TREE
        if r % 24 < 16:
            pixels[horizon, x] = _SURF
        if r % 36 < 10:
            pixels[horizon + 2, x] = _DEEP


def _relief(grid, heights, c, s, theme, pixels, xx, yy, view):
    """Invert the camera on each horizontal slice. Depth is positive toward the viewer."""
    depth = np.full(pixels.shape, -100.0, float)
    row = yy[:, 0] - view.baseline
    distance = view.distance
    for h, (texture, radius2) in enumerate(_texture(grid, heights, theme)):
        # Invert row = (depth*d - rise*h) * distance/(distance-d).
        d = (distance * (row + view.rise * h) / (view.depth * distance + row))[:, None]
        scale = distance / (distance - d)
        # Cull empty rows and columns before the expensive rotated lookup.
        valid = d[:, 0] ** 2 <= radius2
        half = int(view.width * np.max(np.sqrt(radius2 - d[valid] ** 2) * scale[valid])) + 1
        window = valid, slice(max(0, 128 - half), 129 + half)
        across = (xx[window] - 128) * (_UNIT / view.width) / scale[valid]
        along = _UNIT * d[valid]
        u = np.rint(180 + c * across + s * along).astype(int)
        v = np.rint(180 - s * across + c * along).astype(int)
        top = np.full_like(pixels, 255)
        sample = texture[v.clip(0, _SIZE - 1), u.clip(0, _SIZE - 1)]
        sample[(u < 0) | (v < 0) | (u >= _SIZE) | (v >= _SIZE)] = 255
        top[window] = sample
        land = top != 255
        if not h and theme == "orbit":
            _keels(pixels, land)
        # Extend each exposed edge to the layer below at its actual depth.
        iy, ix = np.nonzero(land & ~np.vstack((land[1:], np.zeros((1, 256), bool))))
        lengths = np.rint(scale[iy, 0] * (view.rise if h else view.rise / 2)).astype(int)
        for offset in range(1, min(15 if h else 6, lengths.max(initial=0)) + 1):
            mask = (lengths >= offset) & (iy + offset < 224)
            y, x = iy[mask], ix[mask]
            end = y + lengths[mask]
            path = (top[y, x] == _PATH) & (pixels[end.clip(0, 223), x] == _PATH)
            shadow = offset * 3 > lengths[mask] * 2
            pixels[y + offset, x] = np.where(
                path & (offset % 3 == 1), _PATH, np.where(shadow, _INK, _ROCK)
            )
            depth[y + offset, x] = d[y, 0]
        pixels[land] = top[land]
        depth[land] = np.broadcast_to(d, land.shape)[land]
        if h == 0 and theme != "orbit":
            pixels[_enlarge(depth > -100) & (depth == -100)] = _SURF
    return pixels, depth


class _Scene:
    def __init__(self, base, x, y, c, s):
        self.base, self.x, self.y, self.c, self.s = base, x, y, c, s

    def point(self, a, b, height=0):
        """World offsets in pixels. One cell is 12 world pixels."""
        return (
            round(self.x + a * self.c - b * self.s),
            round(self.y + (a * self.s + b * self.c) * 2 / 3 - height),
        )

    def poly(self, vertices, color, edge=_INK):
        self.base.polygon([self.point(*p) for p in vertices], color, edge)

    def line(self, a, b, color):
        self.base.line([self.point(*a), self.point(*b)], color)

    def bridge(self, links):
        """Plank span, elbow or crossing. Only join walkable neighbours."""
        north, east, south, west = links
        if (north or south) and (east or west):
            # Join each arm to a single deck so a T or bend cannot end
            # in a line of posts across the route.
            for (a, b), active in zip(((0, -1), (1, 0), (0, 1), (-1, 0)), links):
                if not active:
                    continue

                def arm(d, across, a=a, b=b):
                    return a * d - b * across, b * d + a * across, 0

                self.poly([arm(d, k) for d, k in [(2, -4), (7, -4), (7, 4), (2, 4)]], _PATH)
                self.line(arm(6, -3), arm(6, 3), _ROCK)
            self.poly([(-4, -4, 0), (-4, 4, 0), (4, 4, 0), (4, -4, 0)], _PATH, None)
            for d in (-3, 0, 3):
                self.line((-4, d, 0), (4, d, 0), _ROCK)
            for a in (-4, 4):
                for b in (-4, 4):
                    self.line((a, b, 0), (a, b, 3), _INK)
                    self.base.point(self.point(a, b, 3), _LIGHT)
            return
        axis = east or west

        def p(a, b, h):
            return (b, a, h) if axis else (a, b, h)

        for side in (-4, 4):
            self.poly([p(side, a, h) for a, h in [(-7, -3), (7, -3), (7, 0), (-7, 0)]], _ROCK)
        self.poly([p(a, b, 0) for a, b in [(-4, -7), (-4, 7), (4, 7), (4, -7)]], _PATH)
        for link in (-5, -2, 1, 4):
            self.line(p(-3, link, 0), p(3, link, 0), _ROCK)
        for side in (-4, 4):
            self.line(p(side, -6, 0), p(side, 6, 0), _LIGHT)
            for end in (-5, 5):
                self.line(p(side, end, 0), p(side, end, 3), _INK)
                self.base.point(self.point(*p(side, end, 3)), _LIGHT)

    def prism(self, radius, low, high, light, shade, detail=False):
        r = radius
        outline = [(-r, -r), (r, -r), (r, r), (-r, r)]
        for i, (a, b) in enumerate(outline):
            u, v = outline[(i + 1) % 4]
            if (b + v) * self.c + (a + u) * self.s <= 0:
                continue
            tone = light if i % 2 == 0 else shade
            self.poly([(a, b, low), (u, v, low), (u, v, high), (a, b, high)], tone)
            # Recessed windows only on faces wide enough to read.
            if detail and abs(self.point(a, b)[0] - self.point(u, v)[0]) >= 5:

                def wall(t, h, a=a, b=b, u=u, v=v):
                    return a + (u - a) * t, b + (v - b) * t, h

                self.poly(
                    [
                        wall(0.35, low),
                        wall(0.65, low),
                        wall(0.65, low + 4),
                        wall(0.35, low + 4),
                    ],
                    _WOOD,
                )
                self.line(wall(0.18, low + 2), wall(0.18, low + 3), _INK)
                self.line(wall(0.82, low + 2), wall(0.82, low + 3), _INK)
                if high - low >= 12:
                    self.line(wall(0.15, high - 7), wall(0.85, high - 7), _ROCK)
                    for gap in (0.3, 0.7):
                        self.line(wall(gap, high - 5), wall(gap, high - 2), _INK)
                        self.base.point(self.point(*wall(gap, high - 4)), _ROOF)
        self.poly([(a, b, high) for a, b in outline], light)

    def home(self):
        self.prism(5, 0, 7, _LIGHT, _PATH, True)
        roof = [
            ([(-7, -6, 7), (7, -6, 7), (7, 0, 14), (-7, 0, 14)], _ROOF),
            ([(7, -6, 7), (7, 6, 7), (7, 0, 14)], _WOOD),
            ([(-7, 6, 7), (7, 6, 7), (7, 0, 14), (-7, 0, 14)], _ROOF),
            ([(-7, -6, 7), (-7, 6, 7), (-7, 0, 14)], _WOOD),
        ]
        for i, (points, color) in enumerate(roof):
            if (self.c < 0, self.s > 0, self.c >= 0, self.s <= 0)[i]:
                self.poly(points, color)
                if i in (0, 2):
                    sign = 1 if i == 2 else -1
                    self.line((-6, 5 * sign, 8), (6, 5 * sign, 8), _WOOD)
                    for a, b in ((-5, 2), (0, 3), (3, 2)):
                        self.line((a, b * sign, 14 - b), (a + 1, b * sign, 14 - b), _INK)
                else:
                    sign = 1 if i == 1 else -1
                    self.line((7 * sign, 0, 10), (7 * sign, 0, 11), _LIGHT)
        self.line((-6, 0, 14), (6, 0, 14), _LIGHT)
        x, y = self.point(4, -1, 14)
        self.base.rectangle((x - 1, y - 3, x + 1, y), _WOOD, _INK)
        self.base.line((x - 1, y - 3, x + 1, y - 3), _LIGHT)

    def tower(self):
        self.prism(5, 0, 3, _PATH, _ROCK)
        self.prism(4, 2, 18, _LIGHT, _PATH, True)
        self.prism(6, 16, 19, _ROOF, _WOOD)
        ring = [(-6, -6), (6, -6), (6, 6), (-6, 6)]
        for i, (a, b) in enumerate(ring):
            u, v = ring[(i + 1) % 4]
            if (b + v) * self.c + (a + u) * self.s > 0:
                self.poly([(a, b, 19), (u, v, 19), (0, 0, 26)], _ROOF if i % 2 == 0 else _WOOD)
        # The banner faces the screen. At 32 px the tower still fits
        # above a level-three block at the far corner of the map.
        x, y = self.x, self.y - 26
        self.base.line((x, y, x, y - 6), _INK)
        self.base.polygon([(x + 1, y - 6), (x + 7, y - 4), (x + 1, y - 2)], _ROOF)
        self.base.point((x, y - 6), _LIGHT)

    def peak(self):
        rim = [(-8, -2), (-4, -7), (4, -7), (8, 0), (4, 6), (-3, 7)]
        for i, (a, b) in enumerate(rim):
            u, v = rim[(i + 1) % len(rim)]
            if (a + u) * self.s + (b + v) * self.c <= 0:
                continue
            lit = (a + u) * self.c - (b + v) * self.s < 0
            self.poly([(a, b, 0), (u, v, 0), (0, 0, 23)], _ROCK if lit else _TREE)
            self.poly(
                [(a * 0.4, b * 0.4, 14), (u * 0.4, v * 0.4, 14), (0, 0, 23)],
                _LIGHT if lit else _GRASS,
                None,
            )

    def rock(self):
        rim = [(-4, -1), (-2, -4), (2, -3), (5, -1), (4, 2), (0, 4), (-5, 2)]
        x, y = self.x, self.y
        self.base.ellipse((x - 5, y - 5, x + 5, y + 1), _INK)
        self.poly([(a * 0.7, b * 0.7, 5) for a, b in rim], _ROCK)
        self.base.line((x - 2, y - 6, x, y - 6), _LIGHT)
        self.base.line((x + 2, y - 3, x + 3, y - 1), _ROCK)
        self.base.point((x + 5, y + 1), _ROCK)

    def orbital(self, tile):
        x, y = self.x, self.y
        if tile == "T":
            self.prism(4, 0, 5, _GRASS, _ROCK)
            self.prism(2, 5, 14, _LIGHT, _GRASS)
            self.prism(3, 12, 15, _ROOF, _ROOF)
            # Canted dish, feed arm and radio light.
            self.base.line((x, y - 14, x, y - 20), _LIGHT)
            self.base.line((x - 3, y - 19, x + 4, y - 26), _INK)
            self.base.polygon(
                [(x - 7, y - 25), (x + 6, y - 17), (x + 1, y - 16), (x - 5, y - 19)], _GRASS, _INK
            )
            self.base.line((x - 7, y - 25, x + 6, y - 17), _LIGHT)
            self.base.rectangle((x + 3, y - 27, x + 5, y - 25), _ROOF)
            self.base.point((x + 4, y - 26), _LIGHT)
        elif tile == "H":
            self.prism(6, 0, 6, _LIGHT, _GRASS, True)
            self.prism(6, 6, 8, _ROOF, _ROOF)
            self.prism(4, 8, 11, _LIGHT, _GRASS)
            self.prism(2, 11, 12, _ROCK, _ROCK)
        else:
            rim = [(-5, -2), (1, -4), (5, 0), (1, 4), (-4, 3)]
            for i, (a, b) in enumerate(rim):
                u, v = rim[(i + 1) % len(rim)]
                if (a + u) * self.s + (b + v) * self.c <= 0:
                    continue
                lit = (a + u) * self.c - (b + v) * self.s < 0
                self.poly([(a, b, 0), (u, v, 0), (1, 0, 15)], _PATH if lit else _ROCK)
            self.line((1, 0, 14), (1, 0, 16), _LIGHT)

    def pine(self, variant):
        x, y = self.x, self.y
        self.base.rectangle((x - 1, y - 5, x + 1, y), _INK)
        for n, radius in enumerate((5, 4, 3)):
            j = y - 3 - 3 * n
            h = 6 + variant
            self.base.polygon(
                [(x - radius, j), (x, j - h), (x + radius, j), (x + 1, j + 1)],
                _TREE,
                _INK,
            )
            self.base.polygon([(x - radius + 1, j - 1), (x, j - h + 1), (x - 1, j - 1)], _SHADE)
        self.base.line((x - 1, j - h + 2, x, j - h), _GRASS)


def render(world, angle, actors=None, lens=0):
    """RGB panorama and [225,2] foot positions at the selected perspective lens."""
    view = _lens(lens)
    grid = tuple(world["map"])
    heights = tuple(world.get("heights", ["0" * 15] * 15))
    t = angle * 2 * pi / world.get("views", 32)
    c, s = round(cos(t), 14), round(sin(t), 14)
    perspective = world.get("camera") == "perspective"
    pixels = _ground(
        grid,
        heights,
        c,
        s,
        world["theme"],
        perspective,
        angle * 512 // world.get("views", 32),
        view,
    )
    if perspective:
        pixels, depth = pixels
        foreground = depth.copy()
    canvas = Image.fromarray(pixels)
    draw = ImageDraw.Draw(canvas)
    feet = []
    objects = []
    for z, row in enumerate(grid):
        for x, tile in enumerate(row):
            h = 0 if tile in "~+" else int(heights[z][x])
            along = (x - 7) * s + (z - 7) * c
            u = round(128 + 12 * ((x - 7) * c - (z - 7) * s))
            v = round(112 + 8 * along - 4 * h)
            if perspective:
                scale = view.distance / (view.distance - along)
                u = round(128 + view.width * ((x - 7) * c - (z - 7) * s) * scale)
                v = round(view.baseline + (view.depth * along - view.rise * h) * scale)
                u, v = max(0, min(u, 255)), max(0, min(v, 223))
            feet.append((u, v))
            if tile == "+" and any(
                a["x"] == x and a["z"] == z and angle != a["bearing"] * (world["views"] // 4)
                for a in world.get("bridges", [])
            ):
                continue
            if tile in "+^#HT":
                objects.append((tile != "+", along, x, z, tile, u, v))
    for _, along, x, z, tile, u, v in sorted(objects):
        if perspective:
            stamp = Image.new("L", (48, 56), 255)
            scene = _Scene(ImageDraw.Draw(stamp), 24, 40, c, s)
        else:
            scene = _Scene(draw, u, v, c, s)
        if tile == "+":
            scene.bridge(
                [
                    _value(grid, a, b) in ".=+@*>" and int(heights[b][a]) <= 1
                    for a, b in _adjacent(x, z)
                ]
            )
        elif world["theme"] == "orbit" and tile in "TH^":
            scene.orbital(tile)
        elif tile == "^":
            scene.pine((x + z) % 3)
        elif tile == "#":
            if perspective and int(heights[z][x]) == 3:
                scene.peak()
            else:
                scene.rock()
        elif tile == "T":
            scene.tower()
        elif tile == "H":
            scene.home()
        if perspective:
            scale = (view.width / 12) * view.distance / (view.distance - along)
            plane = np.asarray(stamp)
            left = max(0, u - 22)
            right = min(256, u + 23)
            top = max(0, v - 64)
            bottom = min(224, v + 18)
            sx = np.rint((np.arange(left, right) - u) / scale).astype(int) + 24
            sy = np.rint((np.arange(top, bottom) - v) / scale).astype(int) + 40
            overlay = plane[sy.clip(0, 55)[:, None], sx.clip(0, 47)]
            visible = (overlay != 255) & (depth[top:bottom, left:right] <= along + 0.65)
            pixels[top:bottom, left:right][visible] = overlay[visible]
            if tile != "+":
                foreground[top:bottom, left:right][visible] = along
    if actors is not None and perspective:
        # One tile base per square. Three scales and three clipping heights
        # leave two tiles free for the direction marker, without extra DMA.
        for i, (u, v) in enumerate(feet):
            along = (i % 15 - 7) * s + (i // 15 - 7) * c
            scale = (view.width / 12) * view.distance / (view.distance - along)
            tier = 2 if scale < 18 / 20.5 else 1 if scale < 18 / 16.5 else 0
            clip = 0
            if 2 <= u < 254 and v >= 6:
                for j, row in enumerate((v - 2, v - 5), 1):
                    if (foreground[row, u - 2 : u + 3] > along + 0.65).sum() >= 3:
                        clip = j
            actors[i] = tier * 14 + clip * 42
    return Image.fromarray(_colors(world)[pixels if perspective else np.asarray(canvas)]), np.asarray(
        feet, dtype=np.uint8
    )
