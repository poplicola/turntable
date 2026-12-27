"""Keep authored rescue pairs intact through editor operations and conversion."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import hangar
from firmament import rescue, routes


@unittest.skipUnless(shutil.which('node'), 'Optional offline editor checks use Node')
class RescueAuthoring(unittest.TestCase):
    def test_pairs_conversion_and_undo(self):
        source = rescue.generate('authoring')
        race = routes.generate('odd-race')
        race['routes'][0]['gates'] = race['routes'][0]['gates'][:3]
        race['routes'][0]['need'] = 3
        with TemporaryDirectory() as tmp:
            page = Path(tmp) / 'Hangar.html'
            hangar.write(page, spec=source)
            script = page.read_text().split('<script>', 1)[1].split('</script>', 1)[0]
        script += '\nconst raceFixture=' + json.dumps(race) + ';\n'
        script += r'''
const assert=require('node:assert/strict');
// Exercise the same model operations without mounting the browser's canvases.
global.document={getElementById:()=>({disabled:false,textContent:''})};
refresh=()=>{};
const original=copy(project), music=copy(project.routes[0].music);
assert.equal(targets().length,4);
targets()[0].x=-17;targets()[0].height=15;
assert.deepEqual(project.routes[0].rescues[0].raft,[-17,15]);
assert.equal(targets()[0].bend,-5); // Python floor division, including negatives.
assert.deepEqual(altitudeBounds(0),[10,16]);
assert.deepEqual(altitudeBounds(1),[28,46]);
project=copy(original);
changeMission('race');
assert.equal(project.mission,undefined);
assert.equal(project.routes[0].gates.length,4);
assert.equal(project.routes[0].need,4);
assert.deepEqual(project.routes[0].music,music);
assert.equal('rescues' in project.routes[0],false);
assert.equal(project.routes[0].gates[2].bend,-4);
[project,index,selected,originalScores]=changes.pop();
assert.deepEqual(project,original);
project=copy(raceFixture);
const raceOriginal=copy(project);
changeMission('rescue');
assert.equal(project.routes[0].rescues.length,2);
assert.equal(project.mission,'rescue');
assert.equal('gates' in project.routes[0],false);
assert.equal('need' in project.routes[0],false);
assert.deepEqual(project.routes[0].music,raceOriginal.routes[0].music);
check(project);
for(const route of project.routes)for(const pair of route.rescues){
 assert.ok(pair.raft[1]>=10&&pair.raft[1]<=16);
 assert.ok(pair.pad[1]>=28&&pair.pad[1]<=46);
}
[project,index,selected,originalScores]=changes.pop();
assert.deepEqual(project,raceOriginal);
project=copy(original);
edit(()=>project.routes[0].rescues[0].raft[1]=27);
assert.deepEqual(project,original); // Invalid edit rolls back the whole authored pair.
project=copy(original);project.routes[0].music=copy(project.routes[1].music);
delete project.routes[2].music;
originalScores=scoreOrigins(project);
const imported=copy(project), origins=copy(originalScores), bytes=Buffer.from(assemble(project));
edit(()=>setScore('off'));edit(()=>setScore(''));
assert.deepEqual(project,imported);
assert.deepEqual(Buffer.from(assemble(project)),bytes);
edit(()=>{project=copy(raceFixture);originalScores=scoreOrigins(project)});
[project,index,selected,originalScores]=changes.pop();
assert.deepEqual(project,imported);assert.deepEqual(originalScores,origins);
index=2;edit(()=>setScore('off'));edit(()=>setScore(''));
assert.equal(Object.hasOwn(project.routes[2],'music'),false);
assert.deepEqual(Object.keys(project).sort(),['mission','routes','title']);
console.log('rescue authoring, score origins, mission conversion and undo passed');
'''
        result = subprocess.run(['node', '-'], input=script, text=True, capture_output=True, timeout=40)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
