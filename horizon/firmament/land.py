"""A tessellated river valley and three layers of sky.

The moving texture occupies one signed pattern bank (256 tiles). All strips
share it. CGB attributes supply reflections and four sets of material colors.
The hardware renderer chooses the longitudinal phase, altitude and lateral
sample position independently at play time. Only the artwork is packed here.
"""

from functools import lru_cache
from math import cos, sin, pi
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

WIDTH = 256
HEIGHT = 80
DISTANCE = (576, 640, 800)
FOCAL = 84
CAMERA = 64
STRIP = WIDTH * HEIGHT // 64

# Three sky bands, four surfaces and the instrument panel.
LIGHTS = {
    "sun": """
        1246a2 1b86eb 88e9fb fff4b5
        429de0 88e9fb ffd497 fffff1
        2b5ba4 507bbf 8dbff2 ffe8bd
        155798 208ecc 33c7dc fcf5bc
        086264 269b72 70d468 cce863
        184077 2a7a8b 38b48b ffed85
        145b86 38c1ce 72d37c fff2ae
        2d5e98 111934 f9be58 fff9d6
    """,
    "ember": """
        483790 99408e ff8567 fff096
        ac4183 ff8567 ffbe74 fff8bd
        512456 99467d d8698d ffd488
        703268 db5553 ff943a fff59a
        42356e 935376 d77b7a fbc371
        361e56 713360 e77458 ffdf79
        5b2356 e97347 f9a264 fff49a
        794678 21102e f69a49 fff9d6
    """,
    "moon": """
        100f4a 202477 3b46b4 d9ffff
        22286c 3b46b4 5366d4 7fa3ef
        15123e 2c2374 4051a9 46bdcd
        131945 184986 247da6 7bcde5
        112450 1a4770 157f95 55d7b4
        12193c 303472 4586a4 87eabb
        162856 2597b4 32c6b1 c3fff5
        3f457f 0d1231 80eed5 ffecd6
    """,
}


def colors(light):
    return np.asarray([list(bytes.fromhex(c)) for c in LIGHTS[light].split()], np.uint8)


def rgb555(rgb):
    r, g, b = (np.asarray(rgb, np.uint16) >> 3).T
    return (r | (g << 5) | (b << 10)).astype("<u2").tobytes()


def tiles(matrix):
    h, w = matrix.shape
    return matrix.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)


def encode(patterns):
    p = np.asarray(patterns, dtype=np.uint8).reshape(-1, 8)
    return np.packbits(np.stack([p & 1, p >> 1], axis=1), axis=2).tobytes()


def _sun(d, center):
    x, y = center
    for a, b in [(10, -2), (12, 2), (14, 6), (16, 9), (17, 12)]:
        d.line((x - a, y + b, x + a, y + b), 2)
    d.ellipse((x - 12, y - 12, x + 12, y + 12), 2)
    d.ellipse((x - 9, y - 9, x + 9, y + 9), 3)
    d.line((x - 12, y + 4, x + 6, y + 4), 2)
    d.line((x - 6, y + 7, x + 12, y + 7), 2)


