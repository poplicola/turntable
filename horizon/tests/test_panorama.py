"""Exercise every part of the banked panorama layout without a console."""

import itertools
import json
import random
import subprocess
import sys
import unittest
from pathlib import Path

from panorama import pack


class PanoramaTest(unittest.TestCase):
    def test_bank_split(self):
        for sizes in (
            [252],
            [252, 121, 122],
            [122, 121, 252],
            [256, 255],
            [150, 130, 120, 100],
            [90, 90, 76, 75, 70, 65],
        ):
            bases = pack.allocate(sizes)
            used = {0}
            for b, n in zip(bases, sizes, strict=True):
                self.assertEqual(b // 256, (b + n - 1) // 256)
                self.assertLessEqual(b + n, 512)
                interval = set(range(b, b + n))
                self.assertTrue(used.isdisjoint(interval))
                used.update(interval)
        self.assertEqual(pack.allocate([252, 121, 122]), [1, 256, 377])
        for sizes in ([257], [256, 256], [250, 140, 120], [200, 200, 100], []):
            with self.assertRaises(ValueError):
                pack.allocate(sizes)

    def test_unaligned_records(self):
        # Cross metadata, index and dictionary bank boundaries. Exercise both
        # upper bank bits and all 16 offset bits in the pointer encoding.
        rng = random.Random(2411)
        data = rng.randbytes(pack.BANK * 203)
        chunks, counts = pack.encode(data)
        self.assertEqual(counts, [64960] * 3)
        start = 256
        room = {
            "positions": 203,
            "banks": [
                0,
                0,
                *itertools.accumulate((len(c) // pack.BANK for c in chunks[:-1]), initial=start),
            ],
        }
        rom = bytes(pack.BANK * start) + b"".join(chunks)
        self.assertLessEqual(len(rom), pack.BANK * 512)
        self.assertEqual(pack.decode(rom, room), data)
        with self.assertRaisesRegex(ValueError, "65,536"):
            pack.encode(data + rng.randbytes(pack.BANK * 2))

    def test_palette_round_trip(self):
        rng = random.Random(553)
        data = b"".join(bytes(15360) + bytes(rng.randrange(8) for _ in range(960))
                        + rng.randbytes(64) for _ in range(259))
        slots, _ = pack.encode(data, compact=True)
        offsets = list(itertools.accumulate((len(c)//pack.BANK for c in slots[:-1]), initial=0))
        info = {"positions": 259, "banks": [0, 0, *offsets], "palettes": 2}
        self.assertEqual(pack.decode(b"".join(slots), info), data)
        with self.assertRaisesRegex(ValueError, "Palette"):
            pack.encode(bytes(15360) + bytes([8]) + bytes(1023), compact=True)

    def test_band_sharing(self):
        data = bytes(15360) + bytes(range(256)) * 4
        chunks, counts = pack.encode(data * 17)
        self.assertEqual(counts, [1, 1, 1])
        self.assertEqual([len(c) // pack.BANK for c in chunks], [2, 3, 1, 1, 1])
        with self.assertRaises(ValueError):
            pack.encode(data[:-1])

    def test_example(self):
        folder = Path(__file__).resolve().parents[1] / "panorama"
        rooms = json.loads((folder / "lanterns.json").read_text())
        self.assertEqual(len({tuple(r["rows"]) for r in rooms}), 3)
        for room in rooms:
            drawing = "".join(room["rows"])
            for marker in "123O":
                self.assertEqual(drawing.count(marker), 1)
            self.assertEqual(sum(drawing.count(c) for c in "^>v<"), 1)

    def test_trail(self):
        folder = Path(__file__).resolve().parents[1] / "panorama"
        subprocess.run(
            [sys.executable, "-B", "-c", """
from build import validate
import draw
import json
rooms=json.load(open('lanterns.json'))
validate(rooms)
for room, doors in zip(rooms, [2, 1, 1]):
    draw.setup(room)
    cylinder = draw.Cylinder(draw.MAZE)
    assert (cylinder.segments[6] == len(cylinder.walls)-1).sum() == 7*doors
    routes = draw.Catalog().routes
    for goal, row in enumerate(routes):
        for start in range(len(routes)):
            visited = set()
            while start != goal:
                assert start not in visited and row[start] in draw.MAZE.edges[start]
                visited.add(start)
                start = row[start]
            assert row[goal] == goal
assert [r.get('trail',[1]) for r in rooms] == [[1],[2],[1,3]]
for bad in ([],[1,1],[4],[0],["1"],[True],None):
    try: validate([rooms[0]|{"trail":bad}])
    except ValueError: pass
    else: raise AssertionError(bad)
"""],
            cwd=folder, check=True,
        )
