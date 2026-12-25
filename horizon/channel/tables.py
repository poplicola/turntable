from .scenery import layers, currents
from .artwork import art, PENS
from .course import encode, defaults, as_color


def header():
    raws, ids, colors, ice, moon = layers()
    atlas, objects = art()
    assert (
        len(raws) <= 380 * 16
        and len(objects) <= 76 * 16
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
        ("ice", ice, 0x6800),
        ("moon", moon, 0x6C00),
    ]:
        source += block(name, raw).replace("static const", f"const __at({pos})")
    source += (
        block("patterns", ids) + block("attrs", colors) + block("objects", objects)
    )
    source += block("config", encode(defaults()))
    source += block("pens", [as_color(c) for row in PENS for c in row], "uint16_t")
    # Radius, curvature and altitude projections. The boat crosses at phase 224.
    source += block(
        "projection",
        [min(143, 55 + round(5000 / (302 - i) - 5000 / 302)) for i in range(256)],
    )
    source += block(
        "banking",
        [round(c * (1 - min(48, h) / 48) ** 2) for c in range(49) for h in range(88)],
    )
    source += block(
        "lateral", [round(c * (h + 4) / 104) for c in range(49) for h in range(88)]
    )
    source += block(
        "crossing",
        [round((h + 4) * x / 52) for x in (-32, -16, 0, 16, 32) for h in range(88)],
        "int8_t",
    )
    return source
