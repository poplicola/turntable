"""Sunlit ridges and cast shadows for the optional highlands camera.

All shading lives on a 24-texel map grid. The sun, field boundaries and
sheltered sides of the hills stay fixed as the handheld camera turns.
"""

from functools import lru_cache
from math import sqrt

import numpy as np

from .render import (
    _GRASS,
    _INK,
    _LIGHT,
    _PATH,
    _ROCK,
    _DEEP,
    _ROOF,
    _SHADE,
    _SIZE,
    _SUN,
    _SWEEP,
    _TREE,
    _UNIT,
    _hills,
    _Lens,
)


@lru_cache(maxsize=32)
def lenses(grid):
    """Move close on small islands. Leave room for an outlying tree on large ones."""
    radius = sqrt(
        max(
            (x - 7) ** 2 + (z - 7) ** 2
            for z, row in enumerate(grid)
            for x, tile in enumerate(row)
            if tile != "~"
        )
    )
    distance = 20
    width = min(15.35, 109 * sqrt(1 - (radius / distance) ** 2) / max(1, radius))
    rise = 9.5 - (15.35 - width) * 0.23
    depth = min(
        7.95, (117 * (1 - (radius + 0.7) / distance) - rise / 2) / (radius + 0.7)
    )
    return (
        _Lens(distance, width, depth, rise, 99, 0),
        _Lens(26, 11, 6.8, 6, 97, 2),
        _SWEEP[2],
    )


def lens(grid, level):
    views = lenses(grid)
    i = int(level)
    if i == level:
        return views[i]
    return _Lens(*(a + (b - a) * (level - i) for a, b in zip(views[i], views[i + 1])))


def _height(grid, heights, smooth):
    # Center each hill on the authored elevation, then blend toward the rolling
    # spline. A one-cell summit retains its crown without vertical stairs.
    controls = np.pad(
        np.array(
            [
                [-64 if c in "~+" else 256 * int(h) for c, h in zip(row, hr)]
                for row, hr in zip(grid, heights)
            ],
            np.int64,
        ),
        1,
        constant_values=-64,
    )
    return (_blend(controls) * 3 + smooth * 5 + 4) // 8


