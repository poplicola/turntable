"""The offline Hangar and Python build the same Rescue and ring cartridges."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import hangar
from firmament import build, rescue, routes

@unittest.skipUnless(shutil.which('node'), 'Node compares the offline browser compiler')
class RescueCompiler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as tmp:
            page = Path(tmp) / 'Hangar.html'
            hangar.write(page, mission='rescue')
            cls.script = page.read_text().split('<script>', 1)[1].split('</script>', 1)[0]
    def node(self, samples, suffix):
        script = self.script + '\nconst samples=' + json.dumps(samples) + ';\n' + suffix
        result = subprocess.run(['node', '-'], input=script, text=True, capture_output=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr[-1500:])
        return result.stdout.splitlines()
    def test_both_missions_and_cache_switching_match_python(self):
        stock = rescue.generate('core-parity', 'AIRLIFT')
        for r in stock['routes']: r.pop('world')
        custom = rescue.generate('core-parity', 'RIVER RELAY', 819)
        custom['routes'][0]['rescues'][0] = {'raft': [-43, 16], 'pad': [43, 46]}
        custom['routes'][0]['world'].update(arcades=2, mist=2, occlusion=1, falls=3)
        custom['routes'][0]['hover']=24
        custom['routes'][1]['hover']=90
        sparse = deepcopy(custom)
        sparse['routes'] = [deepcopy(custom['routes'][1])]
        sparse['routes'][0]['world'] = {'seed': 0, 'mist': 3}
        expanded = deepcopy(stock)
        expanded['routes'] = [deepcopy(stock['routes'][i % 3]) for i in range(6)]
        expanded['routes'][0]['rescues'] *= 7
        samples = [stock, routes.generate('core-parity'), custom, sparse, expanded,
                   routes.generate('other', world_seed=819), custom, stock]
        result = self.node(samples, """
const {createHash}=require('node:crypto');
for(const spec of samples){
 const before=JSON.stringify(spec),rom=assemble(spec);
 if(JSON.stringify(spec)!==before)throw Error('Compiler changed authored JSON');
 console.log(createHash('sha256').update(rom).digest('hex'));
}
""")
        expected = [sha256((rescue.cartridge if p.get('mission') == 'rescue' else build.cartridge)(p)).hexdigest() for p in samples]
        self.assertEqual(result, expected)
    def test_validation_matches_python(self):
        spec = rescue.generate('validation'); samples = [spec]
        mutations = [
            (('mission',), 'rings'), (('mission',), None), (('title',), ' PAD'),
            (('title',), ''), (('routes',), []), (('routes', 0, 'need'), 2),
            (('routes', 0, 'rescues'), []), (('routes', 0, 'rescues'), spec['routes'][2]['rescues'] * 4),
            (('routes', 0, 'rescues', 0, 'raft'), [0, 17]),
            (('routes', 0, 'rescues', 0, 'pad'), [0, 27]),
            (('routes', 0, 'rescues', 0, 'raft'), [True, 12]),
            (('routes', 0, 'rescues', 0, 'raft'), [-45, 12]),
            (('routes', 0, 'rescues', 0, 'pad'), [44, 46]),
            (('routes', 0, 'rescues', 0, 'pad'), [0]),
            (('routes', 0, 'rescues', 0, 'extra'), 1),
            (('routes', 0, 'speed'), 2), (('routes', 0, 'radius'), 17),
            (('routes', 0, 'light'), 'noon'),
            *[(('routes', 0, 'hover'), v) for v in (0,24,90,-1,1,23,91,True,48.0,'48',None)], (('routes', 0, 'world', 'occlusion'), True),
        ]
        for keys, value in mutations:
            p = deepcopy(spec); here = p
            for k in keys[:-1]: here = here[k]
            here[keys[-1]] = value; samples.append(p)
        missing = deepcopy(spec); del missing['routes'][0]['rescues'][0]['pad']; samples.append(missing)
        rings = routes.generate(); del rings['routes'][0]['gates'][0]['bend']; samples.append(rings)
        expected = []
        for p in samples:
            try:
                (rescue.flight if p.get('mission') == 'rescue' else routes.check)(p)
                expected.append('yes')
            except (ValueError, TypeError): expected.append('no')
        result = self.node(samples, "for(const p of samples){try{check(p);console.log('yes')}catch(e){console.log('no')}}")
        self.assertEqual(result, expected)
    def test_browser_pilot_clears_native_rescue_routes(self):
        device = (hangar.HERE.parent / 'consolekit/device.js').read_text()
        wasm = str(hangar.HERE.parent / 'consolekit/handheld.wasm')
        stress = rescue.generate('limits')
        stress['routes'] = [deepcopy(stress['routes'][i % 3]) for i in range(6)]
        for i, r in enumerate(stress['routes']):
            r.pop('world'); r.update(speed=3 + i % 3, radius=10, hover=90)
            r['rescues'] = [{'raft': [44 if j % 2 else -44, 10 + j % 7],
                             'pad': [-44 if j % 2 else 44, 46 - j % 19]} for j in range(14)]
        result = self.node([stress], device + "\nconst wasmPath=" + json.dumps(wasm) + ";\n" + """
const fs=require('node:fs'),assert=require('node:assert/strict');
const core=new WebAssembly.Module(fs.readFileSync(wasmPath));
const rom=assemble(project);
for(const pace of ['slow','cruise','fast']){
 for(let i=0;i<project.routes.length;i++){
  const game=machine(core,rom);launchTrial(game,i);
  for(let n=0;n<8000&&game.flight(0)===1;n++)game.step(pilot(game.flight,pace,true));
  for(let n=0;n<12;n++)game.step(0);
  assert.equal(game.flight(0),3,pace+' route '+i);
  assert.equal(game.flight(5),project.routes[i].rescues.length*2);
  assert.equal(game.flight(9),0,'No failed rescue attempts');
  console.log(pace+' '+i+' '+game.flight(5));
 }
}

for(const spec of samples){
 const packed=assemble(spec);
 for(let i=0;i<spec.routes.length;i++){
  const game=machine(core,packed);launchTrial(game,i);
  for(let n=0;n<12000&&game.flight(0)===1;n++)game.step(pilot(game.flight,'slow',true));
  for(let n=0;n<12;n++)game.step(0);
  assert.equal(game.flight(0),3,'Limits route '+i);
  assert.equal(game.flight(5),28);
  assert.equal(game.flight(9),0,'No failed boundary rescue attempts');
  console.log('limits '+i+' '+game.flight(5));
 }
}
""")
        self.assertEqual(len(result), 15)

    def test_configuration_preserves_source(self):
        p = rescue.generate(); before = deepcopy(p); config = hangar.configuration(p)
        self.assertEqual(p, before); self.assertEqual(config['source'], p)
        self.assertTrue(config['rescueRom'])

if __name__ == '__main__': unittest.main()
