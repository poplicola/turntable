"""Inspect native moments without editing the project or synthesizing a screen."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import hangar
from firmament import rescue

@unittest.skipUnless(shutil.which('node'), 'Node runs the native offline editor')
class NativeInspection(unittest.TestCase):
    def run_node(self, script, timeout=90):
        result = subprocess.run(['node', '-'], input=script, text=True, capture_output=True, timeout=timeout)
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        return result.stdout

    def test_moments_require_selected_live_target(self):
        script = (hangar.HERE / 'inspect.js').read_text() + """
const assert=require('node:assert/strict');
const state=(target,phase,screen=1)=>i=>({0:screen,3:phase,4:target}[i]||0);
for(const [name,phase] of [['landscape',86],['approach',166],['close',232]]){
 const hit=inspectionMoment(name,2,48,false);
 assert(!hit(state(1,255)));assert(!hit(state(2,phase-1)));
 assert(!hit(state(2,phase,2)));assert(hit(state(2,phase)));
}
assert(inspectionMoment('auto',0,0,true)(state(0,86)));
assert(!inspectionMoment('auto',0,0,false)(state(0,86)));
for(const duration of [0,undefined]){
 const hit=inspectionMoment('transfer',0,duration,false);
 for(let i=0;i<100;i++)assert(!hit(state(0,240)));
}
const hit=inspectionMoment('transfer',0,24,false);
for(let i=0;i<8;i++)assert(!hit(state(0,240)));
assert(!hit(state(0,240,2)));
for(let i=0;i<13;i++)assert(!hit(state(0,240)));
assert(hit(state(0,240)));
"""
        self.run_node(script)

    def test_native_transfer_capture_has_half_filled_meter(self):
        spec = rescue.generate('inspect-native')
        spec['routes'] = spec['routes'][:1]
        spec['routes'][0].pop('world')
        spec['routes'][0]['rescues'] = spec['routes'][0]['rescues'][:2]
        with TemporaryDirectory() as tmp:
            page = Path(tmp) / 'Hangar.html'
            hangar.write(page, spec=spec)
            script = page.read_text().split('<script>', 1)[1].split('</script>', 1)[0]
        script += '\n' + (hangar.HERE.parent / 'consolekit/device.js').read_text()
        script += '\nconst wasmPath=' + json.dumps(str(hangar.HERE.parent / 'consolekit/handheld.wasm')) + ';\n'
        script += """
const assert=require('node:assert/strict');
const core=new WebAssembly.Module(require('node:fs').readFileSync(wasmPath));
for(const duration of [24,25,48,89,90]){
 project.routes[0].hover=duration;
 const before=JSON.stringify(project),rom=assemble(project),device=machine(core,rom);
 launchTrial(device,0);
 const probes=Array.from({length:4},(_,i)=>inspectionMoment('transfer',i,duration,false)),seen=[];
 for(let n=0;n<3000&&device.flight(0)===1;n++){
  for(let j=0;j<probes.length;j++)if(!seen[j]&&probes[j](device.flight)){
   const filled=Array.from({length:6},(_,k)=>device.frame[(139*160+83+k*8)*4]>180);
   assert.deepStrictEqual(filled,[true,true,true,false,false,false],duration+' / '+j);
   seen[j]=true;
  }
  device.step(pilot(device.flight,'cruise',true));
 }
 assert.equal(seen.filter(Boolean).length,4);assert.equal(device.flight(0),3);
 assert.equal(device.flight(9),0);assert.equal(JSON.stringify(project),before);
 assert.deepStrictEqual(assemble(project),rom);
}
"""
        self.run_node(script)

if __name__ == '__main__': unittest.main()
