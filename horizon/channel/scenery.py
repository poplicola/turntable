"""Original coastal artwork for the Channel renderer, drawn at native resolution."""

from PIL import Image, ImageDraw
from random import Random

PALETTES = [
    ["102038", "0a5384", "117fa8", "fd6f43"],  # troughs
    ["211d47", "975280", "ffbc75", "ffec9e"],  # sun
    ["172445", "44437e", "906499", "ffbc75"],  # ridge
    ["102035", "21616d", "50ad85", "ffbc75"],  # palms
    ["103760", "116799", "179eb9", "adeee1"],  # water
    ["102035", "116799", "179eb9", "fff3ad"],  # beach
    ["141d3e", "d64742", "ffbc75", "fff4cf"],  # lighthouse
    ["0e1630", "307999", "ffd351", "fff6d2"],  # panel
]


def radius(h):
    return round(8 + h * 0.73 + 0.0047 * h * h)


def coast():
    g = Random(71)
    sky = Image.new("L", (256, 256), 1)
    attr = Image.new("L", (32, 32), 0)
    a = ImageDraw.Draw(attr)
    p = ImageDraw.Draw(sky)
    a.rectangle((0, 0, 31, 5), 1)

    def rect(x, y, w, h, c):
        p.rectangle((x, y, x + w - 1, y + h - 1), c)

    def line(x, y, x2, y2, c):
        p.line((x, y, x2, y2), c)

    # Distant sky. A clear gap below the sun keeps it legible in motion.
    rect(0, 0, 256, 10, 0)
    rect(0, 16, 256, 33, 2)
    for i in range(29):
        x = g.randrange(256)
        y = g.randrange(5, 30)
        rect(x, y, g.randrange(2, 18), 1, 1 if y > 23 else 2)
    p.ellipse((117, 3, 139, 23), 3)
    for y in (17, 20, 22):
        rect(117, y, 23, 1, 2)
    for x, y in [(10, 12), (79, 17), (156, 8), (193, 20), (225, 14)]:
        p.polygon(
            [
                (x, y),
                (x + 3, y - 3),
                (x + 7, y - 3),
                (x + 11, y - 7),
                (x + 16, y - 7),
                (x + 23, y),
            ],
            2,
        )
        rect(x - 6, y, 36, 1, 3)
        rect(x - 1, y + 2, 17, 1, 2)
    for x, y in [(108, 10), (103, 15), (97, 12), (214, 9)]:
        p.line([(x - 2, y), (x, y + 1), (x + 2, y)], 0)
    # The reflected mountain range loops at x=256.
    a.rectangle((0, 4, 31, 6), 2)
    rect(0, 32, 256, 24, 3)
    for x, y, w in [
        (-5, 33, 22),
        (28, 34, 29),
        (56, 32, 32),
        (76, 36, 24),
        (99, 42, 23),
        (155, 42, 23),
        (175, 36, 18),
        (191, 32, 27),
        (230, 35, 27),
        (251, 33, 22),
    ]:
        p.polygon([(x - w, 54), (x - 6, y + 5), (x, y), (x + w, 54)], 1)
        p.polygon(
            [(x, y), (x + w, 54), (x + 10, 54), (x + 1, y + 6), (x - 4, y + 7)], 2
        )
        p.polygon([(x, y), (x + 2, y + 5), (x, y + 4), (x - 7, y + 6)], 3)
    for x in [0, 15, 48, 62, 83, 91, 157, 171, 182, 198, 212, 231, 247]:
        y = g.randrange(45, 52)
        p.polygon([(x - 18, 55), (x - 10, y + 2), (x, y), (x + 21, 55)], 0)
    # Lighthouse, keeper's hut and a tiny breakwater.
    a.rectangle((8, 3, 11, 6), 6)
    rect(64, 16, 32, 40, 2)
    rect(64, 23, 32, 25, 2)
    p.polygon([(64, 42), (74, 49), (86, 46), (95, 52), (95, 55), (64, 55)], 0)
    p.polygon([(70, 48), (74, 26), (79, 26), (83, 50)], 0)
    p.polygon([(72, 46), (75, 27), (78, 27), (81, 46)], 3)
    rect(74, 33, 6, 4, 1)
    rect(73, 41, 8, 3, 1)
    rect(75, 28, 2, 3, 0)
    rect(75, 38, 2, 2, 0)
    rect(71, 25, 11, 2, 0)
    rect(72, 20, 9, 5, 0)
    rect(74, 21, 5, 3, 3)
    rect(76, 21, 1, 3, 2)
    p.polygon([(71, 20), (76, 16), (81, 20)], 0)
    rect(84, 43, 8, 6, 0)
    rect(85, 44, 6, 4, 3)
    rect(87, 46, 2, 3, 0)
    p.polygon([(82, 44), (88, 40), (93, 44)], 1)
    # Near headlands and palms.
    for x, sgn in [(4, 1), (38, 1), (199, -1), (228, -1)]:
        col = (x // 8) * 8
        a.rectangle((col // 8, 4, col // 8 + 2, 6), 3)
        rect(col, 32, 24, 24, 3)
        p.polygon(
            [
                (col, 49),
                (col + 9, 43),
                (col + 14, 46),
                (col + 23, 51),
                (col + 23, 55),
                (col, 55),
            ],
            1,
        )
        rect(col, 52, 24, 4, 0)
        x = col + 12
        p.line([(x - 4 * sgn, 52), (x - 2 * sgn, 42), (x, 37)], 0, 2)
        for k, v in [(-9, 0), (-7, -4), (-6, 5), (4, -4), (8, 2), (6, 6)]:
            p.polygon(
                [
                    (x, 37),
                    (x + k // 2, 35 + v // 2),
                    (x + k, 37 + v),
                    (x + k // 2, 37 + v // 2),
                ],
                0,
            )
        line(x - 2, 36, x - 7, 34, 2)
    # Lines below the skyline use three maps with *the same footprint*.
    # The HBlank hook chooses a sunlit slice, a shadow, or whitecaps at
    # each depth, so the surf flies past while the river keeps its shape.
    for row in range(7, 32):
        mode = 0 if row < 16 else 1 if row < 25 else 2
        oy = (0, 72, 128)[mode]
        z = row * 8 - oy - 56
        for y in range(8):
            h = z + y
            r = radius(h)
            for x in range(128):
                d = 127 - x
                edge = d - r
                # Long converging streaks, specular ripples down the
                # middle, and racing stripes at the water's edge.
                u = (d * 128 + r // 2) // r
                if edge < -2:
                    c = 1 + (h < 15)
                    if u < 16 and mode != 1 and (y + h // 12) % 3:
                        c = 3 if h < 22 or (y % 4 == 0 and mode == 2) else 2
                    if mode == 2 and (u // 13) % 3 == 1:
                        c = 2
                    if mode == 2 and y in (2, 4) and u < 112 and x % 7 < 3:
                        c = 3
                elif edge < 0:
                    c = 2
                elif edge < 1:
                    c = 0
                elif edge < 4 + h // 20:
                    c = 3
                elif edge < 10 + h // 21:
                    c = 0
                else:
                    c = 1
                    if (x + y + mode * 4) % 8 < (2 if mode != 1 else 5):
                        c = 0
                    if 13 <= edge < 19 + h // 6:
                        c = 2 if mode == 0 else 1
                    if 22 + h // 3 <= edge < 24 + h // 2:
                        c = 0
                    if mode == 2 and (x + 2 * y) % 8 == 1:
                        c = 2
                p.point((x, row * 8 + y), c)
                p.point((255 - x, row * 8 + y), c)
        for j in range(16):
            d = 128 - j * 8
            if d <= radius(z) - 2:
                pal = 0 if mode == 1 else 4
            elif d - 8 >= radius(z + 7) + 8:
                pal = 3
            else:
                pal = 0 if mode == 1 else 5
            for k in [j, 31 - j]:
                a.point((k, row), pal)
    return sky, attr


def tiles(im):
    raw = bytearray()
    for y in range(im.height):
        for b in [0, 1]:
            raw.append(
                sum(((im.getpixel((x, y)) >> b) & 1) << (7 - x) for x in range(8))
            )
    return bytes(raw)


def landmark(image, style):
    """Replace the lighthouse, palms and sun without changing tile attributes."""
    out = image.copy()
    p = ImageDraw.Draw(out)
    if style == "ice":
        # Ice spires with faceted, snow-covered sides.
        p.rectangle((64, 16, 95, 47), 3)
        p.rectangle((64, 23, 95, 47), 3)
        p.polygon(
            [
                (64, 41),
                (69, 37),
                (73, 22),
                (77, 17),
                (81, 19),
                (82, 35),
                (87, 27),
                (90, 29),
                (93, 43),
                (95, 45),
                (95, 55),
                (64, 55),
            ],
            0,
        )
        for x, y, w in [(70, 35, 4), (77, 18, 5), (88, 28, 4)]:
            p.polygon(
                [
                    (x - w, 49),
                    (x - w + 2, y + 5),
                    (x, y),
                    (x + w - 1, y + 3),
                    (x + w, 48),
                ],
                1,
            )
            p.polygon(
                [(x - w, 44), (x - w + 2, y + 6), (x, y), (x + 1, y + 3), (x, 41)], 2
            )
            p.line([(x - w + 1, y + 9), (x - w + 2, y + 5), (x, y), (x + 2, y + 2)], 3)
            p.line([(x - 1, y + 11), (x, 44)], 3)
        for y in (47, 49, 51):
            p.line((65, y, 93 - y % 4, y), 2)
    else:
        # Beacon shrine with swept eaves and lit windows.
        p.rectangle((64, 16, 95, 55), 1)
        p.rectangle((64, 24, 95, 50), 1)
        p.polygon([(64, 44), (70, 49), (81, 46), (94, 41), (95, 55), (64, 55)], 0)
        p.line((79, 16, 79, 25), 3)
        for i in range(3):
            y = 20 + 9 * i
            w = 8 + 2 * i
            p.rectangle((74 - i, y + 4, 84 + i, y + 11), 0)
            p.rectangle((75 - i, y + 5, 83 + i, y + 8), 2)
            for x in range(76 - i, 84 + i, 3):
                p.line((x, y + 5, x, y + 7), 3)
            p.polygon(
                [
                    (79 - w, y + 2),
                    (76, y + 3),
                    (79, y - 2),
                    (82, y + 3),
                    (79 + w, y + 2),
                    (84, y + 5),
                    (74, y + 5),
                ],
                0,
            )
            p.line(
                [
                    (79 - w, y + 2),
                    (76, y + 2),
                    (79, y - 2),
                    (82, y + 2),
                    (79 + w, y + 2),
                ],
                2,
            )
        p.rectangle((67, 50, 90, 51), 2)
        for x, y in [(68, 20), (92, 17), (66, 29), (86, 23), (90, 35), (73, 19)]:
            p.point((x, y), 3)
    for x in (0, 32, 192, 224):
        p.rectangle((x, 32, x + 23, 55), 3)
        p.polygon(
            [(x, 51), (x + 8, 44), (x + 17, 47), (x + 23, 42), (x + 23, 55), (x, 55)], 1
        )
        p.rectangle((x, 52, x + 23, 55), 0)
        for j in (5, 12, 18):
            top = 32 if j == 12 else 39 if j == 5 else 37
            p.line((x + j, top, x + j, 52), 0)
            for k in range(3):
                h = top + 3 * k
                w = 2 + k
                if style == "ice":
                    p.polygon([(x + j - w, h + 5), (x + j, h), (x + j + w, h + 5)], 0)
                    p.line([(x + j - w, h + 4), (x + j, h), (x + j + 1, h + 2)], 2)
                else:
                    p.ellipse((x + j - w, h, x + j + w, h + 4), 0)
                    p.line((x + j - w, h + 1, x + j, h), 2)
    if style == "moon":
        p.rectangle((112, 0, 143, 31), 1)
        p.rectangle((112, 16, 143, 31), 2)
        p.ellipse((118, 2, 138, 23), 3)
        p.ellipse((114, 0, 134, 18), 1)
        for x, y in ((115, 14), (123, 20), (128, 12), (140, 28), (137, 11)):
            p.point((x, y), 3)
        p.line((113, 29, 123, 29), 1)
    return out


def layers():
    im, attrs = coast()
    images = (im, landmark(im, "ice"), landmark(im, "moon"))
    # Move the top of the tower into the middle band. Keep row 23
    # clear of silhouettes so the sun can move independently.
    for picture in images:
        piece = picture.crop((64, 16, 96, 56))
        picture.paste(2, (64, 16, 96, 24))
        picture.paste(piece.resize((32, 32), Image.Resampling.NEAREST), (64, 24))
    index = {}
    ids = bytearray()
    colors = bytearray()
    for y in range(32):
        for x in range(32):
            box = (8 * x, 8 * y, 8 * x + 8, 8 * y + 8)
            variants = [m.crop(box) for m in images]
            for mode in range(4):
                data = tuple(
                    tiles(v if not mode else v.transpose((0, 0, 1, 3)[mode]))
                    for v in variants
                )
                if data in index:
                    break
            else:
                mode = 0
                data = tuple(tiles(v) for v in variants)
                index[data] = len(index)
            n = index[data]
            ids.append(n % 256)
            colors.append(attrs.getpixel((x, y)) + 8 * (n // 256) + 32 * mode)
    keys = sorted(index, key=lambda v: len(set(v)) == 1)
    order = {index[k]: i for i, k in enumerate(keys)}
    n = sum(len(set(v)) != 1 for v in keys)
    for i, (t, f) in enumerate(zip(ids, colors)):
        k = order[t + 32 * (f & 8)]
        ids[i] = k % 256
        colors[i] = f & 247 | 8 * (k // 256)
    return (
        b"".join(v[0] for v in keys),
        ids,
        colors,
        b"".join(v[1] for v in keys[:n]),
        b"".join(v[2] for v in keys[:n]),
    )


def pack():
    return layers()[:3]


def preview():
    im, attrs = coast()
    out = Image.new("RGB", im.size)
    for x in range(im.width):
        for y in range(im.height):
            out.putpixel(
                (x, y),
                tuple(
                    bytes.fromhex(
                        PALETTES[attrs.getpixel((x // 8, y // 8))][im.getpixel((x, y))]
                    )
                ),
            )
    return out


def currents(ids, colors):
    """Scroll six independent water tiles without moving the land."""
    for n, attr in enumerate(colors):
        y, x = divmod(n, 32)
        if attr & 7 not in (0, 4) or y < 9 or y >= 25 or x in (15, 16):
            continue
        y = y - 9 if y >= 16 else y
        if 128 - 8 * min(x, 31 - x) > radius((y - 7) * 8) - 2:
            continue
        ids[n] = 124 + (y >= 12) * 3 + (x + y * 7) % 3
        colors[n] = (attr & 7) | 8 | (32 if x >= 16 else 0)
    data = bytearray()
    for phase in range(16):
        for i in range(6):
            tile = Image.new("L", (8, 8), 1)
            p = ImageDraw.Draw(tile)
            y = (i * 3 + (phase // 2 if i < 3 else phase)) % 8
            p.line((1, y, 4 + (i % 2), y), 2)
            if i % 3:
                y = (y + 4) % 8
                p.line((4, y, 6, y), 0)
            data += tiles(tile)
    return data


def streaks():
    """Eight faster frames stream outwards from the vanishing point."""
    data = bytearray()
    for phase in range(8):
        for i in range(6):
            tile = Image.new("L", (8, 8), 1)
            p = ImageDraw.Draw(tile)
            z = (phase + 3 * i) & 7
            for y in (z, z + 8):
                x = 3 + (i % 3) - phase // 4
                p.line((x, y, x + 2, y - (2 if i < 3 else 4)), 2)
                if i % 3 == 1:
                    p.line((x - 2, y + 1, x - 1, y), 2)
                elif i % 3 == 2:
                    p.point((x - 2, y - 3), 0)
            data += tiles(tile)
    return data
