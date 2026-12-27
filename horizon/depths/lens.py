"""Raycast the authored masonry into aligned 4 KiB CGB views."""

import itertools
import math
from functools import lru_cache

import numpy as np

from .layout import TURN, VECTORS, WALLS
from .stone import arch, colors, distant_walls, materials, skyline

FOCUS = 70.0
EYE, ROOF = 0.317, 0.661
LATERAL = (np.arange(160, dtype=np.float32) - 79.5) / FOCUS
ELEVATION = (47.5 - np.arange(96, dtype=np.float32)).reshape(-1, 1) / FOCUS
COLS = np.arange(160)


@lru_cache(maxsize=1)
def lookup():
    """For each pigment at each exposure, price its nearest entry in each hardware palette."""
    palette = colors("dusk").astype(np.float32)
    # Glass and live coals stay bright long after the other surfaces darken.
    emissive = np.zeros(32, dtype=np.float32)
    emissive[[14, 15, 22, 23, 26, 27]] = (0.54, 0.73, 0.5, 0.71, 0.38, 0.65)
    exposures = np.arange(8, dtype=np.float32).reshape(-1, 1) * 0.143 + 0.23
    factor = (exposures + (1 - exposures) * emissive).reshape(-1, 1)
    raw = np.tile(palette, (8, 1))
    target = (raw - palette[0]) * factor + palette[0]
    delta = target[:, None, None] - palette.reshape(1, 8, 4, 3)
    error = np.sum(delta**2, axis=3)
    # A glint of gold should survive the majority vote of a dark wall tile.
    error *= (1 + target.max(axis=1) / 280)[:, None, None]
    return error.min(axis=2), error.argmin(axis=2).astype(np.uint8)


@lru_cache(maxsize=1)
def lighting_table():
    # Keep direct and bounced light separate. A wax lamp can warm a blue
    # tile without changing the gold leaf or blooming an entire black joint.
    palette = colors("dusk").astype(np.float32)
    luminous = np.zeros(32, np.float32)
    luminous[[14, 15, 22, 23, 26, 27]] = (0.62, 0.87, 0.67, 0.82, 0.53, 0.74)
    exposure = np.arange(16, dtype=np.float32)[:, None] / 10.0
    factor = exposure + (1 - exposure) * luminous
    target = palette[0] + (palette - palette[0]) * factor[:, :, None]
    casts = np.array(
        [(0, 0, 0), (0, 0.45, 0.41), (0.79, 0.19, -0.19), (0.7, 0.01, 0.2)], np.float32
    )
    tint = np.array(
        [(1, 1, 1), (0.4, 0.95, 0.87), (1, 0.69, 0.48), (1, 0.7, 0.89)], np.float32
    )
    shade = np.maximum(0, target.mean(axis=2) - 14) * (1 - luminous)
    adjusted = (
        target[None] * tint[:, None, None]
        + shade[None, :, :, None] * casts[:, None, None]
    )
    adjusted[1:, :, luminous > 0] = target[None, :, luminous > 0]
    raw = adjusted.reshape(-1, 3).clip(0, 255)
    diff = raw[:, None, None, :] - palette.reshape(1, 8, 4, 3)
    error = np.sum(diff**2, axis=3)
    error *= (1 + raw.max(axis=1) / 260)[:, None, None]
    return error.min(axis=2), error.argmin(axis=2).astype(np.uint8)


def quantize(surface, table=None):
    cost, entries = table if table is not None else lookup()
    tiles = surface.reshape(12, 8, 20, 8).transpose(0, 2, 1, 3).reshape(240, 64)
    attr = cost[tiles].sum(axis=1).argmin(axis=1).astype(np.uint8)
    ink = entries[tiles, attr[:, None]].reshape(240, 8, 8)
    planes = np.stack((ink & 1, ink >> 1), axis=2)
    return np.packbits(planes, axis=-1).tobytes() + attr.tobytes()


