"""Check the compiler's fast paths against independent, expanded inputs."""

from copy import deepcopy
from pathlib import Path
from unittest import TestCase

import numpy as np

import bank
import chart
from islands import fine_key, verify_header
from orbit128 import pack, refit, render, world
from orbit128.cartridge import DATA_SIZE

ROOT = Path(__file__).resolve().parents[1]


class ExactRendering(TestCase):
    def test_turn_cost_is_exact_even_at_maximum_contrast(self):
        # Force opposite RGB555 endpoints, including the weighted roof
        # being mistaken for the path, with agreement in both spaces.
        colors = np.zeros((256, 3), np.uint8)
        colors[render._PATH] = 248
        pal = np.full((7, 4, 3), 248, np.uint8)
        _, _, prices = refit.moving_colors(colors.tobytes(), pal.tobytes())
        ink = np.zeros((224, 256), np.uint8)
        scroll = np.zeros((3, 2), np.int32)
        support = refit._support([ink] * 3, scroll)
        bound = int(prices.max()) * int(support.max()) * 64
        self.assertLess(bound, 2**24)
        self.assertGreater(support.min(), refit._support([ink + 1, ink, ink + 1], scroll).max())

    def test_all_cgb_scanlines(self):
        # Exercise every pair of low/high bytes in explicit cartridge order.
        words = np.arange(65536, dtype="<u2").tobytes()
        rows = np.frombuffer(words, np.uint8).reshape(-1, 2, 1)
        bits = np.unpackbits(rows, axis=2)
        expected = bits[:, 0] + 2 * bits[:, 1]
        actual = pack._decode_patterns(words).reshape(-1, 8)
        np.testing.assert_array_equal(actual, expected)

    def test_full_checksum_includes_the_last_byte(self):
        for size, code in ((2, 6), (4, 7)):
            data = bytearray([255]) * (size * 1024 * 1024)
            data[323] = 192
            data[327:330] = bytes([27, code, 2])
            data[333] = (-sum(data[308:333]) - 25) & 255
            checksum = sum(data[:334]) + sum(data[336:])
            data[334:336] = (checksum & 65535).to_bytes(2, "big")
            verify_header(data)
            data[-1] ^= 1
            with self.assertRaisesRegex(ValueError, "Cartridge checksum"):
                verify_header(data)

    def test_bad_tile_cannot_select_a_different_flip(self):
        data = bytearray(DATA_SIZE)
        data[3840] = 128 ^ 240
        for mode in range(4):
            data[4736] = mode << 5
            with self.assertRaises(IndexError):
                pack.decode(data)

    def test_chart_matches_individual_patterns(self):
        image, _ = chart.chart()
        tiles, ids = chart.compress(image)
        for cell, index in enumerate(ids):
            y, x = divmod(cell, 20)
            patch = image.crop((8 * x, 8 * y, 8 * x + 8, 8 * y + 8))
            offset = (index ^ 128) * 16
            self.assertEqual(tiles[offset : offset + 16], chart.pattern(patch))

    def test_repeated_inks_preserve_each_slot_and_flip(self):
        for path in ("mosswater/1.json", "islands/3.json"):
            scene = world.load(ROOT / path)
            for angle, lens in ((17, 0), (32, 1), (111, 2)):
                moving = lens == 0
                source, _ = render.indexed_render(scene, angle, lens=lens)
                _, _, pal, patterns, ids, modes, counts, choices = pack.project(
                    scene, angle, lens=lens, moving=moving
                )
                tiles, selections = pack._fit(
                    source, render._colors(scene), pal, moving
                )
                expanded = pack._reuse(tiles)
                for expected, actual in zip(expanded, (patterns, ids, modes, counts)):
                    np.testing.assert_array_equal(actual, expected)
                np.testing.assert_array_equal(choices, selections)
                self.assertEqual(int(counts.sum()), 896)

    def test_tied_slot_costs_match_full_stable_sort(self):
        rng = np.random.default_rng(1837)
        for maximum in (1, 3, 10000):
            distance = rng.integers(maximum, size=(180, 128)).astype(np.float32)
            counts = rng.integers(1, 8, len(distance))
            free, prefix, batch = 105, 51, 8
            actual = refit.select(distance.copy(), free, prefix, counts, batch)
            keep = np.ones(distance.shape[1], bool)
            while keep[:free].sum() > prefix:
                best = distance.argmin(axis=1)
                first, second = np.sort(distance, axis=1)[:, :2].T
                impact = np.bincount(
                    best, weights=counts * (second - first), minlength=len(keep)
                )
                impact[~keep] = np.inf
                count = min(batch, keep[:free].sum() - prefix)
                drop = np.argsort(impact[:free], kind="stable")[:count]
                keep[drop] = False
                distance[:, drop] = np.inf
            np.testing.assert_array_equal(actual[0], keep)
            np.testing.assert_array_equal(actual[1], distance.argmin(axis=1))

    def test_retiming_reuses_views_but_moving_a_shot_does_not(self):
        original = world.load(ROOT / "islands/1.json")
        edit = deepcopy(original)
        shot = edit["cinema"]["shots"][-1]
        shot["frames"] += 24
        self.assertEqual(bank.key(original, True), bank.key(edit, True))
        shot["x"] -= 1
        self.assertNotEqual(bank.key(original, True), bank.key(edit, True))

    def test_camera_cut_only_reuses_unchanged_tiles(self):
        original = world.load(ROOT / "islands/1.json")
        edit = deepcopy(original)
        first, second, _ = edit["cinema"]["shots"]
        first["circle"] = "swing-right"
        for axis in ("x", "z"):
            first[axis], second[axis] = second[axis], first[axis]
        del second["circle"]
        second["lens"] = 1
        self.assertEqual(bank.key(original, True), bank.key(edit, True))
        self.assertEqual(fine_key(original), fine_key(edit))
        # Removing the last Ground circle changes how the ROM shares tiles.
        del first["circle"]
        self.assertNotEqual(bank.key(original, True), bank.key(edit, True))
        self.assertEqual(fine_key(original), fine_key(edit))

    def test_repeated_centers_and_descent_affect_ground_only(self):
        original = world.load(ROOT / "islands/1.json")
        for change in ("duplicate", "move", "dive"):
            with self.subTest(change=change):
                edit = deepcopy(original)
                shots = edit["cinema"]["shots"]
                if change == "duplicate":
                    shots.insert(1, deepcopy(shots[1]))
                elif change == "move":
                    shots[-1]["x"] -= 1
                else:
                    edit["cinema"]["dive"] = False
                self.assertNotEqual(bank.key(original, True), bank.key(edit, True))
                self.assertEqual(fine_key(original), fine_key(edit))

    def test_all_lenses_follow_scene_lighting(self):
        original = world.load(ROOT / "islands/1.json")
        edit = deepcopy(original)
        edit["cinema"]["light"] = "mist"
        self.assertNotEqual(bank.key(original, True), bank.key(edit, True))
        self.assertNotEqual(fine_key(original), fine_key(edit))
