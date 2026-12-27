"""Alpine shape remains opt-in, loops and compiles identically offline."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import unittest
import numpy as np
from firmament import world, rescue
import hangar

class Alpine(unittest.TestCase):
    def test_existing_variation_order(self):
        names=('Orchard','Rose gorge','Moon harbor','Palm coast')
        for n in range(12):
            got=world.variation(317,n)
            expected=dict(world.PRESETS[names[n%4]])
            expected['seed']=(317+2191*n)&65535
            self.assertEqual(got,expected)

    def test_height_loop_and_shapes(self):
        for speed in (3,4,5):
            for seed in (0,65535):
                for relief in (6,36,48):
                    scene=world.Terrain(speed,seed,'alpine',24,[-32,32]*8,relief,3,arcades=3,mist=3,falls=3)
                    self.assertTrue(all(4 <= h <= 48 for row in scene.cuts.values() for x,h in row))
                    for f in (0,1,13,79,159):
                        a=scene.view(f)
                        self.assertTrue((a < 16).all())
                        np.testing.assert_array_equal(a,scene.view(f+160))
        world.check({'shape':'alpine','seed':0},'alpine')

    def test_compiler_parity(self):
        src=json.loads((Path(__file__).parents[1]/'examples/cascade-crew.json').read_text())
        src['routes']=[deepcopy(src['routes'][i%3]) for i in range(6)]
        for i,r in enumerate(src['routes']):
            r['world']={**world.PRESETS['Alpine lake'],'seed':65535 if i&1 else 0,'width':24 if i&1 else 68,'relief':(6,36,48)[i%3], 'mist':i%4,'arcades':i%4,'falls':i%4,'smooth':i%2,'occlusion':i%2}
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            p=Path(d)/'Hangar.html';hangar.write(p,spec=src);html=p.read_text()
        script=html.split('<script>',1)[1].split('</script>',1)[0]
        script+='\nconst p='+json.dumps(src)+';\nconsole.log(require("node:crypto").createHash("sha256").update(assemble(p)).digest("hex"));\n'
        result=subprocess.run(['node','-'],input=script,text=True,capture_output=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stderr[-1000:])
        self.assertEqual(result.stdout.strip(),sha256(rescue.cartridge(src)).hexdigest())
