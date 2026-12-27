"""Vista lighting must preserve controls, markers and campaign completion."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import sculpt
from islands import build
from orbit128 import render, world
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]


class Vista(TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "examples/far-vale.json").read_bytes())
        self.data["shading"] = "vista"

    def test_projection_and_wrap(self):
        island = sculpt.check(self.data)
        fields = sculpt.check(dict(self.data, shading="fields"))
        for lens in range(3):
            with self.subTest(lens=lens):
                frame, points = render.render(island, 0, lens=lens)
                previous, markers = render.render(fields, 0, lens=lens)
                wrapped, _ = render.render(island, 128, lens=lens)
                self.assertEqual(frame.tobytes(), wrapped.tobytes())
                self.assertNotEqual(frame.tobytes(), previous.tobytes())
                self.assertEqual(points.tobytes(), markers.tobytes())

    def test_highlands_only(self):
        with self.assertRaisesRegex(world.WorldError, "[Ss]hading"):
            sculpt.check(dict(self.data, terrain="rolling"))

    def test_clear_start_during_turn(self):
        island = sculpt.check(self.data)
        hero = world.cells(island).index("@")
        for bearing in range(128):
            actors = bytearray(225)
            render.indexed_render(island, bearing, actors)
            # The first three poses (14 tiles apart) show both boots.
            self.assertLess(actors[hero], 42, bearing)

    def test_campaign(self):
        with TemporaryDirectory() as name:
            folder = Path(name)
            src = folder / "1.json"
            src.write_text(json.dumps(self.data))
            rom = build([src], ROOT / "island-runtime.json", folder / "cache")
            pad = Pad(rom)
            try:
                pad.campaign([src], [], [])
                self.assertEqual(pad.m[0xC521] & 1, 1)
            finally:
                pad.gb.stop(save=False)
