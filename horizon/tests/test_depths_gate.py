"""Native gate opening and pause use only controller inputs."""
import unittest
from io import BytesIO
from pyboy import PyBoy
from depths.build import cartridge
from depths.layout import parse
from depths.replay import Display
class GateOpening(unittest.TestCase):
 def test_opening_finishes_before_success_and_pauses(self):
  spec={'title':'MOON DOOR','nights':[{'name':'THE GATE','light':'tide','music':'off','rows':['#########','#>MO#####']+['#########']*7}]}
  rom=cartridge(spec);_,nights=parse(spec);game=PyBoy(BytesIO(rom),window='null',sound_emulated=False);game.set_emulation_speed(0);m=game.memory;display=Display(rom,nights)
  try:
   game.tick(205,True,False)
   def step(n=1,key=''):
    if key:game.button_press(key)
    for _ in range(n):
     expected,_=display.predict(m);game.tick(1,True,False);display.check(expected,game.screen.ndarray,display.checked)
    if key:game.button_release(key)
   def prompt():
    return ''.join(' ' if x==0 else chr(64+x) if x<=26 else '!' if x==39 else '?' for x in m[0,0x99C6:0x99D4]).strip()
   step(1,'a');step(10);step(1,'a');step(28)
   self.assertEqual(prompt(),'ARCH OPENING');self.assertGreater(m[0xC50F],0)
   step(1,'start');step(3);flair=m[0xC50F];self.assertEqual(m[0xC500],3)
   step(40);self.assertEqual(m[0xC50F],flair)
   step(1,'start');step(3);widths=[]
   for _ in range(25):
    xs=[m[a+1] for a in range(0xFE00,0xFEA0,4) if 60<=m[a+2]<80 and 0<m[a]<112]
    if xs:widths.append(max(xs)-min(xs))
    step()
   self.assertEqual(m[0xC50F],0);self.assertGreater(max(widths),min(widths));self.assertIn(prompt(),('ARCH OPEN!','TO GREEN ARCH'))
   step(1,'up');step(30)
   tiles=[m[a+2] for a in range(0xFE00,0xFEA0,4) if 60<=m[a+2]<80 and 0<m[a]<112]
   self.assertEqual(len(tiles),8);self.assertIn(72,tiles);self.assertLessEqual(display.peak_objects,10)
   step(1,'up');step(30);self.assertEqual(m[0xC500],2)
  finally:game.stop(False)

 def test_final_moth_has_only_call_delay_plus_24_opening_refreshes(self):
  spec={'title':'GATE TIMING','nights':[{'name':'GATE','light':'tide','music':'off','rows':['#########','#>MO#####']+['#########']*7}]}
  rom=cartridge(spec)
  for key,delay in [('up',0),('a',24)]:
   with self.subTest(key=key):
    game=PyBoy(BytesIO(rom),window='null',sound_emulated=False);game.set_emulation_speed(0);m=game.memory
    try:
     game.tick(205,True,False);game.button_press('a');game.tick(1,True,False);game.button_release('a');game.tick(10,True,False)
     game.button_press(key)
     for frame in range(30):
      game.tick(1,True,False)
      if frame==0:game.button_release(key)
      if m[0xC506]:break
     self.assertEqual(m[0xC506],1)
     self.assertEqual(m[0xC509],delay)
     self.assertEqual(m[0xC50F],24+delay)
     # Walking finishes its camera transfer before the next logic refresh.
     # Check each countdown transition, independent of hardware-frame phase.
     last=24+delay;seen=[last]
     for frame in range(65):
      game.tick(1,True,False)
      value=m[0xC50F]
      if value!=last:
       self.assertEqual(value,last-1);seen.append(value);last=value
      if not value:break
     self.assertEqual(seen,list(range(24+delay,-1,-1)))
    finally:game.stop(False)

 def test_open_gate_edge_leaves_fit_ten_objects_per_scanline(self):
  rows=['#########','#>.....M#','#..O!...#','#...!...#','#.......#','#.......#','#########','#########','#########']
  spec={'title':'EDGE AUDIT','nights':[{'name':'OPEN GATE','light':'tide','music':'off','rows':rows}]}
  rom=cartridge(spec);_,nights=parse(spec);game=PyBoy(BytesIO(rom),window='null',sound_emulated=False);game.set_emulation_speed(0);m=game.memory;display=Display(rom,nights)
  try:
   game.tick(205,True,False)
   def tick(n):
    for _ in range(n):
     expected,_=display.predict(m);game.tick(1,True,False);display.check(expected,game.screen.ndarray,display.checked)
   def action(key):
    game.button_press(key);tick(1);game.button_release(key);tick(24)
   action('a');action('a');tick(30)
   self.assertEqual(m[0xC506],1);self.assertEqual(m[0xC50F],0)
   for key in ['up','up','up']+['right']*8:action(key)
   self.assertLessEqual(display.peak_objects,10)
  finally:game.stop(False)
