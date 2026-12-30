"""Check the ROM's actual route, lamp and UI constants."""

import re
import unittest
from pathlib import Path

from panorama.afterglow_art import scene

ROOT = Path(__file__).resolve().parents[1] / "panorama"
CODE = (ROOT / "second.c").read_text()


def entries(table):
    body = CODE.split(" " + table + "[", 1)[1].split("};", 1)[0]
    return [list(map(int, re.findall(r"\d+", row))) for row in re.findall(r"\{([^{}]+)\}", body)]


class SecondWatchTest(unittest.TestCase):
    def test_split_trips_have_a_fixed_pair(self):
        stages = []
        for i, (_, group, _, _, a, b, c, *_) in enumerate(entries("routes")):
            if group == 3:
                continue
            stages.append((i, group))
            pair, other, single = (a, b, c) if group == 2 else (b, c, a)
            self.assertEqual(pair.bit_count(), 2)
            self.assertEqual(pair, other)
            self.assertEqual(single, 7 ^ pair)
        self.assertEqual(stages, [(0, 2), (3, 2), (5, 1)])

    def test_routes(self):
        routes = entries("routes")
        self.assertEqual(len(routes), 9)
        self.assertEqual(sorted(row[0] for row in routes[:6]), list(range(6)))
        self.assertEqual({row[2] for row in routes[6:]}, {1, 2})
        for room, group, power, speed, a, b, c, *_ in routes:
            self.assertIn(room, range(6))
            self.assertIn(group, range(1, 4))
            self.assertIn(power, range(3))
            self.assertIn(speed, range(12))
            # Every allowed first or second pick must leave a valid next pick.
            remaining = {7}
            for mask in (a, b, c):
                choices = set()
                for left in remaining:
                    self.assertTrue(left & mask)
                    choices.update(left ^ bit for bit in (1, 2, 4) if left & mask & bit)
                remaining = choices
            self.assertEqual(remaining, {0})

    def test_complete_lamp_space(self):
        patterns = entries("flips")
        self.assertEqual(len(patterns), 3)
        for rule, flips in enumerate(patterns):
            self.assertEqual(len(flips), 9)
            for i, actual in enumerate(flips):
                expected = 0
                for j in range(9):
                    x, y = abs(i % 3 - j % 3), abs(i // 3 - j // 3)
                    if (x + y <= 1, x == y <= 1, max(x, y) <= 1)[rule]:
                        expected |= 1 << j
                self.assertEqual(actual, expected)
            reachable = {0: 0}
            for i, change in enumerate(flips):
                reachable.update({s ^ change: mask | (1 << i) for s, mask in reachable.items()})
            self.assertEqual(len(reachable), 512)
            for *_, initial, answer, moves, kind in entries("routes"):
                if kind == rule:
                    self.assertNotEqual(initial, 511)
                    self.assertEqual(reachable[511 ^ initial], answer)
                    self.assertLessEqual(answer.bit_count(), moves)
                    self.assertLessEqual(moves, 9)

    def test_bank_tails_and_text(self):
        data = [scene(i) for i in range(6, 10)]
        self.assertEqual(len(set(data)), 4)
        for image in data:
            self.assertEqual(len(image), 0x1300)
            self.assertLess(max(image[0xF00:0x1080]), 8)
        for name in ("second.c", "room.c", "afterglow.h"):
            src = (ROOT / name).read_text()
            for fn, args in re.findall(r"\b(text|line)\(([^;]*)\);", src):
                for text in re.findall(r'"([^"]*)"', args):
                    self.assertLessEqual(len(text), 14 if fn == "text" else 20, text)
                    self.assertRegex(text, r"^[A-Za-z0-9 /!:@#^~=*+-]*$")
            for text in re.findall(r'"([A-Za-z0-9 /!:@#^~=*+-]+)"', src):
                self.assertLessEqual(len(text), 20, text)

    def test_lcd_type(self):
        from panorama.signs import paint

        source = bytes(range(256)) * 17
        output = paint(source)
        self.assertEqual(len(output), len(source))
        for first, stop in [(0, 1), (50, 100), (126, 272)]:
            self.assertEqual(output[first * 16 : stop * 16], source[first * 16 : stop * 16])

        tiles = [output[n * 16 : n * 16 + 16] for n in range(126)]
        self.assertEqual(len(set(tiles[41:50])), 9)
        for glyph in tiles[1:27] + tiles[100:]:
            self.assertTrue(any(glyph))
            self.assertEqual(glyph[:2], bytes(2))
            self.assertEqual(glyph[::2], glyph[1::2])
        for glyph in tiles[27:37] + tiles[41:47]:
            self.assertFalse(any(glyph[::2]))
            self.assertTrue(any(glyph[1::2]))
