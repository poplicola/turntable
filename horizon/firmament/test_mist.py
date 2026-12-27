"""Distance haze uses world depth while keeping the near valley saturated."""
import unittest
import numpy as np
from firmament import world

class Mist(unittest.TestCase):
    def test_off_preserves_the_original_art(self):
        args=(4,317,"hills",37,[0]*16,22,2,2)
        plain, off=world.Terrain(*args),world.Terrain(*args,0)
        for frame in (0,31,79,159):
            np.testing.assert_array_equal(plain.view(frame),off.view(frame))

    def test_foreground_cuts_into_haze_in_world_space(self):
        scene=world.Terrain(4,317,"hills",37,[0]*16,22,2,2,2)
        art=scene.view(53)
        self.assertTrue((art[:8]>=12).any())
        self.assertTrue((art[8:20]<12).any())
        self.assertTrue((art[30:]<12).all())
        patterns,attrs=world.cells(art,2)
        self.assertEqual(patterns.shape,(320,8,8))
        self.assertTrue((patterns<=3).all())
        self.assertTrue(set(attrs)<=set(range(2,7)))

    def test_all_shapes_wrap_and_use_bounded_palettes(self):
        for mist in (1,2,3):
            for shape in world.SHAPES:
                scene=world.Terrain(5,65535,shape,24,[-32,32]*8,48,3,3,mist)
                for frame in (0,9,17,159):
                    art=scene.view(frame)
                    self.assertLessEqual(art.max(),15)
                    np.testing.assert_array_equal(art,scene.view(frame+160))
                    p,a=world.cells(art,mist)
                    self.assertLessEqual(p.max(),3)
                    self.assertTrue(set(a)<=set(range(2,7)))

    def test_validation(self):
        for v in (-1,4,True,"2",1.2):
            with self.assertRaises(ValueError):world.check({"seed":0,"mist":v},"test")
        for v in range(4):world.check({"seed":0,"mist":v},"test")
