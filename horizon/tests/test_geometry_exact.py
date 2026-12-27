"""Optimization must reproduce the pre-optimization raster without tolerance."""
from math import cos, sin
from pathlib import Path
from unittest import TestCase
import numpy as np
from orbit128 import geometry, landmarks, render, world

ROOT=Path(__file__).resolve().parents[1]
FAST=geometry.Raster

class Reference(FAST):
    """The accepted NumPy-bounds/full-meshgrid implementation, frozen here."""
    def triangle(self,a,b,d,ink):
        verts=np.array([self.project(a),self.project(b),self.project(d)])
        lo=np.maximum((0,0),np.floor(verts[:,:2].min(0)).astype(int))
        hi=np.minimum((255,223),np.ceil(verts[:,:2].max(0)).astype(int))
        if np.any(hi<lo):return
        xx,yy=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1))
        x0,y0,z0=verts[0];x1,y1,z1=verts[1];x2,y2,z2=verts[2]
        den=(y1-y2)*(x0-x2)+(x2-x1)*(y0-y2)
        if abs(den)<1e-6:return
        u=((y1-y2)*(xx-x2)+(x2-x1)*(yy-y2))/den
        v=((y2-y0)*(xx-x2)+(x0-x2)*(yy-y2))/den
        t=1-u-v;distance=self.view.distance
        z=distance-1/(u/(distance-z0)+v/(distance-z1)+t/(distance-z2))
        box=np.s_[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
        shown=(u>=-1e-6)&(v>=-1e-6)&(t>=-1e-6)&(z>=self.depth[box]-.045)
        self.pixels[box][shown]=ink;self.depth[box][shown]=z[shown]

class GeometryExact(TestCase):
    def tearDown(self):
        geometry.Raster=FAST;landmarks.Raster=FAST

    def test_pixels_positions_actors_and_flags(self):
        pairs=0
        for name in ('rosewatch','cascade-reach'):
            scene=world.load(ROOT/'examples'/f'{name}.json')
            for lens in (0,1,2,.125,.375,.5,.875,1.125,1.5,1.875):
                for angle in (range(128) if lens in (0,1,2) else range(0,128,8)):
                    outputs=[]
                    for cls in (Reference,FAST):
                        geometry.Raster=cls;landmarks.Raster=cls
                        actors=bytearray(225);flags=[]
                        pixels,points=render.indexed_render(scene,angle,actors,lens,flags=flags)
                        outputs.append((pixels.tobytes(),points.tobytes(),actors,flags))
                    self.assertEqual(outputs[0],outputs[1],(name,lens,angle));pairs+=1
        # A denser shoreline has four independent curtain meshes.
        scene=world.load(ROOT/'examples'/'cascade-reach.json')
        scene['waterfalls'] += [{'x':7,'z':2,'edge':'north'},{'x':13,'z':4,'edge':'east'}]
        world.validate(scene)
        for lens in (0,.5,1,1.5,2):
            for angle in range(0,128,4):
                outputs=[]
                for cls in (Reference,FAST):
                    geometry.Raster=cls;landmarks.Raster=cls
                    pixels,points=render.indexed_render(scene,angle,lens=lens)
                    outputs.append((pixels.tobytes(),points.tobytes()))
                self.assertEqual(outputs[0],outputs[1],('four falls',lens,angle));pairs+=1
        print('Exact complete renderer comparisons:',pairs)

    def test_primitive_clipping_depth_winding_and_degeneracy(self):
        rng=np.random.default_rng(261226)
        for i in range(600):
            points=rng.uniform((-10,-9,-3),(10,9,7),(3,3))
            if i%7==0:points[2]=points[1]
            if i%11==0:points[:]=points[0]
            if i%13==0:points[:,0]+=50
            lens=(0,.375,1,1.625,2)[i%5];view=render._lens(lens,True)
            a=i*.137;c,s=cos(a),sin(a)
            pixels=rng.integers(0,13,(224,256),dtype=np.uint8)
            depth=rng.uniform(-100,12,(224,256))
            output=[]
            for cls in (Reference,FAST):
                p,z=pixels.copy(),depth.copy();r=cls(p,z,c,s,view)
                r.triangle(*points,7)
                r.triangle(*points[::-1],9)
                r.line(points[0],points[2],5)
                output.append((p,z))
            np.testing.assert_array_equal(output[0][0],output[1][0],err_msg=str(i))
            np.testing.assert_array_equal(output[0][1],output[1][1],err_msg=str(i))
