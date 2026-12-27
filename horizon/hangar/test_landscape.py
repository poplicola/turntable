"""Run the exact offline compiler in Node when available. No network or browser needed."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import hangar
from firmament import build, routes, world


@unittest.skipUnless(shutil.which("node"), "Install Node for the optional browser compiler comparison")
class BrowserCompiler(unittest.TestCase):
    def test_exported_rom_matches_python(self):
        base = routes.generate("rock", "VALE")
        saved = routes.generate("rock", "VALE", world_seed=317)
        saved["routes"][0]["world"].update(arcades=1, mist=1, occlusion=1)
        drawn = deepcopy(saved)
        w = drawn["routes"][0]["world"]
        w.update(mist=3, arcades=3, path=[-32, -5, 26, 0] * 4, stamp=[129, 66, 36, 24] * 2, landmarks="both")
        w["ridge"] = [0, 4, 16, 12, 10, 10, 12, 14] * 4
        w["tower"] = "#1177bb"
        extra = deepcopy(drawn["routes"][1])
        extra["world"].update(seed=0, shape="isles", stamp=[0] * 8, landmarks="stamp")
        drawn["routes"].append(extra)
        drawn["routes"].append(deepcopy(extra))
        sparse = deepcopy(base)
        sparse["routes"][1]["world"] = {"seed": 537, "arcades": 2, "mist": 2}
        atlas = json.loads((hangar.HERE.parent / "examples/wind-atlas.json").read_text())
        toggled = deepcopy(saved)
        toggled["routes"][0]["world"].update(arcades=3, mist=3, occlusion=0)
        galleries = deepcopy(saved)
        galleries["routes"][0]["world"].update(arcades=2, mist=1)
        shared = deepcopy(saved)
        shared["routes"] = [deepcopy(saved["routes"][0]) for _ in range(6)]
        for i, route in enumerate(shared["routes"]):
            route["world"]["occlusion"] = i & 1
        samples = [base, saved, toggled, galleries, saved, drawn, sparse, atlas, shared, base]
        with TemporaryDirectory() as path:
            page = Path(path) / "Flights.html"
            hangar.write(page, spec=saved)
            script = page.read_text(encoding="utf-8").split("<script>", 1)[1].split("</script>", 1)[0]
        # stdin avoids platform limits on command-line arguments for large ROMs.
        script += "\nconst examples = " + json.dumps(samples) + ";\n"
        script += """
const {createHash} = require('node:crypto');
for (const p of examples) {
  if (p.routes.length === 5) landscape.fitRings(p.routes[0]);
  const data = assemble(p);
  console.log(createHash('sha256').update(data).digest('hex'));
}
for (const bad of [{}, {seed:true}, {seed:1, path:[4]}, {seed:1, water:'blue'}, {seed:1, occlusion:true}, {seed:1, occlusion:2}]) {
  let ok = false;
  try { landscape.validate(bad); } catch (e) { ok = true; }
  if (!ok) throw Error('Accepted an invalid landscape.');
}
"""
        result = subprocess.run(
            ["node", "-"], input=script, text=True, capture_output=True, timeout=90
        )
        self.assertEqual(result.returncode, 0, result.stderr[-600:])
        world.fit_rings(drawn["routes"][0])
        expected = [sha256(build.cartridge(spec)).hexdigest() for spec in samples]
        self.assertEqual(result.stdout.splitlines(), expected)


if __name__ == "__main__":
    unittest.main()
