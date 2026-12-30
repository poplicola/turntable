"""Fit the six-room Night Watch course in 4 MiB. Run after draw.py."""

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

from afterglow_art import scene
from build import compile_game
from pack import BANK, sha
from signs import paint

ROOT = Path(__file__).resolve().parent
# Number of 16 KiB banks for each horizontal band, top to bottom.
BUDGET = [(10, 13, 10), (5, 5, 5), (5, 5, 5), (7, 8, 7), (7, 9, 7), (8, 9, 8)]


def fit(source, dest, limits, encoder, index):
    dest.mkdir()
    info = json.loads((source / "index.json").read_text())
    points = [tuple(p) for p in info["positions"]]
    cells = set(map(tuple, info["cells"]))
    # Keep every step along the length of each hall. Three parallel
    # positions share the central camera, but retain their own movement
    # edges, collision radii and precise coordinates on the map.
    axis = {
        (7 * x + n * dx, 7 * y + n * dy)
        for x, y in cells
        for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]
        if (x + dx, y + dy) in cells
        for n in range(7)
    }
    chosen = [i for i, p in enumerate(points) if p in axis]
    assert len(chosen) == len(axis)
    raw = (source / "room.bin").read_bytes()
    chase = (source / "chase.bin").read_bytes()
    poses = bytearray()
    for i, (x, y) in enumerate(points):

        def dist(j, x=x, y=y):
            a, b = points[j]
            return (x - a) ** 2 + (y - b) ** 2

        j = min(chosen, key=dist)
        assert dist(j) <= 2
        meta = bytearray(raw[(i + 1) * BANK - 64 : (i + 1) * BANK])
        # Project moths from the displayed camera. Keep physical ranges
        # for movement, pickups and the threshold at the logical position.
        for k in (20, 30, 40):
            a = (j + 1) * BANK - 64 + k
            meta[k : k + 2] = raw[a : a + 2]
            meta[k + 3 : k + 10] = raw[a + 3 : a + 10]
        struct.pack_into("<H", meta, 60, chosen.index(j))
        poses.extend(meta)
    (dest / "poses.bin").write_bytes(poses)
    (dest / "chase.bin").write_bytes(b"".join(chase[j * 128 : (j + 1) * 128] for j in chosen))
    with (dest / "room.bin").open("xb") as out:
        subprocess.run(
            [str(encoder), *map(str, limits)],
            input=b"".join(raw[j * BANK : (j + 1) * BANK] for j in chosen),
            stdout=out,
            check=True,
        )
    (dest / "native.bin").write_bytes(paint((source / "native.bin").read_bytes()))
    for name in ("shapes.bin", "tables.h"):
        shutil.copyfile(source / name, dest / name)
    (dest / "story.bin").write_bytes(scene(index))
    info["centers"] = chosen
    info["sha256"] = {f.name: sha(f.read_bytes()) for f in dest.glob("*.bin")}
    (dest / "index.json").write_text(json.dumps(info, indent=2) + "\n")


def prepare(sources, out):
    out.mkdir()
    encoder = out.resolve() / "tilefit"
    subprocess.run(
        [
            os.environ.get("CXX", "c++"),
            "-O3",
            "-std=c++17",
            str(ROOT / "tilefit.cpp"),
            "-o",
            str(encoder),
        ],
        check=True,
    )
    for i, limits in enumerate(BUDGET, 1):
        fit(sources / f"room-{i}", out / f"room-{i}", limits, encoder, i - 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build the six-room 4 MiB cartridge")
    ap.add_argument("destination", type=Path)
    ap.add_argument(
        "--gbdk", type=Path, default=os.environ.get("GBDK"), required=not os.environ.get("GBDK")
    )
    args = ap.parse_args()
    out = args.destination.resolve()
    out.mkdir(parents=True)
    course = ROOT / "afterglow.json"
    spec = json.loads(course.read_text())
    raw = out / "raw"
    raw.mkdir()
    for i, item in enumerate(spec):
        print("Drawing", item["name"], flush=True)
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "draw.py"),
                str(course),
                str(i),
                str(raw / f"room-{i + 1}"),
            ],
            check=True,
        )
    prepare(raw, out / "fit")
    compile_game(out, [out / "fit" / f"room-{i + 1}" for i in range(len(spec))], spec, args.gbdk)
