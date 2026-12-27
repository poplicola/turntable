"""Ocean controls must survive map edits and reject unsupported imports."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from orbit128 import world
ROOT=Path(__file__).resolve().parents[1]

@unittest.skipUnless(shutil.which('node'), 'Optional editor schema parity')
class WaterMotionEditor(unittest.TestCase):
    def test_schema_matches_compiler(self):
        base=json.loads((ROOT/'examples/cascade-reach.json').read_text())
        cases=[base,dict(base,water_motion='swell')]
        cases += [dict(base,water_motion=v) for v in (None,False,0,'',{},[],'ripple')]
        cases += [dict(base,water_motion='swell',scenery=v) for v in ('aerie','garden','glacier','tempest','caldera',None,'')]
        expected=[]
        for case in cases:
            try:world.validate(case);expected.append(True)
            except world.WorldError:expected.append(False)
        source=(ROOT/'sculpt/tools.js').read_text()
        helper=source[source.index('function waterMotionProblem('):source.index('function focusPoints(')]
        script=helper+"\nconst fs=require('fs');const cases=JSON.parse(fs.readFileSync(0,'utf8'));console.log(JSON.stringify(cases.map(w=>!waterMotionProblem(w))));"
        actual=json.loads(subprocess.check_output(['node','-e',script],input=json.dumps(cases).encode(),timeout=10))
        self.assertEqual(actual,expected)

    def test_edit_restore_and_default_reset(self):
        source=(ROOT/'sculpt/tools.js').read_text()
        helpers=source[source.index('function focusPoints('):source.index('function remember(')]
        original=json.loads((ROOT/'examples/cascade-reach.json').read_text())
        original['water_motion']='swell'
        script="""
const assert=require('assert'),fs=require('fs'),original=JSON.parse(fs.readFileSync(0,'utf8'));
const elements={},$=id=>elements[id]||(elements[id]={value:''});
const keys=['theme','title','terrain','hero','music','item','rule'];
const vale={art:original.art,colors:original.colors};
let slot=0,chain=[],grid,h,waterfalls=[],retained={},stops=[null,null],picking=-1;
const walk=i=>i!==null&&'.=+*>@'.includes(grid[i]),refresh=()=>{};
"""+helpers+"""
restore(original);assert.deepStrictEqual(buildMap(),original);
$('title').value='EDITED ISLAND';const edited=buildMap();
assert.equal(edited.water_motion,'swell');restore(edited);assert.deepStrictEqual(buildMap(),edited);
const legacy={...original};delete legacy.water_motion;restore(legacy);
assert(!Object.hasOwn(buildMap(),'water_motion'));assert.deepStrictEqual(buildMap(),legacy);
restore(original);$('waterMotion').value='';assert(!Object.hasOwn(buildMap(),'water_motion'));
"""
        subprocess.run(['node','-e',script],input=json.dumps(original).encode(),check=True,timeout=10)
