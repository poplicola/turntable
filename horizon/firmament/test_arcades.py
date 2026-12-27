"""Arch geometry keeps its opening and loops with the authored river."""
import unittest
import numpy as np
from firmament import world

class Arcades(unittest.TestCase):
    def test_explicit_zero_preserves_terrain(self):
        for shape in world.SHAPES:
            args = (4, 317, shape, 37, [0] * 16, 32, 2)
            a, b = world.Terrain(*args), world.Terrain(*args, 0)
            for n in (0, 1, 37, 159):
                np.testing.assert_array_equal(a.view(n), b.view(n))

    def test_corridor_remains_clear(self):
        for side_seed in (0, 4):
            scene = world.Terrain(4, side_seed, "hills", 42, [0] * 16, 22, 0, 1)
            m = np.full((80, 256), 255, np.uint8)
            scene.arcade(m, 0, 100)
            self.assertTrue((m != 255).any())
            self.assertTrue((m[:, 119:137] == 255).all())

    def test_near_clipping_keeps_last_visible_arch(self):
        scene = world.Terrain(4, 0, "hills", 24, [0] * 16, 22, 0, 1)
        for z in range(-40, 15):
            m = np.full((80, 256), 255, np.uint8)
            scene.arcade(m, 0, z)
            self.assertTrue(((m == 255) | (m < 12)).all())
            if z + scene.step <= 8:
                self.assertTrue((m == 255).all())

    def test_loop_and_bounds_at_all_densities(self):
        for value in (1, 2, 3):
            for shape in world.SHAPES:
                scene = world.Terrain(5, 65535, shape, 24, [-32, 32] * 8, 48, 3, value)
                for frame in (0, 7, 19, 83, 159):
                    a = scene.view(frame)
                    self.assertLessEqual(a.max(), 11)
                    np.testing.assert_array_equal(a, scene.view(frame + 160))

    def test_validation(self):
        for bad in (-1, 4, True, 1.5, "1"):
            with self.assertRaises(ValueError):
                world.check({"seed": 0, "arcades": bad}, "test")
        for value in (0, 1, 2, 3):
            world.check({"seed": 0, "arcades": value}, "test")
