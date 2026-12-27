"""Waterfall clipping, loop seams and optional-field compatibility."""
import unittest
import numpy as np
from firmament import world

class Falls(unittest.TestCase):
    def test_zero_preserves_every_stored_view(self):
        for shape in world.SHAPES:
            args=(4,317,shape,37,[0]*16,32,2)
            a,b=world.Terrain(*args),world.Terrain(*args,falls=0)
            for frame in range(160):
                np.testing.assert_array_equal(a.view(frame),b.view(frame))

    def test_curtain_is_off_the_center_flight_corridor(self):
        for seed in (0,4):
            scene=world.Terrain(4,seed,'canyon',48,[0]*16,32,0,falls=3)
            m=np.full((80,256),255,np.uint8)
            scene.waterfall(m,2,100)
            self.assertTrue((m!=255).any())
            self.assertTrue((m[:,119:137]==255).all())

    def test_loop_and_near_clipping(self):
        for falls in (1,2,3):
            for shape in world.SHAPES:
                scene=world.Terrain(5,65535,shape,24,[-32,32]*8,48,3,falls=falls)
                for frame in (0,1,7,19,83,159):
                    a=scene.view(frame)
                    self.assertLessEqual(a.max(),11)
                    np.testing.assert_array_equal(a,scene.view(frame+160))
                for z in range(-50,15):
                    m=np.full((80,256),255,np.uint8)
                    scene.waterfall(m,1,z)
                    self.assertTrue(((m==255)|(m<12)).all())
                    if z+scene.step*3//5<=world.NEAR:self.assertTrue((m==255).all())

    def test_validation(self):
        for bad in (-1,4,True,1.5,'1'):
            with self.assertRaises(ValueError):world.check({'seed':0,'falls':bad},'test')
        for value in range(4):world.check({'seed':0,'falls':value},'test')
