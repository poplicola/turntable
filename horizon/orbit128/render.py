"""Orthographic and perspective terrain projection for the Turntable compiler.

The ground, coast, paths, and cast shadows all share a world-space texture.
Each height is a separate slice. The camera samples those slices back to
front, then draws solid landmarks and the sprite-like trees in depth order.
No raster assets or fonts are required.
"""

from functools import lru_cache
from math import cos, pi, sin, sqrt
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
_ABYSS, _MIST = 13, 14
_WATER_BANDS = {
    "aerie": ("204578", "609bb8"),
    "garden": ("125068", "3eb8b2"),
    "glacier": ("1e2a68", "6478c8"),
    "tempest": ("201c50", "486898"),
    "caldera": ("802538", "f05430"),
}
# Palette 0 is common to the moving surface. Fit the other six to each
# landscape separately, keeping a single palette set across the orbit.
_COAST = {
    "aerie": [
        # Keep the pennant red when it crosses the distant waterline.
        [_DEEP, _MIST, _SURF, _ROOF],
        [_INK, _SURF, _DEEP, _ROCK],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_TREE, _SHADE, _GRASS, _PATH],
        [_INK, _ROCK, _PATH, _LIGHT],
        [_INK, _ROCK, _LIGHT, _ROOF],
    ],
    "garden": [
        [_INK, _SURF, _ROCK, _LIGHT],
        [_INK, _DEEP, _SURF, _ROCK],
        [_INK, _SHADE, _GRASS, _PATH],
        # A whole pine can share a tile with open water.
        [_INK, _WATER, _SHADE, _GRASS],
        [_INK, _ROCK, _GRASS, _PATH],
        [_INK, _LIGHT, _ROOF, _MIST],
    ],
    "glacier": [
        [_INK, _ROCK, _TREE, _PATH],
        [_INK, _SHADE, _GRASS, _PATH],
        [_INK, _LIGHT, _ROOF, _MIST],
        # Keep dark water in the gaps between ice shelves. Open water
        # still has the bright cyan foam in palette 0.
        [_INK, _ABYSS, _ROCK, _SHADE],
        [_INK, _DEEP, _ROCK, _LIGHT],
        # Keep the shaded roof face red when the spire crosses the snow.
        [_INK, _WOOD, _LIGHT, _ROOF],
    ],
    "tempest": [
        [_INK, _ROCK, _GRASS, _PATH],
        [_INK, _DEEP, _SURF, _ROCK],
        [_TREE, _SHADE, _GRASS, _PATH],
        [_INK, _MIST, _WOOD, _ROOF],
        [_INK, _DEEP, _LIGHT, _ROOF],
        # A strip of grass and the foam below it often share one tile.
        [_INK, _GRASS, _SURF, _MIST],
    ],
    "caldera": [
        [_INK, _SHADE, _GRASS, _PATH],
        [_INK, _DEEP, _ROCK, _MIST],
        [_INK, _ROCK, _PATH, _LIGHT],
        [_INK, _DEEP, _SURF, _ABYSS],
        [_INK, _LIGHT, _ROOF, _MIST],
        [_INK, _ROCK, _TREE, _SHADE],
    ],
}
_SWATCHES = {
    "garden": "103040 106068 188898 70e8d8 4898b0 106040 289058 88d858 f8e8a0 f8b458 fff8ca a83938 f85850",
    "glacier": "171840 383878 3848a0 48d8f8 6080c8 222860 7098e8 d8f8ff f8f0b0 f8b870 fffff8 901848 f84068",
    "tempest": "101030 302058 304890 7098d8 6048a0 182858 408080 60c890 f0d860 ff9850 c0f8ff 984030 ffd830",
    "caldera": "200f30 582048 b83040 ff9030 984060 301838 682048 b85068 ffe858 ffb038 fff0a8 083058 38e8c0",
    "aerie": "201838 584080 386898 88e8e0 b86088 185060 38a088 a0d880 f0f090 ffb060 fff0b8 b04048 f84050",
    "city": "090c24 3f2a76 111032 875ec8 383477 201f50 696acd 5651a7 ffc883 44fada fff9cd a83273 fd4083",
    "orbit": "0c0d29 343566 0c0d29 5b6ba4 45457c 262650 656997 8992bf ffda97 63f7ed fbfbea ae456f ff825f",
    "meadow": (
        "182840 185088 1888d0 70e8e8 606888 086048 48b048 a0e048 e0f088 f0a048 fff2b1 9d4343 f86a3e"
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
# Each set minimizes tile error across representative views of the same
# landform. Keep the seven groups fixed through rotation and lens changes.
# The eighth palette belongs to the HUD.
_GROUPS = {
    "aerie": [
        [_DEEP, _WATER, _SURF, _LIGHT],
        [_DEEP, _ROCK, _PATH, _LIGHT],
        [_INK, _DEEP, _SURF, _ROCK],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_WATER, _SHADE, _GRASS, _PATH],
        [_INK, _ROCK, _PATH, _LIGHT],
        [_INK, _WATER, _LIGHT, _ROOF],
    ],
    "city": [
        [_WATER, _DEEP, _SURF, _SUN],
        [_INK, _DEEP, _SURF, _ROOF],
        [_INK, _DEEP, _GRASS, _SHADE],
        [_INK, _ROCK, _GRASS, _PATH],
        [_INK, _GRASS, _LIGHT, _ROOF],
        [_INK, _ROCK, _ROOF, _SUN],
        [_INK, _ROCK, _PATH, _LIGHT],
    ],
    "orbit": [
        [_WATER, _WOOD, _ROOF, _SUN],
        [_WATER, _DEEP, _SURF, _LIGHT],
        [_WATER, _TREE, _ROCK, _GRASS],
        [_INK, _ROCK, _GRASS, _PATH],
        [_INK, _GRASS, _LIGHT, _ROOF],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_INK, _ROCK, _PATH, _LIGHT],
    ],
    "meadow": [
        [_DEEP, _WATER, _SURF, _SHADE],
        [_WATER, _SURF, _SHADE, _GRASS],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_INK, _SHADE, _GRASS, _PATH],
        [_INK, _WATER, _LIGHT, _ROOF],
        [_SURF, _ROCK, _SHADE, _GRASS],
        [_INK, _GRASS, _SUN, _ROOF],
    ],
    "frost": [
        [_DEEP, _WATER, _SURF, _LIGHT],
        [_WATER, _SURF, _SHADE, _GRASS],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_DEEP, _SHADE, _GRASS, _PATH],
        [_INK, _WATER, _GRASS, _ROOF],
        [_INK, _ROCK, _GRASS, _PATH],
        [_INK, _WATER, _SHADE, _GRASS],
    ],
    "ember": [
        [_DEEP, _WATER, _SURF, _ROCK],
        [_WATER, _SURF, _SHADE, _GRASS],
        [_INK, _WATER, _SURF, _SHADE],
        [_INK, _SHADE, _GRASS, _PATH],
        [_WATER, _SURF, _TREE, _ROOF],
        [_INK, _SURF, _ROCK, _GRASS],
        [_TREE, _GRASS, _LIGHT, _ROOF],
    ],
    "meadow3d": [
        [_DEEP, _WATER, _SURF, _ROCK],
        [_WATER, _SURF, _SHADE, _GRASS],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_TREE, _SHADE, _GRASS, _PATH],
        [_INK, _WATER, _LIGHT, _ROOF],
        [_INK, _DEEP, _TREE, _LIGHT],
        [_INK, _GRASS, _PATH, _WOOD],
    ],
    "frost3d": [
        [_DEEP, _WATER, _SURF, _LIGHT],
        [_WATER, _SHADE, _GRASS, _SUN],
        [_INK, _ROCK, _SHADE, _GRASS],
        [_INK, _TREE, _GRASS, _PATH],
        [_INK, _WATER, _LIGHT, _ROOF],
        [_INK, _DEEP, _TREE, _LIGHT],
        [_INK, _WATER, _SURF, _ROCK],
    ],
    "ember3d": [
        [_DEEP, _WATER, _SURF, _TREE],
        [_WATER, _SURF, _SHADE, _GRASS],
        [_INK, _SURF, _ROCK, _GRASS],
        [_INK, _SHADE, _GRASS, _PATH],
        [_INK, _WATER, _LIGHT, _ROOF],
        [_INK, _DEEP, _TREE, _LIGHT],
        [_INK, _WATER, _SURF, _SHADE],
    ],
    "rolling": [
        [_DEEP, _WATER, _SURF, _GRASS],
        [_TREE, _SHADE, _GRASS, _SUN],
        [_SURF, _ROCK, _TREE, _SHADE],
        [_TREE, _SHADE, _GRASS, _PATH],
        [_INK, _WATER, _LIGHT, _ROOF],
        [_INK, _DEEP, _TREE, _LIGHT],
        [_DEEP, _TREE, _PATH, _ROOF],
    ],
    "crossing": [
        [_DEEP, _WATER, _SURF, _ROCK],
        [_INK, _DEEP, _TREE, _LIGHT],
        [_INK, _SURF, _ROCK, _SHADE],
        [_INK, _WATER, _SHADE, _PATH],
        [_INK, _WATER, _WOOD, _ROOF],
        [_INK, _ROCK, _PATH, _LIGHT],
        [_INK, _ROCK, _GRASS, _PATH],
    ],
}


