"""Release checks for the shipped runtime, cartridge viewer and track editor."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from channel.build import cartridge, drive
from channel.course import defaults, encode
from channel.editor import write as editor
from channel.link import validate
from inspector import extract
from islands import build, verify_header, B, frame
from maker import make
from orbit128 import kernel, world, pack
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]


class Racing(unittest.TestCase):
    def test_reproducible(self):
        a = defaults(45)
        b = defaults(45)
        self.assertEqual(a, b)
        self.assertNotEqual(a, defaults(46))
        game = cartridge(a)
        self.assertEqual(len(game), 32768)
        self.assertEqual(game, cartridge(b))
        validate(game)
        bad = bytearray(game)
        bad[-1] ^= 1
        with self.assertRaises(ValueError):
            validate(bad)

    def test_invalid_course(self):
        for key, val in [
            ("light", "night"),
            ("gates", [0, 1, 2, 5]),
            ("speed", True),
            ("speed", 29),
            ("need", 0),
            ("need", 9),
            ("name", ""),
            ("name", "X" * 16),
            ("bends", [0, 47]),
        ]:
            with self.subTest(key=key):
                data = defaults()
                data[0][key] = val
                with self.assertRaises(ValueError):
                    encode(data)
        with self.assertRaises(ValueError):
            encode(defaults()[:2])

    def test_open_editor(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "courses.html"
            editor(p)
            self.assertEqual(p.read_bytes(), (ROOT / "Water Race.html").read_bytes())
            with self.assertRaises(FileExistsError):
                editor(p)

    def test_real_race(self):
        c = defaults()
        c[2].update(gates=[0, 4, 0, 4], need=4, bends=[46, -46, 46, -46, 46], speed=28)
        results = drive(cartridge(c), c)
        self.assertEqual([r["score"] for r in results], [8, 10, 4])


class Compact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = TemporaryDirectory()
        cls.addClassCleanup(cls.storage.cleanup)
        cls.folder = Path(cls.storage.name)
        maps = cls.folder / "maps"
        make(maps, 855, "BLUE BAY", 2)
        cls.files = sorted(maps.glob("*.json"))
        cls.image = build(cls.files, ROOT / "island-runtime.json", cls.folder / "cache")
        cls.path = cls.folder / "test.gbc"
        cls.path.write_bytes(cls.image)

    def test_compact_runtime(self):
        self.assertEqual(len(self.image), 2 * 1024 * 1024)
        verify_header(self.image)
        linked = json.loads((ROOT / "island-runtime.json").read_text())
        self.assertEqual(linked["compact"]["runtime"], kernel.runtime_sha())
        maps = extract(self.image)["maps"]
        self.assertEqual(len(maps), 2)
        for i, m in enumerate(maps):
            self.assertEqual(m["base"], (1 + i * 47) * B)
            self.assertEqual(len(m["journeys"]), 3)
            self.assertEqual(m["journeys"][0]["cells"][0], m["anchor"])
            self.assertEqual(m["lookup"][m["anchor"]], m["compact"])

    def test_cache_recovery(self):
        cache = self.folder / "cache"
        page = next(cache.glob("*.bin"))
        page.write_bytes(b"incomplete")
        self.assertEqual(
            self.image, build(self.files, ROOT / "island-runtime.json", cache)
        )

    def test_lookout(self):
        pad = Pad(self.path)
        try:
            pad.act(205)
            pad.tap("start", 32)
            if pad.m[0xC500] == 4:
                pad.tap("start", 30)
            before = list(pad.m[0xC500:0xC504])
            self.assertEqual(before[0], 1)
            pad.tap("start", 22)
            pad.tap("up", 18)
            blob = self.image[B : B * 48]
            w = world.load(self.files[0])
            mapping = extract(self.image)["maps"][0]
            for light in range(3):
                if light:
                    pad.tap("select", 12)
                self.assertEqual(pad.m[0xC541], light)
                slot = 128 + (pad.m[0xC53E] - 1) // 4
                self.assertIn(slot, range(128, 160))
                data = bytearray(frame(blob, slot, w))
                data[6082:6146] = bytes(mapping["inks"][light])
                x, y = pad.m[0xFF43], pad.m[0xFF42] - 32
                expected = np.asarray(pack.decode(bytes(data)))[
                    y : y + 144, x : x + 160
                ]
                self.assertTrue(
                    np.array_equal(expected, pad.gb.screen.ndarray[:, :, :3])
                )
                pad.act(14, "right")
                pad.act(8)
            pad.act(105, "select right down")
            self.assertEqual(list(pad.m[0xC53F:0xC541]), [96, 80])
            pad.tap("start", 20)
            self.assertEqual(list(pad.m[0xC500:0xC504]), before)
            self.assertFalse(pad.m[0xC53E])
            self.assertFalse(pad.m[0xC53D])
        finally:
            pad.gb.stop(False)


if __name__ == "__main__":
    unittest.main()
