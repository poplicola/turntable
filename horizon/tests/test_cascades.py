"""Waterfalls retain world anchors and obey terrain depth at every bearing."""
import json
from pathlib import Path
from unittest import TestCase
import numpy as np
from orbit128 import cascades, render, world
from bank import key
from islands import check_pair

ROOT = Path(__file__).resolve().parents[1]

class Cascades(TestCase):
    def setUp(self):
        self.original = json.loads((ROOT / 'examples/far-vale.json').read_text())
        self.falls = [{'x': 6, 'z': 4, 'edge': 'east'}, {'x': 10, 'z': 8, 'edge': 'west'}]
        self.scene = world.validate(dict(self.original, waterfalls=self.falls))

    def test_schema_rejects_bad_sources_before_rendering(self):
        for falls in [None, {}, [1], [{'x': True, 'z': 4, 'edge': 'east'}],
                      [{'x': 6, 'z': 4, 'edge': 'down'}], [{'x': 0, 'z': 4, 'edge': 'east'}],
                      [{'x': 5, 'z': 8, 'edge': 'east'}], [{'x': 10, 'z': 9, 'edge': 'west'}],
                      self.falls * 2, self.falls * 3]:
            with self.subTest(falls=falls), self.assertRaises(world.WorldError):
                world.validate(dict(self.original, waterfalls=falls))
        with self.assertRaisesRegex(world.WorldError, 'waterfalls'):
            w=dict(self.original, terrain='rolling', waterfalls=self.falls)
            w.pop('shading')
            world.validate(w)

    def test_opt_in_preserves_default_and_world_projection(self):
        plain = world.validate(self.original)
        empty = world.validate(dict(self.original, waterfalls=[]))
        changed = 0
        for lens in (0, 1, 2):
            for bearing in range(0, 128, 8):
                a, xy = render.indexed_render(plain, bearing, lens=lens)
                b, other = render.indexed_render(self.scene, bearing, lens=lens)
                untouched, _ = render.indexed_render(empty, bearing, lens=lens)
                np.testing.assert_array_equal(a, untouched)
                np.testing.assert_array_equal(xy, other)
                changed += np.count_nonzero(a != b)
        self.assertGreater(changed, 100)
        for lens in range(3):
            a, _ = render.indexed_render(self.scene, 0, lens=lens)
            b, _ = render.indexed_render(self.scene, 128, lens=lens)
            np.testing.assert_array_equal(a, b)
        self.assertNotEqual(key(plain, True), key(self.scene, True))
        with self.assertRaisesRegex(ValueError, 'waterfalls'):
            check_pair(plain, self.scene)

    def test_foreground_masks_the_whole_spillway(self):
        view = render._lens(0, True)
        for angle in (0, .6, 1.3, 2.4, 4.7):
            pixels = np.full((224, 256), render._GRASS, np.uint8)
            depth = np.full((224, 256), 100., float)
            before = pixels.copy()
            cascades.draw(pixels, depth, self.scene, np.cos(angle), np.sin(angle), view)
            np.testing.assert_array_equal(pixels, before)
            np.testing.assert_array_equal(depth, 100.)

    def test_hero_and_goal_remain_visible(self):
        start = world.cells(self.scene).index('@')
        for bearing in range(128):
            actors = bytearray(225)
            render.indexed_render(self.scene, bearing, actors)
            self.assertLess(actors[start], 42, bearing)
