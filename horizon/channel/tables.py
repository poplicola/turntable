from .scenery import layers, currents, streaks
from .artwork import art, PENS, shoreline, meter
from .course import encode, defaults, as_color


def projections():
    """Give the preview the same tables used by the handheld renderer."""
    # The boat reaches a flag at phase 224. Positions are measured from
    # the 55th scanline. Curvature falls to zero at the scoring line.
    projection = [
        min(143, 55 + round(5000 / (302 - i) - 5000 / 302)) for i in range(256)
    ]
    banking = [round(c * (1 - h / 48) ** 2) for c in range(49) for h in range(48)]
    crossing = [
        round((h + 4) * x / 52) for x in (-32, -16, 0, 16, 32) for h in range(72)
    ]
    # Invert projection once per visible scanline. Each 32-unit swell
    # alternates a short white crest, shadow and the longer sunlit face.
    swells = []
    for distance in range(32):
        for h in range(72):
            d = round(302 - 5000 / (h + 1 + 5000 / 302))
            q = (d - distance) & 31
            swells.append(128 if q < 1 and h >= 24 else 72 if 1 <= q < 7 and h >= 8 else 0)
    return dict(
        projection=projection, banking=banking, swells=swells, crossing=crossing
    )


def header():
    raws, ids, colors, ice, moon = layers()
    atlas, objects = art()
    assert (
        256 * 16 < len(raws) <= 332 * 16
        and len(objects) <= 60 * 16
        and len(ice) == len(moon) <= 1024
    )

    def block(name, data, kind="uint8_t"):
        return (
            "static const "
            + kind
            + " "
            + name
            + "[]={"
            + ",".join(map(str, data))
            + "};\n"
        )

    source = "".join(f"#define {key} {value}\n" for key, value in atlas.items())
    source += block("ripples", currents(ids, colors)).replace(
        "static const", "const __at(0x7000)"
    )
    for name, raw, pos in [
        ("scene", raws, 0x5000),
        ("spray", streaks(), 0x6500),
        ("ice", ice, 0x6800),
        ("moon", moon, 0x6C00),
        ("trees", shoreline(), 0x7D00),
    ]:
        source += block(name, raw).replace("static const", f"const __at({pos})")
    source += (
        block("patterns", ids) + block("attrs", colors) + block("objects", objects)
    )
    source += block("config", encode(defaults()))
    source += block("gauge", meter())
    source += block("pens", [as_color(c) for row in PENS for c in row], "uint16_t")
    for name, values in projections().items():
        source += block(name, values, "int8_t" if name == "crossing" else "uint8_t")
    return source