def decode(frame, light="dusk"):
    """Decode stored bytes independently of the raycaster, including tile attributes."""
    raw = np.frombuffer(frame, dtype=np.uint8)
    planes = np.unpackbits(raw[:3840]).reshape(240, 8, 2, 8)
    indices = planes[:, :, 0] + 2 * planes[:, :, 1] + 4 * raw[3840:4080, None, None]
    return colors(light)[
        indices.reshape(12, 20, 8, 8).transpose(0, 2, 1, 3).reshape(96, 160)
    ]


def _corner(x, y, dx, dy, local, relief):
    horizontal = local / 144 - 0.5
    return x + (0.5 - relief) * dx - horizontal * dy, y + (
        0.5 - relief
    ) * dy + horizontal * dx


class Lightmap:
    """World-space bounce light from lanterns and colored window projections."""

    SCALE = 96

    def __init__(self, sources):
        n = 9 * self.SCALE
        self.strength = np.zeros((n, n), np.float32)
        self.cast = np.zeros((n, n), np.uint16)
        self.sun = np.zeros((n, n), np.float32)
        radius = self.SCALE
        yy, xx = (
            np.mgrid[-radius:radius, -radius:radius].astype(np.float32) / self.SCALE
        )
        xx += 0.5 / self.SCALE
        yy += 0.5 / self.SCALE
        for x, y, dx, dy, item in sources:
            # Positive range runs into the room. Project the tracery down
            # the floor using the local frame of the wall it came from.
            along = 0.5 - (xx * dx + yy * dy)
            cross = xx * dy - yy * dx
            near = (along >= -0.012) & (along < 0.98) & (abs(cross) < 0.67)
            falloff = np.maximum(0, 1 - along * along - 3.2 * cross * cross) ** 2 * near
            slit = np.zeros_like(falloff)
            if item == "W":
                hue, power = 1, 0.72
                side = abs(cross - 0.21 * along)
                silhouette = (
                    (side < 0.21) & (along > 0.21) & (along + side**2 * 5 < 0.89)
                )
                panes = (abs(side - 0.071) > 0.015) & (abs(along - 0.52) > 0.022)
                slit = silhouette * panes * (0.98 - along * 0.52)
            elif item == "L":
                hue, power = 2, 0.84
            elif item == "R":
                hue, power = 3, 0.71
                rad = (cross * 4) ** 2 + ((along - 0.54) * 3.5) ** 2
                slit = 0.69 * ((rad < 0.62) | ((rad > 0.8) & (rad < 1.0)))
            elif item == "V":
                hue, power = 1, 0.27
            else:
                continue
            weight = power * falloff + 0.75 * slit
            y0, x0 = int((y - 0.5) * self.SCALE), int((x - 0.5) * self.SCALE)
            region = np.s_[y0 : y0 + 2 * radius, x0 : x0 + 2 * radius]
            mask = self.strength[region] < weight
            self.strength[region][mask] = weight[mask]
            self.cast[region][mask] = hue
            self.sun[region][mask] = slit[mask]

    def sample(self, x, y):
        ix = ((x + 0.5) * self.SCALE).astype(np.int32)
        iy = ((y + 0.5) * self.SCALE).astype(np.int32)
        return self.strength[iy, ix], self.cast[iy, ix], self.sun[iy, ix]


