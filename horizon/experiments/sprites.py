"""Count scanline intersections in a conservative model of the solo Sunspire flight."""

import collections
import json
import sys
from pathlib import Path

import numpy as np

d = Path(sys.argv[1])
world = (d / "views.bin").read_bytes()


def card(i):
    return world[64 + 4096 * i + 3968 : 64 + 4096 * i + 3984]


route = json.loads((d / "path.json").read_text())
wave = [
    0,
    3,
    6,
    9,
    11,
    13,
    15,
    16,
    16,
    16,
    15,
    13,
    11,
    9,
    6,
    3,
    0,
    -3,
    -6,
    -9,
    -11,
    -13,
    -15,
    -16,
    -16,
    -16,
    -15,
    -13,
    -11,
    -9,
    -6,
    -3,
]


def s(n):
    return (n + 128) % 256 - 128


def center(i):
    c = card(i)
    if c[0] == 255:
        return (-256, -256)
    t = (wave[(i >> 1) & 31] * s(c[2])) >> 4
    return tuple(c[4 + j] - 32 + ((t * (c[6 + j] - 32)) >> 3) for j in (0, 1))


def beacon(i, near):
    c = card(i)
    x, y = center(i)
    if c[0] == 255:
        return []
    shapes = []
    if 5 < c[1] <= 42 and not near:
        shapes.append((40, c[11] - 4))
    if x not in range(160) or y not in range(14, 139):
        return shapes
    for n in range(0, 8, 2 if c[3] < 4 else 1):
        a, b = wave[n * 4], wave[(n * 4 + 8) & 31]
        X, Y = (u + ((a * (c[6 + j] - 32) + b * (c[8 + j] - 32)) >> 3) for j, u in enumerate((x, y)))
        if 1 < X < 159 and 17 <= Y < 142:
            shapes.append((37 if c[3] < 5 else 36, Y - 4))
    if not near and c[1] > 12 and c[3] > 3:
        shapes.append((35, y - 4))
    return shapes


def test():
    # 119 X values are equivalent for sprite selection except for the close flag.
    # Near removes markers, so far is the conservative case for every Y.
    lines = np.arange(144)
    plane = np.arange(46, 126)[:, None]
    body = 3 * ((lines >= plane - 8) & (lines < plane + 8)).astype(int)
    cases = collections.defaultdict(list)
    peaks = collections.defaultdict(int)
    remaining = {}
    for i in range(1080):
        heading, word = max((start, text) for start, text in route["features"] if start <= i)
        hud = 3 + (len(word) if i - heading < 48 else (7 if i >= route["gates"][1][0] else 0))
        label = max([k for k, *_ in route["gates"] if k <= i], default=-1000)
        fixed = hud * ((lines >= 4) & (lines < 12)).astype(int) + (4 if i - label < 19 else 0) * (
            (lines >= 17) & (lines < 25)
        )
        full = fixed.copy()
        clean = fixed.copy()
        for t, y in beacon(i, False):
            used = (lines >= y) & (lines < y + 8)
            full += used
            if t != 35 or y >= 12:
                clean += used
        jets = plane + 7 + (i & 3)
        jet = ((lines >= jets) & (lines < jets + 8)).astype(int)
        shifted = ((lines >= jets + 1) & (lines < jets + 9)).astype(int)
        for tag, allocation in [
            ("base", body + 2 * jet + full),
            ("no-hud-star", body + 2 * jet + clean),
            ("one-dot", body + jet + clean),
            ("offset", body + jet + shifted + clean),
            ("shift-both", body + 2 * shifted + clean),
        ]:
            peaks[tag] = max(peaks[tag], int(allocation.max()))
            if allocation.max() > 10:
                problem = np.flatnonzero(np.any(allocation > 10, axis=1)) + 46
                affected = np.flatnonzero(np.any(allocation > 10, axis=0))
                cases[tag].append([i + 1, problem.tolist(), affected.tolist()])
            if tag in ("shift-both", "offset") and (allocation[..., 42:129] >= 10).any():
                ys = np.flatnonzero(np.any(allocation[:, 42:129] >= 10, axis=1)) + 46
                remaining.setdefault(tag, []).append([i + 1, ys.tolist()])
    for k in peaks:
        print(
            k,
            "maximum",
            peaks[k],
            "overflows at",
            [v for v, _, _ in cases[k]],
            "ghost conflicts: " + str(len(remaining.get(k, [])))
            if k in ("shift-both", "offset")
            else "",
        )
    return {"peaks": peaks, "failures": cases, "ghost": remaining}


if __name__ == "__main__":
    assert route == json.loads(
        (Path(__file__).resolve().parents[1] / "skyway/sunspire.json").read_text()
    )
    assert len(world) == 64 + 4096 * 1080
    result = test()
    assert [v[0] for v in result["failures"]["base"]] == [395, 753, 837]
    assert result["peaks"]["shift-both"] == 10 and not result["ghost"].get("shift-both")
