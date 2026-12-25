"""Optional, editable flying trials. Ring positions use north-up map coordinates."""

import json
import random
from orbit128 import world


def span(a, b):
    return abs(a % 15 - b % 15) + abs(a // 15 - b // 15)


def generate(w, stage, seed):
    rng = random.Random(f"sky:{seed}:{stage}")
    count = (3, 3, 4, 4, 5)[stage]
    # Each successive course adds a height switch, a longer leg or another turn.
    height = ("LLH", "LHL", "HLHL", "LHLH", "HLHLH")[stage]
    facing = ("NEE", "EES", "WNSW", "ESWN", "SWENE")[stage]
    origin = world.cells(w).index("@")
    gate = world.cells(w).index(">")
    choices = [
        x + 15 * z for x in range(2, 13) for z in range(2, 13) if x + 15 * z not in (origin, gate)
    ]
    best = None
    for _ in range(650):
        path = [origin] + rng.sample(choices, count) + [gate]
        lengths = [span(a, b) for a, b in zip(path, path[1:])]
        penalty = sum(max(0, 4 - d) ** 2 + max(0, d - 11) ** 2 for d in lengths)
        cost = 20 * penalty + abs(sum(lengths) - (21, 28, 35, 42, 52)[stage])
        if best is None or cost < best[0]:
            best = (cost, path)
        if not cost:
            break
    return dict(
        rings=[[n % 15, n // 15] for n in best[1][1:-1]],
        height=height,
        facing=facing,
        wind=(225, 204, 180, 154, 128)[stage],
    )


def read(path, w):
    try:
        s = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=world._pairs)
        if not isinstance(s, dict) or set(s) - {"music"} != {"height", "facing", "wind", "rings"}:
            raise ValueError("Supply rings, height, facing and wind")
        if "music" in s:
            from soundtrack import validate

            validate(s["music"])
        points = s["rings"]
        if not isinstance(points, list) or not 2 <= len(points) <= 5:
            raise ValueError("Use two to five rings")
        if any(
            not isinstance(pt, list)
            or len(pt) != 2
            or any(type(v) != int or not 1 <= v <= 13 for v in pt)
            for pt in points
        ):
            raise ValueError("Use [x,z] coordinates from 1 to 13")
        cells = [x + 15 * z for x, z in points]
        if len(set(cells)) != len(cells) or any(world.cells(w)[p] in "@>" for p in cells):
            raise ValueError("Keep the rings, start and gate separate")
        for key, alphabet in [("height", "LH"), ("facing", "NESW")]:
            if (
                not isinstance(s[key], str)
                or len(s[key]) != len(points)
                or set(s[key]) - set(alphabet)
            ):
                raise ValueError(f"Use one {key} letter per ring from {alphabet}")
        if type(s["wind"]) != int or not 96 <= s["wind"] <= 255:
            raise ValueError("Use a wind period of 96 to 255")
        return s
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from e


def describe(s, w):
    from navigator import turns

    nodes = (
        [world.cells(w).index("@")]
        + [x + 15 * z for x, z in s["rings"]]
        + [world.cells(w).index(">")]
    )
    h = "L" + s["height"]
    headings = "N" + s["facing"]
    return dict(
        title=w["title"],
        moves=sum(span(a, b) for a, b in zip(nodes, nodes[1:])),
        quarter_turns=sum(
            len(turns("NESW".index(a), "NESW".index(b))) for a, b in zip(headings, headings[1:])
        ),
        height_changes=sum(a != b for a, b in zip(h, h[1:])),
        pickups=len(s["rings"]),
        medal="calm",
        course=s,
    )


def overlay(s, ink):
    def padded(seq):
        return bytes(seq).ljust(5, b"\0")

    header = (
        bytes([len(s["rings"]), s["wind"]])
        + padded(x + 15 * z for x, z in s["rings"])
        + padded(4 if c == "L" else 8 for c in s["height"])
        + padded("NESW".index(c) for c in s["facing"])
    )
    # Late afternoon. Keep highlights and the HUD legible.
    warm = bytearray()
    for i in range(0, 56, 2):
        c = int.from_bytes(ink[i : i + 2], "little")
        r, g, b = c & 31, (c >> 5) & 31, c >> 10
        r, g, b = min(31, r + (g + b) // 7 + 2), g * 7 // 8, min(31, b * 3 // 4 + 3)
        warm += (r + 32 * g + 1024 * b).to_bytes(2, "little")
    assert len(header) == 17 and len(ink) == 64
    return header + warm + ink[56:]
