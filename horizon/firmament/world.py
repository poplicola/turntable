"""Per-route landscapes, in the same integer coordinate space as hangar/world.js."""

from functools import lru_cache
import re

import numpy as np

from . import land

# Nine banks hold 160 projected strips, the ridge and all route colors.
# Reuse unselected scenery before growing a 32-bank ROM to 64 banks.
SLOTS = (3, 14, 23, 32, 41, 50)
BANK = 16384
SHAPES = ("hills", "canyon", "isles", "harbor", "alpine")
TOWERS = (0, 96, 70, 54)
LANDMARKS = ("towers", "stamp", "both")
SIZES = (6, 8, 12, 16, 24)
WAVE = (0, 12, 23, 30, 32, 30, 23, 12, 0, -12, -23, -30, -32, -30, -23, -12)
BOUNDS = {
    "seed": (0, 65535),
    "width": (24, 68),
    "turn": (0, 32),
    "relief": (6, 48),
    "glints": (0, 3),
    "towers": (0, 3),
    "copies": (0, 4),
    "arcades": (0, 3),
    "falls": (0, 3),
    "mist": (0, 3),
    "occlusion": (0, 1),
    "smooth": (0, 1),
    "tree_light": (0, 1),
}
COLORS = ("sky", "water", "land", "rock", "tower")
DRAWINGS = {"ridge": (32, 16), "stamp": (8, 255), "path": (16, 32)}
STAMPS = {
    "Pines": [16, 16, 56, 16, 124, 56, 254, 16],
    "Palace": [16, 56, 16, 84, 214, 254, 238, 238],
    "Sail": [8, 12, 44, 110, 238, 8, 255, 126],
    "City": [2, 6, 38, 118, 118, 119, 255, 255],
    "Palm": [0, 102, 255, 189, 24, 8, 8, 12],
}

# These are starting points. Each drawing, material and slope stays editable.
PRESETS = {
    "Orchard": dict(
        shape="hills", seed=317, width=37, turn=27, relief=22, glints=3, towers=2, copies=3,
        sky="#37acf4", water="#1e9ccc", land="#47b85b", rock="#1b6881", tower="#cf5148",
        landmarks="towers", stamp=STAMPS["Pines"],
    ),
    "Rose gorge": dict(
        shape="canyon", seed=3112, width=42, turn=19, relief=34, glints=1, towers=2, copies=2,
        sky="#d76ead", water="#3492ab", land="#e86f72", rock="#7f386d", tower="#aa3965",
        landmarks="towers", stamp=STAMPS["Palace"],
    ),
    "Moon harbor": dict(
        shape="harbor", seed=99, width=48, turn=14, relief=44, glints=1, towers=3, copies=3,
        sky="#4c50ac", water="#1474a4", land="#8e6ed0", rock="#384d9d", tower="#29b8da",
        landmarks="both", stamp=STAMPS["City"],
    ),
    "Palm coast": dict(
        shape="isles", seed=654, width=39, turn=23, relief=36, glints=2, towers=1, copies=3,
        sky="#3587ce", water="#16a9b0", land="#6db64e", rock="#396574", tower="#b45056",
        landmarks="stamp", stamp=STAMPS["Palm"],
    ),
    "Alpine lake": dict(
        shape="alpine", seed=241, width=44, turn=18, relief=36, glints=1, towers=0, copies=2,
        sky="#55a8cf", water="#267b9c", land="#a9d4d8", rock="#486d87", tower="#d46039",
        landmarks="stamp", stamp=STAMPS["Pines"], mist=1,
    ),
}
DEFAULTS = dict(sun="Orchard", ember="Rose gorge", moon="Moon harbor")


