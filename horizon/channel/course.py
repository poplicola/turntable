"""Editable slalom tracks. Each row occupies 128 bytes in the fixed bank."""

import json, re, random
from pathlib import Path
from .scenery import PALETTES

HERE = Path(__file__).resolve().parent
MAGIC = b"TTWAKE01"
LIGHTS = {
    "sunset": PALETTES,
    "ice": [
        ["141e45", "1f4887", "2283bc", "559ece"],
        ["173660", "5f8eb8", "baf4f1", "f8ffe2"],
        ["132357", "274e80", "7ab0cf", "baf4f1"],
        ["102043", "2b5483", "8edadb", "baf4f1"],
        ["192c68", "235694", "2a9dd4", "caffeb"],
        ["141e45", "235694", "2a9dd4", "f4ffff"],
        ["0e2344", "295578", "77bce2", "baf4f1"],
        PALETTES[7],
    ],
    "moon": [
        ["08091e", "142c5a", "325f99", "ed655e"],
        ["0c0b29", "22204a", "524982", "ffefd1"],
        ["0d1025", "242249", "433674", "524982"],
        ["0b0d21", "283460", "54659c", "524982"],
        ["100d31", "1c4684", "567dc6", "9fe5f0"],
        ["08091e", "1c4684", "567dc6", "83ceed"],
        ["0c0b29", "524982", "e24b63", "ffdb74"],
        PALETTES[7],
    ],
}


def as_color(rgb):
    r, g, b = bytes.fromhex(rgb)
    return (r >> 3) + (g >> 3) * 32 + (b >> 3) * 1024


def defaults(seed=None):
    courses = json.loads((HERE / "courses.json").read_text())
    if seed is not None:
        rng = random.Random(seed)
        for i, c in enumerate(courses):
            last = 2
            for j in range(len(c["gates"])):
                if j:
                    last = rng.choice(
                        [x for x in range(5) if 1 <= abs(x - last) <= i + 2]
                    )
                    c["gates"][j] = last
                    c["bends"][j] = rng.randint(-32 - i * 7, 32 + i * 7)
    return courses


def encode(courses):
    data = bytearray(MAGIC)
    if not isinstance(courses, list) or len(courses) != 3:
        raise ValueError("Use three courses")
    for i, c in enumerate(courses, 1):

        def check(ok, why):
            if not ok:
                raise ValueError(f"Course {i} needs {why}")

        check(
            type(c) == dict and (set(c)-{"music", "rivals"}) == {"name", "gates", "bends", "light", "speed", "need"},
            "name, gates, bends, light, speed and need",
        )
        check(type(c.get("rivals", 0)) == int and 0 <= c.get("rivals", 0) <= 2,
              "zero, one or two pace boats")
        from soundtrack import validate
        validate(c.get("music","auto"))
        name, g, b = c["name"], c["gates"], c["bends"]
        check(
            isinstance(name, str)
            and re.fullmatch("[A-Z0-9 ]{1,15}", name)
            and name.strip(),
            "a name of 1–15 uppercase letters, digits or spaces",
        )
        check(
            isinstance(g, list)
            and 3 <= len(g) <= 20
            and all(type(x) == int and 0 <= x <= 4 for x in g),
            "3–20 gates in lanes 0–4",
        )
        check(
            isinstance(b, list)
            and len(b) == len(g) + 1
            and all(type(x) == int and -46 <= x <= 46 for x in b),
            "one more bend than gates, each between -46 and 46",
        )
        check(type(c["speed"]) == int and 12 <= c["speed"] <= 28, "a speed of 12–28")
        check(
            type(c["need"]) == int and 1 <= c["need"] <= len(g),
            "a reachable gate target",
        )
        check(
            isinstance(c["light"], str) and c["light"] in LIGHTS,
            "sunset, ice or moon light",
        )
        data += name.encode().ljust(16, b"\0") + bytes([len(g), c["need"], c["speed"]])
        data += (
            bytes(g).ljust(20, b"\0")
            + bytes(v & 255 for v in b).ljust(21, b"\0")
            + bytes([list(LIGHTS).index(c["light"]), c.get("rivals", 0), 0, 0])
        )
        data += b"".join(
            as_color(p).to_bytes(2, "little") for row in LIGHTS[c["light"]] for p in row
        )
    assert len(data) == 392
    return data
