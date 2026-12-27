"""Opt-in architecture keeps routes and exposes real holes in its meshes."""
import json
from pathlib import Path
from unittest import TestCase
import numpy as np
from orbit128 import geometry, landmarks, render, world
from bank import key
from islands import check_pair

ROOT=Path(__file__).resolve().parents[1]
class Landmarks(TestCase):
    def setUp(self):
        self.original=json.loads((ROOT/'examples/far-vale.json').read_text())
        row=self.original['map'][5]
        self.original['map'][5]=row[:12]+'T'+row[13:]
        self.scene=world.validate(dict(self.original,landmarks='ruins'))

    def test_schema_and_night_match(self):
        for setting in (None,True,1,'houses',{},[]):
            with self.subTest(setting=setting),self.assertRaises(world.WorldError):
                world.validate(dict(self.original,landmarks=setting))
        data=dict(self.original,terrain='rolling',landmarks='ruins');data.pop('shading')
        with self.assertRaisesRegex(world.WorldError,'landmarks'):
            world.validate(data)
        plain=world.validate(self.original)
        self.assertNotEqual(key(plain,True),key(self.scene,True))
        with self.assertRaisesRegex(ValueError,'landmarks'):
            check_pair(plain,self.scene)

    def test_projection_wrap_and_spawn_clearance(self):
        plain=world.validate(self.original);hero=world.cells(plain).index('@')
        for lens in range(3):
            for angle in range(128):
                actor=bytearray(225)
                _,before=render.indexed_render(plain,angle,lens=lens)
                _,after=render.indexed_render(self.scene,angle,actor,lens)
                np.testing.assert_array_equal(before,after)
                self.assertLess(actor[hero],42,(lens,angle))
            a,_=render.indexed_render(self.scene,0,lens=lens)
            b,_=render.indexed_render(self.scene,128,lens=lens)
            np.testing.assert_array_equal(a,b)

    def test_gate_has_a_visible_hole(self):
        pixels=np.full((224,256),render._WATER,np.uint8)
        depth=np.full((224,256),-100.,float)
        view=render._lens(0,True)
        landmarks.draw(pixels,depth,1,0,view,7,7,0,'H')
        # Looking straight through its center must reveal the background.
        center=geometry.Raster(pixels,depth,1,0,view).project((0,0,.5))
        x,y=np.rint(center[:2]).astype(int)
        self.assertEqual(pixels[y,x],render._WATER)
        self.assertGreater(np.count_nonzero(pixels!=render._WATER),40)

    def test_mesh_depth_is_order_independent(self):
        view=render._lens(0,True)
        def draw(reverse):
            pixels=np.zeros((224,256),np.uint8);depth=np.full((224,256),-100.,float)
            mesh=geometry.Raster(pixels,depth,1,0,view)
            faces=[([(-1,-.5,0),(1,-.5,0),(1,-.5,2),(-1,-.5,2)],3),
                   ([(-1,.5,0),(1,.5,0),(1,.5,2),(-1,.5,2)],7)]
            for face,ink in (faces[::-1] if reverse else faces):mesh.quad(face,ink)
            return pixels
        np.testing.assert_array_equal(draw(False),draw(True))
