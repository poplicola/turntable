"""Compare the offline camera, chart, palette selection and full cartridge to Python."""

import gzip
import json
import shutil
import subprocess
import unittest
from base64 import b64decode
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import lantern
from depths.build import BANK, MAGIC, cartridge
from depths.layout import generate, parse

# Run the scripts from the actual single-file export, skipping only the UI startup.
# Every pose goes through the normal on-demand preview and export paths.
CHECK = r"""
const assert = require('node:assert/strict'), fs = require('node:fs');
const sha = data => require('node:crypto').createHash('sha256').update(data).digest('hex');
(async () => {
  original = await unzip(kit.template);
  signs = await Promise.all(kit.signs.map(unzip));
  for(const key of Object.keys(kit.end))ends[key] = await unzip(kit.end[key]);
  await loadLens();
  const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
  for(const {spec, frames, walk, digest, cells} of cases){
    const floor = setFloor(spec);
    assert.equal(floor.frames, frames);
    assert.equal(kit.walk, walk);
    assert.deepEqual(kit.cells, cells);
    const opening = solve(spec.nights[0]).initial;
    const preview = lensView(indexAt(opening));
    assert.equal(preview.length, 4096);
    const progress = [];
    const rom = await cartridge(spec, (n, total) => {
      assert.equal(total, frames);
      assert.ok(n > (progress.at(-1) ?? -1));
      progress.push(n);
    });
    assert.equal(progress[0], 0);
    assert.equal(progress.at(-1), frames);
    assert.equal(sha(rom), digest, spec.title);
    for(let page = 0; page < frames; page++){
      const at = pageAt(page);
      assert.deepEqual(lensView(page), rom.subarray(at, at+4096));
    }
    assert.throws(() => lensView(frames));
    setFloor(spec);
    assert.equal(lensView(indexAt(opening)), preview);
  }
  const tiny = cases.at(-1).spec;
  const row = text => ({nights:[{rows:['#########',text,...Array(7).fill('#########')]}]});
  assert.throws(() => planFloor(row('#>.M...O.')), /outside/);
  assert.throws(() => planFloor(row('#>M#O####')), /onnect/);
  assert.throws(() => planFloor({nights:[{rows:Array(9).fill('.........')}]}));
  assert.throws(() => planFloor({nights:[{rows:['#########',...Array(7).fill('#.......#'),'#########']}]}), /35/);
  assert.throws(() => planFloor({nights:[tiny.nights[0], cases[0].spec.nights[0]]}), /wall/i);
  // Exporting a different snapshot must leave the selected preview alone.
  const still = lensView(0);
  assert.equal(sha(await cartridge(cases[0].spec)), cases[0].digest);
  assert.equal(lensView(0), still);
})().catch(error => {console.error(error); process.exitCode = 1});
"""


def specimen(*rows):
    return {
        "title": "LANTERN 4",
        "nights": [
            {
                "name": "LAMP",
                "light": "dawn",
                "music": "effects",
                "rows": ["#########", *rows, *(["#########"] * (8 - len(rows)))],
            }
        ],
    }


class OfflineLens(unittest.TestCase):
    def test_template_contains_only_the_two_static_banks(self):
        raw = gzip.decompress(b64decode(lantern.template()))
        self.assertEqual(len(raw), 2 * BANK)
        self.assertEqual(raw[0x4030:0x4038], MAGIC)
        self.assertEqual(set(raw[0x4040:0x4800]), {255})

    @unittest.skipUnless(shutil.which("node"), "Node is optional")
    def test_all_views_chart_and_no_stale_bytes_after_resize(self):
        major = subprocess.check_output(["node", "-p", "process.versions.node.split('.')[0]"])
        if int(major) < 18:
            self.skipTest("The offline gzip decoder requires Node 18 or later")
        projects = [
            generate("r4", "LIGHTKEEPER", 5),
            specimen("#>.....MW", "#..!...ML", "#...!..MV", "#M......R", "#......O#"),
            specimen("#>MO#####"),
        ]
        cases = []
        for spec in projects:
            maze, _ = parse(spec)
            cases.append(
                {
                    "spec": spec,
                    "walk": maze.walk,
                    "frames": maze.frames,
                    "cells": maze.cells,
                    "digest": sha256(cartridge(spec)).hexdigest(),
                }
            )
        self.assertEqual([case["walk"] for case in cases], [10, 6, 10])
        with TemporaryDirectory() as tmp:
            page = Path(tmp) / "Lantern.html"
            with redirect_stdout(StringIO()):
                lantern.write(page)
            scripts = page.read_text(encoding="utf-8").split("<script>")[1].split("</script>")[0]
            source, entry, _ = scripts.rpartition("init().catch(")
            self.assertTrue(entry)
            script = Path(tmp) / "lens.cjs"
            script.write_text(source + "\n" + CHECK, encoding="utf-8")
            subprocess.run(
                ["node", script], input=json.dumps(cases).encode(), check=True, timeout=60
            )
