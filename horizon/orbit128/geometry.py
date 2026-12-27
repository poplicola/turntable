"""Small world-space meshes baked into the terrain's depth buffer.

Geometry is compiled to ordinary GBC tiles. Perspective-correct depth keeps
arches hollow and lets terrain, other meshes and gameplay actors occlude them.
"""
from math import floor, ceil
import numpy as np

_COLUMNS = np.arange(256)[None, :]
_ROWS = np.arange(224)[:, None]
_COLUMNS.setflags(write=False)
_ROWS.setflags(write=False)


class Raster:
    def __init__(self, pixels, depth, c, s, view):
        self.pixels, self.depth, self.c, self.s, self.view = pixels, depth, c, s, view

    def project(self, p):
        x, z, h = p
        along = x * self.s + z * self.c
        scale = self.view.distance / (self.view.distance - along)
        return np.array((128 + self.view.width * (x * self.c - z * self.s) * scale,
                         self.view.baseline + (self.view.depth * along - self.view.rise * h) * scale,
                         along), float)

    def triangle(self, a, b, d, ink):
        verts = np.array([self.project(a), self.project(b), self.project(d)])
        x0, y0, z0 = verts[0]; x1, y1, z1 = verts[1]; x2, y2, z2 = verts[2]
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-6:
            return
        left = max(0, floor(min(x0, x1, x2)))
        top = max(0, floor(min(y0, y1, y2)))
        right = min(255, ceil(max(x0, x1, x2)))
        bottom = min(223, ceil(max(y0, y1, y2)))
        if right < left or bottom < top:
            return
        # Broadcast read-only coordinate views instead of allocating two grids.
        xx = _COLUMNS[:, left:right+1]
        yy = _ROWS[top:bottom+1, :]
        u = ((y1 - y2) * (xx - x2) + (x2 - x1) * (yy - y2)) / den
        v = ((y2 - y0) * (xx - x2) + (x0 - x2) * (yy - y2)) / den
        t = 1 - u - v
        distance = self.view.distance
        z = distance - 1 / (u / (distance - z0) + v / (distance - z1) + t / (distance - z2))
        box = np.s_[top:bottom+1, left:right+1]
        shown = (u >= -1e-6) & (v >= -1e-6) & (t >= -1e-6) & (z >= self.depth[box] - 0.045)
        self.pixels[box][shown] = ink
        self.depth[box][shown] = z[shown]

    def quad(self, points, ink):
        self.triangle(*points[:3], ink)
        self.triangle(points[0], points[2], points[3], ink)

    def box(self, x0, z0, x1, z1, low, high, tones):
        points = ((x0, z0), (x1, z0), (x1, z1), (x0, z1))
        self.quad([(x, z, high) for x, z in points], tones[0])
        for i, (x, z) in enumerate(points):
            u, v = points[(i + 1) % 4]
            self.quad([(x, z, low), (u, v, low), (u, v, high), (x, z, high)], tones[1 + i % (len(tones) - 1)])

    def line(self, a, b, ink):
        first, last = self.project(a), self.project(b)
        count = max(2, int(np.max(np.abs(last[:2] - first[:2])) * 2) + 1)
        t = np.linspace(0, 1, count)
        xy = np.rint(first[:2, None] * (1 - t) + last[:2, None] * t).astype(int)
        along = self.view.distance - 1 / ((1 - t) / (self.view.distance - first[2]) + t / (self.view.distance - last[2]))
        for x, y, z in zip(xy[0], xy[1], along):
            if 0 <= x < 256 and 0 <= y < 224 and z >= self.depth[y, x] - .065:
                self.pixels[y, x] = ink
                self.depth[y, x] = z