def _cloud(d, x, y, span):
    # A rounded updraft catches warm light, with a blue shelf underneath.
    for dx, dy, col in [(0, 0, 3), (-3, 2, 2), (-5, 5, 0)]:
        for k, h in [(-12, 2), (-8, 5), (-2, 8), (4, 6), (9, 3), (13, 2)]:
            cx = x + span * k // 16 + dx
            r = max(1, span * h // 22)
            d.ellipse((cx - r - 1, y - r + dy, cx + r + 1, y + r + dy), col)
    d.rectangle((x - span - 3, y, x + span + 2, y + 14), 1)
    d.line((x - span // 2, y, x + span // 2, y), 3)
    d.line((x - span // 3, y + 1, x + 1, y + 1), 0)

def sky(light):
    art = Image.new("L", (256, 64))
    d = ImageDraw.Draw(art)
    rng = random.Random(799)
    d.rectangle((0, 14, 255, 31), 1)
    for x in range(0, 256, 4):
        d.point((x, 13), 1)
        d.point((x + 2, 14), 0)
    d.rectangle((0, 27, 255, 63), 2)
    for x, y, length in [
        (9, 22, 17), (25, 19, 8), (126, 25, 28), (218, 18, 26), (233, 21, 12),
        (46, 23, 16), (66, 22, 22), (92, 25, 12), (118, 24, 18), (209, 27, 10),
    ]:
        d.line((x, y, x + length, y), 2)
    if light == "moon":
        for i in range(43):
            x, y = rng.randrange(256), rng.randrange(6, 28)
            d.point((x, y), 3)
            if i % 12 == 0:
                d.line((x, y - 1, x, y + 1), 3)
                d.line((x - 1, y, x + 1, y), 3)
        d.ellipse((171, 12, 188, 29), 3)
        d.ellipse((167, 10, 184, 26), 1)
    else:
        _sun(d, (171, 24))
    rng = random.Random(799)
    # Cloud tops in the upper sky stay fixed to the sun.
    for x, y, width in [(66, 26, 20), (42, 26, 15), (118, 28, 25), (202, 26, 20)]:
        d.line((x - width, y, x + width, y), 2)
        d.line((x - width // 2, y - 1, x + width // 2, y - 1), 2)
        d.line((x + 2, y - 2, x + width // 3, y - 2), 2)
    # A middle layer of clouds can move without tearing the long horizon.
    d.rectangle((0, 32, 255, 47), 1)
    for x, y, span in [(11, 41, 15), (48, 45, 28), (84, 43, 24), (110, 44, 14),
                       (164, 43, 27), (192, 45, 18), (226, 45, 29)]:
        _cloud(d, x, y, span)
    for x, y, w in [(6, 45, 21), (110, 40, 16), (98, 43, 11), (176, 46, 13)]:
        d.line((x, y, x + w, y), 3)
    # Angular peaks and hanging settlements along the horizon.
    d.rectangle((0, 48, 255, 63), 3)
    for x in range(-10, 276, 13):
        y = rng.randint(48, 55)
        d.polygon([(x - 24, 61), (x, y), (x + 18, 61)], 2)
    for x in range(-10, 276, 24):
        y = rng.randint(49, 58)
        d.polygon([(x - 23, 63), (x, y), (x + 19, 63)], 1)
        d.polygon([(x, y), (x + 4, y + 6), (x + 7, y + 5), (x + 19, 63)], 2)
    for x in [1, 27, 36, 72, 84, 107, 133, 158, 198, 209, 224, 247]:
        y = rng.randint(53, 60)
        d.polygon([(x - 14, 63), (x - 6, y + 3), (x, y), (x + 12, 63)], 0)
        d.line((x - 4, y + 2, x, y), 2)
        if x % 2:
            d.rectangle((x - 2, y - 2, x + 1, y + 2), 0)
            d.line((x, max(48, y - 7), x, y), 0)
            d.point((x, max(48, y - 7)), 3)
    d.line((0, 63, 255, 63), 1)
    return np.asarray(art)


def horizon_data(strip):
    """Keep one quarter of the 256 × 16 ridge in each 256-byte transfer."""
    return encode(tiles(strip).reshape(2, 4, 8, 8, 8).swapaxes(0, 1))


def sky_data():
    # Both maps stay resident. The last 64 cells are unique to the ridge.
    library = {}
    maps = bytearray()
    for light in ("sun", "moon"):
        art = sky(light)
        for tile in tiles(art[:48]):
            code = encode(tile)
            maps.append((128 + library.setdefault(code, len(library))) & 255)
        for row in range(2):
            for col in range(32):
                maps.append(18 + 16 * (col // 8) + row * 8 + col % 8)
    if len(library) > 146:
        raise ValueError(f"Upper sky took {len(library)} tiles")
    attrs = bytes(128) + bytes([1]) * 64 + bytes([2]) * 64
    dictionary = b"".join(library).ljust(2336, b"\0") + horizon_data(art[48:])
    return dictionary, bytes(maps), attrs


# The same amount of chip memory holds three distinct landscapes. One
# map step equals one frame at each default route's cruising speed.
WORLDS = ((192, 3), (160, 4), (160, 5))


@lru_cache(None)
def edge(world, z, side):
    t = z * (2 * pi / DISTANCE[world])
    if world == 0:
        center = 19 * sin(2 * t) + 7 * cos(5 * t)
        return center + side * (39 + 10 * cos(3 * t + side) + 5 * sin(7 * t))
    center = 21 * sin(3 * t + 0.4) - 8 * sin(t)
    return center + side * (41 + 16 * cos(4 * t + side) + 5 * sin(5 * t))


@lru_cache(None)
def column(world, z, side, step):
    t = z * (2 * pi / DISTANCE[world])
    x = edge(world, z, side) + step * side * 32
    if world == 0:
        y = (
            10 + 4 * sin(3 * t + side) + step * 2 + (3 + 3 * step) * sin(t * 5 + step * 1.5)
            + side * step * 3 * cos(2 * t)
        )
    else:
        rim = 16 + int(2.4 * (sin(3 * t) + side * cos(5 * t))) * 4
        y = rim + min(step, 2) * 6 + max(0, cos(7 * t + step) * 16)
    return x, min(43, max(4, y))


def project(x, y, z):
    return round(128 + x * FOCAL / z), round((CAMERA - y) * FOCAL / z)


def water(d, world, distance, quiet):
    # Far glints merge into mist, while perspective stretches the highlights
    # nearest the plane into a long trail. World-space stripes cast shadows.
    period = DISTANCE[world]
    for i in range(HEIGHT):
        z = FOCAL * CAMERA / (i + 0.5)
        t = (z + distance) % period
        angle = 2 * pi * t / period
        stripe = int(t * (12, 16, 20)[world] / period)
        tone = 1 if (stripe + world) % 2 else 2
        if world == 2:
            tone -= 1
        if i < 8:
            tone = 1
        d.line((0, i, 255, i), tone)
        # A long, broken sun track. The shadow and the specular marks ride
        # on the water plane at the same speed as the rock walls.
        if i < 9:
            continue
        if world == 2 and quiet:
            # One reflection running down the middle of the ice channel.
            x = 128 + int((18 * sin(2 * angle) + 6 * sin(5 * angle)) * FOCAL / z)
            u = int(t) % 40
            w = 1 + i // 17
            if u < 8:
                d.line((x - w, i, x + w, i), 3 if u < 2 else 2)
            elif 22 < u < 28:
                d.line((x + 16, i, x + 16 + w, i), 2)
            continue
        for group in range(1 if world < 2 else 3):
            u = int(t * (1 + 0.25 * group)) + 17 * group
            u1 = int(t * 32 / period)
            x = 128 + int((11 + (u1 * 19 % 31) - 13 + 18 * sin(2 * angle)) * FOCAL / z)
            x += (0, -67, 56)[group]
            w = 1 + i // 10
            if u % 14 < 4:
                d.line((x - w, i, x + w, i), 3)
            elif u % 14 < 8 and world == 2:
                d.line((x - w * 2, i, x + w, i), 2)
            if u % 19 < 8:
                x -= 13 + int((u1 * 15 % 53) * FOCAL / z)
                d.line((x - i // 7, i, x + i // 9, i), tone ^ (1 if world == 2 else 3))


def _cliff(d, z0, z1, a, b, p, q, side, tier):
    # Vertical sediment bands turn with the mesa. Preserve the inside edge
    # in warm light and the outer cut in deep shadow.
    d.polygon([a, p, q, b], 8 if tier % 2 else 9)
    if z0 > 240:
        return
    if p[1] > a[1] or q[1] > b[1]:
        return
    for i, shade in ((3, 0), (5, 9), (6, 8)):
        l = (p[0], a[1] + (p[1] - a[1]) * i // 8)
        r = (q[0], b[1] + (q[1] - b[1]) * i // 8)
        d.line((l, r), shade, width=1 if i == 3 or z1 > 130 else 2)
    d.line((a, p), 8 if side == 1 else 9)
    d.line((a, b), 3)


def _front(a, b, z0, z1, plane):
    if z0 >= plane:
        return project(*a, z0)
    t = (plane - z0) / (z1 - z0)
    return project(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, plane)


def _banks(d, distance, world, *, training=False):
    # Reproduce the original sample set only when rebuilding terrain.2bpp.
    # Gameplay draws every face with a visible far edge.
    plane = 3 if training else 12
    # A horizontal section is a chain of projected triangles. Draw the
    # distant row first to hide faces behind a closer crest.
    for tile_z in range((distance // 32 + 18) * 32, distance, -32):
        z1 = tile_z - distance
        z0 = z1 - 32
        if z1 <= plane or (training and z0 < plane):
            break
        for side in (-1, 1):
            w1 = tile_z % DISTANCE[world]
            w0 = (tile_z - 32) % DISTANCE[world]
            near = column(world, w0, side, 0)
            far = column(world, w1, side, 0)
            p0 = _front(near, far, z0, z1, plane)
            p1 = project(*far, z1)
            a = _front((near[0], 0), (far[0], 0), z0, z1, plane)
            b = project(far[0], 0, z1)
            tier = tile_z // 32
            if world == 0:
                d.line((a, b), 3, 1 if z0 > 100 else 2)
                d.polygon([a, p0, p1, b], 8 if tier & 1 else 9)
                if z0 < 165:
                    d.line((a, p0), 0)
            else:
                _cliff(d, z0, z1, a, b, p0, p1, side, tier)
            for step in range(1, 10):
                next_near = column(world, w0, side, step)
                next_far = column(world, w1, side, step)
                q0 = _front(next_near, next_far, z0, z1, plane)
                q1 = project(*next_far, z1)
                base = 5 if (tier + step) & 1 else 6
                if world == 1:
                    base = 5 if ((tier & 3) > 1) == (side == 1) else 6
                cut = _front(near, next_far, z0, z1, plane)
                d.polygon([cut, q0, q1], base)
                slope = next_far[1] - next_near[1]
                inset = -1 if slope < -9 else 1 if slope > 17 else 0
                d.polygon([p0, p1, q1, cut] if z0 < plane else [p0, p1, q1], base + inset)
                near = next_near
                if step == 1 and z0 < 220:
                    d.line((p0, p1), 7, width=2 if z0 < 100 and world else 1)
                p0, p1 = q0, q1
                if side * (q1[0] - 128) >= 128 and (training or side * (q0[0] - 128) >= 128):
                    break


def _atolls(d, distance):
    # Ice spires stand in loose formations with dark facets and a small
    # ring of surf. Thin distant points eventually resolve as rocky islands.
    for k in range(distance // 40 + 16, distance // 40, -1):
        z = k * 40 - distance
        if z < 18:
            continue
        i = k % 20
        for row in (2, 1, 0):
            side = -1 if (i + row) & 1 else 1
            x = side * (47 + (i * 19 % 30) + 69 * row)
            r = 14 + (7 * i + row * 2) % 14
            h = (i * 13 + row * 5) % 26 + (20 if row else 8)
            c = project(x, 0, z)
            if c[0] < -55 or c[0] >= 311:
                continue
            a = project(x - r, 0, z)
            b = project(x + r, 0, z)
            far = project(x + 4, 1, z + r)
            near = project(x + r // 3, 1, max(8, z - r * 0.75))
            tip = project(x + side * 3, h, z)
            point = project(x - r // 2, h // 2, z - 4)
            d.polygon((a, far, b, near), 2)
            d.polygon((a, tip, b, near), 4)
            d.polygon((a, tip, near), 6)
            d.polygon((a, point, near), 5)
            d.polygon((point, tip, ((point[0] + tip[0]) // 2, c[1] - 2)), 7)
            if z < 220:
                d.line((a, near, b), 3, width=1 if z > 105 else 2)
                d.line((tip, b), 8)


def valley(distance, world=0, *, quiet=True, training=False):
    art = Image.new("L", (WIDTH, HEIGHT), 2)
    d = ImageDraw.Draw(art)
    water(d, world, distance, quiet)
    if world < 2:
        _banks(d, distance, world, training=training)
    else:
        _atolls(d, distance)
    return np.asarray(art)


def paint(m):
    """Keep material boundaries legible where water and rock share a tile."""
    rgb = colors("sun")[12:28].astype(np.int32)
    paintbox = rgb[[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]]
    diff = np.sum((rgb.reshape(4, 1, 4, 3) - paintbox.reshape(1, 10, 1, 3)) ** 2, axis=-1)
    # Favor the mixed shore tile when a streak of white water meets grass.
    distance = diff.min(axis=2)
    index = diff.argmin(axis=2)
    t = tiles(m)
    choice = distance[:, t].sum(axis=(-1, -2)).argmin(axis=0)
    result = index[choice[:, None, None], t].astype(np.uint8)
    palettes = choice.astype(np.uint8) + 3
    # Aerial perspective. The last mountain ink doubles as distant haze.
    result[:32] = np.asarray((0, 1, 2, 2, 0, 0, 1, 2, 0, 0), np.uint8)[t[:32]]
    palettes[:32] = 2
    return result, palettes


def preview(field, attr):
    swatches = colors("sun")
    strip = swatches[(field + 4 * attr[:, None, None]).reshape(-1, 32, 8, 8)]
    return strip.transpose(0, 2, 1, 3, 4).reshape(-1, 256, 3)


def _mirrors(samples):
    p = samples.reshape(-1, 8, 8)
    return np.concatenate((p, p[:, :, ::-1], p[:, ::-1], p[:, ::-1, ::-1])).reshape(-1, 64)


def _classify(samples, book):
    other = _mirrors(book).T.copy()
    result = np.empty(len(samples), np.int32)
    rhs = (other * other).sum(axis=0)
    size = 2048
    for k in range(0, len(samples), size):
        score = samples[k : k + size] @ other
        score *= -2
        score += rhs
        result[k : k + size] = score.argmin(axis=1)
    return result


def codebook(patterns, n):
    """Train with horizontal and vertical CGB tile reflections enabled."""
    rng = np.random.default_rng(13)
    pts = patterns.reshape(-1, 64).astype(np.float32)
    examples = pts[::9].copy()
    # Keep solid fields exact.
    anchors = np.repeat(np.arange(4, dtype=np.float32), 64).reshape(4, 64)
    pool = examples[examples.min(axis=1) != examples.max(axis=1)]
    seeds = np.concatenate((anchors, pool[rng.choice(len(pool), n - 4, replace=False)]))
    flips = _mirrors(np.arange(64)[None, :])
    for _ in range(8):
        index = _classify(examples, seeds)
        best = index % n
        corrected = np.take_along_axis(examples, flips[index // n], 1)
        sums = np.zeros_like(seeds)
        np.add.at(sums, best, corrected)
        count = np.bincount(best, minlength=n)
        seeds = sums / np.maximum(count[:, None], 1).astype(np.float32)
        seeds[count == 0] = pool[rng.choice(len(pool), int((count == 0).sum()), replace=False)]
        seeds[:4] = anchors
    seeds = seeds.round()
    index = _classify(pts, seeds)
    return seeds.astype(np.uint8).reshape(-1, 8, 8), index % n, index // n


def pack_strips(tile_data, patterns, attrs, extra=16, *, optimize=False):
    planes = np.unpackbits(np.frombuffer(tile_data, np.uint8)).reshape(-1, 8, 2, 8)
    dictionary = planes[:, :, 0] + 2 * planes[:, :, 1]
    n = 256 - extra
    if len(dictionary) != n:
        raise ValueError("Wrong number of landscape tiles")
    # Repeated cells share their nearest-pattern lookup, including tie order.
    cells = np.ascontiguousarray(patterns, dtype=np.uint8).reshape(-1, 64)
    unique, inverse = np.unique(cells.view("V64").ravel(), return_inverse=True)
    result = _classify(unique.view(np.uint8).reshape(-1, 64).astype(np.float32),
                       dictionary.astype(np.float32))[inverse]
    compressor = _shared_compress if optimize else compress
    return compressor(patterns, attrs, dictionary, result % n, result // n, extra)


def atlas(extra=16):
    """Reuse the shared terrain tiles so editing one landscape cannot alter the others."""
    poses = (
        paint(valley(z * stride, world))
        for world, (frames, stride) in enumerate(WORLDS)
        for z in range(frames)
    )
    patterns, attrs = map(np.concatenate, zip(*poses))
    if extra == 16:
        # Trained on the original three routes using codebook() above.
        tileset = Path(__file__).with_name("terrain.2bpp").read_bytes()
    else:
        tileset = encode(codebook(patterns, 256 - extra)[0])
    return tileset, pack_strips(tileset, patterns, attrs, extra)


def compress(patterns, attrs, dictionary, ids, flips, extra=16):
    n = len(dictionary)
    approx = _mirrors(dictionary)[ids + n * flips].reshape(-1, 8, 8)
    diff = ((approx.astype(np.int16) - patterns) ** 2).sum(axis=(1, 2))
    # The middle 120 pixels remain visible even at large bank angles.
    # Spend the per-view escape budget where most eyes actually see it.
    diff = diff.reshape(-1, 10, 32)
    diff[:, :, 4:28] *= 3
    diff[:, 1:9, 8:24] *= 2
    rank = np.argsort(-diff.reshape(-1, STRIP), axis=1, kind="stable")[:, :extra]
    indices = rank + (np.arange(len(rank)) * STRIP)[:, None]
    ids[indices] = np.arange(n, 256)
    flips[indices] = 0
    attr = (attrs | (flips << 5) | 8).astype(np.uint8)
    tiles = ((ids + 128) & 255).astype(np.uint8)
    pages = []
    for i, idx in enumerate(indices):
        s = slice(i * STRIP, (i + 1) * STRIP)
        pages.append(tiles[s].tobytes() + attr[s].tobytes() + encode(patterns[idx]))
    return pages




def _shared_compress(patterns, attrs, dictionary, ids, flips, extra=16):
    n = len(dictionary)
    approx = _mirrors(dictionary)[ids + n * flips].reshape(-1, 8, 8)
    diff = ((approx.astype(np.int16) - patterns) ** 2).sum(axis=(1, 2))
    # The middle 120 pixels remain visible even at large bank angles.
    # Spend the per-view escape budget where most eyes actually see it.
    diff = diff.reshape(-1, 10, 32)
    diff[:, :, 4:28] *= 3
    diff[:, :, 8:24] *= 2
    diff *= ((np.arange(10) + 2) // 2)[None, :, None]
    rank = np.argsort(-diff.reshape(-1, STRIP), axis=1, kind="stable")
    # An escape pattern can serve every identical reflected cell in a view.
    # Walk foreground-weighted priority order. Duplicate shapes free escape
    # slots for the next most expensive shapes under that same weighting.
    pages = []
    for i, order in enumerate(rank):
        start = i * STRIP
        local = patterns[start:start + STRIP]
        variants = _mirrors(local).reshape(4, STRIP, 64).transpose(1, 0, 2)
        keys = [[row.tobytes() for row in tile] for tile in variants]
        modes = [min(range(4), key=lambda f: tile[f]) for tile in keys]
        canonical = [tile[f] for tile, f in zip(keys, modes)]
        selected = {}
        exact = []
        for k in order:
            if len(exact) == extra:
                break
            key = canonical[k]
            if key not in selected:
                selected[key] = len(exact)
                exact.append(np.frombuffer(key, np.uint8).reshape(8, 8))
                if len(exact) == extra:
                    break
        for k, key in enumerate(canonical):
            if key in selected:
                ids[start + k] = n + selected[key]
                flips[start + k] = modes[k]
        sl = slice(start, start + STRIP)
        attr = (attrs[sl] | (flips[sl] << 5) | 8).astype(np.uint8)
        tilemap = ((ids[sl] + 128) & 255).astype(np.uint8)
        pages.append(tilemap.tobytes() + attr.tobytes() + encode(exact).ljust(extra * 16, b"\0"))
    return pages



def training_tiles():
    """Rebuild the fixed 240-tile sheet from the original three landscapes."""
    patterns = [
        paint(valley(z * stride, world, quiet=False, training=True))[0]
        for world, (frames, stride) in enumerate(WORLDS)
        for z in range(frames)
    ]
    return encode(codebook(np.concatenate(patterns), 240)[0])


if __name__ == "__main__":
    from argparse import ArgumentParser
    from hashlib import sha256

    parser = ArgumentParser(description=training_tiles.__doc__)
    parser.add_argument("output", type=Path, help="New 2bpp file to create")
    output = parser.parse_args().output
    data = training_tiles()
    with output.open("xb") as stream:
        stream.write(data)
    print(sha256(data).hexdigest(), output)
