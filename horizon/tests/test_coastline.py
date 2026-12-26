"""The offline writer and Python compiler must make the same cartridge."""

from pathlib import Path
from shutil import which
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest

import coastline
from orbit128 import world
from islands import build

HERE = Path(__file__).resolve().parents[1]


class Coast(unittest.TestCase):
    def test_move_markers_only(self):
        w = world.load(HERE / "mosswater/1.json")
        original = w["map"]
        grid = list(world.cells(w))
        a, b = grid.index("@"), grid.index("*")
        grid[a], grid[b] = grid[b], grid[a]
        w.update(
            map=["".join(grid[n : n + 15]) for n in range(0, 225, 15)],
            backdrop=original,
        )
        self.assertEqual(world.validate(w)["backdrop"], original)
        w["backdrop"] = world.load(HERE / "mosswater/2.json")["map"]
        with self.assertRaisesRegex(ValueError, "Backdrop"):
            world.validate(w)

    def test_rebuild_keeps_earlier_work(self):
        with TemporaryDirectory() as t:
            folder = Path(t)
            p = folder / "game.json"
            p.write_text("[]")
            with self.assertRaises(FileExistsError):
                coastline.restore(p, folder)
            with self.assertRaisesRegex(ValueError, "two to five"):
                coastline.restore(p, folder / "sub")
            self.assertFalse((folder / "sub").exists())

    @unittest.skipUnless(which("node"), "Optional JavaScript replay requires Node")
    def test_rebuild(self):
        with TemporaryDirectory() as t:
            folder = Path(t)
            # Use a fresh render cache without writing into the installation.
            data = coastline.package(cache=folder / "cache")
            js = folder / "exercise.cjs"
            (folder / "kit.json").write_text(json.dumps(data))
            script = """
const crypto=require('node:crypto').webcrypto;
const kit=require('./kit.json'),fs=require('node:fs');
"""
            page = (HERE / "coastline.html").read_text(encoding="utf-8")
            script += page[page.index("const sound=((kit)=>{") : page.index("/*film.js*/")]
            script = script.replace(
                "/*player*/", (HERE / "channel/score.js").read_text(encoding="utf-8")
            )
            for f in ("walk.js", "film.js"):
                script += (HERE / "coastline" / f).read_text(encoding="utf-8")
            script += """
(async()=>{
 const levels=structuredClone(kit.maps),w=levels[0];
 w.backdrop=w.map;
 const cells=[...w.map.join('')],a=cells.indexOf('@'),b=cells.indexOf('*');
 [cells[a],cells[b]]=[cells[b],cells[a]];
 w.map=cells.join('').match(/.{15}/g);
 w.title='HONEY HILL';
 w.story.intro[0]='FOLLOW THE BEES';
 w.cinema=kit.profiles[5].movies[1].cinema;
 levels[1].music={theme:'crystal'};
 levels[2].music='effects';
 levels[3].music={theme:'thermals',sfx:false};
 levels[4].music='off';
 const data=await makeRom(await cartridgeBase(5),levels);
 fs.writeFileSync('project.json',JSON.stringify(levels));
 fs.writeFileSync('check.gbc',data);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
            js.write_text(script, encoding="utf-8")
            if (
                int(
                    subprocess.check_output(
                        ["node", "-p", "process.versions.node.split('.')[0]"]
                    )
                )
                < 18
            ):
                self.skipTest("Node 18+ required")
            subprocess.run(["node", js], cwd=folder, check=True, timeout=40)
            maps = coastline.restore(folder / "project.json", folder / "build")
            data = build(
                sorted(maps.glob("*.json")),
                HERE / "island-runtime.json",
                folder / "cache",
            )
            from hashlib import sha256

            self.assertEqual(
                sha256(data).digest(),
                sha256((folder / "check.gbc").read_bytes()).digest(),
            )