class Lens:
    def __init__(self, maze, nights=()):
        self.maze = maze
        self.zones = np.array(maze.cells, dtype=np.float32)
        self.walls, self.floor, self.ceiling = materials()
        # Distance textures keep large clean silhouettes as tiny joints
        # and enamel details go below the size of an LCD pixel.
        self.distant = distant_walls()
        lines = []
        sources = []
        # Keep the end of a moth's sight line quieter. Only automatic walls
        # change. An explicit glass, lamp or carving always wins.
        perches = {p for n in nights for p in n.objects[: n.count]}
        for cell, (x, y) in enumerate(maze.cells):
            for direction, (dx, dy) in enumerate(VECTORS):
                wall = maze.rows[y + dy][x + dx]
                if wall not in WALLS:
                    continue
                if wall == "#":
                    wall = "WVLWR#LVL#W"[
                        (x * 13 + y * 5 + direction * 7 + x * y * 3) % 11
                    ]
                    if cell in perches and maze.edges[cell][direction ^ 2] != 255:
                        wall = "#"
                    elif wall == "L" and (x + 2 * y + direction) % 3 == 0:
                        wall = "V"
                # The vertical flutes project out from the wall. They move relative
                # to the windows behind them on a turn, including at an inside corner.
                # Both endpoints must be exactly on the grid vertex. Even
                # a small relief offset there opens a crack at a convex corner.
                sources.append((x, y, dx, dy, wall))
                profile = [
                    (0, 0),
                    (6, 0.062),
                    (17, 0.062),
                    (24, 0),
                    (120, 0),
                    (127, 0.062),
                    (138, 0.062),
                    (144, 0),
                ]
                for (u, a), (v, b) in itertools.pairwise(profile):
                    ax, ay = _corner(x, y, dx, dy, u, a)
                    bx, by = _corner(x, y, dx, dy, v, b)
                    lines.append(
                        (
                            ax,
                            ay,
                            bx - ax,
                            by - ay,
                            u,
                            v - u,
                            WALLS.index(wall),
                            (0.84 if dx else 1) * (0.78 if a > b else 1),
                        )
                    )
        self.lighting = Lightmap(sources)
        self.segments = np.array(lines, dtype=np.float32).T.copy()
        spans = []
        for p, d in maze.strides:
            x, y = maze.cells[p]
            if d not in (1, 2) or (x + y) % 2:
                continue
            dx, dy = VECTORS[d]
            spans.append((x + dx * 0.5, y + dy * 0.5, dx, dy))
        self.spans = np.array(spans, dtype=np.float32).reshape(-1, 4).T.copy()

    def vault(self, x, y, eye, sx, sy, z, pigment, glow):
        # Perspective-scaled ribs hang from alternate openings. Paint from the
        # furthest arch to the nearest, testing the wall depth on every ray.
        if not self.spans.size:
            return
        cx, cy, dx, dy = self.spans[:, :, None]
        divisor = dx * sx + dy * sy
        t = ((cx - x) * dx + (cy - y) * dy) / divisor
        where = (y + sy * t - cy) * dx - (x + sx * t - cx) * dy
        see = (t > 0.004) & (t < z) & (np.abs(where) < 0.5)
        t[~see] = 100
        for slots in t.argsort(axis=0)[:4][::-1]:
            if np.min(t[slots, COLS]) >= 100:
                continue
            distance = t[slots, COLS]
            curve = ((ROOF - eye - distance * ELEVATION[:48]) * (96 / ROOF)).astype(
                np.int32
            )
            u = ((where[slots, COLS] + 0.5) * 144).astype(np.int32).clip(0, 143)
            ink = arch()[curve.clip(0, 95), u]
            live = (ink != 255) & (curve >= 0) & (distance < z)
            pigment[:48][live] = ink[live]
            exposure = (1.08 - distance * 0.15).clip(0.23, 1.1)
            glow[:48][live] = np.broadcast_to(exposure, live.shape)[live]

    def rays(self, x, y, fx, fy, sx, sy):
        a, b, ex, ey, u, du, material, lighting = self.segments
        ax, ay = a - x, b - y
        # Cull back faces and panels entirely behind the eye.
        moment = ax * ey - ay * ex
        visible = (moment > 0) & ((ax * fx + ay * fy) > -1)
        ax, ay, ex, ey, moment = (q[visible, None] for q in (ax, ay, ex, ey, moment))
        cross = sx * ey - sy * ex
        # Segment endpoints at a shared corner count as a hit on either face.
        relative = ax * sy - ay * sx
        hits = (cross > 0) & (relative >= -0.000001) & (relative <= cross + 0.000001)
        t = np.full_like(cross, 100)
        np.divide(moment, cross, out=t, where=hits)
        index = t.argmin(axis=0)
        z = t[index, COLS]
        if np.any(z >= 100):
            raise ValueError("View ray escaped the maze")
        local = relative[index, COLS] / cross[index, COLS]
        i = np.flatnonzero(visible)[index]
        uv = (u[i] + du[i] * local).astype(np.int32).clip(0, 143)
        return z, uv, material[i].astype(np.int32), lighting[i]

    def windows(self, pigment, height, stone, sx, sy, eye):
        # View-dependent parallax through the tracery. The frame and lead
        # joints remain in wall space. The horizon tracks ray direction
        # rather than the orientation of the intersected face.
        cols = np.flatnonzero(stone == WALLS.index("W"))
        if not cols.size:
            return
        pane = pigment[:, cols]
        mask = (
            (pane >= 13)
            & (pane <= 15)
            & (height[:, cols] >= 13)
            & (height[:, cols] < 76)
        )
        if not mask.any():
            return
        azimuth = np.arctan2(sx[cols], -sy[cols])
        y = 64 - ELEVATION * (77 / np.hypot(sx[cols], sy[cols])) + (eye - EYE) * 55
        x = np.rint(azimuth * (256 / math.pi) + 56).astype(np.int32) & 511
        scene = skyline()[y.astype(np.int32).clip(0, 127), x]
        pane[mask] = scene[mask]
        pigment[:, cols] = pane

    def actors(self, x, y, fx, fy, z):
        """Always reserve the straight beam, then choose the nearest side paths.

        An open atrium can contain more than eight projected centres. An empty
        nearby side path mustn't crowd the lamp's target out of the slot list.
        """
        dx, dy = (self.zones - (x, y)).T
        depth = dx * fx + dy * fy
        cross = dy * fx - dx * fy
        candidates = []
        for i in np.lexsort((depth, np.abs(cross) > 0.001)):
            if depth[i] < 0.06:
                continue
            screen = int(80.5 + cross[i] * FOCUS / depth[i])
            if not -15 <= screen < 176 or z[max(0, min(159, screen))] + 0.01 < depth[i]:
                continue
            size = (
                3
                if depth[i] < 1.25
                else 2
                if depth[i] < 1.9
                else 1
                if depth[i] < 3.3
                else 0
            )
            candidates.append((depth[i], screen + 16, int(i) + size * 64))
            if len(candidates) == 8:
                break
        # Recover painter order after reserving the central column.
        candidates.sort(key=lambda entry: entry[0])
        return bytes(v for _, x, word in candidates for v in (x, word)).ljust(
            16, b"\x00"
        )

    def frame(self, x, y, direction, rise=0):
        angle = direction * math.pi / 2
        fx, fy = math.sin(angle), -math.cos(angle)
        sx, sy = fx - fy * LATERAL, fy + fx * LATERAL
        z, u, stone, light = self.rays(x, y, fx, fy, sx, sy)
        eye = EYE + rise
        # Each pixel follows the nearer intersection, with the floor, ceiling or wall.
        distance = np.where(ELEVATION > 0, ROOF - eye, -eye) / ELEVATION
        floor = distance < z
        height = ((ROOF - eye - z * ELEVATION) * (96 / ROOF)).astype(np.int32)
        pigment = self.walls[stone, height.clip(0, 95), u]
        # Use radial range for the detail level. Turning in place must
        # not switch the texture of an object near the edge of the view.
        radius = z * np.hypot(sx, sy)
        lod = np.searchsorted((1.64, 2.30, 3.1), radius)
        far = lod > 0
        pigment[:, far] = self.distant[
            lod[far] - 1, stone[far], height[:, far].clip(0, 95), u[far]
        ]
        self.windows(pigment, height, np.where(far, 0, stone), sx, sy, eye)
        distance_wall = (1.03 - np.maximum(0, z - 0.4) * 0.204).clip(0.21, 1.04)
        amount = light * distance_wall
        glow = np.broadcast_to(amount, pigment.shape).copy()
        px = ((x + 0.5 + distance * sx) * 128).astype(np.int32) & 127
        py = ((y + 0.5 + distance * sy) * 128).astype(np.int32) & 127
        other = np.where(ELEVATION > 0, self.ceiling[py, px], self.floor[py, px])
        pigment[floor] = other[floor]
        strength = (1.05 - distance * 0.255).clip(0.21, 1)
        glow[floor] = np.broadcast_to(strength, pigment.shape)[floor]
        # Reflect the emitting areas in the polished floor. At the original
        # wall distance, the reflected ray has the opposite vertical component.
        mirror = ((ROOF + eye + z * ELEVATION[48:]) * (96 / ROOF)).astype(np.int32)
        stripe = ((py[48:] * 5 + (px[48:] >> 4)) % 7) - 3
        reflected = self.walls[stone, mirror.clip(0, 95), (u + stripe).clip(0, 143)]
        lit = (
            (reflected == 14)
            | (reflected == 15)
            | (reflected == 22)
            | (reflected == 23)
            | (reflected == 26)
            | (reflected == 27)
        )
        glint = floor[48:] & lit & (mirror >= 0) & (mirror < 96) & (pigment[48:] > 1)
        pigment[48:][glint] = reflected[glint] - 1
        glow[48:][glint] = 0.60
        world = np.minimum(z - 0.001, distance)
        bounce, cast, sunlight = self.lighting.sample(x + world * sx, y + world * sy)
        vertical = np.minimum(1, np.abs(ELEVATION * world) * 3)
        ceiling = floor & (ELEVATION > 0)
        fade = (1.03 - world * 0.20).clip(0.19, 1)
        pool = np.where(floor, 1, 0.76 - vertical * 0.61)
        pool[ceiling] = 0.4
        local = pool * bounce
        # Narrow joints between stones should stay dark under colored light.
        local[(pigment == 0) | (pigment == 1)] *= 0.41
        # Walls meet the paving in shade even directly under a window.
        occlusion = np.minimum(1, abs(z - distance) * 6)
        glow *= 0.58 + 0.42 * occlusion
        beam = np.where(floor & ~ceiling, sunlight, 0)
        # Warm radial spill from the carried light just below the eye.
        lamp = np.maximum(
            0, 1 - ((world - 0.42) * 1.8) ** 2 - ((LATERAL - 0.69) * 1.1) ** 2
        )
        lamp *= np.maximum(0, 0.5 - ELEVATION) * 0.48
        lamp *= 1 - np.minimum(1, local)
        glow = (
            glow * (0.98 - 0.21 * vertical)
            + fade * (local * 0.87 + beam * 0.48)
            + lamp * 0.75
        )
        # Keep true shadows inside the split ring of the lantern surround.
        glow[(pigment == 17) | (pigment == 18)] *= 0.82
        glow[48:] += floor[48:] * (0.162 + 0.055 * occlusion[48:])
        # A low, blue haze catches the silhouettes at the far end of a hall.
        haze = (world > 3.55) & (pigment < 13)
        glow[haze] = 0.60
        pigment[haze] = 2
        self.vault(x, y, eye, sx, sy, z, pigment, glow)
        # Adapt the eye for the torch. Lower exposure on flank walls
        # and hold detail around the central playable sight line.
        glow *= np.where(floor, 1.0, 0.91 - 0.16 * np.abs(LATERAL))
        exposure = (glow * 10 + 0.5).clip(0, 15).astype(np.uint16)
        hue = np.where(local + beam > 0.18, cast, np.uint16(0))
        hue[lamp > 0.365] = 2
        return quantize(
            pigment + 32 * exposure + 512 * hue, lighting_table()
        ) + self.actors(x, y, fx, fy, z)

    def still(self, pose):
        return self.frame(*self.maze.cells[pose.cell], pose.direction)

    def poses(self):
        for x, y in self.maze.cells:
            for d in range(4):
                for step in range(TURN):
                    f = step / TURN
                    yield (x, y, d + f - 0.036 * math.sin(2 * math.pi * f))
        for p, d in self.maze.strides:
            x, y = self.maze.cells[p]
            dx, dy = VECTORS[d]
            for step in range(1, self.maze.walk):
                f = step / self.maze.walk
                yield (x + dx * f, y + dy * f, d, 0.014 * math.sin(2 * math.pi * f))

    def render(self):
        for point in self.poses():
            yield self.frame(*point)
