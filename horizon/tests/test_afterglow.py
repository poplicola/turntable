"""Check the actual switch tables, screen bounds and display data."""

import json
import re
import unittest
from pathlib import Path

from panorama.afterglow_art import scene

ROOT = Path(__file__).resolve().parents[1] / "panorama"
CODE = (ROOT / "afterglow.h").read_text()


def table(name):
    body = re.search(name + r"\[\]\s*=\s*\{([0-9, ]+)\}", CODE).group(1)
    return [int(n) for n in body.split(",")]


class AfterglowTest(unittest.TestCase):
    def test_every_board_has_a_unique_solution(self):
        for level, width in enumerate((3, 2, 3)):
            offset = table("starts")[level]
            n = table("counts")[level]
            initial = table("initial")[level]
            crosses = table("crosses")[offset : offset + n]
            for i, value in enumerate(crosses):
                x, y = i % width, i // width
                self.assertEqual(
                    value,
                    sum(1 << j for j in range(n) if abs(x - j % width) + abs(y - j // width) <= 1),
                )
            solutions = {}
            for switches in range(1 << n):
                lamps = initial
                for i, mask in enumerate(crosses):
                    if switches >> i & 1:
                        lamps ^= mask
                self.assertNotIn(lamps, solutions)
                solutions[lamps] = switches
            solution = solutions[(1 << n) - 1]
            self.assertEqual(solution, table("solutions")[level])
            self.assertEqual(solution.bit_count(), (2, 3, 7)[level])

    def test_scene_sizes(self):
        scenes = [scene(i) for i in range(6)]
        self.assertEqual(len(set(scenes)), 6)
        for data in scenes:
            self.assertEqual(len(data), 0x1300)
            self.assertLess(max(data[0xF00:0x1080]), 8)
            self.assertNotEqual(data[-512:-256], bytes(256))

    def test_text_fits(self):
        for literal in re.findall(r'"([^"]*)"', CODE):
            self.assertLessEqual(len(literal), 20, literal)
            self.assertRegex(literal, r"^[A-Za-z0-9 /!:@#^~=*+-]*$")
        rooms = json.loads((ROOT / "afterglow.json").read_text())
        self.assertEqual(rooms[:3], json.loads((ROOT / "lanterns.json").read_text()))
        self.assertEqual(len(rooms), 6)
        self.assertEqual(len({tuple(room["rows"]) for room in rooms}), 6)
        for room in rooms:
            self.assertLessEqual(len(room["name"]), 14)
