"""Check the crossing point at every lead time, even on an invisible ring."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class FlightGuideTest(unittest.TestCase):
    def test_course(self):
        course = json.loads((ROOT / "skyway/sunspire.json").read_text())
        self.assertEqual(
            [s for _, _, s in course["maneuvers"]], ["BANK", "LOOP", "BANK", "DIVE", "ROLL"]
        )
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-c",
                """
from build import config
from path import camera, actors, routes
import json
import numpy as np
spec=json.load(open('sunspire.json'))
projection = camera(spec)
baseline = projection.copy()
views, data, offsets = routes(spec,projection)
assert np.array_equal(baseline,projection)
assert len(views) == 1525 and len(data) == 1524
header=config(spec,bytes(64),offsets)
assert "#define FORKS 3" in header and "#define SCHOOL 1" in header
assert "#define SCHOOL 0" in config(spec|{"lessons":[]},bytes(64),offsets)
for lesson in (["BAD",246,440,99],["BAD",247,440,1],["BAD",246,330,2],["BAD",246,808,2]):
    try: config(spec|{"lessons":[lesson]+spec["lessons"][1:]},bytes(64),offsets)
    except ValueError: pass
    else: raise AssertionError(lesson)
for at,end,label,gate,x,y in spec["choices"]:
    target = spec["gates"][gate-1][0]
    assert list(data[target + offsets[at],4:6]) == [x+112,y+121]
    assert data[target + offsets[at],18] and not data[target,18]
    np.testing.assert_allclose(views[at],views[at+offsets[at]],atol=1e-10)
for bad in ([266,418,"LOOP",3,-39,-23],[266,418,"LOOP",4,99,0],[268,418,"LOOP",4,31,4]):
    try: routes(spec|{"choices":[bad]},projection)
    except ValueError: pass
    else: raise AssertionError(bad)
cards=actors(spec,projection)
expected=np.zeros((len(cards),3),dtype='u1')
for i,(at,x,y,amplitude) in enumerate(spec['gates']):
    a,b=map(int,cards[at,10:12])
    assert abs(a-80-x)<=amplitude and b==y+89
    expected[at-60:at+1,0]=np.arange(61,0,-1)
    expected[at-60:at+1,1:]=a,b
assert ((data[:,0]==255)&(data[:,13]>0)).any()
assert np.array_equal(expected,cards[:,13:16])
alternates=np.zeros((len(cards),2),dtype='u1')
for index,x,y in spec["doubles"]:
    at=spec["gates"][index-1][0]
    alternates[at-60:at+1]=x+80,y+89
assert np.array_equal(alternates,cards[:,16:18])
assert "#define CHOICES 5" in config(spec,bytes(64))
plain=spec.copy()
plain.pop("doubles")
assert not actors(plain,camera(plain))[:,16:].any()
assert "#define CHOICES 0" in config(plain,bytes(64))
for bad in ([[0,40,0]],[[3,49,29]],[[1,-26,0]],[[3,49,0],[3,49,0]],[[1,51,0]],[[1,40,0.5]]):
    try: actors(spec|{"doubles":bad},camera(spec))
    except ValueError: pass
    else: raise AssertionError(bad)
assert '#define MOVES 5' in config(spec,bytes(64))
spec.pop('maneuvers')
assert '#define MOVES 0' in config(spec,bytes(64))
for moves in ([[5,4,'DIVE']],[[1,2,'ROLL'],[2,4,'BANK']],[[1,2,'GLIDE']],[[3,1080,'LOOP']]):
    try: config(spec|{'maneuvers':moves},bytes(64))
    except ValueError: pass
    else: raise AssertionError(moves)
""",
            ],
            cwd=ROOT / "skyway",
            check=True,
        )
