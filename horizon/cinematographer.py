"""Three example cuts of the same island. The last shot always lands on the player."""

import base64
import gzip
import json
from pathlib import Path
import tempfile

from orbit128 import cinema, world
from islands import B, build, poses, frame
from bank import prepare


def compressed(data):
    return base64.b64encode(gzip.compress(data, compresslevel=4, mtime=0)).decode()


def presets(w):
    gate = world.cells(w).index(">")
    bridge = world.cells(w).index("+")
    for label, circle, light in [
        ("A short dive", None, None),
        ("Sunrise orbit", "right", "dawn"),
        ("Through the mist", "swing-left", "mist"),
    ]:
        first = dict(x=gate % 15, z=gate // 15, lens=0, frames=32)
        if circle:
            first.update(frames=257, circle=circle)
        opts = dict(
            w["cinema"],
            shots=[first, dict(x=bridge % 15, z=bridge // 15, lens=2, frames=52)],
            dive=True,
        )
        if light:
            opts["light"] = light
        yield label, world.validate(dict(w, cinema=opts))


def cuts(root, rom, source, cache, pages):
    # Keep only the pages touched by a cut, including banked graphics, timing
    # and lighting. The fixed terrain and play data remain in the original ROM.
    result = []

    for label, w in presets(source[0]):
        with tempfile.TemporaryDirectory() as td:
            maps = []
            for i, level in enumerate([w, *source[1:]], 1):
                path = Path(td) / f"{i}.json"
                path.write_text(json.dumps(level), encoding="utf-8")
                maps.append(path)
            movie = build(maps, root / "island-runtime.json", cache)
        patches = []
        for p in range(0, len(rom), 8192):
            if movie[p : p + 8192] != rom[p : p + 8192]:
                data = bytes(movie[p : p + 8192])
                if data not in pages:
                    pages[data] = len(pages)
                patches.append([p, pages[data]])
        binary = prepare([w], cache)[0].read_bytes()
        series = list(poses(True)) + cinema.dive(w)
        table = {pose: frame(binary, j, w) for j, pose in enumerate(series)}
        views = [table.get(pose, b"") for pose in cinema.lenses(w)]
        track = cinema.track(w, views)
        idx = movie.index(track, len(rom) - 2 * B, len(rom) - B)
        # Camera pans back to each eligible starting square. The rest of the
        # movie is identical for all arrangements of collectibles.
        ends = {}
        grid = world.cells(w).replace("@", ".").replace("*", ".")
        for cell, c in enumerate(grid):
            if c not in ".=":
                continue
            layout = grid[:cell] + "@" + grid[cell + 1 :]
            moved = dict(w, map=[layout[i : i + 15] for i in range(0, len(grid), 15)])
            script = cinema.track(moved, views)
            assert script[:-144] == track[:-144]
            ends[cell] = base64.b64encode(script[-144:]).decode()
        needed = set(cinema.film_codes(track))
        lenses = {
            str(code): compressed(table[cinema.pose(code, w)])
            for code in sorted(needed)
            if code < 512
        }
        result.append(
            dict(
                label=label,
                cinema=w["cinema"],
                patches=patches,
                start=idx,
                frames=len(track) // 3,
                ends=ends,
                lenses=lenses,
            )
        )
    return result