def check(source, label):
    keys = {"shape", "landmarks", *BOUNDS, *COLORS, *DRAWINGS}
    if not isinstance(source, dict) or "seed" not in source or not source.keys() <= keys:
        raise ValueError(f"{label} needs a landscape seed and known fields")
    if "shape" in source and source["shape"] not in SHAPES:
        raise ValueError(f"{label} shape needs hills, canyon, isles, harbor or alpine")
    if "landmarks" in source and source["landmarks"] not in LANDMARKS:
        raise ValueError(f"{label} landmarks needs towers, stamp or both")
    for k, (low, high) in BOUNDS.items():
        if k in source and ((type(source[k]) is not int and not (k in ("smooth", "tree_light") and type(source[k]) is float and source[k].is_integer())) or not low <= source[k] <= high):
            raise ValueError(f"{label} {k} needs a whole number from {low} to {high}")
    for k in COLORS:
        if k in source and (not isinstance(source[k], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", source[k])):
            raise ValueError(f"{label} {k} needs a color such as #2176b8")
    for k, (length, limit) in DRAWINGS.items():
        if k in source:
            row = source[k]
            low = -limit if k == "path" else 0
            if not isinstance(row, list) or len(row) != length or any(
                type(n) is not int or not low <= n <= limit for n in row
            ):
                raise ValueError(f"{label} {k} needs {length} whole numbers from {low} to {limit}")


def noise(seed, index):
    # The low 16 bits are sufficient. Both runtimes round to the same pixels.
    n = ((seed ^ (index * 40503)) * 25173 + 13849) & 65535
    n = ((n ^ (n >> 7)) * 17187) & 65535
    return n >> 8


def skyline(seed):
    return [
        4 + (noise(seed, i) % 7) + ((32 + WAVE[(i * 3 + seed) & 15]) >> 4)
        for i in range(32)
    ]


def bends(seed, turn):
    return [
        (3 * WAVE[(2 * i + seed) & 15] + WAVE[(3 * i + (seed >> 4)) & 15]) * turn // 128
        for i in range(16)
    ]


def shore(seed, width, path, i, side):
    k = 2 * i + (side == 1)
    return side * max(9, width + path[i] * side + noise(seed, k) % 15 - 7)


def fit_rings(route):
    """Move ring centers above the channel. Preserve height and challenge settings."""
    style = profile(route["world"], route["light"])
    step = route["speed"] * 10
    centers = [
        sum(shore(style["seed"], style["width"], style["path"], j, side) for side in (-1, 1))
        for j in range(16)
    ]

    def sample(z):
        i, f = divmod(z, step)
        return (centers[i % 16] * (step - f) + centers[(i + 1) % 16] * f + step) // (2 * step)

    for j, gate in enumerate(route["gates"]):
        # At the instant of a crossing the ring sits 84 units in front
        # of the camera. Its world coordinate is constant during approach.
        z = 340 + j * 256
        x = sample(z)
        gate["x"] = x
        gate["bend"] = min(16, max(-16, (sample(z + 80) - x) // 2))


def profile(source, light):
    style = {"tree_light": 0, "smooth": 0, "occlusion": 0, "mist": 0, "arcades": 0, "falls": 0, **PRESETS[DEFAULTS[light]], **source}
    style["stamp"] = list(style["stamp"])
    style["ridge"] = list(source.get("ridge", skyline(style["seed"])))
    style["path"] = list(source.get("path", bends(style["seed"], style["turn"])))
    return style


def variation(seed, n):
    style = dict([PRESETS[name] for name in ("Orchard", "Rose gorge", "Moon harbor", "Palm coast")][n % 4])
    style["stamp"] = list(style["stamp"])
    style["seed"] = (seed + 2191 * n) & 65535
    return style


def ridge(style):
    """Draw the 256 × 16 ridge from 32 heights and an eight-pixel stamp."""
    seed, heights = style["seed"], style["ridge"]
    art = np.full((16, 256), 3, np.uint8)
    for x in range(256):
        i, f = divmod(x, 8)
        a, b = heights[i], heights[(i + 1) & 31]
        h = (a * (8 - f) + b * f + 4) // 8
        # Uneven saddles and long triangular faces catch the eastern light.
        # Wrap the samples so circling never shows a seam at the map edge.
        u = (x + seed) & 255
        a0 = 5 + (noise(seed, 180 + (u >> 4)) % 11)
        b0 = 5 + (noise(seed, 180 + (((u >> 4) + 1) & 15)) % 11)
        far = (a0 * (16 - (u & 15)) + b0 * (u & 15) + 8) >> 4
        art[16 - far :, x] = 2
        art[16 - h :, x] = 1
        if a > b:
            edge = (a - b) * (8 - f) // 8 + 1
            art[16 - h : 16 - h + min(h, edge), x] = 2
        front = max(1, (h + ((WAVE[(x // 4 + seed) & 15] + 32) >> 4)) // 3)
        art[16 - front :, x] = 0
    count = style["copies"] * 4
    for i in range(count):
        x = (i * 256 // count + noise(seed, 216 + i) % 9) & 255
        y = 9 - max(1, heights[((x + 4) & 255) >> 3] // 2)
        for j, bits in enumerate(style["stamp"]):
            for k in range(8):
                if bits & (128 >> k):
                    art[y + j, (x + k) & 255] = 0
    return art


def sprites(stamp):
    """Light the opaque cells of a silhouette, keeping each 8 x 16 pair together."""
    blob = bytearray()
    for side in SIZES:
        width = (side + 7) & ~7
        height = (side + 15) & ~15
        x0 = (width - side) // 2
        y0 = (height - side) // 2
        field = np.zeros((height, width), np.uint8)
        for y in range(side):
            for x in range(side):
                row = (y * 8 + 4) // side
                col = (x * 8 + 4) // side
                if stamp[row] & (128 >> col):
                    field[y0 + y, x0 + x] = 2
        paint = np.pad(field, 1)
        for y, x in zip(*np.nonzero(field)):
            if not paint[y + 2, x + 1] or not paint[y + 1, x + 2]:
                field[y, x] = 1
            elif not paint[y, x + 1] or not paint[y + 1, x]:
                field[y, x] = 3
        for y in range(0, height, 16):
            for x in range(0, width, 8):
                blob.extend(land.encode(field[y : y + 16, x : x + 8]))
    return blob


def inks(style, light):
    """Keep the instrument and ring colors fixed across landscapes."""
    def mix(a, b, f):
        return tuple((x * (16 - f) + y * f) // 16 for x, y in zip(a, b))

    def safe(c):
        # Leave the brightest yellow and white to the ring and wing tips.
        if c[0] > 216 and c[1] > 160:
            return (207, min(c[1], 208), c[2])
        return c

    base = [tuple(map(int, row)) for row in land.colors(light)]
    sky, water, grass, rock, tower = (tuple(bytes.fromhex(style[k][1:])) for k in COLORS)
    dark = (12, 19, 62)
    white = (210, 255, 251)
    warm = (250, 246, 126)
    night = light == "moon"
    swatches = [mix(c, sky, (6, 7, 4, 0, 5, 4, 2, 0, 1, 2, 2, 0)[j]) for j, c in enumerate(base[:12])]
    swatches[5] = swatches[2]
    swatches[8] = mix(swatches[8], rock, 5)
    swatches[9] = mix(swatches[9], grass, 3)
    swatches[11] = mix(swatches[5], swatches[11], 3)
    if style["mist"]:
        # The ridge palette also serves the distant valley. Lift its shadows
        # toward sky blue so the near material palettes keep the strongest contrast.
        swatches[8:12] = [mix(c, swatches[2], 5) for c in swatches[8:12]]

    def ramp(c, tint):
        v = mix(c, dark, 3 if night else 0)
        bright = tuple(min(246, x * 19 // 16 + 8) for x in v)
        return [safe(mix(v, dark, 9)), safe(mix(v, dark, 2)), safe(bright), safe(mix(bright, tint, 11))]

    sea, earth, wall = ramp(water, white), ramp(grass, white if night else warm), ramp(rock, white)
    sea[0] = mix(water, dark, 10)
    sea[1] = mix(water, dark, 2)
    sea[2] = mix(water, (55, 234, 240) if not night else (46, 141, 199), 5)
    sea[3] = mix(sea[2], white, 11) if not night else (105, 216, 244)
    earth[0] = mix(rock, dark, 4) if not night else mix(grass, dark, 12)
    earth[1] = mix(grass, rock, 6) if not night else mix(grass, dark, 6)
    earth[2] = mix(grass, warm, 4) if not night else mix(grass, (92, 68, 204), 6)
    earth[3] = mix(grass, warm, 9) if not night else (99, 224, 223)
    # Authored night colors keep opt-in forest faces attached to their trees.
    # Preserve the shared object highlight for target readability.
    object_highlight = earth[3]
    forest_moon = night and style["shape"] == "hills" and style.get("tree_light", 0)
    if forest_moon:
        earth[3] = safe(mix(mix(grass, sky, 5), white, 4))
    wall[2] = mix(rock, grass, 6) if not night else mix(rock, grass, 3)
    if style["shape"] == "alpine":
        # Snow shares four terrain inks with the dark evergreen silhouettes.
        earth = [mix(rock, dark, 9), mix(rock, grass, 4), mix(grass, white, 6), mix(grass, white, 13)]
        if night:
            earth[2:] = [mix(c, sky, 8) for c in earth[2:]]
    swatches.extend(sea + earth + [wall[0], wall[1], wall[2], earth[3]])
    swatches.extend([wall[0], sea[2], earth[2], sea[3]])
    swatches.extend(base[28:])
    beacon = ramp(tower, white)
    shadow = (5, 10, 36)
    objects = [
        dark, dark, beacon[2], mix(beacon[3], white, 5),
        dark, dark, wall[1], object_highlight if forest_moon else earth[3],
        dark, shadow, mix(shadow, water, 3), (181, 255, 234),
    ]
    return land.rgb555(swatches + objects)


def materials():
    """Precompute the cost of fitting mixed shoreline cells into each CGB palette."""
    rgb = land.colors("sun")[12:28].astype(np.int32)
    diff = np.sum((rgb.reshape(4, 1, 4, 3) - rgb[None, :12, None]) ** 2, axis=-1)
    return diff.min(axis=2), diff.argmin(axis=2).astype(np.uint8)


COST, INDEX = materials()
HAZE = (0, 1, 1, 1, 0, 0, 1, 1, 0, 0, 0, 1)


FOG_DISTANCE = (0, 350, 260, 210)
FOG_MAP = np.asarray((0, 1, 2, 3, 0, 1, 2, 3, 0, 0, 1, 2), np.uint8)

def fog_materials():
    base = land.colors("sun").astype(np.int32)
    choices = np.concatenate((base[12:28], base[8:12])).reshape(5, 4, 3)
    wanted = np.concatenate((base[12:24], base[8:12]))
    diff = ((choices[:, None] - wanted[None, :, None]) ** 2).sum(axis=-1)
    return diff.min(axis=2), diff.argmin(axis=2).astype(np.uint8)

FOG_COST, FOG_INDEX = fog_materials()

def cells(art, mist=0):
    t = land.tiles(art)
    if mist:
        choice = FOG_COST[:, t].sum(axis=(2, 3)).argmin(axis=0)
        choice[(t >= 12).all(axis=(1, 2))] = 4
        out = FOG_INDEX[choice[:, None, None], t]
        attr = np.asarray((3, 4, 5, 6, 2), np.uint8)[choice]
    else:
        choice = COST[:, t].sum(axis=(2, 3)).argmin(axis=0)
        out = INDEX[choice[:, None, None], t]
        attr = choice.astype(np.uint8) + 3
        attr[:32] = 2
        out[:32] = np.asarray(HAZE, np.uint8)[t[:32]]
    return out, attr


def settings():
    return dict(
        slots=SLOTS, shapes=SHAPES, towers=TOWERS, landmarks=LANDMARKS, sizes=SIZES, wave=WAVE, bounds=BOUNDS, colors=COLORS,
        drawings=DRAWINGS, stamps=STAMPS, presets=PRESETS, defaults=DEFAULTS,
        cost=COST.tolist(), index=INDEX.tolist(), haze=HAZE,
        fog_cost=FOG_COST.tolist(), fog_index=FOG_INDEX.tolist(), fog_map=FOG_MAP.tolist(), fog_distance=FOG_DISTANCE,
        paints={k: land.colors(k).tolist() for k in land.LIGHTS},
    )


def project(x, h, z):
    return 128 + (84 * x + z // 2) // z, (84 * (64 - h) + z // 2) // z


# The tallest cliff is 48 units high. At z=12 its top would land on row
# 112, safely below the 80-row map. Clip edges in world space so a bank
# survives until its last visible pixel crosses the bottom of the screen.
NEAR = 12


def front(a, b, z0, z1):
    if z0 >= NEAR:
        return project(*a, z0)
    span = z1 - z0
    x = a[0] * (z1 - NEAR) + b[0] * (NEAR - z0)
    h = a[1] * (z1 - NEAR) + b[1] * (NEAR - z0)
    scale = span * NEAR
    return 128 + (84 * x + scale // 2) // scale, (84 * (64 * span - h) + scale // 2) // scale


def along(a, b, n, d):
    return a[0] + (b[0] - a[0]) * n // d, a[1] + (b[1] - a[1]) * n // d


def triangle(m, a, b, c, ink):
    """Fill both boundary pixels so adjacent clipped faces never open a crack."""
    if b[1] < a[1]:
        a, b = b, a
    if c[1] < b[1]:
        b, c = c, b
    if b[1] < a[1]:
        a, b = b, a
    x0, y0 = a
    x1, y1 = b
    x2, y2 = c
    lo, hi = max(0, y0), min(79, y2)
    if lo > hi or max(x0, x1, x2) < 0 or min(x0, x1, x2) > 255:
        return
    if y0 == y2:
        m[y0, max(0, min(x0, x1, x2)) : max(x0, x1, x2) + 1] = ink
        return
    for y in range(lo, hi + 1):
        x = x0 + (x2 - x0) * (y - y0) // (y2 - y0)
        if y < y1:
            end = x0 + (x1 - x0) * (y - y0) // (y1 - y0)
        else:
            end = x1 if y1 == y2 else x1 + (x2 - x1) * (y - y1) // (y2 - y1)
        if x > end:
            x, end = end, x
        if end >= 0:
            m[y, max(x, 0) : end + 1] = ink


def quad(m, a, b, c, d, ink):
    triangle(m, a, b, c, ink)
    triangle(m, a, c, d, ink)


def line(m, a, b, ink):
    x0, y0 = a
    x1, y1 = b
    if max(y0, y1) < 0 or min(y0, y1) >= 80 or max(x0, x1) < 0 or min(x0, x1) >= 256:
        return
    if abs(y1 - y0) > abs(x1 - x0):
        if y1 < y0:
            x0, y0, x1, y1 = x1, y1, x0, y0
        for y in range(max(0, y0), min(79, y1) + 1):
            x = x0 + ((x1 - x0) * (y - y0) + (y1 - y0) // 2) // (y1 - y0)
            if 0 <= x < 256:
                m[y, x] = ink
    else:
        if x1 < x0:
            x0, y0, x1, y1 = x1, y1, x0, y0
        for x in range(max(0, x0), min(255, x1) + 1):
            y = y0 + ((y1 - y0) * (x - x0) + (x1 - x0) // 2) // max(1, x1 - x0)
            if 0 <= y < 80:
                m[y, x] = ink


class Terrain:
    """Build a closed loop. One strip advances the world by one cruising tick."""

    def __init__(self, speed, seed, shape, width, path, relief, glints, arcades=0, mist=0, falls=0, tree_light=0):
        self.tree_light = tree_light
        self.snowline = min(78, relief * 3)
        self.falls = falls
        self.flow = 0
        self.mist = mist
        self.arcades = arcades
        self.step = speed * 10
        self.seed, self.shape, self.glints = seed, shape, glints
        self.cuts = {}
        self.center = path
        self.props = {}
        for i in range(16):
            for side in (-1, 1):
                k = 2 * i + (side == 1)
                edge = abs(shore(seed, width, path, i, side))
                points = []
                for j in range(10):
                    wiggle = noise(seed, 40 + k * 10 + j)
                    wave = WAVE[(3 * i + j * 2 + (seed >> 5) + side) & 15]
                    if shape == "alpine":
                        peak = (10, 27, 39, 29, 43, 35, 45, 36, 44, 40)[j]
                        h = relief * (peak + (wave >> 3) + wiggle % 5) // 36
                    elif shape == "hills":
                        peak = 10 + (wave >> 2) + wiggle % 13 + min(4, j) * 10
                        h = relief * peak // 36
                    else:
                        peak = 23 + (wave >> 2) + (wiggle % 7 if j else 0)
                        h = (relief * peak // 28 // 4) * 4 + min(j, 2) * 4
                    points.append((side * (edge + j * 32), max(4, min(48, h))))
                self.cuts[i, side] = points
                items = []
                for j in range(4):
                    u = noise(seed, 400 + k * 4 + j)
                    v = noise(seed, 600 + k * 4 + j)
                    x = side * (edge + 20 + j * 64 + u % 12)
                    h = max(5, relief * (11 + v % 23) // 30)
                    items.append((x, 13 + u % 12, min(49, h), (u + v) & 3))
                self.props[i, side] = items

    def sea(self, m, distance):
        for y in range(80):
            z = 10752 // (2 * y + 1)
            t = z + distance
            i = (t // self.step) & 15
            # A directional reflection runs along the channel. Break its
            # silhouette into glints fixed in the same world as the banks.
            m[y] = 2 if y < 23 else 1
            f = t % self.step
            n = self.center[i] + (self.center[(i + 1) & 15] - self.center[i]) * f // self.step
            x = 128 + (n + 11) * 84 // z
            width = 2 + y // 9
            if y >= 23:
                v = noise(self.seed, 800 + i)
                start = x - width - (v & 7)
                m[y, start : x + width + (v >> 4)] = 2
                if self.shape == "harbor" and self.glints and y >= 38:
                    for side in (-1, 1):
                        sx = 128 + side * (7 + noise(self.seed, 1040 + i) % 21) * 84 // z
                        if f > self.step // 3:
                            m[y, sx : sx + 1 + y // 28] = 3
                        m[y, sx - 5 : sx - 3] = 2
                if f < self.step // 4:
                    m[y, x - 2 * width - 12 : x - width - 7] = 2
                if f > self.step * 3 // 4:
                    m[y, x + width + 9 : x + 2 * width + 17] = 2
            if y < 35 or not self.glints:
                continue
            if f < self.glints * 2 or (self.glints > 1 and f > self.step - 4):
                k = noise(self.seed, 950 + i) % 17 - 8 if i & 1 else -24
                w = 2 + y // 18
                m[y, x + k - w : x + k + w + 1] = 3

    def quay(self, m, distance):
        """Place the harbor on a continuous quay following the edited shoreline."""
        for y in range(8, 80):
            z = 10752 // (2 * y + 1)
            i, t = divmod(z + distance, self.step)
            width = 1 + y // 16
            for side in (-1, 1):
                near = self.cuts[i & 15, side][0][0]
                far = self.cuts[(i + 1) & 15, side][0][0]
                scale = self.step * z
                x = 128 + ((near * (self.step - t) + far * t) * 84 + scale // 2) // scale
                if side < 0:
                    m[y, :max(0, x)] = 4
                    m[y, max(0, x - width):max(0, x)] = 8
                else:
                    m[y, x:] = 4
                    m[y, x:x + width] = 8

    def grove(self, m, i, side, z):
        # Project the same rooted silhouettes from every position. Both
        # base vertices sit on the actual slope, including authored routes.
        near = self.cuts[i, side]
        far = self.cuts[(i + 1) & 15, side]
        for j in range(4, -1, -1):
            key = noise(self.seed, 1120 + 10 * i + j * 2 + (side == 1))
            if key < 86:
                continue
            d = self.step * (2 + (key & 3)) // 7
            depth = z + d
            if depth < 16 or depth > 425:
                continue
            k = j % 3
            u = 3 + (key >> 4) % 5
            a = along(near[k], near[k + 1], u, 8)
            b = along(far[k], far[k + 1], u, 8)
            x, h = along(a, b, d, self.step)
            height = min(49 - h, 10 + key % 16)
            if height < 7 or abs(x) * 84 > 136 * depth:
                continue
            cx, ground = project(x, h, depth)
            top = project(x, h + height, depth)[1]
            size = ground - top
            r = max(1, size // 3)
            if top >= 80 or cx < -r or cx > 255 + r:
                continue
            peak = (cx, top)
            base = (cx, ground)
            left = (cx - r, ground - max(1, size // 5))
            right = (cx + r, left[1])
            if self.shape in ("hills", "alpine"):
                if r > 1:
                    triangle(m, left, (cx - 2 * r, ground), base, 4)
                triangle(m, peak, left, base, 4)
                triangle(m, peak, base, right, 7 if self.tree_light and self.shape == "hills" else 5)
                if size > 6:
                    tier = (cx, top + (size * 3) // 5)
                    triangle(m, peak, tier, (cx - r, top + size // 2), 4)
                    triangle(m, peak, tier, (cx + r, top + size // 2), 6)
                    line(m, peak, (cx, ground - 2), 4)
            else:
                tl, tr = (cx - r, top), (cx + r, top + 1)
                quad(m, left, tl, peak, base, 8)
                quad(m, base, peak, tr, right, 9)
                triangle(m, tl, tr, (cx, top + 2), 7)
                if r > 2:
                    line(m, along(tl,left,1,3), along(tr,right,1,3), 9)
                    line(m, along(tl,left,2,3), along(tr,right,2,3), 8)

    def bank(self, m, i, side, z):
        near = self.cuts[i, side]
        far = self.cuts[(i + 1) & 15, side]
        end = z + self.step
        a = front((near[0][0], 0), (far[0][0], 0), z, end)
        b = project(far[0][0], 0, end)
        p = front(near[0], far[0], z, end)
        q = project(*far[0], end)
        if side > 0:
            # Shift the shadow onto the water plane. It stretches as the
            # river approaches the camera and follows each change in slope.
            back_x = far[0][0] - 4 - far[0][1] // 2
            c = front((near[0][0] - 4 - near[0][1] // 2, 0), (back_x, 0), z, end)
            d = project(back_x, 0, end)
            quad(m, a, b, d, c, 0)
        face = 8 + (1 if side < 0 else 0) + int(far[0][0] > near[0][0] + 10)
        quad(m, a, p, q, b, face)
        if z < 260:
            line(m, along(a, p, 3, 4), along(b, q, 3, 4), 8)

        if self.shape == "canyon" and z < 235:
            for n, ink in ((2, 8), (5, 9), (6, 8)):
                line(m, along(a, p, n, 8), along(b, q, n, 8), ink)
            line(m, a, p, 8)
        if z < 210:
            line(m, a, b, 2)
            if z < 135:
                line(m, along(a, b, 1, 8), along(a, b, 5, 8), 3)
        for j in range(1, 10):
            r = front(near[j], far[j], z, end)
            s = project(*far[j], end)
            # Signed face slopes along each triangle's two orthogonal
            # edges. A single fixed light replaces alternating patch colors.
            h0, h1 = near[j - 1][1], near[j][1]
            h2, h3 = far[j - 1][1], far[j][1]
            p1 = (h1 - h0) * side + (h3 - h1)
            p2 = (h3 - h2) * side + (h2 - h0)
            ink = 7 if p1 < -13 else 6 if p1 < 5 else 5 if p1 < 18 else 4
            shade = 7 if p2 < -13 else 6 if p2 < 5 else 5 if p2 < 18 else 4
            if self.shape == "alpine":
                ink = (7 if p1 < 5 else 6) if h0 + h1 + h3 >= self.snowline else (5 if p1 < 5 else 4)
                shade = (7 if p2 < 5 else 6) if h0 + h2 + h3 >= self.snowline else (5 if p2 < 5 else 4)
            # Preserve the diagonal of each roof triangle at the near plane.
            if z < NEAR:
                cross = front(near[j - 1], far[j], z, end)
                triangle(m, cross, r, s, ink)
                quad(m, p, q, s, cross, shade)
            else:
                triangle(m, p, r, s, ink)
                triangle(m, p, q, s, shade)
            if j == 1:
                line(m, p, q, 7 if side < 0 else 6)
            p, q = r, s
            if side * (p[0] - 128) >= 128 and side * (q[0] - 128) >= 128:
                break

        self.grove(m, i, side, z)

    def island(self, m, x, r, h, kind, z):
        if kind == 0:
            return
        a, b = project(x - r, 0, z), project(x + r, 0, z)
        near = project(x, 0, z - r // 2)
        far = project(x + 3, 0, z + r)
        apex = project(x + (kind - 2) * 3, h, z)
        left, right = project(x - r // 2, h * 3 // 4, z), project(x + r // 2, h // 2, z)
        quad(m, a, far, b, near, 0)
        quad(m, a, left, apex, near, 6)
        quad(m, b, right, apex, near, 4)
        triangle(m, a, project(x - r // 3, h // 2, z), near, 5)
        triangle(m, left, apex, along(apex, near, 1, 3), 7)
        if z < 206:
            line(m, a, near, 3)
            line(m, near, b, 3)

    def harbor(self, m, x, r, h, kind, z):
        sign = 1 if x > 0 else -1
        front, back = max(NEAR, z - self.step // 3), z + self.step // 3
        inside, outside = x - sign * r, x + sign * r
        a, b = project(inside, 0, front), project(inside, 0, back)
        c = project(outside, 0, front)
        p, q = project(inside, h, front), project(inside, h, back)
        r, s = project(outside, h, front), project(outside, h, back)
        quad(m, a, b, q, p, 8 + (kind & 1))
        quad(m, c, a, p, r, 4 + (kind >> 1))
        quad(m, p, q, s, r, 6)
        if kind == 2:
            cap = project(x, min(49, h + 8), max(1, z))
            triangle(m, p, q, cap, 5)
            triangle(m, p, cap, r, 6)
            line(m, p, cap, 7)
        if z < 230:
            line(m, q, p, 7)
            line(m, p, r, 7)
            line(m, a, c, 3)
            if h > 20:
                for n in (2, 5):
                    u, v = along(a, c, n, 7), along(p, r, n, 7)
                    line(m, u, v, 4)
                for n in range(2, 8, 2):
                    u, v = along(a, p, n, 8), along(c, r, n, 8)
                    line(m, u, v, 4)
                    for w in range(1, 6, 2):
                        if (w + n + kind) % 4:
                            line(m, along(u, v, w, 7), along(u, v, w + 1, 7), 7)
                line(m, p, a, 8)
                line(m, r, c, 4)

    def arcade(self, m, i, z):
        """A riverbank gallery with a curved opening and extruded stone roof."""
        if not self.arcades or i % (16 >> (self.arcades - 1)) != (self.seed & 3):
            return
        if z + self.step <= 8 or z > 650:
            return
        # Alternate banks across repeated landmarks. Keep the facade beside
        # the river so it never suggests a barrier in the flight corridor.
        side = 1 if ((i + self.seed) >> 2) & 1 else -1
        near = self.cuts[i, side][0][0] - side * 6
        far = self.cuts[(i + 1) & 15, side][0][0] - side * 6
        def archfront(a, b, z0, z1):
            if z0 >= 8:
                return project(*a, z0)
            span = z1 - z0
            x = a[0] * (z1 - 8) + b[0] * (8 - z0)
            h = a[1] * (z1 - 8) + b[1] * (8 - z0)
            scale = span * 8
            return 128 + (84*x + scale//2)//scale, (84*(64*span-h) + scale//2)//scale
        top = 56
        hs = (0, 38, 46, 49, 50, 49, 46, 38, 0)
        for n in range(7, -1, -1):
            z0 = z + self.step * n // 8
            z1 = z + self.step * (n + 1) // 8
            if z1 <= 8:
                continue
            x0 = near + (far - near) * n // 8
            x1 = near + (far - near) * (n + 1) // 8
            a = archfront((x0, hs[n]), (x1, hs[n + 1]), z0, z1)
            b = project(x1, hs[n + 1], z1)
            p = archfront((x0, top), (x1, top), z0, z1)
            q = project(x1, top, z1)
            outer0, outer1 = x0 + side * 9, x1 + side * 9
            # Recessed arch soffit behind the lit face.
            c = archfront((outer0, hs[n]), (outer1, hs[n + 1]), z0, z1)
            d = project(outer1, hs[n + 1], z1)
            quad(m, a, b, d, c, 8)
            quad(m, a, p, q, b, 9 if side < 0 else 8)
            r = archfront((outer0, top), (outer1, top), z0, z1)
            t = project(outer1, top, z1)
            quad(m, p, r, t, q, 10)
            if z0 < 280:
                line(m, a, b, 10)
                line(m, a, p, 8)
                line(m, p, q, 11)
        # Near end pier gives a broad, shaded face in the foreground.
        if z >= 8:
            quad(m, project(near, 0, z), project(near + side * 9, 0, z),
                 project(near + side * 9, top, z), project(near, top, z), 8)

    def waterfall(self, m, i, z):
        """A projected curtain follows the river wall and lands on its water plane."""
        if not self.falls or i % (16 >> (self.falls - 1)) != ((self.seed + 2) & 3):
            return
        z0, z1 = z + self.step * 2 // 5, z + self.step * 3 // 5
        if z1 <= NEAR or z0 > 480:
            return
        side = 1 if ((i + self.seed) >> 2) & 1 else -1
        near = self.cuts[i, side][0]
        far = self.cuts[(i + 1) & 15, side][0]
        x0, h0 = along(near, far, 2, 5)
        x1, h1 = along(near, far, 3, 5)
        x0 -= side * 2
        x1 -= side * 2
        h0, h1 = max(16, h0), max(16, h1)
        a = front((x0, 0), (x1, 0), z0, z1)
        b = project(x1, 0, z1)
        p = front((x0, h0), (x1, h1), z0, z1)
        q = project(x1, h1, z1)
        # Foam spreads onto the channel, giving the fall a visible depth anchor.
        c = front((x0-side*7, 0), (x1-side*7, 0), z0, z1)
        d = project(x1-side*7, 0, z1)
        quad(m, a, b, d, c, 2)
        line(m, c, d, 3)
        quad(m, a, p, q, b, 2)
        # Falling streaks use the same perspective as the cliff. The phase
        # loops over the 160 stored views, including the final-to-first seam.
        for n in (1, 3, 5, 7):
            u, v = along(a, b, n, 8), along(p, q, n, 8)
            line(m, u, v, 3 if n != 5 else 1)
        for n in range(3):
            f = (self.flow + n * 5) & 15
            u, v = along(a, p, f, 16), along(b, q, f, 16)
            line(m, u, v, 3 if n == 1 else 2)
        line(m, p, q, 3)
        line(m, a, b, 3)

    def view(self, frame):
        m = np.empty((80, 256), np.uint8)
        distance = frame * (self.step // 10)
        self.flow = frame & 15
        self.sea(m, distance)
        fog_depth = FOG_DISTANCE[self.mist]
        fog_rows = (5376 + fog_depth - 1) // fog_depth if self.mist else 0
        if self.mist:
            m[:fog_rows] = 12 + FOG_MAP[m[:fog_rows]]
        if self.shape == "harbor":
            self.quay(m, distance)
        props = self.shape in ("harbor", "isles")
        reach = 900 // self.step if self.shape in ("hills", "alpine") else 17
        for k in range(distance // self.step + reach, distance // self.step - 1, -1):
            z = self.step * k - distance
            if z + self.step <= (8 if self.arcades else NEAR):
                break
            for side in (-1, 1):
                if z + self.step <= NEAR or (props and z < 0):
                    continue
                if not props:
                    self.bank(m, k & 15, side, z)
                    continue
                for item in reversed(self.props[k & 15, side]):
                    x, radius, height, kind = item
                    # A passing building can have its center off screen and a
                    # visible back corner. Test the whole bounding box.
                    island = self.shape == "isles"
                    end = z + (radius if island else self.step // 3)
                    if (abs(x) - radius) * 84 > 128 * end or (64 - height) * 84 > 80 * end:
                        continue
                    if island:
                        if z >= 16:
                            self.island(m, *item, z)
                    else:
                        self.harbor(m, *item, z)
            self.arcade(m, k & 15, z)
            self.waterfall(m, k & 15, z)
            if self.mist and z >= fog_depth:
                band = m[:fog_rows]
                bare = band < 12
                band[bare] = 12 + FOG_MAP[band[bare]]
        return m


@lru_cache(maxsize=12)
def strips(atlas, speed, seed, shape, width, path, relief, glints, arcades=0, mist=0, falls=0, tree_light=0):
    geometry = Terrain(speed, seed, shape, width, path, relief, glints, arcades, mist, falls, tree_light)
    views = [cells(geometry.view(i), mist) for i in range(160)]
    patterns, attrs = map(np.concatenate, zip(*views))
    return land.pack_strips(atlas, patterns, attrs, optimize=True)


def assignment(routes):
    reserved = {SLOTS[list(land.LIGHTS).index(r["light"])] for r in routes if "world" not in r}
    free = iter(b for b in SLOTS if b not in reserved)
    used = []
    for i, route in enumerate(routes):
        if "world" not in route:
            continue
        style = profile(route["world"], route["light"])
        key = (route["speed"], route["light"], {k: (0 if k == "tree_light" and style["shape"] != "hills" else v) for k, v in style.items() if k not in ("occlusion", "smooth")})
        for original, bank in used:
            if original == key:
                break
        else:
            bank = next(free)
            used.append((key, bank))
        yield i, bank, style


def pack(rom, routes):
    atlas = bytes(rom[0x8000:0x8F00])
    filled = set()
    for i, bank, style in assignment(routes):
        if bank >= 32 and len(rom) == 32 * BANK:
            rom.extend(b"\xff" * (32 * BANK))
            rom[0x148] = 5
        at = 0x4115 + i * 256
        distance = TOWERS[style["towers"]]
        kind = LANDMARKS.index(style["landmarks"])
        if not any(style["stamp"]):
            # A transparent sprite would leave a visible shadow on the river.
            if kind == 1:
                distance = 0
            kind = 0
        rom[at : at + 4] = bytes((bank, distance, kind, style["occlusion"]))
        rom[at + 5] = int(style["smooth"])
        if bank in filled:
            continue
        filled.add(bank)
        route = routes[i]
        content = strips(atlas, route["speed"], style["seed"], style["shape"], style["width"],
                         tuple(style["path"]), style["relief"], style["glints"], style["arcades"], style["mist"], style["falls"], style["tree_light"] if style["shape"] == "hills" else 0)
        for j, strip in enumerate(content):
            pos = BANK * (bank + j // 18) + 896 * (j % 18)
            rom[pos : pos + 896] = strip
        pos = BANK * (bank + 8) + 0x3800
        blob = land.horizon_data(ridge(style)) + inks(style, route["light"])
        rom[pos : pos + len(blob)] = blob
        rom[pos + 1120 : pos + 1504] = sprites(style["stamp"])
