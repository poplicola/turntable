"""Verify a browser-edited selection against a clean native rebuild."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from shutil import which
import json
import subprocess
from cabinet.build import ROOT, build, check
from cabinet.stages import project
from cabinet.board_sound import board_sound
from cabinet.mixer import slots
from orbit128.cartridge import NOTICE
from cartcheck import identify


class ShortCartridge(TestCase):
    def test_variation(self):
        game = project("golf")
        for value in (None, False, -1, 15, 0.9):
            game["stages"][0]["variation"] = value
            with self.assertRaisesRegex(ValueError, "variation"):
                check([game])

    @skipUnless(which("node"), "Browser logic check uses Node")
    def test_arrange(self):
        games = [project(m) for m in ("golf", "slide")]
        games[1]["stages"][0]["mood"] = "contrast"
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            rom = build(check(games), folder)
            (folder / "game.gbc").write_bytes(rom)
            src = (
                """
const window={addEventListener(){}},document=window;
const fs=require("fs"),assert=require('node:assert/strict');
const games=JSON.parse(fs.readFileSync(0,"utf8"));
const entries=games.flatMap(game=>game.stages.map((s,i)=>({game,s,i})));
const template=new Uint8Array(fs.readFileSync('game.gbc'));
"""
                + (ROOT / "rules.js").read_text()
                + "\n"
                + board_sound(games)
                + "\n"
                + (ROOT / "sequence.js").read_text()
                + """
const notice=Number(process.argv[2]);
const make=groups=>compileSelection(template,entries,{},groups,BoardSound.track,notice);
assert.throws(()=>make([[]]));
assert.throws(()=>make([[0,0]]));
assert.throws(()=>make([[0,5]]));
for(const [i,groups] of [[[2]],[[1,2],[4]],[[2,0,1],[4,5]]].entries()){
 const res=make(groups);
 fs.writeFileSync(i+'.json',JSON.stringify(res.project));
 fs.writeFileSync(i+'.gbc',res.bytes);
}
"""
            )
            (folder / "run.cjs").write_text(src)
            subprocess.run(
                ["node", "run.cjs", str(len(NOTICE))],
                cwd=folder,
                check=True,
                input=json.dumps(games).encode(),
                timeout=50,
            )
            for i, count in enumerate((1, 3, 5)):
                source = json.loads((folder / f"{i}.json").read_bytes())
                data = build(check(source), folder)
                self.assertEqual(len(data), (1 << 19) << i)
                self.assertEqual(slots(data)[1], count)
                self.assertEqual(identify(data)[1], count)
                self.assertTrue(data == (folder / f"{i}.gbc").read_bytes())
