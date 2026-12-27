"""Opt-in exposed cliffs preserve navigation and keep world-space occlusion."""
import json
from pathlib import Path
from unittest import TestCase
import numpy as np
from orbit128 import highlands, render, world
from bank import key
from islands import check_pair
import sculpt

ROOT = Path(__file__).resolve().parents[1]

class Strata(TestCase):
    def setUp(self):
        self.original = json.loads((ROOT / 'examples/far-vale.json').read_text())
        self.scene = world.validate(dict(self.original, shading='strata'))

    def test_highlands_only_and_editor_acceptance(self):
        self.assertEqual(sculpt.check(dict(self.original, shading='strata'))['shading'], 'strata')
        for terrain in ('rolling', 'terraced', None):
            with self.subTest(terrain=terrain), self.assertRaises(world.WorldError):
                world.validate(dict(self.original, terrain=terrain, shading='strata'))
        self.assertNotEqual(key(world.validate(self.original), True), key(self.scene, True))
        with self.assertRaisesRegex(ValueError, 'shading'):
            check_pair(world.validate(self.original), self.scene)

    def test_steeper_coast_preserves_routes_for_every_theme(self):
        for theme in ('meadow', 'ember', 'frost'):
            scene = dict(self.scene, theme=theme)
            fields = [highlands.surface(tuple(scene['map']), tuple(scene['heights']), theme, mode)
                      for mode in ('vista','strata')]
            self.assertGreater(np.count_nonzero(fields[0][0] != fields[1][0]), 1000)
            self.assertTrue(np.isfinite(fields[1][0]).all())
            self.assertGreater(np.count_nonzero(fields[0][1] != fields[1][1]), 1000)
            self.assertEqual(world.route(scene), world.route(dict(scene, shading='vista')))

    def test_all_bearings_clear_actor_and_wrap(self):
        plain=world.validate(self.original)
        start=world.cells(self.scene).index('@')
        changed=0
        for lens in range(3):
            for bearing in range(128):
                actors=bytearray(225)
                frame, points=render.indexed_render(self.scene,bearing,actors,lens=lens)
                previous, markers=render.indexed_render(plain,bearing,lens=lens)
                self.assertEqual(points.shape,markers.shape)
                self.assertTrue(np.isfinite(points).all())
                self.assertLess(actors[start],42,(lens,bearing))
                changed += np.count_nonzero(frame != previous)
            a,_=render.indexed_render(self.scene,0,lens=lens)
            b,_=render.indexed_render(self.scene,128,lens=lens)
            np.testing.assert_array_equal(a,b)
        self.assertGreater(changed,1000)

    def test_standard_bridge_poses_retain_their_palette(self):
        # Golden raster of the shipped bridge at eight bearings and four
        # opening positions catches accidental outline/width changes.
        import hashlib
        from math import cos, sin, pi
        from PIL import Image, ImageDraw
        digest = hashlib.sha256()
        for angle in range(8):
            for turn in (0, .125, .25, .5):
                image = Image.new('L', (96, 96), 255)
                scene = render._Scene(ImageDraw.Draw(image), 48, 60,
                                      cos(angle*pi/4), sin(angle*pi/4), 1)
                highlands.bridge(scene, (True, True, False, True),
                                 render._lens(0, True), .5, -.8, turn)
                digest.update(image.tobytes())
        self.assertEqual(digest.hexdigest(),
                         'da99cd87bd69bd08e24b9b70f36f26367f0576d850472f3e2e935025ac586733')


    def test_tidal_crown_critical_cells_remain_visible(self):
        scene = world.load(ROOT / 'examples/tidal-crown.json')
        critical = [i for i, tile in enumerate(world.cells(scene)) if tile in '@*>']
        self.assertEqual(len(critical), 5)
        for lens in range(3):
            for bearing in range(128):
                actors = bytearray(225)
                render.indexed_render(scene, bearing, actors, lens=lens)
                self.assertTrue(all(actors[i] < 42 for i in critical), (lens, bearing))
