"""Generate the seven 16x16 views shared by pushable and moving brass machinery."""

from math import cos, pi, sin

from PIL import Image, ImageDraw


def shape(angle, gear):
    frame = Image.new("P", (16, 16), 0)
    draw = ImageDraw.Draw(frame)

    def pt(x, y, z):
        return round(7.5 + x * cos(angle) - z * sin(angle)), round(
            10 - y + (x * sin(angle) + z * cos(angle)) * 0.48
        )

    if gear:

        def teeth(h):
            result = []
            for i in range(32):
                t = 2 * pi * i / 32
                r = 7 if i % 4 in (0, 1) else 5
                result.append(pt(r * cos(t), h, r * sin(t)))
            return result

        for i in range(-1, 3):
            draw.polygon(teeth(i), 1 if i == -1 else 3, outline=1)
        draw.polygon(teeth(3), 2, outline=1)
        draw.ellipse((5, 5, 10, 9), fill=3, outline=1)
        draw.line((7, 6, 8, 7), fill=2)
    else:
        corners = [(-4, -4), (4, -4), (4, 4), (-4, 4)]
        for a, b in zip(corners, corners[1:] + corners[:1]):
            lo, hi = pt(a[0], 0, a[1]), pt(b[0], 0, b[1])
            if lo[0] <= hi[0]:
                continue
            top, end = pt(a[0], 7, a[1]), pt(b[0], 7, b[1])
            draw.polygon([lo, hi, end, top], 3, outline=1)
            draw.line((lo, end), fill=1)
            draw.line((top, hi), fill=1)
        draw.polygon([pt(x, 7, z) for x, z in corners], 2, outline=1)
    return frame


def pattern(frame):
    for left in (0, 8):
        for y in range(16):
            for plane in (0, 1):
                yield sum(((frame.getpixel((left + i, y)) >> plane) & 1) << (7 - i) for i in range(8))


def header():
    frames = [shape(i * pi / 8, False) for i in range(4)] + [
        shape(i * pi / 12, True) for i in range(3)
    ]
    return (
        "static const uint8_t models[448]={\n"
        + "".join(",".join(map(str, pattern(f))) + ",\n" for f in frames)
        + "};\n"
    )
