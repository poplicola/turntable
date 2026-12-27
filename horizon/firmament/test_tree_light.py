"""Opt-in forest faces preserve legacy builds and both offline compilers."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from firmament import build, rescue, routes, world

class TreeLight(unittest.TestCase):
    def test_default_and_unaffected_shapes(self):
        spec=rescue.generate();spec['routes']=spec['routes'][:1]
        for shape in world.SHAPES:
            spec['routes'][0]['world']['shape']=shape
            spec['routes'][0]['world'].pop('tree_light',None)
            original=rescue.cartridge(spec)
            spec['routes'][0]['world']['tree_light']=0
            self.assertEqual(original,rescue.cartridge(spec))
            spec['routes'][0]['world']['tree_light']=1
            lit=rescue.cartridge(spec)
            if shape=='hills':
                self.assertNotEqual(original,lit)
                self.assertEqual(original[:334],lit[:334])
                self.assertEqual(original[336:3*16384],lit[336:3*16384])
                self.assertEqual(original[12*16384:],lit[12*16384:])
            else:self.assertEqual(original,lit)
            build.validate(lit)

    def test_validation_and_closed_loop(self):
        for value in (0,1,0.0,1.0):world.check({'seed':1,'tree_light':value},'Test')
        for value in (-1,2,True,False,.5,'1',None,float('nan'),float('inf')):
            with self.subTest(value=value),self.assertRaisesRegex(ValueError,'tree_light'):
                world.check({'seed':1,'tree_light':value},'Test')
        for speed in (3,4,5):
            scene=world.Terrain(speed,65535,'hills',24,[-32,32]*8,48,3,3,3,3,1)
            np.testing.assert_array_equal(scene.view(0),scene.view(160))
            np.testing.assert_array_equal(scene.view(159),scene.view(319))

    @unittest.skipUnless(shutil.which('node'),'Node needed for offline compiler parity')
    def test_browser_parity_cache_toggle_and_bank_assignment(self):
        import hangar
        base=rescue.generate();base['routes']=base['routes'][:1]
        base['routes'][0]['world'].update(shape='hills',seed=637)
        off=deepcopy(base);off['routes'][0]['world']['tree_light']=0
        on=deepcopy(base);on['routes'][0]['world']['tree_light']=1
        mixed=deepcopy(on);mixed['routes']=[deepcopy(on['routes'][0])for _ in range(6)]
        for i,r in enumerate(mixed['routes']):r['world']['tree_light']=i&1
        rom=rescue.cartridge(mixed)
        self.assertEqual(len({rom[0x4115+i*256]for i in range(6)}),2)
        self.assertEqual(len(rom),512*1024)
        flight=routes.generate('tree-light','LIT FOREST',world_seed=637)
        for r in flight['routes']:r['world'].update(shape='hills',tree_light=1)
        inactive=deepcopy(mixed)
        for r in inactive['routes']:r['world']['shape']='canyon'
        inactive_rom=rescue.cartridge(inactive)
        self.assertEqual(len({inactive_rom[0x4115+i*256]for i in range(6)}),1)
        inactive_off=deepcopy(inactive)
        for r in inactive_off['routes']:r['world'].pop('tree_light')
        self.assertEqual(inactive_rom,rescue.cartridge(inactive_off))
        samples=[base,on,off,on,mixed,flight,inactive,inactive_off,base]
        with TemporaryDirectory()as tmp:
            page=Path(tmp)/'Hangar.html';hangar.write(page,spec=base)
            script=page.read_text().split('<script>',1)[1].split('</script>',1)[0]
        script+='\nconst samples='+json.dumps(samples)+';\n'
        script+="const {createHash}=require('node:crypto');for(const p of samples){console.log(createHash('sha256').update(assemble(p)).digest('hex'))}"
        script+="for(const tree_light of [-1,2,true,false,.5,'1',null,NaN,Infinity]){let failed=false;try{landscape.validate({seed:1,tree_light})}catch(e){failed=true}if(!failed)throw Error('Bad tree_light accepted')}"
        result=subprocess.run(['node','-'],input=script,text=True,capture_output=True,timeout=120)
        self.assertEqual(result.returncode,0,result.stderr[-1000:])
        self.assertEqual(result.stdout.splitlines(),[sha256(rescue.cartridge(p)if p.get('mission')=='rescue'else build.cartridge(p)).hexdigest()for p in samples])

if __name__=='__main__':unittest.main()