def _is_rolling(world):
    return (
        world.get("camera") == "perspective"
        and world.get("terrain") in ("rolling", "highlands")
        and world["theme"] != "orbit"
    )


def _is_city(world):
    return world.get("scenery") == "city"


def coastal_palette(world):
    """An explicit seven-palette override always owns its original 13 inks."""
    return world.get("scenery") in _WATER_BANDS and "inkSets" not in world


def _green_hills(world):
    return world.get("terrain") == "highlands" and world.get("scenery") in (
        "garden",
        "aerie",
    )


def _colors(world):
    colors = _SWATCHES[world.get("scenery", world["theme"])].split()
    if _green_hills(world):
        colors[_TREE : _SUN + 1] = ("105048", "309850", "78d040", "c0f870")
    for name, value in world.get("colors", {}).items():
        colors[_OVERRIDE[name]] = value.lstrip("#")
    if coastal_palette(world):
        colors.extend(_WATER_BANDS[world["scenery"]])
    table = (
        np.frombuffer(bytes.fromhex("".join(colors)), np.uint8).reshape(-1, 3).copy()
    )
    # A custom meadow or ice field needs its own shadow color.
    if (
        not _is_city(world)
        and world["theme"] != "orbit"
        and "grass" in world.get("colors", {})
    ):
        table[_SHADE] = (
            table[_GRASS].astype(int) * 5 + table[_TREE].astype(int) * 2
        ) // 7
    if coastal_palette(world) and "water" in world.get("colors", {}):
        table[_ABYSS] = (
            table[_WATER].astype(int) * 5 + table[_INK].astype(int) * 2
        ) // 7
        table[_MIST] = (
            table[_WATER].astype(int) * 5 + table[_SURF].astype(int) * 2
        ) // 7
    if (
        coastal_palette(world)
        and world["scenery"] == "tempest"
        and world["theme"] == "meadow"
    ):
        # Under storm clouds, keep the tufts close to the local grass
        # color so a few bright pixels can't look like a section of trail.
        table[_SUN] = (3 * table[_GRASS].astype(int) + table[_SUN]) // 4
    if world.get("shading") in ("fields", "vista", "strata"):
        # An unused sun swatch can jump between white and ochre as the
        # tile fit changes. Use an available highlight without changing
        # any entry in the author's seven palettes.
        inks = world.get("inkSets") or groups(world)
        if not any(_SUN in row for row in inks) and any(_PATH in row for row in inks):
            table[_SUN] = table[_PATH]
    return table


def groups(world):
    """Seven suggested CGB background palettes as RGB888."""
    profile = world["theme"]
    if world.get("camera") == "perspective" and profile != "orbit":
        if world.get("crossings"):
            profile = "crossing"
        elif _is_rolling(world):
            profile = "rolling"
        else:
            profile += "3d"
    sets = _GROUPS.get(world.get("scenery", profile), _GROUPS["aerie"])
    if coastal_palette(world):
        sets = [[_ABYSS, _WATER, _SURF, _MIST], *_COAST[world["scenery"]]]
        if _green_hills(world):
            sets = [
                sets[0],
                [_INK, _SURF, _ROCK, _LIGHT]
                if world["scenery"] == "garden"
                else [_DEEP, _ROCK, _PATH, _LIGHT],
                [_INK, _DEEP, _SURF, _ROCK],
                # One tile can cover the riverbank and the water beneath it.
                [_TREE, _SHADE, _GRASS, _ABYSS],
                [_INK, _SHADE, _GRASS, _PATH],
                [_TREE, _SHADE, _GRASS, _SUN],
                [_INK, _LIGHT, _ROOF, _GRASS],
            ]
    return sets


def palettes(world, colors=None):
    """Seven fixed palettes for all views of this world."""
    if colors is None:
        colors = _colors(world)
    return colors[world.get("inkSets", groups(world))]


# Rounded corners on exposed land, square corners where adjoining cells meet.
_UNIT = 24
_SIZE = 15 * _UNIT


def _patch(draw, x, z, reach, links, color):
    u, v = x * _UNIT + 12, z * _UNIT + 12
    draw.rounded_rectangle(
        (u - reach, v - reach, u + reach, v + reach), reach // 2, color
    )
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


def _terrain_light(upper):
    """Bake the slope lighting once in map space, before trails and vegetation."""
    height = np.pad(np.asarray(upper, dtype=np.int16), 1, constant_values=-1)
    center = height[1:-1, 1:-1]
    y, x = np.ogrid[:_UNIT, :_UNIT]
    dark = np.zeros((15, 15, _UNIT, _UNIT), np.int16)
    # A northwest sun darkens the base of uphill steps and the far edge
    # of downhill steps. Two levels of relief cast a longer shadow.
    for dz, dx in ((-1, 0), (0, -1), (-1, -1), (1, 0), (0, 1), (1, 1)):
        neighbor = height[1 + dz : 16 + dz, 1 + dx : 16 + dx]
        delta = neighbor - center if dx + dz < 0 else center - neighbor
        reach = np.clip(delta, 0, 2) * 11
        u = (_UNIT - 1 - x if dx > 0 else x) if dx else 0
        v = (_UNIT - 1 - y if dz > 0 else y) if dz else 0
        dark += np.maximum(0, reach[..., None, None] - u - v)
    shadows = dark.transpose(0, 2, 1, 3).reshape(_SIZE, _SIZE)
    return Image.fromarray(shadows >= 7)


