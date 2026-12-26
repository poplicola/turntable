"""Guard star and planet parallax through one complete orbit."""

from hashlib import sha256
from unittest import TestCase

import numpy as np

from orbit128 import render


class OrbitPanorama(TestCase):
    def test_full_rotation(self):
        # These are indexed bytes from the original per-bearing painter.
        # A varied backdrop catches changes to transparent regions.
        y, x = np.ogrid[:224, :256]
        backdrop = ((x + 7 * y) % 13).astype(np.uint8)
        stars = sha256()
        for shift in range(0, 512, 4):
            scene = backdrop.copy()
            render._starfield(scene, shift)
            stars.update(scene.tobytes())
        self.assertEqual(
            stars.hexdigest(),
            "cd84bbf15b7ab4eddd13963972ec82d1d8f61c4539a76c53f0c4fd723d80852f",
        )

    def test_layered_keel_facets(self):
        y, x = np.ogrid[:224, :256]
        land = (x // 17 + y // 13) % 3 != 0
        scene = np.full(land.shape, 255, np.uint8)
        render._keels(scene, land)
        self.assertEqual(
            sha256(scene.tobytes()).hexdigest(),
            "f561df613ed8e4d76f6fdbdb2ea0e6609f09fdced2b09a3a06605580cd0f593d",
        )
