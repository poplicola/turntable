"""Render one room per process so the perspective of the campaign stays untouched."""

import hashlib
import json
import math
import re
import struct
import sys
from collections import Counter
from functools import cache, lru_cache
from math import atan2, hypot
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from depths import layout, lens, objects, stone

N, FIRST, BANK, CIRCLE = 7, 16, 16384, 640
RADIUS = CIRCLE / (2 * math.pi)


def setup(spec):
    global MAZE, POINTS, IDS, TARGETS, START, HEADING, LIGHT
    rows = spec["rows"]
    MAZE = layout.Maze([re.sub("[123]", "M", row) for row in rows])

    def one(chars):
        hits = [(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch in chars]
        if len(hits) != 1:
            raise ValueError("Use exactly one of " + chars)
        return hits[0]

    if any(ch in "M!" for row in rows for ch in row):
        raise ValueError("Label the moths 1, 2 and 3.")
    TARGETS = [one(c) for c in "123O"]
    x, y = one("^>v<")
    START = x * N, y * N
    HEADING = "^>v<".index(rows[y][x]) * 160
    LIGHT = spec["light"]
    POINTS = [(x, y) for y in range(9 * N) for x in range(9 * N) if legal(x, y)]
    IDS = {p: i + FIRST for i, p in enumerate(POINTS)}
    lens.LATERAL = np.zeros(160, dtype=np.float32)
    lens.ELEVATION = (47.5 - np.arange(96, dtype=np.float32))[:, None] / RADIUS
    camera.cache_clear()


def legal(x, y):
    return all(((x + a + 3) // N, (y + b + 3) // N) in MAZE.cells for a in (-2, 2) for b in (-2, 2))


def threshold():
    """A pointed arch set in the end wall. Its sill touches the last floor texel."""
    image = Image.fromarray(stone.materials()[0][0].copy())
    d = ImageDraw.Draw(image)
    for radius, top, color in ((48, 2, 0), (46, 4, 6), (42, 8, 1), (40, 10, 11),
                               (38, 12, 8), (36, 14, 10), (34, 16, 0), (31, 20, 13)):
        arc = [(72 - radius, 95), (72 - radius, 45)]
        arc.extend((72 + int(t * radius / 24), top + int((45 - top) *
                    (1 - math.sqrt(1 - (abs(t) / 24) ** 1.4)))) for t in range(-24, 25))
        d.polygon(arc + [(72 + radius, 95)], color)
    # Recessed light, leaded glass and the moth seal.
    for x in range(-28, 29):
        y = int(22 + 18 * abs(x / 28) ** 2)
        d.line((72 + x, y, 72 + x, 91 - abs(x) // 3), 14 if abs(x) < 20 else 9)
        if x % 9 == 0:
            d.line((72 + x, y, 72 + x, 91 - abs(x) // 3), 13)
    for sign in (-1, 1):
        x = 72 + 41 * sign
        for y in (44, 48, 71, 82, 87):
            d.rectangle((x - 7, y, x + 7, y + 3), 0)
            d.line((x - 6, y, x + 6, y), 11)
        d.line((x, 51, x, 68), 14, 2)
        for k in (0, 1):
            pts = [(0, 0), (7, -9), (19, -12), (15, -1), (8, 3)] if not k else [(0, 0), (13, 3), (9, 13), (4, 8)]
            d.polygon([(72 + sign * a, 53 + b) for a, b in pts], 15, 12)
    d.line((72, 46, 72, 61), 12, 3)
    d.polygon([(72, 3), (80, 10), (72, 19), (64, 10)], 15, 12)
    for y, r, c in ((87, 32, 12), (89, 36, 15), (91, 39, 8), (93, 45, 14), (95, 48, 8)):
        d.line((72 - r, y, 72 + r, y), c, 2)
    return np.array(image)


class Cylinder(lens.Lens):
    def __init__(self, maze):
        super().__init__(maze)
        tx, ty = TARGETS[3]
        faces = [v for v in layout.VECTORS if (tx + v[0], ty + v[1]) not in maze.cells]
        if not faces:
            raise ValueError("Put the exit beside a wall")
        # At a corner there may be two straight routes home. Give each
        # corridor a visible threshold into the same refuge.
        approaches = [(x, y) for x, y in faces if (tx - x, ty - y) in maze.cells] or faces[:1]
        ax, ay, bx, by = self.segments[:4]
        u, v = ax + bx / 2 - tx, ay + by / 2 - ty
        for dx, dy in approaches:
            depth = u * dx + v * dy
            hit = (depth > .43) & (depth < .51) & (np.abs(u * dy - v * dx) < .5)
            # Select the centre panel and its three bevels on either side.
            middle, = np.flatnonzero(hit & (self.segments[4] == 24) & (self.segments[5] == 96))
            self.segments[6, middle - 3 : middle + 4] = len(self.walls)
        panel = threshold()
        self.walls = np.concatenate((self.walls, panel[None]))
        # Keep the glowing seal readable even at the end of a long hall.
        distant_panel = np.stack([panel] * len(self.distant))[:, None]
        self.distant = np.concatenate((self.distant, distant_panel), axis=1)

    def rays(self, x, y, fx, fy, sx, sy):
        center = math.atan2(fx, -fy)
        turns = center + (np.arange(160) + 0.5 - 80) / RADIUS
        sx[:] = np.sin(turns)
        sy[:] = -np.cos(turns)
        # Ray direction length is one. Keep all wall segments for side rays.
        return super().rays(x, y, 0, 0, sx, sy)

    def actors(self, x, y, fx, fy, z):
        self.depth.append(z.copy())
        return b""

    def shoot(self, x, y):
        self.depth = []
        with np.errstate(divide="ignore", invalid="ignore"):
            strips = [self.frame(x / N, y / N, d + 0.5) for d in range(4)]
        tiles = np.hstack([np.frombuffer(s[:3840], "u1").reshape(12, 20, 16) for s in strips])
        attrs = np.hstack([np.frombuffer(s[3840:], "u1").reshape(12, 20) for s in strips])
        return tiles.transpose(1, 0, 2).tobytes() + attrs.T.tobytes(), np.concatenate(self.depth)


def scan(p):
    raw, z = camera().shoot(*p)
    assert len(raw) == 16320
    assert z.max() < 9 and z.min() > 0.23
    return raw, z


@lru_cache(maxsize=1)
def camera():
    return Cylinder(MAZE)


def font():
    text = (HERE / "glyphs.h").read_text()
    rows = [[int(n) for n in row.split(",")] for row in re.findall(r"\{([0-9,]+)\}", text)]
    assert len(rows) == 37
    rows.extend(
        [
            [0, 0, 0, 31, 0, 0, 0],
            [1, 1, 2, 4, 8, 16, 16],
            [0, 4, 0, 0, 0, 4, 0],
            [4, 4, 4, 4, 4, 0, 4],
            [4, 21, 14, 31, 14, 21, 4],
            [0, 0, 0, 0, 0, 0, 4],
        ]
    )
    data = []
    for glyph in rows:
        shape = np.zeros((8, 8), dtype="u1")
        for y, num in enumerate(glyph):
            for x in range(5):
                if num & (16 >> x):
                    shape[y + 1, 1 + x] = 2
                    shape[y, 1 + x] = 3
        data.append(shape)
    return data


def map_art():
    a = Image.new("L", (48, 48))
    g = ImageDraw.Draw(a)
    g.rounded_rectangle((0, 0, 47, 47), radius=5, outline=1)
    for x, y in MAZE.cells:
        u = 6 * x
        v = 6 * y
        g.rectangle((u - 3, v - 3, u + 3, v + 3), 1)
    for x, y in MAZE.cells:
        u = 6 * x
        v = 6 * y
        g.rectangle((u - 1, v - 1, u + 1, v + 1), 2)
        for dx, dy in layout.VECTORS:
            if (x + dx, y + dy) in MAZE.cells:
                g.line((u, v, u + 3 * dx, v + 3 * dy), 2, 3)
    for y in (4, 43):
        g.line((12, y, 19, y), 2)
        g.line((28, y, 35, y), 2)
        g.polygon([(24, y - 2), (26, y), (24, y + 2), (22, y)], 3)
    return a


def marker(rows):
    im = Image.new("L", (8, 16))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            im.putpixel((x, y + (16 - len(rows)) // 2), int(c))
    return im


def arrow(i):
    t = i * math.pi / 8

    def point(x, y):
        return (
            round(3.5 + x * math.cos(t) - y * math.sin(t)),
            round(7.5 + x * math.sin(t) + y * math.cos(t)),
        )

    im = Image.new("L", (8, 16))
    draw = ImageDraw.Draw(im)
    draw.polygon([point(0, -3.8), point(3, 3), point(0, 2), point(-3, 3)], 1)
    draw.polygon([point(0, -2.9), point(2, 2), point(0, 1.4), point(-2, 2)], 3)
    draw.line([point(0, -1), point(0, 1)], 2)
    return im


def shade_art():
    # Bright eyes inside a tattered hood. Two rows of 8x16 hardware objects.
    a = Image.new("L", (24,32))
    d=ImageDraw.Draw(a)
    d.polygon([(0,0),(8,5),(12,3),(16,5),(23,0),(20,11),(23,18),(21,30),
               (17,24),(13,31),(10,26),(5,30),(6,23),(0,27),(3,15),(4,10)],1,2)
    for i in (-1,1):
        d.line([(12+i*10,3),(12+i*5,8),(12+i*9,14),(12+i*7,19)],2)
        d.polygon([(12+i,13),(12+i*7,10),(12+i*5,14),(12+i*2,15)],3)
        d.line([(12+i*5,19),(12+i,22),(12+i*4,25)],2)
    d.line((12,6,12,9),3)
    strips=[]
    for w,h,canvas in [(24,32,32),(16,24,32),(16,16,16),(8,12,16)]:
        image = Image.new("L",(w,canvas))
        image.paste(a.resize((w,h),Image.Resampling.NEAREST),(0,(canvas-h)//2))
        strips.extend(image.crop((x,y,x+8,y+16)) for y in range(0,canvas,16) for x in range(0,w,8))
    strips.append(marker(["01000010","01211210","01222210","01311310","01222210","00122100","00011000"]))
    return strips


def native_tiles():
    glyphs = font()
    chars = b"".join(objects.pack(Image.fromarray(f)) for f in glyphs)
    assert len(chars) <= 64 * 16
    chars = chars.ljust(64 * 16, b"\0") + objects.pack(map_art())
    chars = chars.ljust(128 * 16, b"\0")
    icons = [arrow(i) for i in range(16)]
    icons.append(marker(["00000000", "00020000", "00232000", "00020000", "00000000"]))
    icons.append(
        marker(
            [
                "00001000",
                "00012000",
                "00130000",
                "01320000",
                "01320000",
                "00130000",
                "00012000",
                "00001000",
            ]
        )
    )
    icons.append(
        marker(
            [
                "00111100",
                "01222210",
                "01211210",
                "01211210",
                "01211210",
                "01211210",
                "01333310",
                "00111100",
            ]
        )
    )
    icons.append(marker(["00030000", "00030000", "03323300", "00030000", "00030000"]))
    light = objects._lantern().resize((16, 32), Image.Resampling.NEAREST)
    icons.extend(light.crop((x, y, x + 8, y + 16)) for y in (0, 16) for x in (0, 8))
    for char in "MOTHLIGHT":
        pic = np.pad(glyphs[ord(char) - 64], ((4, 4), (0, 0)))
        im = np.array(pic)
        mask = np.pad(im > 0, 1)
        around = mask[:-2, 1:-1] | mask[2:, 1:-1] | mask[1:-1, :-2] | mask[1:-1, 2:]
        im[(im == 0) & around] = 1
        icons.append(Image.fromarray(im))
    icons.extend(shade_art())
    assert 32 + len(icons) * 2 <= 128
    obj = bytes(512) + b"".join(objects.pack(a) for a in icons)
    obj = obj.ljust(2048, b"\0")
    pens = np.array([list(bytes.fromhex(c)) for c in objects.PENS.split()], dtype="u1")
    return chars + obj + stone.hardware(stone.colors(LIGHT)) + stone.hardware(pens)


def tables():
    sine = [round(92 * math.sin(i / RADIUS)) for i in range(161)]
    point = [round(i * 6 / 7) for i in range(64)]
    s = ""
    for dtype, name, arr in [("int8_t", "wave", sine), ("uint8_t", "plot", point)]:
        s += f"static const {dtype} {name}[]={{" + ",".join(map(str, arr)) + "};\n"
    return s


@cache
def shape(kind, size):
    original = Image.new("L", (32, 32))
    draw = ImageDraw.Draw(original)
    objects._moth(draw, kind == 1)
    original.paste(original.crop((0, 0, 16, 32)).transpose(Image.Transpose.FLIP_LEFT_RIGHT), (16, 0))
    tile = original.resize((size, size), Image.Resampling.NEAREST)
    out = Image.new("L", (32, 32))
    out.paste(tile, ((32 - size) // 2, (32 - size) // 2))
    ink = np.array(out)
    if kind < 2:
        pad = np.pad(ink != 0, 1)
        border = pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:]
        ink[(ink == 0) & border] = 1
    return ink


def pack32(im):
    # 8x16 hardware sprite tile order, four across by two down.
    a = Image.fromarray(im)
    return b"".join(
        objects.pack(a.crop((x, y, x + 8, y + 16))) for y in (0, 16) for x in (0, 8, 16, 24)
    )


def archmask(x, y, slots, r):
    azimuth = (slots + 0.5) / RADIUS
    sx, sy = np.sin(azimuth), -np.cos(azimuth)
    visible = np.ones((32, 32), bool)
    # Exact foreground span hit against the canopy in the campaign lens.
    for cx, cy, dx, dy in camera().spans.T:
        divisor = dx * sx + dy * sy
        t = ((cx - x) * dx + (cy - y) * dy) / divisor
        local = (y + sy * t - cy) * dx - (x + sx * t - cx) * dy
        live = (t > 0.004) & (t < r) & (np.abs(local) < 0.5)
        if not live.any():
            continue
        u = ((local + 0.5) * 144).astype(np.int32).clip(0, 143)
        h = ((lens.ROOF - lens.EYE - lens.ELEVATION[32:48] * t) * (96 / lens.ROOF)).astype(np.int32)
        ink = stone.arch()[h.clip(0, 95), u]
        visible[:16] &= ~((ink != 255) & (h >= 0) & live)
    return visible


class Catalog:
    def __init__(self):
        self.bitmaps = {bytes(256): 0}
        self.counts = Counter()
        self.examples = {}
        self.chase = bytearray()
        # 128 free bytes after each set of tile indices. One four-byte
        # entry per possible pursuer cell, for this exact player position.
        if len(MAZE.cells) > 32:
            raise ValueError("A shade can patrol up to 32 floor squares")
        self.routes = []
        for i in range(len(MAZE.cells)):
            step = {i:i}
            queue = [i]
            for here in queue:
                for other in MAZE.edges[here]:
                    if other != 255 and other not in step:
                        step[other]=here
                        queue.append(other)
            self.routes.append(step)

    def frames(self, kind, sz, mask):
        result = []
        for k in (0, 1):
            form = shape(k, sz)
            kept = form * mask
            raw = pack32(kept)
            assert len(raw) == 256
            result.append(self.bitmaps.setdefault(raw, len(self.bitmaps)))
        return result

    def object(self, i, x, y, z, bank):
        tx, ty = TARGETS[i]
        distance = hypot(tx - x, ty - y)
        if i == 3:
            # The gate now lives on the wall. Keep its trigger distance.
            return struct.pack("<HBBHHBB", 0, min(255, round(distance * 28)), 0, 0, 0, 0, 3)
        angle = round(atan2(tx - x, y - ty) * RADIUS) % 640
        size = 2 * min(16, max(4, round(20 / max(0.20, distance))))
        slots = np.arange(angle - 16, angle + 16)
        permitted = z[slots % 640] * np.cos((slots + 0.5 - angle) / RADIUS) >= distance - 0.0001
        mask = archmask(x, y, slots, distance) & permitted
        frames = self.frames(i, size, mask)
        central = bool(mask[16, 15:17].all())
        if not any(frames):
            label = "hidden"
        elif not mask[:, 16 - size // 2 : 16 + size // 2].all():
            label = "clipped"
        else:
            label = "visible"
        self.counts[label] += 1
        self.examples.setdefault((i, label), (bank, angle))
        # A call needs the moth's body in the open. A single wing cannot
        # be used to pull a moth through a pillar.
        return struct.pack(
            "<HBBHHBB", angle, min(255, round(distance * 28)), size, *frames, int(central), i
        )

    def panorama(self, p):
        raw, z = scan(p)
        x, y = p
        around = [IDS.get((x + dx, y + dy), 0) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        meta = struct.pack("<BB9H", x, y, *around)
        for i in range(4):
            meta += self.object(i, x / N, y / N, z, IDS[p])
        assert len(meta) == 60
        cell = MAZE.cells.index(((x+3)//N,(y+3)//N))
        path = bytearray()
        for j,(tx,ty) in enumerate(MAZE.cells):
            dx,dy=tx*N-x,ty*N-y
            angle=round(atan2(dx,-dy)*RADIUS)%640
            distance=hypot(dx,dy)
            # Hide the shade around corners. Do not let a nearby shade
            # inside an adjacent corridor catch the player through a wall.
            if z[angle]*N < distance-.03:
                angle=65535
            path.extend(struct.pack("<HBB",angle,round(distance),self.routes[cell][j]))
        self.chase.extend(path.ljust(128,b"\0"))
        return raw + meta.ljust(64, b"\0")

    def build(self, out):
        out.mkdir()
        with (out / "room.bin").open("xb") as f:
            for p in POINTS:
                f.write(self.panorama(p))
        (out/"chase.bin").write_bytes(self.chase)
        size = len(self.bitmaps)
        print(
            "unique clipped bitmaps", size, "banks", (size + 63) // 64, dict(self.counts), flush=True
        )
        if size > 255:
            raise ValueError("Room needs more than 255 distinct actor images")
        (out / "shapes.bin").write_bytes(b"".join(self.bitmaps.keys()))
        spec = {
            "count": len(POINTS),
            "width": CIRCLE,
            "first": FIRST,
            "heading": HEADING,
            "start": IDS[START],
            "targets": TARGETS,
            "cells": MAZE.cells,
            "positions": POINTS,
            "bitmaps": size,
            "objects": dict(self.counts),
            "example": {f"{i}-{kind}": val for (i, kind), val in self.examples.items()},
        }
        spec["sha256"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*.bin")
        }
        (out / "index.json").write_text(json.dumps(spec, indent=2) + "\n")
        print(spec["example"], flush=True)


if __name__ == "__main__":
    setup(json.loads(Path(sys.argv[1]).read_text())[int(sys.argv[2])])
    out = Path(sys.argv[3])
    Catalog().build(out)
    (out / "native.bin").write_bytes(native_tiles())
    (out / "tables.h").write_text(tables())