@lru_cache(maxsize=4)
def _texture(grid, heights, theme, rolling=False):
    """Cache each texture and its squared radius. 255 means empty space."""
    upper = [
        [-1 if c in "~+" else int(h) for c, h in zip(row, hr)]
        for row, hr in zip(grid, heights)
    ]
    shade = (
        _terrain_light(upper)
        if theme not in ("orbit", "city") and not rolling
        else None
    )
    surfaces = []
    for level in range(1 if rolling else max(map(max, upper)) + 1):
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
                radius2 = max(
                    radius2, (abs(x - 7) + edge) ** 2 + (abs(z - 7) + edge) ** 2
                )
                links = [
                    0 <= u < 15 and 0 <= v < 15 and upper[v][u] >= level
                    for u, v in _adjacent(x, z)
                ]
                _patch(paint, x, z, 12, links, _GRASS)
        mask = terrain.copy()
        if shade is not None:
            terrain.paste(_SHADE, (0, 0, _SIZE, _SIZE), shade)
        # Cast shadows underneath trails so long silhouettes never cut a route.
        for z, row in enumerate(grid):
            for x, c in enumerate(row):
                if c not in "^#TH" or (not rolling and upper[z][x] != level):
                    continue
                u, v = x * _UNIT + 12, z * _UNIT + 12
                extent = {"^": 19, "#": 13, "H": 22, "T": 26}[c]
                if rolling:
                    paint.ellipse((u - 7, v - 5, u + extent * 2 // 3, v + 9), _TREE)
                else:
                    paint.ellipse(
                        (u - 9, v - 7, u + extent, v + 13),
                        _TREE if theme == "city" else _SHADE,
                    )
        # Map-anchored tufts and daisies, fixed in map space across views.
        for z, row in enumerate(grid):
            for x, c in enumerate(row):
                u, v = x * _UNIT + 12, z * _UNIT + 12
                if theme == "city" and c == ".":
                    paint.rectangle((u - 11, v - 11, u + 11, v + 11), _ROCK)
                    paint.rectangle((u - 8, v - 8, u + 8, v + 8), _GRASS)
                elif c == "." and not rolling:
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
                        paint.rectangle(
                            (u - 1, v - 6, u + 2, v - 3), _LIGHT if seed <= 2 else _SUN
                        )
                    elif seed < 13:
                        paint.ellipse((u - 6, v - 3, u + 5, v + 2), _SUN)
                        paint.rectangle((u + 6, v - 5, u + 9, v - 3), _SUN)
                elif c in "=@*>":
                    connections = "=+@*H>T" if c == "=" else "=+"
                    links = [
                        _value(grid, a, b) in connections for a, b in _adjacent(x, z)
                    ]
                    if c != "=" and not any(links):
                        continue
                    _patch(paint, x, z, 8, links, _PATH)
                    if theme == "city":
                        if links[0] and links[2]:
                            paint.rectangle((u - 1, v - 6, u + 1, v + 6), _ROCK)
                        if links[1] and links[3]:
                            paint.rectangle((u - 6, v - 1, u + 6, v + 1), _ROCK)
                    elif (3 * x + z) % 5 < 2:
                        paint.line((u - 5, v - 2, u - 2, v - 2), _LIGHT, 2)
                        paint.point((u + 4, v + 2), _LIGHT)
        surfaces.append(
            (np.where(np.asarray(mask) != 255, np.asarray(terrain), 255), radius2)
        )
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


def _shore(pixels, land, shadow=2):
    # A short shadow under the shelf keeps the one-pixel foam legible.
    coast = _enlarge(land)
    if shadow:
        pixels[_down(coast, shadow) & ~land] = _DEEP
    pixels[coast & ~land] = _SURF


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


# An optional lower approach at ground level, opening out to a steeper
# survey of the map. Keep the horizon between integer rows on low views.
_SWEEP = (
    _Lens(17, 12, 4.5, 6.5, 99, 0),
    _Lens(24, 9, 5.5, 4.5, 96, 2),
    _Lens(48, 6.5, 5, 2, 99, 4),
)


@lru_cache(maxsize=32)
def _coastal(grid):
    # Follow the player more closely on compact islands. At the corners
    # of a full 13x13 map, cap the projected radius at 108px out of 128.
    radius = sqrt(
        max(
            (x - 7) ** 2 + (z - 7) ** 2
            for z, row in enumerate(grid)
            for x, tile in enumerate(row)
            if tile != "~"
        )
    )
    cells = sum(tile != "~" for row in grid for tile in row)
    close = min(1, max(0, (60 - cells) / 20))
    width = min(14 + close, 108 * sqrt(1 - (radius / 17) ** 2) / max(1, radius))
    return (
        _Lens(17, width, 5.5 + 0.75 * close, 7 + close, 99, 0),
        _Lens(24, 10, 6, 5, 96, 2),
        _SWEEP[2],
    )


def _lens(level, sweep=False, grid=None):
    if not 0 <= level <= 2:
        raise ValueError("Lens must be between 0 and 2")
    lenses = _coastal(grid) if sweep and grid else _SWEEP if sweep else _LENSES
    i = int(level)
    if i == level:
        return lenses[i]
    # Interpolate the camera, then reproject terrain and landmarks for each
    # step of the approach. Interpolating finished pixels loses the parallax.
    return _Lens(*(a + (b - a) * (level - i) for a, b in zip(lenses[i], lenses[i + 1])))


@lru_cache(maxsize=1)
def _wavelets():
    # Stagger the rows in world space. One patch covers the widest lens
    # in every direction, including the far corners at the horizon.
    j, i = np.indices((21, 21)).reshape(2, -1)
    seed = (37 * i + 67 * j + 13 * i * j) % 31
    x = 4 * (i - 10) + (j % 2) * 2 + (seed - 15) / 16
    z = 4 * (j - 10) + (seed * 7 % 31 - 15) / 16
    return x, z, seed


def _water(theme, c, s, view):
    """Short glints turn with the sea plane and stay horizontal in the lens."""
    pixels = np.full((224, 256), _WATER, np.uint8)
    x, z, seed = _wavelets()
    d, across = x * s + z * c, x * c - z * s
    if view:
        scale = view.distance / np.maximum(view.distance - d, 1)
        u = np.rint(128 + view.width * across * scale).astype(int)
        v = np.rint(view.baseline + (view.depth * d + view.rise / 2) * scale).astype(
            int
        )
        scale = scale * view.width / 12
        horizon = 55 - round(view.sky)
    else:
        u = np.rint(128 + 12 * across).astype(int)
        v = np.rint(114 + 8 * d).astype(int)
        scale = np.ones_like(d)
        horizon = 0
    visible = (u >= -4) & (u <= 259) & (v >= horizon) & (v < 224)
    for i in np.flatnonzero(visible):
        x, y = int(u[i]), int(v[i])
        r = 1 + int(scale[i] >= 0.95) + int(scale[i] >= 1.4)
        left, right = max(0, x - r), min(256, x + r + 1)
        if left >= right:
            continue
        if seed[i] % 3:
            pixels[y, left:right] = _DEEP
        else:
            pixels[y, left:right] = _SURF
        if r > 1 and seed[i] % 4 == 1 and y < 223:
            pixels[y + 1, left : left + r] = _LIGHT if theme == "frost" else _SURF
    return pixels


def _sample(texture, c, s, across, along):
    u = np.rint(180 + c * across + s * along).astype(np.int32)
    v = np.rint(180 - s * across + c * along).astype(np.int32)
    sample = texture.ravel()[(v * _SIZE + u).clip(0, texture.size - 1)]
    sample[(u < 0) | (v < 0) | (u >= _SIZE) | (v >= _SIZE)] = 255
    return sample


@lru_cache(maxsize=1)
def _harbor():
    """A seamless circuit of the waterfront. Repeated 8px bays save CGB tiles."""
    scene = np.full((224, 512), _WATER, np.uint8)
    scene[40:80] = _DEEP
    scene[56:80] = _SURF
    for i in range(64):
        scene[(i * 11 + i * i) % 31, i * 8 + i % 7] = _SURF
    for cx in (96, 368):
        for dy in range(-16, 17):
            if dy in (3, 7, 10, 13, 14):
                continue
            dx = int((264 - dy * dy) ** 0.5)
            scene[44 + dy, cx - dx : cx + dx + 1] = _SUN
    for i in range(32):
        x = i * 16
        top = (
            8 + (40, 56, 48, 32, 48, 56, 64, 56, 48, 40, 56, 32, 48, 56, 40, 48)[i % 16]
        )
        scene[top + 8 : 80, x : x + 16] = _INK
        scene[top:80, x + 1 : x + 13] = _INK
        scene[top - 4 : top, x + 4 : x + 10] = _INK
        if top <= 40:
            scene[top - 12 : top, x + 6] = _INK
            scene[top - 12, x + 6] = _ROOF
        scene[top + 1, x + 2 : x + 12] = _SURF
        scene[top + 4 : 79 : 4, x + 3 : x + 11 : 3] = _SURF
        scene[top + 4 : 79 : 8, x + 6] = _DEEP
        scene[top + 10 : 78, x + 14] = _DEEP
        glint = _ROOF if i % 3 == 0 else _SURF
        scene[top + 3 : min(80, top + 12), x + 1] = glint
        scene[80, x : x + 16] = _DEEP
        scene[81, x + 1 : x + 6] = glint
        for y in range(84, 197, 8):
            offset = (y // 8 + i * i + y // 24) % 4
            if y > 120 and (i * 7 + y // 8) % 5 > 1:
                continue
            bright = y < 96 or (i % 5 == 1 and y < 128)
            scene[y + offset, x + offset : x + offset + 5] = _SURF if bright else _DEEP
            scene[y + 3, x + 10 : x + 13] = _DEEP
    return scene


def _ground(
    grid,
    heights,
    c,
    s,
    theme,
    perspective=False,
    shift=0,
    view=_LENSES[0],
    rolling=False,
    dawn=False,
    aerie=False,
    highlands=False,
    relief=False,
):
    if theme == "city":
        pixels = _harbor()[:, (np.arange(256) - shift) % 512].copy()
    elif theme == "orbit":
        pixels = np.full((224, 256), _WATER, np.uint8)
        _starfield(pixels, shift)
    elif aerie and perspective:
        if aerie == "aerie":
            from .aerie import panorama

            pixels = panorama(shift, round(view.sky), vista=relief in ("vista", "strata"))
        else:
            from .shores import panorama

            pixels = panorama(aerie, shift, round(view.sky))
    else:
        pixels = _water(theme, c, s, view if perspective else None)
    if perspective:
        if not aerie and theme not in ("orbit", "city"):
            _horizon(pixels, shift, round(view.sky), dawn)
        if rolling:
            return _rolling(grid, heights, c, s, theme, pixels, view, highlands, relief)
        return _relief(grid, heights, c, s, theme, pixels, view)
    yy, xx = np.ogrid[:224, :256]
    for h, (texture, radius2) in enumerate(_texture(grid, heights, theme)):
        # Same bounding disk as the perspective camera, at fixed magnification.
        radius = radius2**0.5
        half = int(12 * radius) + 1
        rise = int(8 * radius) + 1
        center = 112 - 4 * h
        rows = slice(max(0, center - rise), center + rise + 1)
        cols = slice(max(0, 128 - half), 129 + half)
        across = (xx[:, cols] - 128) * 2
        along = (yy[rows] - center) * 3
        top = np.full_like(pixels, 255)
        top[rows, cols] = _sample(texture, c, s, across, along)
        land = top != 255
        face = _down(land, 1) | _down(land, 2)
        if h:
            face |= _down(land, 3) | _down(land, 4)
        elif theme == "orbit":
            _keels(pixels, land)
        else:
            # A two pixel seawall keeps narrow inlets open even at low angles.
            _shore(pixels, land | face)
        # Trace both ends of a trail before painting the cliff over its foot.
        if h and theme != "orbit":
            steps = land & (top == _PATH) & np.roll(pixels == _PATH, -4, axis=0)
        pixels[face] = _ROCK
        if h:
            pixels[face & ~_down(land, 1) & ~_down(land, 2)] = _INK
            if theme != "orbit":
                for d in range(1, 5):
                    pixels[_down(steps, d)] = _PATH
        np.copyto(pixels, top, where=land)
    return pixels


def _starfield(pixels, shift):
    # Far stars move at a quarter of the planet layer's speed. Near stars
    # have a 256-pixel period, so two copies fill the whole planet strip.
    far, near = _space_layers()
    start = -(shift // 4) % 128
    sky = far[:, start : start + 256]
    np.copyto(pixels, sky, where=sky != 255)
    start = -shift % 512
    sky = near[:, start : start + 256]
    np.copyto(pixels, sky, where=sky != 255)


@lru_cache(maxsize=1)
def _space_layers():
    far = np.full((224, 128), 255, np.uint8)
    pixels = np.full((224, 512), 255, np.uint8)
    for j in range(14):
        for i in range(8):
            n = (i * 19 + j * 29 + i * j * 5) % 41
            x = (i * 16 + (n * 5) % 16) % 128
            y = j * 16 + (n * 11) % 16
            far[y, x] = _SURF if n < 15 else _DEEP
    for j in range(30):
        x = (j * 99 + 53) % 256
        y = (j * 73 + 32) % 218 + 3
        if j % 5 == 0:
            pixels[y - 2 : y + 3, x] = _SURF
            pixels[y, [(x - 1) % 256, (x + 1) % 256]] = _SURF
        pixels[y, x] = _LIGHT

    pixels[:, 256:] = pixels[:, :256]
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
    x = xx + 86
    y = yy + 20
    pixels[y, x] = np.where(
        track,
        np.where((ring >= 35**2) & (ring < 37**2), _WOOD, _SUN),
        np.where(radius <= 21**2, body, pixels[y, x]),
    )
    # The opposite hemisphere frames a second, cold moon.
    yy, xx = np.indices((35, 35))
    x = xx + 360
    y = yy + 26
    u, v = xx - 17, yy - 17
    mask = u * u + v * v <= 16**2
    crater = (
        ((u + 8) ** 2 + (v + 3) ** 2 <= 8)
        | ((u - 4) ** 2 + (v + 2) ** 2 <= 12)
        | ((u + 3) ** 2 + (v - 7) ** 2 <= 3)
    )
    shadow = (u - 5) ** 2 + (v - 4) ** 2 <= 15**2
    color = np.where(
        shadow, np.where(crater, _TREE, _DEEP), np.where(crater, _ROCK, _SURF)
    )
    color[(~shadow) & (u * u + v * v > 13**2)] = _LIGHT
    pixels[y[mask], x[mask]] = color[mask]
    return np.tile(far, (1, 3)), np.concatenate((pixels, pixels[:, :256]), axis=1)


@lru_cache(maxsize=1)
def _facets():
    x = np.arange(256)
    k = np.arange(1, 18)[:, None]
    facet = ((x + k) // 12) % 2 == 0
    return np.where(
        (k >= 6) & facet,
        np.where(k <= 12, _DEEP, _TREE),
        np.where(k > 7, _TREE, _ROCK),
    ).astype(np.uint8)


def _keels(pixels, land):
    # Erode each projected scanline as the island descends into shadow.
    # Shift the destination slice and paint each facet in depth order.
    hull = land.copy()
    for k, colors in enumerate(_facets(), 1):
        if k >= 3:
            hull[:, 1:-1] &= hull[:, :-2] & hull[:, 2:]
            hull[:, 0] = hull[:, -1] = False
        np.copyto(pixels[k:], colors, where=hull[:-k])


def _horizon(pixels, shift, lift, dawn=False):
    # A full turn is 512 pixels. The sky and far range close after one wrap,
    # the nearer foothills after two. Both keep moving while changing lenses.
    horizon = 48 - lift
    pixels[:horizon] = _INK
    x = np.arange(256)
    i = (x - shift // 2) % 256
    if dawn:
        # Reuse the existing swatches so the sunrise costs no extra palettes.
        pixels[16 - lift : 24 - lift] = _DEEP
        pixels[24 - lift : 33 - lift] = _ROOF
        pixels[33 - lift : horizon] = _PATH
        for y in range(26, 48):
            pixels[y - lift, (i - 109) ** 2 + (y - 37) ** 2 <= 121] = _LIGHT
    else:
        for j in range(16):
            sky_x = (j * 13 + j * j * 18 + shift // 2) % 256
            sky_y = (j * 7 + j * j * 11) % 34 + 4 - lift
            pixels[sky_y, sky_x] = _LIGHT
        # Sliver of moonlight over the far shore.
        for y in range(21, 46):
            pixels[
                y - lift,
                ((i - 109) ** 2 + (y - 33) ** 2 <= 100)
                & ((i - 106) ** 2 + (y - 29) ** 2 > 82),
            ] = _LIGHT
    far = i % 128
    near = (x - shift) % 128
    ridge = np.maximum.reduce(
        [
            19 - abs(far - 25) * 3 // 4,
            13 - abs(far - 42) * 2 // 3,
            9 - abs(far - 53) // 2,
            20 - abs(far - 78) * 2 // 3,
            15 - abs(far - 89),
            5 - abs(far - 125) // 3,
        ]
    )
    hill = np.maximum.reduce(
        [
            9 - abs(near - 13) // 2,
            4 - abs(near - 48) // 5,
            11 - abs(near - 78) // 3,
            6 - abs(near - 109) // 4,
            2 + near % 5 // 4,
        ]
    )
    for k in range(1, 21):
        row = pixels[horizon - k]
        row[ridge >= k] = _DEEP
        if not dawn:
            row[(ridge - k >= 0) & (ridge - k < 3) & (ridge >= 16)] = _LIGHT
        row[hill >= k] = _TREE
    pixels[horizon : horizon + 5] = _DEEP
    pixels[horizon, near % 24 < 14] = _SURF
    pixels[horizon + 2, near % 22 < 14] = _WATER
    pixels[horizon + 6, far % 24 < 11] = _DEEP
    for k, w in ((1, 3), (3, 5), (5, 4), (8, 7), (12, 4), (16, 2)):
        pixels[horizon + k, abs(i - 109 + (k * 7) % 9 - 4) < w] = (
            _LIGHT if k < 6 else _SURF
        )


@lru_cache(maxsize=4)
def _hills(grid, heights, theme):
    """A quadratic B-spline heightfield, in 1/256 elevation steps."""
    # Three quadratic weights sum to 1152 at every texture coordinate.
    # Using integer weights also makes quantization portable to JS.
    t = np.arange(_SIZE) % _UNIT
    weights = [(_UNIT - t) ** 2, 576 + 2 * t * (_UNIT - t), t**2]
    cell = np.arange(_SIZE) // _UNIT
    padded = np.pad(
        np.array(
            [
                [-64 if c in "~+" else 296 * int(h) for c, h in zip(row, hr)]
                for row, hr in zip(grid, heights)
            ],
            np.int64,
        ),
        1,
        constant_values=-64,
    )
    rows = sum(w * padded[:, cell + j] for j, w in enumerate(weights))
    field = sum(w[:, None] * rows[cell + j] for j, w in enumerate(weights))
    field = (field + 663552) // 1327104
    f = np.pad(field, 4, mode="edge")
    dx = f[4:-4, 8:] - f[4:-4, :-8]
    dz = f[8:, 4:-4] - f[:-8, 4:-4]
    surface = _texture(grid, heights, theme, True)[0][0].copy()
    # A narrow margin keeps highlights from blending into sunlit trails.
    trail = surface == _PATH
    margin = np.zeros_like(trail)
    margin[3:] |= trail[:-3]
    margin[:-3] |= trail[3:]
    margin[:, 3:] |= trail[:, :-3]
    margin[:, :-3] |= trail[:, 3:]
    surface[margin & (surface == _GRASS)] = _SHADE
    return field, surface, dx, dz


@lru_cache(maxsize=9)
def _rays(view, radius2):
    """Only rays inside the bounding disk can touch land at any bearing."""
    bound = int(16 * radius2**0.5) + 2
    d = np.arange(-bound, bound + 1)[:, None] / 16
    scale = view.distance / (view.distance - d)
    half = min(
        128,
        int(view.width * np.max(np.sqrt(np.maximum(0, radius2 - d * d)) * scale)) + 2,
    )
    across = np.arange(-half, half) * (_UNIT / view.width) / scale
    base = np.rint(view.baseline + (view.depth * d + view.rise / 2) * scale).astype(int)
    return d, scale, across, _UNIT * d, base, 128 - half


def _rolling(grid, heights, c, s, theme, pixels, view, highlands=False, relief=False):
    """Walk through depth planes. Fill the span up to the next depth sample."""
    if highlands:
        from .highlands import surface as lit_surface

        field, surface = lit_surface(grid, heights, theme, relief)
    else:
        field, surface, dx, dz = _hills(grid, heights, theme)
    radius2 = _texture(grid, heights, theme, True)[0][1]
    d, scale, across, along, bottom, left = _rays(view, radius2)
    u = np.rint(180 + c * across + s * along).astype(np.int32)
    v = np.rint(180 - s * across + c * along).astype(np.int32)
    valid = (u >= 0) & (u < _SIZE) & (v >= 0) & (v < _SIZE)
    texel = (v * _SIZE + u).clip(0, surface.size - 1)
    samples = surface.ravel()[texel]
    valid &= samples != 255
    heights_at = field.ravel()[texel]
    y = np.rint(
        view.baseline + (view.depth * d - view.rise * heights_at / 256) * scale
    ).astype(np.int32)
    # A water sample after dry land marks the lip of the bank.
    shore = valid & ~np.roll(valid, -1, axis=0)
    end = np.where(shore, bottom, np.roll(y, -1, axis=0))
    row, col = np.nonzero(valid & (end > y))
    color = samples[row, col]
    if not highlands:
        u, v = u[row, col], v[row, col]
        # Camera-left light on the gradient. Pasture markings stay in map space.
        h = field[v, u]
        xg = dx[v, u]
        zg = dz[v, u]
        gx = round(13 * c + 9 * s)
        gz = round(-13 * s + 9 * c)
        light = (gx * xg + gz * zg) // 16 - (xg * xg + zg * zg) // 210 + h // 20
        # Meadow patches are anchored to the map. Snow and lava need clear silhouettes.
        if theme == "meadow":
            checks = ((u + 18) // 40 + (v + 18) // 40) % 2
            light += 33 * checks - 16
        tone = np.select(
            [light < -85, light < -9, light > 40], [_TREE, _SHADE, _SUN], _GRASS
        ).astype(np.uint8)
        color = np.where(color == _GRASS, tone, color)

    start = y[row, col]
    run = end[row, col] - start
    idx = np.repeat(np.arange(len(row)), run)
    offset = np.arange(len(idx)) - np.repeat(run.cumsum() - run, run)
    row, col = row[idx], col[idx]
    screen = start[idx] + offset
    visible = (screen >= 0) & (screen < 224)
    cap = shore[row, col] & (offset >= 1)
    edge, bank = (_TREE, _SHADE) if highlands else (_INK, _ROCK)
    if highlands and relief == "strata":
        edge, bank = _INK, _DEEP
    layers = color[idx]
    layers[cap] = np.where(offset[cap] * 3 >= run[idx[cap]] * 2, edge, bank)
    depth = np.full(pixels.shape, -100.0, float)
    dst = screen[visible] * pixels.shape[1] + col[visible] + left
    # Several slopes can overlap. Choose the nearest sample explicitly.
    front = np.full(pixels.shape, -1, int)
    np.maximum.at(front.ravel(), dst, np.flatnonzero(visible))
    land = front >= 0
    nearest = front[land]
    pixels[land] = layers[nearest]
    depth[land] = d[row[nearest], 0]
    _shore(pixels, land, 2 - round(view.sky / 2))
    return pixels, depth


@lru_cache(maxsize=24)
def _slice_rays(view, h, radius2):
    """Inverse perspective for a terrace is independent of its bearing."""
    # Invert row = (depth*d - rise*h) * distance/(distance-d).
    row = np.arange(224) - view.baseline
    distance = view.distance
    d = (distance * (row + view.rise * h) / (view.depth * distance + row))[:, None]
    scale = distance / (distance - d)
    valid = d[:, 0] ** 2 <= radius2
    half = int(view.width * np.max(np.sqrt(radius2 - d[valid] ** 2) * scale[valid])) + 1
    cols = slice(max(0, 128 - half), 129 + half)
    across = (np.arange(256)[None, cols] - 128) * (_UNIT / view.width) / scale[valid]
    return d, scale, valid, cols, across, _UNIT * d[valid]


def _relief(grid, heights, c, s, theme, pixels, view):
    """Invert the camera on each horizontal slice. Depth is positive toward the viewer."""
    depth = np.full(pixels.shape, -100.0, float)
    slices = _texture(grid, heights, theme)
    for h, (texture, radius2) in enumerate(slices):
        d, scale, valid, cols, across, along = _slice_rays(view, h, radius2)
        top = np.full_like(pixels, 255)
        top[valid, cols] = _sample(texture, c, s, across, along)
        land = top != 255
        if not h and theme == "orbit":
            _keels(pixels, land)
        # Extend each exposed edge to the layer below at its actual depth.
        # Only projected rows and columns can contain a cliff edge.
        edges = land[:-1] & ~land[1:]
        iy, ix = np.nonzero(edges[valid[:-1], cols])
        iy = np.flatnonzero(valid)[iy]
        ix += cols.start
        if theme not in ("orbit", "city"):
            # Surface normals from the unrotated terrain. West-facing
            # cliffs catch the last light, eastern walls sit in shadow.
            across = (ix - 128) * (_UNIT / view.width) / scale[iy, 0]
            along = _UNIT * d[iy, 0]
            tx = np.rint(180 + c * across + s * along).astype(int)
            tz = np.rint(180 - s * across + c * along).astype(int)
            west = texture[tz, tx - 5] != 255
            east = texture[tz, tx + 5] != 255
            bright = ~west & east
            ledge = west & ~east
            # A single vertical seam at each cell boundary.
            seam = np.where(west == east, tx, tz) % _UNIT < 2
        if h and theme not in ("orbit", "city"):
            # One scanline beyond the lip, is there ground on the next
            # lower terrace? Use the local grass shade for those embankments.
            across = (ix - 128) * (_UNIT / view.width) / scale[iy + 1, 0]
            along = _UNIT * d[iy + 1, 0]
            u = np.rint(180 + c * across + s * along).astype(int)
            v = np.rint(180 - s * across + c * along).astype(int)
            low = slices[h - 1][0]
            valid = (u >= 0) & (v >= 0) & (u < _SIZE) & (v < _SIZE)
            beyond = low[v.clip(0, _SIZE - 1), u.clip(0, _SIZE - 1)]
            slopes = valid & (beyond != 255)
            # A lower slice repeats the upper trail directly underneath it.
            # Continue only if the route extends beyond the lip.
            trails = valid & (beyond == _PATH)
        lengths = np.rint(scale[iy, 0] * (view.rise if h else view.rise / 2)).astype(
            int
        )
        # Form each column of the cliff once. Preserve row order because
        # a path may meet a previously drawn lower ledge.
        trail = None
        stop = min(15 if h else 6, lengths.max(initial=0))
        offsets = np.arange(1, stop + 1)[:, None]
        shadow = offsets * 3 > lengths * 2
        if theme not in ("orbit", "city"):
            face = np.where(ledge, _DEEP, _ROCK)
            ambient = (shadow | seam) & (lengths >= 4)
            colors = np.where(ambient, _INK, face)
            if stop:
                colors[0, bright] = _PATH
            if h:
                moss = np.where(ledge | ambient, _TREE, _SHADE)
                colors = np.where(slopes, moss, colors)
                trail = trails & (top[iy, ix] == _PATH)
        else:
            colors = np.where(shadow, _INK, _ROCK)
            if stop and theme == "city" and not h:
                colors[0] = _SHADE
            else:
                trail = top[iy, ix] == _PATH
        # Clipping and destinations do not depend on the underlying color.
        end = (iy + lengths).clip(0, 223)
        span = np.minimum(lengths, 223 - iy)
        for offset, face in enumerate(colors, 1):
            mask = span >= offset
            y, x = iy[mask], ix[mask]
            if trail is not None and (
                theme not in ("orbit", "city") or offset % 3 == 1
            ):
                face[trail & (pixels[end, ix] == _PATH)] = _PATH
            pixels[y + offset, x] = face[mask]
            depth[y + offset, x] = d[y, 0]
        np.copyto(pixels, top, where=land)
        np.copyto(depth, d, where=land)
        if h == 0 and theme not in ("orbit", "city"):
            # At flight altitude only the foam fits below the island.
            _shore(pixels, depth > -100, 2 - round(view.sky / 2))
    return pixels, depth


@lru_cache(maxsize=8)
def _shoal(grid, cells, phase):
    """Carve one continuous bank, with broken whitecaps over submerged sand."""
    # Each path arm reaches past its cell edge, under the adjacent shore.
    # A shared distance field avoids seams at elbows and between cells.
    distance = np.full((_SIZE, _SIZE), 1024, np.int32)
    for x, z in cells:
        u, v = 24 * x + 12, 24 * z + 12
        row, col = np.ogrid[-18:19, -18:19]
        dx = np.abs(col)
        dz = np.abs(row)
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if _value(grid, x + a, z + b) in ".=@*>+":
                if a:
                    dx = np.where(col * a > 0, 0, dx)
                else:
                    dz = np.where(row * b > 0, 0, dz)
        patch = distance[v - 18 : v + 19, u - 18 : u + 19]
        # Union the two axes, never fill the square inside a bend.
        d2 = np.minimum(dx**2 + row**2, col**2 + dz**2)
        np.minimum(patch, d2, out=patch)

    bank = np.full(distance.shape, 255, np.uint8)
    v, u = np.nonzero(distance < 256)
    # Two out-of-phase triangle waves break up the shore without random noise.
    r = 8 + abs((u + v) % 38 - 19) // 5 + abs((u - v) % 22 - 11) // 6
    d = distance[v, u]
    ripple = abs((2 * u + v) % 41 - 20) + abs((u + 2 * v) % 33 - 16)
    crest = (u + 3 * v + ripple + 4 * phase) % 29
    if phase == 0:
        bank[v, u] = np.select(
            [d <= r**2, d <= (r + 2) ** 2, (d < (r + 4) ** 2) & (crest < 15)],
            [_PATH, _SURF, _LIGHT],
            255,
        )
    else:
        # Receding foam thickens just before the playable quarter turn.
        wet = d < (r + 3) ** 2
        width = (0, 12, 7, 3)[phase]
        bank[v, u] = np.select(
            [wet & (crest < width // 3), wet & (crest < width)], [_LIGHT, _SURF], 255
        )
    return bank


def _tide(pixels, depth, world, angle, c, s, view):
    tides = world["tides"]
    n = world.get("views", 32)
    gap = abs(angle - tides[0]["bearing"] * (n // 4))
    phase = min(3, (min(gap, n - gap) * 32 + n - 1) // n)
    texture = _shoal(tuple(world["map"]), tuple((a["x"], a["z"]) for a in tides), phase)
    yy, xx = np.ogrid[:224, :256]
    if depth is None:
        across, along = (xx - 128) * 2, (yy - 112) * 3
        sea = np.isin(pixels, [_WATER, _SURF, _DEEP])
    else:
        row = yy - view.baseline
        d = view.distance * row / (view.depth * view.distance + row)
        scale = view.distance / (view.distance - d)
        across, along = (xx - 128) * (24 / view.width) / scale, 24 * d
        # At low water the shoal must cover the descending face of the far
        # shoreline, while raised ground in front still occludes it.
        sea = depth < d if phase == 0 else depth == -100
    top = _sample(texture, c, s, across, along)
    np.copyto(pixels, top, where=sea & (top != 255))


def _arch(pixels, depth, crossing, c, s, view):
    """Intersect camera rays with the deck and the visible arched facade.

    In local coordinates a runs along the deck, b along the lower trail.
    Both are affine in depth for a given screen column. The closer bound
    on depth (deck height or front wall) determines the visible surface.
    """
    x, z = crossing["x"] - 7, crossing["z"] - 7
    distance, stride, step, rise, baseline, _ = view
    scale = distance / (distance - x * s - z * c)
    center = round(128 + stride * (x * c - z * s) * scale)
    base = round(baseline + step * (x * s + z * c) * scale)
    box = slice(max(0, base - 56), base + 32), slice(max(0, center - 40), center + 41)
    col = (np.arange(256)[box[1]] - 128) / stride
    row = np.arange(224)[box[0]][:, None] - baseline
    u, du = c * col - x, s - c * col / distance
    v, dv = -s * col - z, c + s * col / distance
    if crossing["axis"] == "z":
        u, du, v, dv = v, dv, u, du
    top = distance * (row + 2 * rise) / (step * distance + row)
    wall = (0.57 - np.sign(dv) * v) / np.maximum(abs(dv), 1e-9)
    d = np.minimum(top, wall)
    a, b = abs(u + du * d), abs(v + dv * d)
    h = (step * d - row * (1 - d / distance)) / rise
    visible = (a <= 0.84) & (b < 0.571) & (h >= 0) & (d >= depth[box] - 0.09)

    # A rounded portal set into a stone face with a contrasting arch ring.
    radius = a**2 + (np.maximum(0, h - 0.72) * 0.56) ** 2
    face = np.where(radius < 0.43**2, _INK, np.where(radius < 0.58**2, _LIGHT, _ROCK))
    face = np.where(((h < 0.18) & (a > 0.43)) | (h > 1.78) | (a > 0.76), _INK, face)
    face = np.where((a < 0.32) & (h < 0.28), _PATH, face)
    deck = np.where(b < 0.31, _PATH, np.where(b < 0.43, _LIGHT, _INK))
    deck = np.where((a > 0.58) & (b >= 0.31), _INK, deck)
    pixels[box][visible] = np.where(top <= wall, deck, face)[visible]
    depth[box][visible] = d[visible]

    # Four lamp posts mark both ends, even when the portal turns edge on.
    for side in (-1, 1):
        for end in (-1, 1):
            dx, dz = end * 0.68, side * 0.44
            if crossing["axis"] == "z":
                dx, dz = dz, dx
            along = (x + dx) * s + (z + dz) * c
            scale = distance / (distance - along)
            u = round(128 + stride * ((x + dx) * c - (z + dz) * s) * scale)
            v = round(baseline + (step * along - 2 * rise) * scale)
            if 0 < u < 255 and 3 < v < 224 and depth[v - 1, u] <= along + 0.22:
                pixels[v - 3 : v, u - 1 : u + 2] = _INK
                pixels[v - 2, u] = _LIGHT


def _cutaway(lanes, x, z, tile, c, s, lens):
    """Retain full height away from lanes. Ease down as the facade turns in front."""
    amount = 1
    reach = 3 if tile == "T" else 2
    for a, b, ground in lanes:
        dx, dz = x - a, z - b
        front = dx * s + dz * c
        if front <= 0:
            continue
        # A continuous cone around each lane avoids a binary cut at the
        # road edge. Open ground needs less clearance than marked paths.
        distance = sqrt(dx * dx + dz * dz)
        amount = min(
            amount,
            max(
                0.44 if ground == "." else 0,
                1.5 - 1.55 * front / distance,
                (distance - 1) / reach,
            ),
        )
    # Steeper views already expose more of the road.
    return min(1, amount + 0.11 * lens)


class _Scene:
    def __init__(self, base, x, y, c, s, scale=1):
        self.scale = scale
        self.relief = 1
        self.base, self.x, self.y, self.c, self.s = base, x, y, c, s

    def point(self, a, b, height=0):
        """World offsets in pixels. One cell is 12 world pixels."""
        return (
            round(self.x + (a * self.c - b * self.s) * self.scale),
            round(
                self.y
                + ((a * self.s + b * self.c) * 2 / 3 - height * self.relief)
                * self.scale
            ),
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

                self.poly(
                    [arm(d, k) for d, k in [(2, -4), (7, -4), (7, 4), (2, 4)]], _PATH
                )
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
            self.poly(
                [p(side, a, h) for a, h in [(-7, -3), (7, -3), (7, 0), (-7, 0)]], _ROCK
            )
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
            # A foreshortened wall can collapse to a line. The roof already
            # outlines that edge. Pillow fills stray pixels on zero-area faces.
            if (
                self.relief < 1
                and self.point(a, b, low) == self.point(a, b, high)
                and self.point(u, v, low) == self.point(u, v, high)
            ):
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

    def skyscraper(self, tile, variant, amount=1):
        """Setbacks and recessed light strips on the two camera-facing walls."""
        height = 19 if tile == "T" else 9 + variant * 2
        # Remove floors instead of squeezing the window rows together.
        height = round(3 + (height - 3) * amount)
        antenna = height + 6 + round(5 * amount)
        neon = _PATH if variant == 1 else _ROOF
        r = 5 if tile == "T" else 4
        self.prism(r, 0, height, _ROCK, _TREE)
        for a, b in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            if a * self.s + b * self.c <= 0:
                continue

            def wall(d, h, a=a, b=b):
                return r * a + b * d, r * b - a * d, h

            self.line(wall(-4, height - 1), wall(4, height - 1), neon)
            if abs(self.point(*wall(4, 0))[0] - self.point(*wall(-4, 0))[0]) >= 5:
                for d in (-3, 0, 3):
                    for h in range(2, height - 2, 3):
                        self.base.point(
                            self.point(*wall(d, h)), _SUN if d != 0 else neon
                        )
        self.prism(3, height, height + 3, neon, _ROCK)
        if variant == 1:
            self.line((-1, 0, height + 3), (1, 0, height + 3), _INK)
        if tile == "T" or variant == 2:
            self.prism(2, height + 3, height + 6, _LIGHT, neon)
            self.line((0, 0, height + 6), (0, 0, antenna), _INK)
            self.base.point(self.point(0, 0, antenna), neon)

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
                        self.line(
                            (a, b * sign, 14 - b), (a + 1, b * sign, 14 - b), _INK
                        )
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
                self.poly(
                    [(a, b, 19), (u, v, 19), (0, 0, 26)], _ROOF if i % 2 == 0 else _WOOD
                )
                # A glint on the facing eave keeps the lantern balcony
                # distinct from the spire even when both use the same ink.
                if abs(self.point(a, b)[0] - self.point(u, v)[0]) >= 6:
                    self.line((a * 0.8, b * 0.8, 19), (u * 0.8, v * 0.8, 19), _LIGHT)
        # The banner faces the screen. At 32 px the tower still fits
        # above a level-three block at the far corner of the map.
        x, y = self.point(0, 0, 26)
        tip = y - max(3, round(6 * self.scale * self.relief))
        span = min(8, max(3, round(7 * self.scale * self.relief)))
        self.base.line((x, y, x, tip), _INK)
        self.base.polygon(
            [(x + 1, tip), (x + span, tip + span // 3), (x + 1, tip + 2 * span // 3)],
            _ROOF,
        )
        self.base.point((x, tip), _LIGHT)
        return x, tip, span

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
                [(x - 7, y - 25), (x + 6, y - 17), (x + 1, y - 16), (x - 5, y - 19)],
                _GRASS,
                _INK,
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

    def broadleaf(self, variant):
        # Draw the crown in screen pixels. A branch on the rotated
        # sunward side helps distinguish individual trees in a thicket.
        x, y = self.x, self.y
        r = max(2, round(4 * self.scale))
        base = y - max(2, round(4 * self.scale))
        top = base - 2 * r - round(variant * self.scale)
        branch = round((r - 1) * (self.c if variant == 0 else self.s))
        self.base.rectangle((x - 1, base - 1, x + 1, y), _INK)
        self.base.line((x, y - 1, x + branch, base - 2), _INK)
        # Integer circle spans give identical edges in Pillow and JS.
        for j in range(top, base + 1):
            dy = max(top + r - j, j - base + r, 0)
            w = int((r * r + r // 2 - dy * dy) ** 0.5)
            self.base.line((x - w, j, x + w, j), _TREE)
            if w and top < j < base - 1:
                self.base.line((x - w + 1, j, x + w - 1, j), _SHADE)
                if j <= top + r:
                    self.base.line((x - w + 1, j, x + w // 2, j), _GRASS)
        self.base.line((x - r // 2, top + 1, x, top + 1), _SUN)
        self.base.point((x + branch, top + r), _SUN)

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
            self.base.polygon(
                [(x - radius + 1, j - 1), (x, j - h + 1), (x - 1, j - 1)], _SHADE
            )
            self.base.line((x - radius + 2, j - 2, x - 1, j - h + 2), _GRASS)
        self.base.line((x - 1, j - h + 2, x, j - h), _GRASS)


def _reflect(pixels, water, overlay, left, top, line, city):
    """Reflect a skyline about its projected waterline, clipping to open sea."""
    y, x = np.nonzero(overlay != 255)
    yy = line * 2 - y - top
    distance = yy - line
    xx = x + left + np.take([0, 0, -1, 0, 1, 1, 0, -1], yy & 7)
    mask = (
        (distance >= 0)
        & (yy < 224)
        & (yy >= 0)
        & (xx >= 0)
        & (xx < 256)
        & ((yy % 5) != 0)
        & ((distance < 30) | (yy % 2 == 1))
    )
    xx, yy, y, x = xx[mask], yy[mask], y[mask], x[mask]
    if city:
        shade = np.array(
            [
                _DEEP,
                _DEEP,
                _WATER,
                _SURF,
                _DEEP,
                _DEEP,
                _SURF,
                _SURF,
                _SUN,
                _SURF,
                _SURF,
                _DEEP,
                _ROOF,
            ],
            np.uint8,
        )
    else:
        shade = np.array(
            [
                _DEEP,
                _DEEP,
                _WATER,
                _SURF,
                _DEEP,
                _DEEP,
                _DEEP,
                _WATER,
                _SURF,
                _SURF,
                _SURF,
                _DEEP,
                _DEEP,
            ],
            np.uint8,
        )
    color = shade[overlay[y, x]]
    wet = water[yy, xx]
    pixels[yy[wet], xx[wet]] = color[wet]


@lru_cache(maxsize=64)
def _shelf(dawn, night):
    # Long horizontal streaks of reflected sky at the horizon. Nearer
    # ripples are larger; darkness grows towards the viewer.
    light = np.full((224, 256), _WATER, np.uint8)
    light[:dawn] = _MIST
    light[night:] = _ABYSS
    for y, x, stroke in (
        (dawn - 2, 0, _WATER),
        (dawn + 1, 6, _MIST),
        (dawn + 3, 21, _MIST),
        (night - 4, 2, _ABYSS),
        (night - 1, 7, _ABYSS),
        (night + 2, 0, _WATER),
        (night + 5, 16, _WATER),
    ):
        for i in range(x, 256, 32):
            light[y, i : i + 18] = stroke
    return light


def _shimmer(pixels, foreground, view):
    surf = pixels.copy()
    ocean = foreground < -90
    shelf = _shelf(round(84 - view.sky), round(131 - view.sky))
    clear = ocean & (pixels == _WATER)
    np.copyto(surf, shelf, where=clear)
    # Only darken open water. Preserve foam, trails and reflections.
    land = ~ocean
    pool = _down(land, 3) | _down(land, 6)
    surf[clear & pool] = _ABYSS
    # Keep ripples inside the surface palette.
    below = round(78 - view.sky)
    surf[below:][ocean[below:] & (pixels[below:] == _DEEP)] = _ABYSS
    return surf


@lru_cache(maxsize=8)
def _coordinates(grid, heights, terrain, highlands=False, relief=False):
    """Cache world positions and non-water cells for the entire camera path."""
    z, x = np.indices((15, 15), dtype=float)
    cells = [
        (u, v, mark)
        for v, row in enumerate(grid)
        for u, mark in enumerate(row)
        if mark != "~"
    ]
    height = np.zeros((15, 15), float)
    if highlands:
        from .highlands import surface

        hill = surface(grid, heights, terrain, relief)[0]
    else:
        hill = _hills(grid, heights, terrain)[0] if terrain else None
    for u, v, mark in cells:
        if mark != "+":
            height[v, u] = (
                int(hill[v * 24 + 12, u * 24 + 12]) / 256
                if terrain
                else int(heights[v][u])
            )
    return x.ravel() - 7, z.ravel() - 7, height.ravel(), cells


def indexed_render(world, angle, actors=None, lens=0, *, flags=None):
    """Swatch-indexed panorama and [225,2] foot positions at the selected perspective lens."""
    grid = tuple(world["map"])
    coastal = coastal_palette(world)
    highlands = world.get("terrain") == "highlands"
    relief = world.get("shading", False)
    if highlands:
        from . import highlands as hills

        view = hills.lens(grid, lens)
    else:
        view = _lens(lens, world.get("framing") == "sweep", grid if coastal else None)
    from .world import cable

    tram = cable(world)
    if tram:
        rows = list(grid)
        for n in tram[1:-1]:
            x, z = n % 15, n // 15
            rows[z] = rows[z][:x] + "~" + rows[z][x + 1 :]
        grid = tuple(rows)
    if world.get("tides"):
        # Keep the seabed out of the terrain spline at every bearing.
        rows = list(grid)
        for a in world["tides"]:
            x, z = a["x"], a["z"]
            rows[z] = rows[z][:x] + "~" + rows[z][x + 1 :]
        grid = tuple(rows)
    heights = tuple(world.get("heights", ["0" * 15] * 15))
    t = angle * 2 * pi / world.get("views", 32)
    c, s = round(cos(t), 14), round(sin(t), 14)
    perspective = world.get("camera") == "perspective"
    rolling = _is_rolling(world)
    city = _is_city(world)
    pixels = _ground(
        grid,
        heights,
        c,
        s,
        "city" if city else world["theme"],
        perspective,
        angle * 512 // world.get("views", 32),
        view,
        rolling,
        world.get("cinema", {}).get("light") == "dawn",
        world.get("scenery") if not city else None,
        highlands,
        relief,
    )
    if perspective:
        pixels, depth = pixels
    falling = None
    if world.get("waterfalls"):
        from .cascades import draw as draw_cascades
        before_falls = depth.copy() if flags is not None else None
        draw_cascades(pixels, depth, world, c, s, view)
        if flags is not None:
            falling = ((depth != before_falls) &
                       np.isin(pixels, (_WATER, _SURF, _LIGHT)))
            fall_depth, fall_ink = depth.copy(), pixels.copy()
    if world.get("tides"):
        _tide(pixels, depth if perspective else None, world, angle, c, s, view)
    if perspective:
        for crossing in world.get("crossings", []):
            _arch(pixels, depth, crossing, c, s, view)
        foreground = depth.copy()
        if world.get("reflections") and lens < 1.75:
            water = (depth < -90) & (pixels == _WATER)
    else:
        canvas = Image.fromarray(pixels)
        draw = ImageDraw.Draw(canvas)
    east, south, levels, cells = _coordinates(
        grid, heights, world["theme"] if rolling else None, highlands, relief
    )
    distances = east * s + south * c
    side = east * c - south * s
    if perspective:
        scales = view.distance / (view.distance - distances)
        columns = np.rint(128 + view.width * side * scales).clip(0, 255)
        rows = np.rint(
            view.baseline + (view.depth * distances - view.rise * levels) * scales
        ).clip(0, 223)
    else:
        columns = np.rint(128 + 12 * side)
        rows = np.rint(112 + 8 * distances - 4 * levels)
    xy = np.column_stack((columns, rows)).astype(np.uint8)
    feet = xy.tolist()
    objects = []
    lanes = []
    cutaway = perspective and world.get("cutaway")
    locks = {(b["x"], b["z"]): b["bearing"] for b in world.get("bridges", [])}
    quarter = world.get("views", 32) // 4
    for x, z, tile in cells:
        if (
            tile == "+"
            and not highlands
            and (x, z) in locks
            and angle != quarter * locks[x, z]
        ):
            continue
        if cutaway and tile in ".=+@*>":
            lanes.append((x, z, tile))
        if tile in "+^#HT":
            k = 15 * z + x
            u, v = feet[k]
            objects.append((tile != "+", float(distances[k]), x, z, tile, u, v))
    for _, along, x, z, tile, u, v in sorted(objects):
        if perspective:
            # Rasterize architecture at its final size so a one-pixel edge
            # never vanishes between samples on the far side of the island.
            scale = (view.width / 12) * view.distance / (view.distance - along)
            vector = (
                (tile == "^" and rolling and world["theme"] != "frost")
                or tile == "+"
                or (tile in "TH" and (city or world["theme"] != "orbit"))
                or (tile == "#" and heights[z][x] == "3")
            )
            crown = highlands and tile == "^" and world["theme"] != "frost"
            if not crown:
                stamp = Image.new("L", (48, 88), 255)
            pen = None if crown else ImageDraw.Draw(stamp)
            scene = _Scene(pen, 24, 68, c, s, scale if vector else 1)
        else:
            scene = _Scene(draw, u, v, c, s)
        amount = 1
        if coastal and lanes and tile == "^":
            # Preserve the pine on the skyline. Shorten only where a
            # marked lane is behind it at the same projected elevation.
            amount = 1.0
            for a, b, mark in lanes:
                if mark == "." or (x - a) * s + (z - b) * c <= 0:
                    continue
                fx, fy = feet[15 * b + a]
                amount = min(
                    amount,
                    max(0, (abs(u - fx) - 2) / 8, (v - fy - 8) / 14, (fy - v) / 6),
                )
            scale *= 0.76 + 0.24 * amount
            if vector:
                scene.scale = scale
        if lanes and tile in "HT":
            amount = _cutaway(lanes, x, z, tile, c, s, lens)
            if coastal and tile == "H":
                # Elevation can hide the player even when two map cells
                # look far apart. Check actual projected clearance too.
                for a, b, marker in lanes:
                    if marker != "@" or (x - a) * s + (z - b) * c < 0:
                        continue
                    fx, fy = feet[15 * b + a]
                    clearance = max(
                        0, (abs(u - fx) - 7) / 12, (v - fy - 9) / 13, (fy - v - 11) / 10
                    )
                    amount = min(amount, clearance)
            if city:
                scene.scale *= 0.80 + 0.20 * amount
            elif tile == "T":
                scene.scale *= 0.68 + 0.32 * amount
                scene.relief = 0.32 + 0.68 * amount
            else:
                scene.scale *= 0.49 + 0.51 * amount
                if coastal:
                    scene.relief = 0.55 + 0.45 * amount
        if highlands and tile in "HT" and world.get("landmarks") == "ruins":
            from .landmarks import draw as draw_landmark
            draw_landmark(pixels, depth, c, s, view, x, z, levels[z * 15 + x], tile, amount)
            if falling is not None:
                falling &= depth == fall_depth
            np.maximum(foreground, depth, out=foreground)
            if world.get("reflections") and lens < 1.75:
                water[depth >= -90] = False
            continue
        if highlands and tile == "T":
            scene.scale = min(scene.scale, 1.4)
            scene.relief = min(scene.relief, 1.07 / scene.scale)
        if tile == "+":
            links = [
                _value(grid, a, b) in ".=+@*>" and int(heights[b][a]) <= 1
                for a, b in _adjacent(x, z)
            ]
            if highlands:
                turns = (
                    abs((angle / quarter - locks[x, z] + 2) % 4 - 2)
                    if (x, z) in locks
                    else 0
                )
                hills.bridge(scene, links, view, side[z * 15 + x], along, turns)
            else:
                scene.bridge(links)
        elif city and tile in "TH":
            scene.skyscraper(tile, (x + 2 * z) % 3, amount)
        elif world["theme"] == "orbit" and tile in "TH^":
            scene.orbital(tile)
        elif highlands and tile == "^" and world["theme"] != "frost":
            if relief in ("vista", "strata") and lanes:
                # Keep distant tree silhouettes and trim only the crowns
                # that compete with a landmark or a walking lane.
                for a, b, marker in lanes:
                    if marker == "." or (x - a) * s + (z - b) * c <= 0:
                        continue
                    fx, fy = feet[15 * b + a]
                    clearance = max(
                        0, (abs(u - fx) - 2) / 12, (v - fy - 4) / 26, (fy - v) / 10
                    )
                    scene.scale = min(scene.scale, 0.28 + 1.2 * clearance)
            plane = hills.crown(scene, (x + z) % 3, relief in ("vista", "strata"))
        elif rolling and tile == "^" and world["theme"] != "frost":
            scene.broadleaf((x + z) % 3)
        elif tile == "^":
            scene.pine((x + z) % 3)
        elif tile == "#":
            if perspective and int(heights[z][x]) == 3:
                scene.peak()
            else:
                scene.rock()
        elif tile == "T":
            scene.relief = min(scene.relief, 2 / scene.scale)
            pole, top, span = scene.tower()
            if flags is not None:
                flags.append((u + pole - 24, v + top - 68, span))
        elif tile == "H":
            if highlands:
                hills.hut(scene)
            else:
                scene.home()
        if perspective:
            if not crown:
                plane = np.asarray(stamp)
            left = max(0, u - 22)
            right = min(256, u + 23)
            top = max(0, v - 64)
            bottom = min(224, v + 18)
            if vector:
                # These objects were rasterized at their projected size.
                # Even the unclipped overlay fits inside the stamp.
                overlay = plane[
                    top - v + 68 : bottom - v + 68, left - u + 24 : right - u + 24
                ]
            else:
                sx = np.rint((np.arange(left, right) - u) / scale).astype(int) + 24
                sy = np.rint((np.arange(top, bottom) - v) / scale).astype(int) + 68
                overlay = plane[sy.clip(0, 87)[:, None], sx.clip(0, 47)]
            visible = (overlay != 255) & (depth[top:bottom, left:right] <= along + 0.65)
            if falling is not None:
                falling[top:bottom, left:right][visible] = False
            if world.get("reflections") and lens < 1.75:
                water[top:bottom, left:right][visible] = False
                factor = view.distance / (view.distance - along)
                line = round(
                    view.baseline + (view.depth * along + view.rise / 2) * factor
                )
                if tile in "HT^" and line < 224:
                    _reflect(pixels, water, overlay, left, top, line, city)
            np.copyto(pixels[top:bottom, left:right], overlay, where=visible)
            if tile != "+":
                foreground[top:bottom, left:right][visible] = along
    if tram:
        # Perspective towers and two strands strung above the chasm.
        a, b = feet[tram[0]], feet[tram[-1]]
        # Match the fixed 24-pixel ground tether and 18-pixel survey cab.
        height = round(24 * _lens(lens, world.get("framing") == "sweep").width / 12)
        marks = Image.fromarray(pixels)
        wire = ImageDraw.Draw(marks)
        for k, ink in ((1, _INK), (0, _LIGHT)):
            wire.line((a[0], a[1] - height + k, b[0], b[1] - height + k), ink)
        for x, y in sorted((a, b), key=lambda p: p[1]):
            top = y - height
            wire.rectangle((x - 3, top, x - 1, y), _INK)
            wire.line((x - 2, top, x - 2, y - 1), _WOOD)
            wire.rectangle((x - 5, top - 2, x + 4, top + 1), _INK)
            wire.line((x - 4, top - 1, x + 3, top - 1), _ROOF)
            wire.rectangle((x - 2, top - 4, x, top - 2), _SUN)
            wire.line((x - 5, y + 1, x + 5, y + 1), _INK)
        pixels = np.asarray(marks)
    if perspective and coastal:
        pixels = _shimmer(pixels, foreground, view)
    if flags is not None and falling is not None:
        # Later bridges, terrain stamps and landmarks must remain still,
        # including foreground objects that happen to use the same ink.
        falling &= (foreground <= fall_depth + 1e-6) & (pixels == fall_ink)
        flags.append({"waterfall": falling.tobytes()})
    if actors is not None and perspective:
        # One tile base per square. Three scales and three clipping heights
        # leave two tiles free for the direction marker, without extra DMA.
        along = distances
        scale = (view.width / 12) * view.distance / (view.distance - along)
        tier = np.where(scale < 18 / 20.5, 2, np.where(scale < 18 / 16.5, 1, 0))
        u, v = xy.astype(int).T
        valid = (u >= 2) & (u < 254) & (v >= 6)
        cols = u[valid, None] + np.arange(-2, 3)
        clip = np.zeros(len(feet), int)
        # Measure coverage across the boots and waist. One isolated
        # branch at the sampled row should not hide half the sprite.
        rows = v[valid, None, None] - np.arange(1, 7)[None, :, None]
        nearer = foreground[rows, cols[:, None, :]] > along[valid, None, None] + 0.65
        coverage = nearer.reshape(-1, 2, 15).sum(axis=2)
        clip[valid] = np.where(coverage[:, 1] >= 8, 2, coverage[:, 0] >= 8)
        if highlands:
            # Let only a solid foreground obstruction cover the boots.
            clip[valid] = coverage[:, 1] >= 11
        if city:
            # Preserve the rider and parcel above a four-row wheel shadow.
            # The deck override below still masks an actual underpass.
            np.minimum(clip, 1, out=clip)
        for i, value in enumerate((tier * 14 + clip * 42).tolist()):
            actors[i] = value
        # The north sea border has no actors. Its first six bytes hold
        # three deck Y positions and three unclipped sprite bases. The
        # walkable cell keeps its ground XY and the deepest stipple.
        for index, crossing in enumerate(world.get("crossings", [])):
            cell = 15 * crossing["z"] + crossing["x"]
            magnification = view.distance / (view.distance - along[cell])
            y = (
                view.baseline
                + (view.depth * along[cell] - 2 * view.rise) * magnification
            )
            actors[index] = max(0, min(223, round(y)))
            actors[3 + index] = int(tier[cell]) * 14
            actors[cell] = actors[3 + index] + 84
    return pixels if perspective else np.asarray(canvas), xy


def render(world, angle, actors=None, lens=0):
    """RGB panorama and [225,2] foot positions at the selected perspective lens."""
    pixels, xy = indexed_render(world, angle, actors, lens)
    return colorize(pixels, _colors(world)), xy


def colorize(pixels, colors):
    """Expand indexed terrain via Pillow's packed palette converter."""
    image = Image.fromarray(pixels)
    image.putpalette(colors.tobytes())
    return image.convert("RGB")
