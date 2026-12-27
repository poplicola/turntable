"""Optional sustained rescue pickups preserve legacy route bytes."""
import unittest
from firmament import build, rescue, routes

class Hover(unittest.TestCase):
    def test_packed_default_and_boundaries(self):
        spec=rescue.generate();base=rescue.cartridge(spec)
        spec['routes'][0]['hover']=0
        self.assertEqual(base,rescue.cartridge(spec))
        for duration in (24,24.0,48,48.0,90,90.0):
            spec['routes'][0]['hover']=duration
            plan=rescue.flight(spec)
            self.assertEqual(routes.encode(plan['routes'][0])[25],duration)
            self.assertEqual(rescue.cartridge(spec)[0x4119],duration)
    def test_reject_invalid_duration(self):
        for duration in (-1,1,23,91,True,48.5,'48'):
            spec=rescue.generate();spec['routes'][0]['hover']=duration
            with self.assertRaisesRegex(ValueError,'hover'):
                rescue.flight(spec)
    def test_alignment_then_transfer(self):
     from reel import Camera
     for enabled in (False,True):
      spec=rescue.generate();spec['routes']=spec['routes'][:1];r=spec['routes'][0];r.pop('world')
      if enabled:r['hover']=48
      cam=Camera(rescue.cartridge(spec))
      try:
       cam.pad(205);cam.pad(4,'start');cam.pad(4)
       seen=False
       for _ in range(160):
        keys='b'+(' down'if cam.m[0xc502]>12 else ' up'if cam.m[0xc502]<11 else '')
        cam.pad(1,keys)
        if 100<cam.m[0xc503]<180 and cam.m[0xc51d] and cam.m[0xc504]==0:
         cam.pad(2,keys);wanted='LINED UP'if enabled else 'AT RAFT';expected=[82+(ord(c)-64 if c!=' 'else 0)for c in wanted]
         self.assertEqual(list(cam.m[0x9c20:0x9c20+len(wanted)]),expected);seen=True;break
       self.assertTrue(seen)
       if enabled:
        for _ in range(160):
         cam.pad(1,'b')
         if cam.m[0xc567]>5:break
        self.assertGreater(cam.m[0xc567],5)
        self.assertEqual(list(cam.m[0x9c20:0x9c28]),[82+ord(c)-64 for c in 'WINCHING'])
      finally:cam.gb.stop(False)
    def test_ring_rules_cannot_silently_ignore_hover(self):
        for duration in (0,48):
            spec=routes.generate();spec['routes'][0]['hover']=duration
            with self.assertRaisesRegex(ValueError,'rescue'):
                build.cartridge(spec)

    def test_native_transfer_meter(self):
        from reel import Camera
        from firmament import replay
        for duration in (24,48,90):
            with self.subTest(duration=duration):
                spec=rescue.generate();spec['routes']=spec['routes'][:1]
                route=spec['routes'][0];route.pop('world')
                route['rescues']=route['rescues'][:2];route['hover']=duration
                rom=rescue.cartridge(spec);plan=rescue.flight(spec)['routes'][0]
                cam=Camera(rom);seen={g:set() for g in range(4)};last={g:0 for g in range(4)}
                try:
                    cam.pad(205);cam.pad(1,'start');cam.pad(1)
                    for _ in range(1800):
                        state=bytearray(cam.m[0xc500:0xc520]);gate=state[4]
                        if state[0]==3:break
                        self.assertEqual(state[0],1)
                        keys=[k for k in replay.steer(state,plan).split() if k not in ('a','b')]
                        keys.append('a' if gate&1 and state[3]>=210 else 'b')
                        cam.pad(1,' '.join(keys))
                        # The displayed meter can trail the live gate by one frame.
                        tiles=list(cam.m[0x9c2a:0x9c30])
                        if all(v in (126,127) for v in tiles):
                            shown=gate if (gate&1)==(cam.m[0x9c20]==94) else gate-1
                            filled=tiles.count(126)
                            self.assertEqual(tiles,[126]*filled+[127]*(6-filled))
                            self.assertGreaterEqual(filled,last[shown]);last[shown]=filled;seen[shown].add(filled)
                    self.assertEqual(cam.m[0xc500],3);self.assertEqual(cam.m[0xc505],4)
                    self.assertEqual(cam.m[0xc509],0)
                    for values in seen.values():self.assertEqual(values,set(range(6)))
                finally:cam.gb.stop(False)
