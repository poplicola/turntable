"""Check the offline editor against the compiler and a cartridge flight."""

import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from firmament import build, routes
import hangar


class Editor(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Optional flight simulation")
    def test_course_encoding_and_pilot(self):
        with TemporaryDirectory() as td:
            spec = routes.generate("142")
            folder = Path(td)
            html = folder / "Flight School.html"
            hangar.write(html, spec=spec)
            text = html.read_text(encoding="utf-8")
            self.assertEqual(text.count("</script>"), 2)
            editor = (
                text.split("<script>")[1].split("</script>")[0]
            )
            player = hangar.HERE.parent / "consolekit"
            cases = []
            for n in range(1, 7):
                game = routes.generate(str(9001 + n))
                game["routes"] = (game["routes"] * 2)[:n]
                r = game["routes"][-1]
                r.update(light="moon", radius=10, speed=5, need=2, name="TAILWIND")
                r["gates"] = [
                    dict(x=-44, height=10, bend=16),
                    dict(x=44, height=46, bend=-16),
                ] * 14
                r["music"] = ["off", "auto", "effects", "harbor", "lantern", "regatta"][
                    n - 1
                ]
                if n == 5:
                    del r["music"]
                (folder / f"{n}.gbc").write_bytes(build.cartridge(game))
                cases.append(game)
            script = folder / "trial.cjs"
            code = (player / "device.js").read_text(encoding="utf-8") + "\n" + editor
            script.write_text(
                code
                + r"""
const fs=require("fs"),assert=require('node:assert/strict');
const core=new WebAssembly.Module(fs.readFileSync(process.argv[2]));
for(const [i,s] of JSON.parse(fs.readFileSync(0)).entries()){
 assert.deepEqual(Buffer.from(assemble(s)),fs.readFileSync((i+1)+'.gbc'));
 const edge=copy(s);
 edge.routes[0].gates[0].height=48;
 assert.throws(()=>assemble(edge));
}
const game=machine(core,assemble(project));
launchTrial(game,0);
for(let i=0;i<4000&&game.flight(0)===1;i++)game.step(pilot(game.flight,'slow'));
assert.equal(game.flight(0),3);
assert.equal(game.flight(5),project.routes[0].gates.length);
""",
                encoding="utf-8",
            )
            subprocess.run(
                ["node", script, player / "handheld.wasm"],
                cwd=td,
                input=json.dumps(cases).encode(),
                check=True,
                timeout=45,
            )
