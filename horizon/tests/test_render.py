"""Guard ground compression and weather against what the real ROM displays."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from bank import extra_tiles, tail_offset
from cadence import check_pixels
from inspector import extract
from islands import B, build, frame
from orbit128 import pack, render, weather, world
from orbit128.refit import basis, ground_points, tile_keys
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]


class IslandRendering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage = TemporaryDirectory()
        cls.addClassCleanup(cls.storage.cleanup)
        folder = Path(cls.storage.name)
        paths = sorted((ROOT / "islands").glob("*.json"))
        cls.worlds = [world.load(p) for p in paths]
        cls.rom = build(paths, ROOT / "island-runtime.json", folder / "cache")
        cls.maps = extract(cls.rom)["maps"]
        cls.path = folder / "sample.gbc"
        cls.path.write_bytes(cls.rom)

    def ground(self, island, angle):
        scene = self.worlds[island]
        start = self.maps[island]["base"]
        page = frame(self.rom[start : start + 47 * B], angle, scene)
        pos = 5632 + 2 * world.cells(scene).index("@")
        return np.asarray(pack.decode(page)), *page[pos : pos + 2]

    def test_stormwatch_ledge(self):
        # A moving grass highlight crosses a tile boundary just below the
        # starting point. At heading 14 the entire 8x3 strip flashed yellow.
        for angle in range(11, 18):
            image, x, y = self.ground(3, angle)
            strip = image[y + 21 : y + 24, x - 20 : x - 12]
            with self.subTest(angle=angle):
                self.assertTrue(np.all(strip[:, :, 1] > strip[:, :, 0]))

    def test_explicit_storm_inks(self):
        scene = {**self.worlds[3], "colors": {"grass": "#305090"}}
        custom = [[0, 6, 7, 8]] * 7
        table = render.palettes({**scene, "inkSets": custom})
        np.testing.assert_array_equal(table[0, 2], (48, 80, 144))
        np.testing.assert_array_equal(table[0, 3], (240, 216, 96))

    def test_pennant_over_the_horizon(self):
        # At heading 82 the flag straddles two different sky tiles.
        scene = self.worlds[0]
        red = (np.minimum(render._colors(scene)[render._ROOF], 248) + 4) & 248
        for angle in range(78, 87):
            flags = []
            inks, _ = render.indexed_render(scene, angle, flags=flags)
            ((x, y, span),) = flags
            area = np.s_[y : y + 2 * span // 3 + 1, x + 1 : x + span + 1]
            cloth = inks[area] == render._ROOF
            image, _, _ = self.ground(0, angle)
            kept = (image[area][cloth] == red).all(axis=1)
            self.assertGreater(kept.mean(), 0.5, angle)

    def test_ice_ledge_gap(self):
        # The two ice ledges share a tile, but dark water must still show
        # between their rims. An unbroken cyan bar joins them in motion.
        image, x, y = self.ground(2, 109)
        row = image[y + 29, x - 23 : x - 15]
        green = row[:, 1]
        self.assertLess(green[2:4].max(), 80)
        self.assertGreater(green[4:7].mean(), 100)

    def test_reachable_windows(self):
        """Every walkable center and duel site fits a 17-row ground DMA."""
        self.assertEqual(len(self.rom), 256 * B)
        counts = set()
        for scene, meta in zip(self.worlds, self.maps, strict=True):
            blob = self.rom[meta["base"] : meta["base"] + 47 * B]
            anchors = ground_points(scene)
            for angle in range(128):
                if not angle % 32:
                    continue
                start = angle // 4 * B + angle % 4 * 3584
                extra = blob[start + 3583]
                counts.add(extra)
                self.assertIn(extra, (0, 4, 8, 12, 16))
                rows = 28 - extra // 4
                decoded = frame(blob, angle, scene)
                xy = np.frombuffer(decoded[5632:6082], np.uint8).reshape(225, 2)
                ymax = int(xy[anchors, 1].max())
                scroll = min(96, max(32, ymax - 72))
                self.assertLessEqual(min(11, scroll // 8) + 17, rows)
                # The full-load path can leave the gap uninitialized.
                ids = np.frombuffer(decoded[3840 : 3840 + rows * 32], np.uint8) ^ 128
                self.assertFalse(np.any((ids >= 96 + extra) & (ids < 112)))
        self.assertIn(16, counts)

    def test_resident_tiles(self):
        # The very first step in either direction primes VRAM bank 1.
        # Check all 620 moving maps, including views reached in reverse.
        active = set()
        for scene, meta in zip(self.worlds, self.maps, strict=True):
            blob = self.rom[meta["base"] : meta["base"] + 47 * B]
            circle = any(
                shot["lens"] == 0 and "circle" in shot
                for shot in scene["cinema"]["shots"]
            )
            for angle in range(128):
                if not angle % 32:
                    continue
                pos = angle // 4 * B + angle % 4 * 3584
                extra = blob[pos + 3583]
                count = 896 - 8 * extra
                data = frame(blob, angle, scene)
                ids = np.frombuffer(data, np.uint8, count, 3840) ^ 128
                attrs = np.frombuffer(data, np.uint8, count, 4736)
                shared = not circle and not angle % 2
                self.assertEqual(bool(attrs[1] & 16), shared)
                banks = (attrs >> 3) & 1
                expected = np.where(ids >= 96 + extra, int(shared), 0)
                np.testing.assert_array_equal(banks, expected | (angle & 1))
                if shared and banks.any():
                    active.add(scene["title"])
        self.assertTrue(active)

    def test_parallax_wrap(self):
        from orbit128.aerie import panorama

        for lift in (0, 4, 8):
            north = panorama(0, lift)
            np.testing.assert_array_equal(north, panorama(512, lift))
            for shift in (4, 8, 12, 16):
                # The closest wave strip moves a whole tile on every
                # heading. No alternating hold/jump or seam at north.
                wave = panorama(shift, lift)[112:]
                np.testing.assert_array_equal(
                    wave, np.roll(north[112:], 2 * shift, axis=1)
                )

    def test_protected_trail(self):
        # East of a tower, the cast shadow otherwise covers the first
        # four pixels of the trail. Its color must reach the corner.
        grid = ["~" * 15] * 15
        grid[7] = "~~~~~~~T==~~~~~"
        heights = ("0" * 15,) * 15
        surface = render._texture(tuple(grid), heights, "meadow")[0][0]
        x = 8 * 24
        z = 7 * 24 + 13
        np.testing.assert_array_equal(surface[z, x : x + 8], render._PATH)

    def test_large_map_falls_back(self):
        scene = self.worlds[0]
        xy = np.zeros((225, 2), np.uint8)
        xy[112, 1] = 201
        self.assertEqual(extra_tiles(scene, [(None, xy)] * 128), [0] * 128)
        grid = tuple("~" + "." * 13 + "~" for _ in range(13))
        view = render._coastal(("~" * 15, *grid, "~" * 15))
        self.assertLess(view[0].width, 14)

    def test_tile_keys(self):
        # All 256 quartets, including a non-contiguous horizontal flip.
        values = np.arange(256)
        pixels = (values[:, None] >> [6, 4, 2, 0]) & 3
        cells = np.tile(pixels, (1, 16)).astype(np.uint8)
        keys = np.repeat(values[:, None], 16, axis=1)
        np.testing.assert_array_equal(tile_keys(cells), keys)
        flipped = cells[:, ::-1]
        expected = np.eye(4, dtype=np.float32)[flipped].reshape(256, 256)
        np.testing.assert_array_equal(basis(flipped), expected)

    def test_custom_inks_keep_their_palette(self):
        scene = dict(self.worlds[0], inkSets=[list(range(4)) for _ in range(7)])
        self.assertFalse(render.coastal_palette(scene))
        self.assertEqual(render._colors(scene).shape, (13, 3))
        np.testing.assert_array_equal(
            render.palettes(scene)[0], render._colors(scene)[:4]
        )

    def test_weather_windows(self):
        for phase in range(8):
            start = 43 * B + phase * 8192 + weather.OFFSET
            self.assertGreaterEqual(start, tail_offset(17 + 2 * phase) + 688)
            self.assertEqual(start + 128 + 4 * 64, 43 * B + (phase + 1) * 8192)

    def test_weather_in_play(self):
        """Check VRAM and the visible sea against all eight cartridge phases."""
        for i, meta in enumerate(self.maps):
            pad = Pad(self.path)
            try:
                pad.act(205)
                for _ in range(i):
                    pad.tap("right", 92)
                pad.tap("start", 32)
                if pad.m[0xC500] == 4:
                    pad.tap("start", 30)
                blob = self.rom[meta["base"] : meta["base"] + 47 * B]
                for q in range(4):
                    pad.face(q)
                    self.assertEqual(pad.m[0xC500], 1)
                    self.assertEqual(pad.m[0x4DFF], weather.MARKER)
                    data = bytearray(frame(blob, 32 * q, self.worlds[i]))
                    atlas = {}
                    for phase in range(8):
                        src = 43 * B + phase * 8192 + weather.OFFSET
                        flag = src + 128 + q * 64
                        tiles = blob[flag : flag + 64] + blob[src : src + 128]
                        if not phase:
                            self.assertEqual(data[1344:1536], tiles)
                        data[1344:1536] = tiles
                        atlas[bytes(tiles)] = (
                            phase,
                            np.asarray(pack.decode(bytes(data))),
                        )
                    self.assertEqual(len(atlas), 8)
                    changes = []
                    for step in range(72):
                        phase, pic = atlas[bytes(pad.m[0x8D40:0x8E00])]
                        if not changes or phase != changes[-1][1]:
                            changes.append((step, phase))
                        sx, sy = pad.m[0xC506:0xC508]
                        sprites = pad.m[0xFE00:0xFE30]
                        pad.act(1)
                        check_pixels(
                            pad,
                            pic[sy : sy + 128, sx : sx + 160],
                            sprites,
                            f"map {i + 1}, stop {q}, phase {phase}",
                        )
                    self.assertEqual(len(set(p for _, p in changes)), 8)
                    for (a, p), (b, n) in zip(changes[1:], changes[2:]):
                        self.assertEqual((b - a, n), (8, (p + 1) % 8))
            finally:
                pad.gb.stop(False)
