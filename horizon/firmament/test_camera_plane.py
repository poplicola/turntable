"""Camera-plane roof caps retain nearby legacy views and a closed loop."""
import hashlib,unittest
import numpy as np
from firmament import world

class HarborNearCap(unittest.TestCase):
 def test_crossing_zero_keeps_previously_valid_views(self):
  scene=world.Terrain(5,65535,'harbor',24,[-32,32]*8,48,3,3,3,3)
  unchanged={48:'75107af3af3ab4d63793c1a29cac0ff5e4f2ddc1c0bded0f748e29a2d0ee1dc4',49:'f39e7f836b830a28e0a46250148783e56278dd0fed4683b68deb66e26b0e0b9c',51:'4bff3aed7699dde025cbe78ad4829b6787aed78c085700dcc42723ff9eb78fbc'}
  for frame,digest in unchanged.items():self.assertEqual(hashlib.sha256(scene.view(frame).tobytes()).hexdigest(),digest)
  repaired=scene.view(50)
  self.assertEqual(repaired.shape,(80,256));self.assertGreaterEqual(int(repaired.min()),0);self.assertLess(int(repaired.max()),16)
  np.testing.assert_array_equal(repaired,scene.view(210))

if __name__ == "__main__": unittest.main()
