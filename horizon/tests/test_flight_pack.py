"""Shared-tile classification can deduplicate cells without changing ROM pages."""
import unittest
from pathlib import Path
import numpy as np
from firmament import land, world

class Classification(unittest.TestCase):
    def check_pages(self,patterns,attrs):
        data=Path(land.__file__).with_name('terrain.2bpp').read_bytes()
        planes=np.unpackbits(np.frombuffer(data,np.uint8)).reshape(-1,8,2,8)
        book=planes[:,:,0]+2*planes[:,:,1]
        old=land._classify(patterns.reshape(-1,64).astype(np.float32),book.astype(np.float32))
        expected=land.compress(patterns,attrs,book,old%240,old//240)
        actual=land.pack_strips(data,patterns,attrs)
        self.assertEqual(actual,expected)
        self.assertTrue(all(len(page)==896 for page in actual))
    def test_repeated_reflected_and_tied_cells(self):
        rng=np.random.default_rng(719)
        cells=rng.integers(0,4,(16,8,8),dtype=np.uint8)
        cells[:4]=np.arange(4,dtype=np.uint8)[:,None,None]
        patterns=np.concatenate((cells,cells[:,:,::-1],cells[:,::-1],cells[:,::-1,::-1]))
        patterns=np.tile(patterns,(10,1,1))
        attrs=np.tile(np.arange(2,7,dtype=np.uint8),128)
        self.check_pages(patterns,attrs)
    def test_authored_terrain_pages(self):
        for shape in world.SHAPES:
            with self.subTest(shape=shape):
                style=world.profile(dict(seed=6026,shape=shape,mist=2,falls=3,arcades=2),'moon')
                terrain=world.Terrain(4,style['seed'],shape,style['width'],tuple(style['path']),style['relief'],style['glints'],2,2,3)
                patterns,attrs=map(np.concatenate,zip(*(world.cells(terrain.view(i),2)for i in range(0,160,16))))
                self.check_pages(patterns,attrs)

if __name__=='__main__':unittest.main()