def _blend(controls):
    """Interpolate a padded 15 by 15 control grid in fixed point."""
    cell, t = np.divmod(np.arange(_SIZE) + _UNIT // 2, _UNIT)
    weight = t * t * (3 * _UNIT - 2 * t)
    span = _UNIT**3
    rows = controls[:, cell] * (span - weight) + controls[:, cell + 1] * weight
    relief = rows[cell] * (span - weight[:, None]) + rows[cell + 1] * weight[:, None]
    return relief // (span * span)


def _grade(grid, heights, field, ramp):
    """Ease climbs where a step toward the camera would look like a retreat.

    Limit the difference at adjacent walkable centers to about 100/256 of
    a height unit. Split each correction between the two ends. Leave steep
    cliffs, landmarks, bridge piers and gameplay elevation records alone.
    """
    centers = field[12::_UNIT, 12::_UNIT]
    desired = centers.copy()
    levels = np.array([list(map(int, row)) for row in heights])
    walkable = np.array([[tile in ".=@*>" for tile in row] for row in grid])
    edges = []
    for a, b in ((np.s_[1:, :], np.s_[:-1, :]), (np.s_[:, 1:], np.s_[:, :-1])):
        join = walkable[a] & walkable[b] & (abs(levels[a] - levels[b]) <= 1)
        edges.append((a, b, join))
    for _ in range(7):
        for a, b, join in edges:
            delta = desired[a] - desired[b]
            half = (np.maximum(0, abs(delta) - 100) + 1) // 2
            shift = half * np.sign(delta) * join
            desired[a] -= shift
            desired[b] += shift
    # Fade corrections into the same shoreline as the original field.
    gain = np.maximum(64, ramp[12::_UNIT, 12::_UNIT])
    controls = np.pad((desired - centers) * 256 // gain, 1)
    return field + (_blend(controls) * ramp + 128) // 256


def _blur(plane, radius):
    k = 2 * radius + 1
    padded = np.pad(plane, ((radius + 1, radius), (radius + 1, radius)))
    sums = padded.cumsum(0).cumsum(1)
    return (
        sums[k:, k:] - sums[:-k, k:] - sums[k:, :-k] + sums[:-k, :-k] + k * k // 2
    ) // (k * k)


def _shore_distance(land):
    # A capped chamfer distance in texels. One diagonal step every third
    # erosion keeps the rounded corners and diagonal inlets at similar widths.
    distance = np.zeros_like(land, dtype=np.int32)
    inner = land.copy()
    for step in range(_UNIT):
        distance += inner
        horizontal = inner[:, 1:-1] & inner[:, :-2] & inner[:, 2:]
        neighbor = horizontal if step % 3 == 0 else inner[:, 1:-1]
        inner[1:-1, 1:-1] = horizontal[1:-1] & neighbor[:-2] & neighbor[2:]
    return distance


def _shadow(grid, height):
    # Approximate each obstacle with its plan and roof height, then march
    # toward the northwest sun. The same rays include neighbouring hills.
    cover = height.copy()
    for z, row in enumerate(grid):
        for x, tile in enumerate(row):
            if tile not in "^HT#":
                continue
            u, v = x * _UNIT + 12, z * _UNIT + 12
            radius, rise = {
                "^": (8, 306),
                "H": (9, 293),
                "T": (8, 506),
                "#": (7, 146),
            }[tile]
            region = cover[v - radius : v + radius + 1, u - radius : u + radius + 1]
            y, xoff = np.ogrid[-radius : radius + 1, -radius : radius + 1]
            mask = xoff**2 + y**2 <= radius**2 if tile in "^#" else np.s_[:]
            # A tapered crown casts a narrower shadow at its tip.
            roof = height[v, u] + rise - (xoff**2 + y**2) * rise // (3 * radius**2)
            region[mask] = roof[mask]
    shade = np.zeros_like(height, dtype=bool)
    for step in range(1, 18):
        x, y = step * 3, step * 2
        shade[y:, x:] |= cover[:-y, :-x] > height[y:, x:] + step * 38 + 20
    return shade


def _pasture(grid, field, theme):
    f = np.pad(field, 4, mode="edge")
    dx = f[4:-4, 8:] - f[4:-4, :-8]
    dz = f[8:, 4:-4] - f[:-8, 4:-4]
    shade = _shadow(grid, field)
    light = (14 * dx + 10 * dz) // 22 - (dx * dx + dz * dz) // 740 + field // 25 + 8
    if theme == "meadow":
        # Broad patches bend over the contours and clarify slope direction.
        z, x = np.ogrid[:_SIZE, :_SIZE]
        plots = ((x + 7) // 36 + (z + 17) // 36) & 1
        light += 88 * plots - 44
    light[shade] = np.minimum(-20, light[shade] - 60)
    return np.select(
        [light < -105, light < -12, light > 66], [_TREE, _SHADE, _SUN], _GRASS
    ).astype(np.uint8)


def _slope_light(grid, field, theme):
    """Cel-shade a softened copy of the surface without moving any terrain."""
    # A half-cell baseline is 12 texels or 128 units of 8.8 height.
    # Use its normal for light from the same northwest sun as _shadow.
    f = np.pad(_blur(field, 5), 6, mode="edge")
    dx = f[6:-6, 12:] - f[6:-6, :-12]
    dz = f[12:, 6:-6] - f[:-12, 6:-6]
    length = np.sqrt(dx * dx + dz * dz + 128**2)
    light = (60 * dx + 40 * dz + 70 * 128) / length + np.minimum(field, 448) / 11
    # Broad field edges bend with the relief. Feather their light in map
    # space, so far banks keep a contour without the old hard corners.
    z, x = np.ogrid[:_SIZE, :_SIZE]
    plots = ((x + 7) // 40 + (z + 17) // 40) & 1
    contrast = 24 if theme == "meadow" else 8
    light += _blur((2 * plots - 1) * contrast, 3)
    shade = _shadow(grid, field)
    light[shade] = np.minimum(light[shade] - 84, 38)
    return np.select(
        [light < 33, light < 89, light > 118], [_TREE, _SHADE, _SUN], _GRASS
    ).astype(np.uint8)


@lru_cache(maxsize=6)
def surface(grid, heights, theme, relief=False):
    """Return 8.8 heights and a pre-lit indexed surface. Ink 255 means water."""
    smooth, original, _, _ = _hills(grid, heights, theme)
    field = _height(grid, heights, smooth)
    # Roll a grassy bank down to the river instead of adding a rock wall
    # below each dry tile. The same height samples place the actors' feet.
    mask = (original != 255).astype(np.int32) * 256
    land = _blur(_blur(mask, 8), 5) >= 128
    distance = _blur(8 * _shore_distance(land), 3)
    ramp = 256 - (192 - distance) ** 2 * 256 // (192 * 192)
    if relief == "strata":
        # A short upper shelf ends in a steeper seaward face. Its height is
        # sampled again for every actor, so feet follow the authored surface.
        ramp = 256 - (192 - distance) ** 4 * 256 // (192 ** 4)
    field = ((field + 85) * ramp + 128) // 256 - 85
    field = _grade(grid, heights, field, ramp)
    tones = _slope_light(grid, field, theme) if relief else _pasture(grid, field, theme)

    if relief == "strata":
        # Expose stone only on the seaward slope. The world-space contour
        # bands turn with the island and share the terrain depth buffer.
        f = np.pad(_blur(field, 4), 4, mode="edge")
        dx = f[4:-4, 8:] - f[4:-4, :-8]
        dz = f[8:, 4:-4] - f[:-8, 4:-4]
        coast = (distance < 125) & (field > -70)
        light = 3 * dx + 2 * dz
        band = (field // 64) % 4
        stone = np.where(light > 60, _ROCK, _DEEP)
        stone = np.where((band == 0) & (light > 60), _DEEP, stone)
        stone = np.where((band == 3) & (light < -100), _INK, stone)
        tones[coast] = stone[coast]

    # The dark contact patch stays under the trunk as the sunlit side turns.
    y, x = np.ogrid[-8:9, -8:9]
    contact = x * x + y * y <= 64
    for z, row in enumerate(grid):
        for i, tile in enumerate(row):
            u, v = i * _UNIT + 12, z * _UNIT + 12
            if tile in "^HT#":
                tones[v - 8 : v + 9, u - 8 : u + 9][contact] = _TREE
            elif not relief and tile == "." and theme == "meadow":
                seed = (i * 17 + z * 23 + i * z * 3) % 17
                if seed > 5 or tones[v, u] == _TREE:
                    continue
                # A few clover patches travel with the ground rather than the screen.
                tint = _GRASS if tones[v, u] == _SUN else _SUN
                for sx, sz in ((0, 0), (-5, 3), (4, -4)):
                    tones[v + sz : v + sz + 3, u + sx : u + sx + 4] = tint

    # Narrow the ochre road, leaving a darker verge for contrast against sun.
    route = (original == _PATH) | (original == _LIGHT)
    road = route.copy()
    for axis in (0, 1):
        for side in (3, -3):
            road &= np.roll(route, side, axis=axis)
    tones[distance <= 14] = _DEEP if relief == "strata" else _SHADE
    tones[route & ~road] = _TREE if relief and theme == "meadow" else _SHADE
    tones[road] = _PATH
    tones[~land & ~road] = 255
    return field, tones


def crown(scene, variant, trim=False):
    """Many trees at different distances have exactly the same raster."""
    if trim and scene.scale < 0.45:
        return _stump(scene.x, scene.y)
    radius = min(12, max(2 if trim else 3, round((4.75 + 0.5 * variant) * scene.scale)))
    stem = max(2 if trim else 4, round(4.6 * scene.scale))
    sun = round((0.55 * scene.s - 0.83 * scene.c) * radius)
    return _crown(scene.x, scene.y, radius, stem, sun, variant)


@lru_cache(maxsize=512)
def _crown(x, y, radius, stem, sun, variant):
    """Three overlapping tufts, one continuous outline and a lit shoulder."""
    from PIL import Image, ImageDraw

    stamp = Image.new("L", (48, 88), 255)
    draw = ImageDraw.Draw(stamp)
    base = y - stem
    trunk = max(1, radius // 5)
    draw.rectangle((x - trunk, base - 3, x + trunk, y), _INK)
    if radius >= 5:
        draw.line((x, base, x, y - 1), _TREE)
    top = base - radius - radius // 2 - (variant == 1) * max(1, radius // 2)
    branch = max(2, 3 * radius // 5)
    lobes = (
        (-radius // 2, base - radius, branch),
        (radius // 2, base - radius + 1, branch),
        (0, top, max(2, 3 * radius // 4)),
    )
    # Join the profiles before drawing. Interior outlines would break
    # the small tree into dark squares when a tile is shared.
    bounds = {}
    for offset, center, r in lobes:
        for j in range(-r, r + 1):
            width = int(sqrt(r * r + r // 2 - j * j))
            row = center + j
            lo, hi = bounds.get(row, (30, -30))
            bounds[row] = min(offset - width, lo), max(offset + width, hi)
    first, last = min(bounds), max(bounds)
    for row, (left, right) in bounds.items():
        draw.line((x + left, row, x + right, row), _INK)
        if row not in (first, last) and left + 1 <= right - 1:
            draw.line((x + left + 1, row, x + right - 1, row), _TREE)
    for offset, center, r in lobes:
        for j in range(-r + 1, r):
            width = int(sqrt(r * r + r // 2 - j * j))
            row = center + j
            lo, hi = bounds[row]
            left = max(offset - width, lo + 1)
            right = min(offset + width, hi - 1)
            if left > right:
                continue
            if j < r // 2:
                draw.line((x + left, row, x + right, row), _SHADE)
            gleam = min(right, max(left, offset + sun // 3))
            w = max(0, (r - 1 - abs(j + r // 2)) // 2)
            if j <= 0:
                draw.line(
                    (x + max(left, gleam - w), row, x + min(right, gleam + w), row),
                    _GRASS,
                )
            if j == -r // 2 and r >= 4:
                draw.line(
                    (x + max(left, gleam - 1), row, x + min(right, gleam + 1), row),
                    _SUN,
                )
    return np.asarray(stamp)


def bridge(scene, links, view, across, along, turns):
    """Keep the piers visible while the two halves slide out to meet.

    turns is the absolute distance to the unlocked stop, in quarter turns.
    There are no playable intermediate stops, so the bridge can move through
    half a quarter turn without changing where the player can walk.
    """
    t = min(1, turns * 2)
    gap = 0.42 * t * t * (3 - 2 * t)
    draw = scene.base
    c, s = scene.c, scene.s
    # Sort the arms by depth, including T junctions and elbows.
    arms = [
        (dx * s + dz * c, dx * c - dz * s)
        for active, (dx, dz) in zip(links, ((0, -1), (1, 0), (0, 1), (-1, 0)))
        if active
    ]
    anchor = view.distance / (view.distance - along)
    left = scene.x - round(view.width * across * anchor)
    top = scene.y - round(view.depth * along * anchor)
    for forward, right in sorted(arms):

        def point(d, r, h=0, forward=forward, right=right):
            z = along + d * forward + r * right
            x = across + d * right - r * forward
            scale = view.distance / (view.distance - z)
            # The stamp is centred on a rounded anchor. Project each end
            # directly to avoid wobbling by a pixel as the anchor moves.
            return (
                left + round(view.width * x * scale),
                top + round((view.depth * z - view.rise * h) * scale),
            )

        for r in (-0.32, 0.32):
            draw.polygon(
                [
                    point(d, r, h)
                    for d, h in ((0.74, 0), (0.74, -0.22), (gap, -0.22), (gap, 0))
                ],
                _TREE,
            )
        draw.polygon(
            [
                point(d, r)
                for d, r in ((0.74, -0.32), (0.74, 0.32), (gap, 0.32), (gap, -0.32))
            ],
            _PATH,
        )
        for d in (0.24, 0.51):
            if d > gap:
                draw.line((point(d, -0.28), point(d, 0.28)), _SHADE)
        for r in (-0.32, 0.32):
            draw.line((point(0.68, r), point(gap, r)), _TREE)
            draw.line((point(0.53, r, -0.19), point(0.53, r, 0.32)), _INK)
            draw.line((point(0.53, r, 0.26), point(gap, r, 0.26)), _TREE)
            draw.point(point(0.53, r, 0.32), _PATH)


def hut(scene):
    scene.scale = max(0.81, scene.scale)
    scene.relief = max(0.79, scene.relief)
    scene.prism(4.5, 0, 8, _LIGHT, _LIGHT)
    # Chunky shutters and a front door.
    for a, b in ((0, 1), (0, -1), (-1, 0), (1, 0)):
        if a * scene.s + b * scene.c <= 0.2:
            continue

        def side(offset, h, a=a, b=b):
            return 4.5 * a + b * offset, 4.5 * b - a * offset, h

        scene.poly([side(k, h) for k, h in ((-1, 0), (-1, 4), (1, 4), (1, 0))], _INK)
        for k in (-3, 3):
            scene.line(side(k, 3), side(k, 5), _INK)
    for z in (-1, 1):
        # Raised gables and triangular eaves.
        if z * scene.c > -0.15:
            scene.poly([(-6, 5 * z, 7), (6, 5 * z, 7), (6, 0, 14), (-6, 0, 14)], _ROOF)
            scene.line((-5, 4 * z, 8), (5, 4 * z, 8), _INK)
            scene.line((-4, z, 12), (-2, z, 12), _LIGHT)
            scene.line((0, z, 12), (0, 3 * z, 10), _INK)
            scene.line((-4, 3 * z, 10), (-3, 3 * z, 10), _INK)
        if z * scene.s > 0:
            scene.poly([(6 * z, -5, 7), (6 * z, 5, 7), (6 * z, 0, 14)], _ROOF)
            scene.line((6 * z, 0, 9), (6 * z, 0, 11), _LIGHT)
    scene.line((-5, 0, 14), (5, 0, 14), _LIGHT)
    x, y = scene.point(3, 0, 14)
    scene.base.rectangle((x - 1, y - 4, x + 1, y), _INK)
    scene.base.line((x - 1, y - 4, x + 1, y - 4), _LIGHT)


@lru_cache(maxsize=4)
def _stump(x, y):
    pixels = np.full((88, 48), 255, np.uint8)
    pixels[y - 1 : y + 1, x - 2 : x + 3] = _INK
    pixels[y - 1, x - 1 : x + 2] = _GRASS
    pixels[y, x - 1 : x + 2] = _TREE
    return pixels
