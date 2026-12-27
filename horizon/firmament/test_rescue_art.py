"""Rescue rooftop artwork fits the existing native marker allocation."""
import unittest
import numpy as np
from firmament import objects
from firmament.rescue_art import target

class RescueArt(unittest.TestCase):
    def test_target_bounds_and_pens(self):
        for side in (8,12,16,20,24,32):
            for hospital in (False,True):
                a=target(side,hospital)
                self.assertEqual(a.shape,((side+15)&~15,(side+7)&~7))
                self.assertTrue(set(np.unique(a)) <= {0,1,2,3})
                self.assertTrue(np.any(a==3))
                # The central H crossbar stays at the projected aim point.
                if hospital:
                    y,x=np.array(a.shape)//2
                    self.assertTrue(np.any(a[y-1:y+1,x-1:x+2]==3))
    def test_native_atlas_budget(self):
        sprites,metas,pens=objects.pack(rescue=True)
        self.assertLessEqual(len(sprites),3712)
        self.assertLessEqual(len(metas),1216)
        self.assertEqual(len(pens),64)

    def test_near_raft_leaves_room_for_live_passenger(self):
        # A moving character must not leave a second pilot painted in the boat.
        for side in (24,32):
            a=target(side,False);y,x=np.array(a.shape)//2
            self.assertFalse(np.any(a[:y-2,x-3:x+3]))
        from firmament.rescue_art import passenger
        a,b=passenger(0),passenger(1)
        self.assertEqual(a.shape,(16,8))
        self.assertEqual(b.shape,(16,8))
        self.assertFalse(np.array_equal(a,b))
        self.assertTrue(np.any(a==3) and np.any(b==3))
