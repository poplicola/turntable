"""Painting terrain must preserve imported story and camera options."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TerrainRoundTrip(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Optional editor round trip")
    def test_import_edit_and_restore_preserve_story_and_orbit(self):
        source = (ROOT / "sculpt/tools.js").read_text()
        helpers = source[source.index("function focusPoints()"):source.index("function remember(")]
        maps = [json.loads((ROOT / "examples" / name).read_text())
                for name in ("rosewatch.json", "cascade-reach.json")]
        script = """
const assert=require('assert'),fs=require('fs'),maps=JSON.parse(fs.readFileSync(0,'utf8'));
const elements={},$=id=>elements[id]||(elements[id]={value:''});
const keys=['theme','title','terrain','hero','music','item','rule'];
const vale={art:maps[0].art,colors:maps[0].colors};
let slot=0,chain=[],grid,h,waterfalls=[],retained={},stops=[null,null],picking=-1;
const walk=i=>i!==null&&'.=+*>@'.includes(grid[i]),refresh=()=>{};
""" + helpers + """
for(const original of maps){
 restore(original);
 assert.deepStrictEqual(buildMap(),original);
 $('title').value='EDITED ISLAND';$('landmarks').value='';
 const edited=buildMap();
 assert.deepStrictEqual(edited.story,original.story);
 assert.strictEqual(edited.cinema.orbit,original.cinema.orbit);
 const noStory=JSON.parse(JSON.stringify(original));delete noStory.story;delete noStory.cinema.orbit;
 restore(noStory);assert(!Object.hasOwn(buildMap(),'story'));assert(!Object.hasOwn(buildMap().cinema,'orbit'));
 restore(edited);assert.deepStrictEqual(buildMap(),edited);
 restore(original);assert.deepStrictEqual(buildMap(),original);
}
"""
        subprocess.run(["node", "-e", script], input=json.dumps(maps).encode(), check=True, timeout=10)
