"""Keep score imports, playback and ROM downloads in step with Python."""

import json
import shutil
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from cabinet.board_sound import board_sound
from cabinet.build import ROOT, build, check
from cabinet.stages import MODES, THEMES, project
from soundtrack import OPTIONS, compile_track


def node(games, code, data):
    source = (
        "const window={addEventListener(){}},document=window;\n"
        + (ROOT / "rules.js").read_text()
        + "\n"
        + board_sound(games)
        + """
const assert=require('node:assert/strict'),fs=require('fs');
const data=JSON.parse(fs.readFileSync(0,'utf8'));
const track=BoardSound.track;
"""
        + code
    )
    with TemporaryDirectory() as folder:
        script = Path(folder) / "check.js"
        script.write_text(source, encoding="utf-8")
        subprocess.run(
            ["node", str(script)],
            input=json.dumps(data).encode(),
            check=True,
            timeout=30,
        )


@unittest.skipUnless(shutil.which("node"), "Node is optional")
class BoardMusic(unittest.TestCase):
    def test_automatic_variations_and_overrides(self):
        cases = []
        games = []
        for mode, theme in zip(MODES, THEMES, strict=True):
            games.append({"mode": mode, "stages": [{}] * 15})
            for i in range(15):
                for value in (
                    "auto",
                    {
                        "transpose": -5,
                        "tone": "reed",
                        "groove": "none",
                        "variation": False,
                    },
                    {"transpose": 5, "sfx": False, "frames": 28},
                    OPTIONS[i % len(OPTIONS)],
                ):
                    cases.append([mode, i, value, list(compile_track(value, theme, i))])
        node(
            games,
            """
for(const [mode,i,music,expected] of data){
  assert.deepEqual([...track({mode,music},{},i)],expected);
  assert.deepEqual([...track({mode,music:'off'},{music},i)],expected);
  if(music==='auto')assert.deepEqual([...track({mode},{},i)],expected);
}
""",
            cases,
        )

    def test_project_import(self):
        games = [project(mode) for mode in MODES]
        edit = deepcopy(games)
        for game in edit:
            del game["music"]
            del game["stages"][0]["music"]
            game["stages"][1]["music"] = "effects"
            game["stages"][2]["music"] = "off"
        edit[0]["music"] = {
            "notes": "C3 - D#4 - E5 C6 B6 -",
            "cues": {"clear": "G#5 B6"},
            "frames": 8,
        }
        edit[0]["title"] = "SNOW"
        edit[2]["stages"][1]["mood"] = "dusk"
        node(
            games,
            """
const [base,next]=data;
const validate=project=>validateEdits(base,project,track);
validate(next);
const snapshot=JSON.stringify(base),merged=mergeMusic(base,next);
assert.equal(JSON.stringify(base),snapshot);
assert.equal(merged[0].title,base[0].title);
assert.equal(merged[2].stages[1].mood,undefined);
assert.deepEqual(merged[0].music,next[0].music);
assert(!Object.hasOwn(merged[1],'music'));
assert(!Object.hasOwn(merged[0].stages[0],'music'));
validate(merged);
assert.throws(()=>validateEdits(base,next)); // No score compiler in bare rules.js.
for(const music of [null,false,[],{},'__proto__',{frames:true},{frames:29},{theme:'off'},
    {tones:'flute'},{transpose:6},{notes:'B#3 - - - - - - -'},{cues:{clear:'-'}},
    {cue:{}},{variation:1},{tone:'bass'},{sfx:1},{groove:'waltz'}]){
  for(const target of ['game','stage']){
    const bad=JSON.parse(JSON.stringify(base));
    const game=bad.at(-1);
    (target==='game'?game:game.stages.at(-1)).music=music;
    assert.throws(()=>validate(bad));
  }
}
for(const change of [
  g=>g.stages[0].terrain[0]='.......',g=>g.mode='flight',
  g=>g.stages.pop(),g=>g.stages[0].start=g.stages[0].exit,
  g=>g.stages[0].extra=true,g=>g.stages[0].guards=[],
]){
  const bad=JSON.parse(JSON.stringify(next));
  change(bad.at(-1));assert.throws(()=>validate(bad));
}
""",
            [games, edit],
        )

    def test_whole_cartridge(self):
        game = project("golf")
        changed = deepcopy(game)
        changed["music"] = {"theme": "cinder", "transpose": -4, "frames": 9}
        del changed["stages"][0]["music"]
        changed["stages"][1]["music"] = {
            "notes": "- D3 A#4 - B3 C5 - F#5",
            "tone": "bell",
        }
        changed["stages"][2].update(mood="contrast", music="off")
        with TemporaryDirectory() as folder:
            root = Path(folder)
            first = root / "first.gbc"
            last = root / "last.gbc"
            first.write_bytes(build(check([game]), root / "cache"))
            last.write_bytes(build(check([changed]), root / "cache"))
            node(
                [game],
                """
const [base,edit,first,last]=data;
const template=new Uint8Array(fs.readFileSync(first));
validateEdits(base,edit,track);
assert(Buffer.from(cartridge(template,edit,{},track)).equals(fs.readFileSync(last)));
assert(Buffer.from(cartridge(template,base,{},track)).equals(fs.readFileSync(first)));
""",
                [[game], [changed], str(first), str(last)],
            )
