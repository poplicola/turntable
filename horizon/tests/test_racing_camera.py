"""Exercise the cartridge's line effects, score boundary and display timing."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cadence import measure
from channel.build import cartridge
from channel.course import defaults
from channel.lens import scroll
from channel.tables import projections
from verify import Tester as Pad


class RaceCamera(unittest.TestCase):
    def test_all_lanes_at_the_scoring_line(self):
        tables = projections()
        y = tables["projection"][224]
        self.assertEqual(y, 103)
        for bend in (-46, 0, 46):
            for lane in range(-48, 49):
                sx, _ = scroll(lane, bend, 0, 224)
                center = 128 - int(sx[y])
                hull = 80 + int(lane / 2)
                for gate in range(5):
                    target = center + tables["crossing"][gate * 72 + y - 55]
                    self.assertEqual(hull - target, lane - (gate - 2) * 16)

    def test_full_width_turns_in_both_directions(self):
        courses = defaults()
        for index, c in enumerate(courses):
            c.update(
                gates=[0, 4, 0, 4],
                bends=[46, -46, 46, -46, 46],
                need=3 + index % 2,
                speed=(12, 20, 28)[index],
            )
        with TemporaryDirectory() as directory:
            out = Path(directory)
            path = out / "corners.gbc"
            path.write_bytes(cartridge(courses))
            report = measure(path, out)
            self.assertEqual(report, json.loads((out / "camera.json").read_text()))
            self.assertEqual(len(report["camera"]), 3)
            for row, sign in zip(report["camera"], (1, -1, 1)):
                self.assertLessEqual(row["peak_sprites_per_line"], 10)
                self.assertEqual(
                    [g["offset"] for g in row["crossings"]],
                    [0, 15 * sign, -16 * sign, 0],
                )
                self.assertEqual([g["score"] for g in row["crossings"]], [1, 2, 2, 3])
                self.assertTrue({10, 34} <= set(row["speeds"]))

    def test_hud_course_swap_and_pause(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "pause.gbc"
            path.write_bytes(cartridge(defaults()))
            pad = Pad(path)
            try:
                m = pad.m
                pad.act(205)
                for index in (1, 2, 0):
                    pad.act(1, "right")
                    pad.act(1)
                    self.assertEqual(m[0xC507], index)
                    self.assertIn(m[0xC517], range(144, 154))
                pad.act(1, "start")
                pad.act(1)
                self.assertEqual(m[0xFF4A], 128)
                self.assertEqual(m[0x9C00:0x9C03], [137, 145, 150])  # GOT
                self.assertEqual(m[0x9C00:0x9C14], m[0xC800:0xC814])
                pad.act(30, "left a")
                pad.tap("start")
                self.assertEqual(m[0xC500], 2)
                before = m[0xC501:0xC50A]
                image = pad.gb.screen.ndarray.tobytes()
                pad.act(48, "right a")
                self.assertEqual(before, m[0xC501:0xC50A])
                self.assertEqual(image, pad.gb.screen.ndarray.tobytes())
                pad.tap("start")
                self.assertEqual(m[0xC500], 1)
                self.assertNotEqual(before[2], m[0xC503])
                pad.tap("start")
                pad.tap("b")
                self.assertEqual(m[0xC500], 0)
            finally:
                pad.gb.stop(False)
