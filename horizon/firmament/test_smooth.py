"""Optional ground interpolation shares terrain banks and browser exports."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from firmament import build, rescue, routes, world

class Smooth(unittest.TestCase):
    def test_default_and_route_flag_preserve_terrain(self):
        spec=rescue.generate();spec['routes']=spec['routes'][:1]
        omitted=rescue.cartridge(spec)
        spec['routes'][0]['world']['smooth']=0
        self.assertEqual(omitted,rescue.cartridge(spec))
        spec['routes'][0]['world']['smooth']=1
        on=rescue.cartridge(spec)
        changes={i for i,(a,b) in enumerate(zip(omitted,on)) if a!=b}
        self.assertEqual(changes-{334,335},{0x411a})
        spec['routes']=[deepcopy(spec['routes'][0]) for _ in range(6)]
        for i,r in enumerate(spec['routes']):r['world']['smooth']=i&1
        rom=rescue.cartridge(spec)
        self.assertEqual(len({rom[0x4115+i*256] for i in range(6)}),1)
        self.assertEqual([rom[0x411a+i*256] for i in range(6)],[0,1,0,1,0,1])
        self.assertEqual(len(rom),512*1024)
        build.validate(rom)
        bad=bytearray(rom);bad[0x411a]=2
        with self.assertRaisesRegex(ValueError,'smooth'):build.validate(bad)

    def test_validation(self):
        for value in (0,1,0.0,1.0):
            spec=rescue.generate();spec['routes'][0]['world']['smooth']=value
            self.assertEqual(rescue.cartridge(spec)[0x411a],int(value))
        for value in (-1,2,True,False,0.5,'1',None,float('nan'),float('inf')):
            with self.subTest(value=value),self.assertRaises(ValueError):
                world.check({'seed':1,'smooth':value},'Test')

    @unittest.skipUnless(shutil.which('node'),'Node needed for browser compiler parity')
    def test_browser_parity_and_mixed_cache(self):
        import hangar
        flight=routes.generate(171,'SMOOTH FLIGHT',world_seed=317)
        mission=rescue.generate();shared=deepcopy(mission)
        shared['routes']=[deepcopy(mission['routes'][0])for _ in range(6)]
        for sample in (flight,mission,shared):
            for i,r in enumerate(sample['routes']):r['world']['smooth']=i&1
        off=deepcopy(mission)
        for r in off['routes']:r['world'].pop('smooth')
        samples=[flight,mission,off,shared,mission,off]
        with TemporaryDirectory() as tmp:
            page=Path(tmp)/'Hangar.html';hangar.write(page,spec=mission)
            script=page.read_text().split('<script>',1)[1].split('</script>',1)[0]
        script+='\nconst samples='+json.dumps(samples)+';\n'
        script+="const {createHash}=require('node:crypto');for(const p of samples){const r=assemble(p);console.log(createHash('sha256').update(r).digest('hex'))}"
        script+="for(const smooth of [-1,2,true,false,.5,'1',null,NaN,Infinity]){let failed=false;try{landscape.validate({seed:1,smooth})}catch(e){failed=true}if(!failed)throw Error('Bad smooth accepted')}"
        result=subprocess.run(['node','-'],input=script,text=True,capture_output=True,timeout=120)
        self.assertEqual(result.returncode,0,result.stderr[-1000:])
        expected=[sha256(rescue.cartridge(p)if p.get('mission')=='rescue'else build.cartridge(p)).hexdigest()for p in samples]
        self.assertEqual(result.stdout.splitlines(),expected)
