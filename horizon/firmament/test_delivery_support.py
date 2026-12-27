"""Delivery support reuses existing art without consuming effects or atlas cells."""
from hashlib import sha256
import unittest
import numpy as np
from firmament import objects
from firmament.rescue_art import equip

class DeliverySupport(unittest.TestCase):
    def test_success_art_survives(self):
        original=objects.art();rescue=objects.art();equip(rescue)
        for pose in (17,18,19):
            np.testing.assert_array_equal(original[pose][0],rescue[pose][0])
            self.assertEqual(original[pose][1],rescue[pose][1])

    def test_support_reuses_tower_cells(self):
        atlas,metas,_=objects.pack(rescue=True)
        self.assertEqual(len(atlas),116*32)
        def records(p):
            at=int.from_bytes(metas[2*p:2*p+2],'little')-0x6000
            return metas[at:at+3],np.frombuffer(metas[at+3:at+3+metas[at+2]],dtype='u1').reshape(-1,4)
        head,wide=records(48);singlehead,single=records(49)
        self.assertEqual(tuple(head),(2,8,8));self.assertEqual(tuple(singlehead),(1,8,4))
        _,tower=records(40)
        tiles={(int(c[2]),int(c[3])&8)for c in tower}
        for cell in list(wide)+list(single):
            self.assertIn((int(cell[2]),int(cell[3])&8),tiles)
            self.assertEqual(int(cell[3])&7,6)
        self.assertEqual(int(wide[0,2]),int(wide[1,2]))
        self.assertEqual(int(wide[0,3])^int(wide[1,3]),32)

    def test_ring_atlas_stays_unchanged(self):
        self.assertEqual([sha256(x).hexdigest() for x in objects.pack()], ['9c6a99831e21382dce89637478b892e3888d3f51afdfedfb379df4ba6c41b333', '0578cb14961917e53aa71395aea984fc4cd5c8bd19b5bcaad77bb4e749b2e915', 'b25b868ee15640766d64b43ce4e554cdf72a151e18ae6fb371a7062057ec4b49'])
