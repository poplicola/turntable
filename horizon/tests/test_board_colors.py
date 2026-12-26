"""Keep browser and Python grading identical without baking any views."""

import json
import shutil
import subprocess
import unittest

from cabinet.build import ROOT, background, grade
from cabinet.rules import Board
from cabinet.stages import MODES, project


class StageColors(unittest.TestCase):
    def test_choices(self):
        stage = project("vault")["stages"][0]
        for bad in (None, 1, ["original"], "noon", "__proto__"):
            with self.assertRaisesRegex(ValueError, "mood"):
                Board("vault", dict(stage, mood=bad))

    @unittest.skipUnless(shutil.which("node"), "Node is optional")
    def test_browser(self):
        cases = []
        for mode in MODES:
            for stage in range(3):
                raw = background(mode, stage)
                self.assertEqual(grade(raw, "original"), raw)
                for mood in ("original", "dusk", "daylight", "nocturne", "contrast"):
                    colors = grade(raw, mood)
                    self.assertEqual(len(colors), 56)
                    for i in range(0, 56, 8):
                        self.assertEqual(
                            len(
                                set(
                                    zip(
                                        colors[i : i + 8 : 2], colors[i + 1 : i + 8 : 2]
                                    )
                                )
                            ),
                            4,
                        )
                    cases.append([list(raw), mood, list(colors)])
        source = (
            (ROOT / "rules.js").read_text()
            + """
const assert=require('assert'),data=JSON.parse(require('fs').readFileSync(0,'utf8'));
const rom=new Uint8Array(0x9400);
for(const [raw,mood,expected] of data.cases){
  rom.set(raw,0x9000);
  assert.deepStrictEqual([...stageColors(rom,0,mood)],expected);
  rom.set(expected,0x9000);
  assert.deepStrictEqual([...stageColors(rom,0,mood,{0:raw})],expected);
  assert.deepStrictEqual([...stageColors(rom,0,'original',{0:raw})],raw);
}
const edit=JSON.parse(JSON.stringify(data.games));
edit[0].title='TIDE';
edit[0].stages[0].mood='dusk';
validateEdits(data.games,edit);
validateEdits(edit,data.games);
for(const bad of [{music:'auto'},{terrain:[]},{mood:'__proto__'},{mood:['dusk']}]){
  const copy=JSON.parse(JSON.stringify(edit));
  Object.assign(copy[0].stages[0],bad);
  assert.throws(()=>validateEdits(data.games,copy));
}
"""
        )
        data = dict(cases=cases, games=[project("vault")])
        subprocess.run(
            ["node", "-e", source],
            input=json.dumps(data).encode(),
            timeout=30,
            check=True,
        )
