"""Photometry, texture filtering and camera checks on the vault renderer."""

import unittest

import numpy as np

from depths.layout import WALLS, generate, parse
from depths.lens import EYE, Lens, Lightmap, decode
from depths.pages import fingerprint
from depths.stone import distant_walls, materials


class LightTests(unittest.TestCase):
    def test_window_projection_and_colored_lamp_have_fixed_world_positions(self):
        # Both sources face north. Only the glass casts the narrow mullion.
        lit = Lightmap([(2, 2, 0, -1, "W"), (6, 2, 0, -1, "L")])
        x = np.array([1.92, 5.92, 4, 1.99])
        y = np.full(4, 1.9)
        strength, hue, sun = lit.sample(x, y)
        self.assertEqual(hue.tolist(), [1, 2, 0, 1])
        self.assertGreater(sun[0], 0.5)
        self.assertEqual(sun[1], 0)
        self.assertGreater(strength[0], strength[3])
        self.assertEqual(strength[2], 0)

    def test_sky_moves_only_through_glass(self):
        pane = np.full((96, 160), 13, np.uint8)
        pane[:, 75:80] = 0
        wall = np.full(160, WALLS.index("W"))
        wall[:40] = WALLS.index("L")
        height = np.broadcast_to(np.arange(96)[:, None], pane.shape)
        maze, nights = parse(generate())
        camera = Lens(maze, nights)

        def look(offset):
            shot = pane.copy()
            camera.windows(
                shot, height, wall, np.linspace(-1, 1, 160) + offset, -np.ones(160), EYE
            )
            return shot

        a, b = look(0), look(0.3)
        self.assertGreater(np.count_nonzero(a != b), 300)
        np.testing.assert_array_equal(a[:, :40], pane[:, :40])
        np.testing.assert_array_equal(a[:, 75:80], pane[:, 75:80])
        np.testing.assert_array_equal(a[76:], pane[76:])

    def test_far_wall_levels_remove_detail(self):
        last = 1
        for atlas in [materials()[0], *distant_walls()]:
            self.assertEqual(atlas.shape, (len(WALLS), 96, 144))
            self.assertLess(int(atlas.max()), 32)
            edges = np.mean(np.diff(atlas, axis=2) != 0)
            self.assertLess(edges, last)
            last = edges

    def test_floor_readable_on_all_three_nights(self):
        maze, nights = parse(generate())
        lens = Lens(maze, nights)
        key = fingerprint(lens)
        for night in nights:
            page = lens.still(night.start)
            self.assertEqual(len(page), 4096)
            self.assertLess(max(page[3840:4080]), 8)
            pixels = decode(page, night.spec["light"]) & 248
            floor = pixels[76:94, 24:120].mean(axis=2)
            self.assertGreater(floor.mean(), 45)
            self.assertGreater(floor.std(), 10)
            self.assertEqual(lens.still(night.start), page)
        self.assertEqual(key, fingerprint(lens))


class HaloTests(unittest.TestCase):
    def test_aura_uses_remaining_four_sprite_pairs(self):
        from depths.objects import sprites

        atlas, colors = sprites()
        self.assertEqual(len(atlas), 2048)
        self.assertEqual(len(colors), 64)
        for tile in range(120, 128, 2):
            self.assertTrue(any(atlas[16 * tile : 16 * (tile + 2)]))


if __name__ == "__main__":
    unittest.main()
