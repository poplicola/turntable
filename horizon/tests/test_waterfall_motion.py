"""Native waterfall slots preserve geometry and static foreground pixels."""
import json
from pathlib import Path
from unittest import TestCase
import numpy as np
from orbit128 import render, weather, world, pack

ROOT = Path(__file__).resolve().parents[1]

class WaterfallMotion(TestCase):
    def setUp(self):
        self.source = json.loads((ROOT/'examples/far-vale.json').read_text())
        self.source['waterfalls'] = [{'x':6,'z':4,'edge':'east'}, {'x':10,'z':8,'edge':'west'}]
        self.world = world.validate(self.source)

    def test_capture_does_not_change_terrain_or_actors(self):
        for bearing in range(0,128,4):
            flags=[];a=bytearray(225);b=bytearray(225)
            first,xy=render.indexed_render(self.world,bearing,a)
            other,uv=render.indexed_render(self.world,bearing,b,flags=flags)
            np.testing.assert_array_equal(first,other)
            np.testing.assert_array_equal(xy,uv)
            self.assertEqual(a,b)
            mask=[np.frombuffer(f['waterfall'],np.bool_).reshape(224,256) for f in flags if isinstance(f,dict)][0]
            self.assertFalse(np.any(mask & ~np.isin(other,(render._WATER,render._SURF,render._LIGHT))))

    def test_reserved_tiles_keep_unmasked_pixels_still(self):
        for bearing in (0,32,64,96):
            flags=[];pixels,_=render.indexed_render(self.world,bearing,flags=flags)
            block=bytearray(6146)
            block[3840:4736]=bytes([128])*896
            data=weather.waterfall(self.world,block,pixels,flags)
            self.assertIsNotNone(data)
            self.assertEqual(data.shape,(8,64))
            raw=np.unpackbits(np.frombuffer(data.tobytes(),np.uint8).reshape(8,4,8,2,1),axis=4)
            tiles=raw[:,:,:,0,:]+2*raw[:,:,:,1,:]
            slots=np.flatnonzero(np.isin(np.frombuffer(block,np.uint8)[3840:4736]^128,np.arange(84,88)))
            self.assertLessEqual(len(slots),4)
            masks=np.logical_or.reduce([np.frombuffer(f['waterfall'],np.bool_).reshape(224,256) for f in flags if isinstance(f,dict)])
            cells=masks.reshape(28,8,32,8).transpose(0,2,1,3).reshape(-1,8,8)
            changed=0
            for slot in slots:
                idx=(block[3840+slot]^128)-84
                motion=tiles[:,idx].max(axis=0)!=tiles[:,idx].min(axis=0)
                self.assertFalse(np.any(motion & ~cells[slot]))
                changed+=motion.sum()
            self.assertGreater(changed,10)

    def test_absent_waterfalls_use_original_pennant_payload(self):
        w=world.validate({k:v for k,v in self.source.items() if k!='waterfalls'})
        for bearing in (0,32,64,96):
            flags=[];pixels,_=render.indexed_render(w,bearing,flags=flags)
            page=bytearray(6146)
            page[3840:4736]=bytes([128])*896
            baseline=weather.pennant(w,bytearray(page),pixels,flags)
            _,payload=weather.animate(w,page,pixels,flags)
            np.testing.assert_array_equal(baseline,payload)

    def test_same_ink_partial_bridge_occluder_never_flows(self):
        from unittest.mock import patch
        from orbit128 import highlands
        total=0
        for bearing in (0,32,64,96):
            clear=[]
            with patch.object(highlands,'bridge',lambda *args: None):
                original,_=render.indexed_render(self.world,bearing,flags=clear)
            before=[np.frombuffer(f['waterfall'],np.bool_).reshape(224,256) for f in clear if isinstance(f,dict)][0]
            def tracer(scene,*args):
                scene.base.rectangle((0,44,47,86),fill=render._ROOF)
            with patch.object(highlands,'bridge',tracer):
                traced,_=render.indexed_render(self.world,bearing)
            opaque=before & (traced==render._ROOF)
            for ink in (render._WATER,render._SURF,render._LIGHT):
                def painted(scene,*args):
                    scene.base.rectangle((0,44,47,86),fill=ink)
                covered=[]
                with patch.object(highlands,'bridge',painted):
                    pixels,_=render.indexed_render(self.world,bearing,flags=covered)
                after=[np.frombuffer(f['waterfall'],np.bool_).reshape(224,256) for f in covered if isinstance(f,dict)][0]
                # The separate tracer locates coverage without depending
                # on the animated mask or the water-colored occluder.
                self.assertFalse(np.any(after & opaque))
                total+=int((opaque & (original==ink)).sum())
        self.assertGreater(total,20)

    def test_swell_schema_and_fixed_native_budget(self):
        import hashlib
        for value in (None,False,'',{},'waves',1):
            with self.subTest(value=value), self.assertRaises(world.WorldError):
                world.validate(dict(self.source,water_motion=value))
        for scenery in ('aerie','garden','glacier','tempest','caldera'):
            validated=world.validate(dict(self.source,scenery=scenery,water_motion='swell'))
            self.assertEqual(validated['water_motion'],'swell')
        for overrides in ({'camera':'orthographic'},{'scenery':'city'},{'inkSets':[[0,1,2,3]]*7}):
            with self.subTest(overrides=overrides), self.assertRaises(world.WorldError):
                world.validate(dict(self.source,water_motion='swell',**overrides))
        frames=[weather.crests(i,'swell') for i in range(8)]
        self.assertTrue(all(len(f)==128 for f in frames))
        self.assertEqual(len(set(frames)),8)
        self.assertEqual(hashlib.sha256(b''.join(weather.crests(i) for i in range(8))).hexdigest(),
                         'f79f7ff2d8eadf1d0ff172eeef2511a697298b5f6c9dd212aebd709ba886cafb')

    def test_swells_never_replace_a_mixed_shore_cell(self):
        for bearing in (0,32,64,96):
            pixels,_=render.indexed_render(self.world,bearing)
            at,indices,flips=weather.wave_cells(pixels,'swell')
            cells=pixels.reshape(28,8,32,8).transpose(0,2,1,3).reshape(-1,64)
            selected=cells[at]
            self.assertTrue(np.all((selected==render._WATER).all(axis=1)|(selected==render._ABYSS).all(axis=1)))
            self.assertTrue(np.all(indices<8))
            self.assertTrue(np.all(flips==0))

    def test_mixed_tile_static_indices_and_palette_are_exact(self):
        flags=[];pixels,_=render.indexed_render(self.world,32,flags=flags)
        page=bytearray(6146)
        page[:16]=bytes([85,170,13,249,63,17,85,170,7,193,11,82,100,17,90,43])
        page[3840:4736]=bytes([128])*896
        page[4736:5632]=bytes([96])*896  # Both hardware flip bits.
        original=bytes(page)
        data=weather.waterfall(self.world,page,pixels,flags)
        raw=np.unpackbits(np.frombuffer(data.tobytes(),np.uint8).reshape(8,4,8,2,1),axis=4)
        tiles=raw[:,:,:,0,:]+2*raw[:,:,:,1,:]
        masks=np.logical_or.reduce([np.frombuffer(f['waterfall'],np.bool_).reshape(224,256) for f in flags if isinstance(f,dict)])
        cells=masks.reshape(28,8,32,8).transpose(0,2,1,3).reshape(-1,8,8)
        static=pack._decode_patterns(original[:16])[0][::-1,::-1]
        slots=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
        self.assertEqual(len(slots),4)
        for slot in slots:
            idx=(page[3840+slot]^128)-84
            for frame in tiles[:,idx]:
                np.testing.assert_array_equal(frame[~cells[slot]],static[~cells[slot]])
            self.assertEqual(page[4736+slot]&7,original[4736+slot]&7)

    def test_waterfall_slots_follow_ground_camera_coverage(self):
        # Large off-screen falls must not consume all slots while a smaller
        # foreground fall stays still. Moving the camera anchors reverses it.
        pixels = np.full((224,256), render._WATER, np.uint8)
        mask = np.zeros((224,256), bool)
        near = [10*32+i for i in (5,6,7,8)]
        far = [24*32+i for i in (28,29,30,31)]
        for slot in near:
            y,x=divmod(slot,32);mask[y*8:y*8+2,x*8:x*8+4]=True
        for slot in far:
            y,x=divmod(slot,32);mask[y*8:y*8+8,x*8:x*8+8]=True
        for anchor, expected in (((80,72),near),((176,168),far)):
            page=bytearray(6146)
            page[3840:4736]=bytes([128])*896
            page[5632:6082]=bytes(anchor)*225
            payload=weather.waterfall(self.world,page,pixels,[{'waterfall':mask.tobytes()}])
            selected=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
            self.assertEqual(set(selected),set(expected))
            self.assertEqual(payload.shape,(8,64))

    def test_unseen_waterfall_tiles_keep_largest_mask_fallback(self):
        pixels=np.full((224,256),render._WATER,np.uint8)
        mask=np.zeros((224,256),bool)
        slots=[24*32+i for i in (23,24,25,26,27)]
        for n,slot in enumerate(slots):
            y,x=divmod(slot,32);mask[y*8:y*8+n+1,x*8:x*8+4]=True
        page=bytearray(6146);page[3840:4736]=bytes([128])*896
        page[5632:6082]=bytes((80,72))*225
        weather.waterfall(self.world,page,pixels,[{'waterfall':mask.tobytes()}])
        selected=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
        self.assertEqual(set(selected),set(slots[1:]))

    def test_sparse_waterfall_masks_do_not_allocate_empty_tiles(self):
        pixels=np.full((224,256),render._WATER,np.uint8)
        one=np.zeros((224,256),bool);two=one.copy()
        one[80,40:44]=True;two[88,48:52]=True
        two[96,56:58]=True  # Too small to animate.
        page=bytearray(6146);page[3840:4736]=bytes([128])*896
        page[5632:6082]=bytes((80,72))*225
        weather.waterfall(self.world,page,pixels,[{'waterfall':m.tobytes()} for m in (one,two)])
        selected=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
        self.assertEqual(set(selected),{10*32+5,11*32+6})

    def test_single_authored_fall_retains_original_dense_selection(self):
        w=dict(self.world,waterfalls=self.world['waterfalls'][:1])
        for bearing in (0,32,64,96):
            flags=[];pixels,xy=render.indexed_render(w,bearing,flags=flags)
            mask=np.logical_or.reduce([np.frombuffer(f['waterfall'],bool).reshape(224,256) for f in flags if isinstance(f,dict)])
            scores=mask.reshape(28,8,32,8).transpose(0,2,1,3).sum(axis=(2,3)).ravel()
            expected=np.argsort(-scores,kind='stable')[:4];expected=expected[scores[expected]>=3]
            page=bytearray(6146);page[3840:4736]=bytes([128])*896
            page[5632:6082]=xy.astype(np.uint8).tobytes()
            weather.waterfall(w,page,pixels,flags)
            selected=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
            self.assertEqual(set(selected),set(expected))

    def test_dense_selection_stays_when_every_view_already_has_motion(self):
        pixels=np.full((224,256),render._WATER,np.uint8)
        mask=np.zeros((224,256),bool)
        near=[10*32+i for i in (5,6,7,8)]
        far=[24*32+i for i in (28,29,30)]
        for i,slot in enumerate(near):
            y,x=divmod(slot,32);mask[y*8:y*8+(5 if i==0 else 2),x*8:x*8+8]=True
        for slot in far:
            y,x=divmod(slot,32);mask[y*8:y*8+8,x*8:x*8+8]=True
        page=bytearray(6146);page[3840:4736]=bytes([128])*896
        page[5632:6082]=bytes((80,72))*225
        weather.waterfall(self.world,page,pixels,[{'waterfall':mask.tobytes()}])
        selected=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
        self.assertEqual(set(selected),set(far+[near[0]]))

    def test_unfixable_tiny_visible_fall_does_not_reorder_slots(self):
        pixels=np.full((224,256),render._WATER,np.uint8)
        mask=np.zeros((224,256),bool);mask[80,40:42]=True
        far=[24*32+i for i in (27,28,29,30,31)]
        for n,slot in enumerate(far):
            y,x=divmod(slot,32);mask[y*8:y*8+n+1,x*8:x*8+4]=True
        page=bytearray(6146);page[3840:4736]=bytes([128])*896
        page[5632:6082]=bytes((80,72))*225
        weather.waterfall(self.world,page,pixels,[{'waterfall':mask.tobytes()}])
        selected=np.flatnonzero(np.frombuffer(page,np.uint8)[3840:4736]!=128)
        self.assertEqual(set(selected),set(far[1:]))
