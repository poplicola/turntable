"""Check projected water against independently measured terrain outlines."""

import unittest

import numpy as np
from PIL import Image, ImageDraw

from firmament import land, world


class DryFloor(world.Terrain):
    """Leave water blank so only a missing face can expose the marker."""

    def sea(self, m, distance):
        m.fill(255)


class NearPlane(unittest.TestCase):
    def check_banks(self, image, edges, distance, spacing, *, floor=False):
        # Looking back along each visible water-plane ray gives a reference
        # depth independent of the triangle and edge clipping code.
        z = land.CAMERA * land.FOCAL / (np.arange(32, 80) + (0.5 if floor else 0))
        if floor:
            z = np.floor(z)
        position = (z + distance) / spacing
        index = position.astype(int)
        weight = (position - index)[:, None]
        x = edges[index % len(edges)] * (1 - weight) + edges[(index + 1) % len(edges)] * weight
        limits = 128 + x * (land.FOCAL / z)[:, None]
        # Allow two pixels for endpoint rounding and scanline fill rules.
        u = np.arange(land.WIDTH)
        outside = (u < limits[:, :1] - 2) | (u > limits[:, 1:] + 2)
        leaked = (image[32:] == 255) & outside
        self.assertFalse(leaked.any(), f"{leaked.sum()} exposed pixels at distance {distance}")

    def test_stock_banks(self):
        for slot, (frames, stride) in enumerate(land.WORLDS[:2]):
            edges = np.array([[land.edge(slot, z, side) for side in (-1, 1)]
                              for z in range(0, land.DISTANCE[slot], 32)])
            for distance in range(0, frames * stride, stride):
                image = Image.new("L", (land.WIDTH, land.HEIGHT), 255)
                land._banks(ImageDraw.Draw(image), distance, slot)
                self.check_banks(np.asarray(image), edges, distance, 32)

    def test_authored_banks(self):
        gorge = [21, 26, 6, -9, -24, -5, 9, 21, 10, -7, -17, -29, -26, -1, 16, 21]
        cases = [
            (4, 3112, "canyon", 42, gorge, 34),
            (3, 0, "hills", 24, [-32, 32] * 8, 48),
            (5, 65535, "canyon", 24, [32, -32] * 8, 48),
        ]
        for speed, seed, shape, width, path, relief in cases:
            with self.subTest(shape=shape, speed=speed):
                scene = DryFloor(speed, seed, shape, width, path, relief, 0)
                edges = np.array([[world.shore(seed, width, path, i, side) for side in (-1, 1)]
                                  for i in range(16)])
                for frame in range(160):
                    self.check_banks(scene.view(frame), edges, frame * speed, 10 * speed)

    def test_harbor_footings(self):
        path = [-16, 4, 18, 21, 21, -4, -16, -19, 0, 26, 25, 8, 0, -5, -22, -26]
        scene = DryFloor(5, 99, "harbor", 43, path, 44, 1)
        edges = np.array([[world.shore(99, 43, path, i, side) for side in (-1, 1)]
                          for i in range(16)])
        for frame in range(160):
            image = scene.view(frame)
            self.check_banks(image, edges, frame * 5, 50, floor=True)
            self.assertTrue((image[64:, 128] == 255).all())


if __name__ == "__main__":
    unittest.main()
