"""Check the editable projects, stored graphics and native guide without a compiler."""

import json
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from cabinet.build import ROOT, build, check, signature
from cabinet.remix import remix, series
from cabinet.rules import Board
from cabinet.scenery import COMMON, STEPS, decode, palette, scene
from cabinet.stages import MODES, project
from cabinet.replay import Driver, verify
from cabinet.editor import write
from channel.link import checksums
from io import BytesIO


class Courses(unittest.TestCase):
    def test_inputs_and_fairness(self):
        for m in MODES:
            with self.subTest(mode=m):
                g = project(m)
                stages = g["stages"]
                a = Board(m, stages[0])
                route = a.solve()
                self.assertTrue(route)
                state = a.init
                for cmd in route:
                    state = a.step(state, cmd)
                    self.assertIsNotNone(state)
                self.assertTrue(a.won(state))
                self.assertLessEqual(len(route), stages[0]["limit"])
                s = stages[0]
                s["start"] = s["exit"]
                with self.assertRaisesRegex(ValueError, "stage 1"):
                    check([g])
                self.assertNotEqual(project(m)["stages"][0]["start"], s["start"])

    def test_progression(self):
        for m in MODES:
            g = remix(m, "field")
            self.assertEqual(g, remix(m, "field"))
            lengths = [len(route) for _, _, route in check([g])]
            self.assertTrue(lengths[0] < lengths[1] < lengths[2], (m, lengths))

    def test_series(self):
        for mode in MODES:
            stages = series(mode, 15, "cinder")
            rows = check([stages])
            self.assertEqual(len(rows), 15)
            self.assertEqual(len(set(b.spec["name"] for b, _, _ in rows)), 15)
            costs = [len(path) for _, _, path in rows]
            self.assertEqual(costs, sorted(costs))
            self.assertGreater(costs[-1], costs[0])
        with self.assertRaises(ValueError):
            series("slide", 16)
        self.assertEqual(series("golf"), project("golf"))

    def test_limits(self):
        g = project("vault")
        for wrong in (
            [],
            g,
            [{}],
            [{**g, "title": "BAD!"}],
            [{**g, "stages": []}],
            [{**g, "music": "typo"}],
            [{**g, "stages": [None]}],
            [g] * 6,
        ):
            with self.assertRaises(ValueError):
                check(wrong)
        g["stages"][0]["limit"] = 1
        with self.assertRaisesRegex(ValueError, "No winning route"):
            check([g])

    def test_ice_and_power(self):
        first = project("slide")["stages"][0]
        b = Board("slide", first)
        self.assertTrue(b.won(b.step(b.init, 1)))
        first["terrain"][3] = "~.....~"
        b = Board("slide", first)
        self.assertFalse(b.won(b.step(b.init, 1)))
        s = project("golf")["stages"][0]
        s["terrain"][5] = "~.1...~"
        b = Board("golf", s)
        self.assertIsNone(b.step(b.init, (1, 1)))
        self.assertEqual(b.step(b.init, (1, 2))[0], b.a + 1)
        self.assertEqual(b.step(b.init, (1, 3))[0], b.a + 3)

    @unittest.skipUnless(shutil.which("node"), "Node is optional")
    def test_editor_parity(self):
        games = [project(m) for m in MODES]
        source = (
            (ROOT / "rules.js").read_text()
            + """
const games=JSON.parse(require('fs').readFileSync(0,'utf8'));
const loaded=validateEdits(games,games);
const routes=games.flatMap(g=>g.stages.map(s=>board(g.mode,s).solve()));
const sorted=JSON.parse(JSON.stringify(games,(k,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v));
validateEdits(games,sorted);
const bad=JSON.parse(JSON.stringify(games));
bad[1].stages[1].terrain[0]='.......';
let rejected=false;
try{validateEdits(games,bad)}catch(e){rejected=true}
if(!rejected)throw Error('A changed terrain must be rebaked');
process.stdout.write(JSON.stringify(routes));
"""
        )
        js = subprocess.check_output(
            ["node", "-e", source], input=json.dumps(games).encode(), timeout=30
        )
        self.assertEqual(
            json.loads(js), json.loads(json.dumps([r for _, _, r in check(games)]))
        )


class Cartridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        cls.games = []
        for m in MODES:
            game = project(m)
            game["stages"] = game["stages"][:1]
            cls.games.append(game)
        cls.boards = check(cls.games)
        cls.data = build(cls.boards, cls.root / "cache")

    def test_template(self):
        self.assertEqual(
            signature(), json.loads((ROOT / "runtime.json").read_text())["source"]
        )
        self.assertEqual(len(self.data), 2 * 1024 * 1024)
        copy = bytearray(self.data)
        checksums(copy)
        self.assertEqual(self.data, copy)
        self.assertEqual(self.data, build(self.boards, self.root / "cache"))
        write(self.root / "sample.html", self.data, self.games)
        html = (self.root / "sample.html").read_text()
        for tag in ("__ROM__", "__MODEL__", "__LOGIC__", "__PLAY__"):
            self.assertNotIn(tag, html)
        self.assertIn("Download .gbc", html)

    def test_coordinates(self):
        for i, (b, record, route) in enumerate(self.boards):
            start = 0xC000 + i * 16 * COMMON
            atlas = self.data[start : start + 16 * COMMON]
            self.assertEqual(len(route), self.data[0x9C00 + 128 * i])
            for n in (0, 1, 16, 31, 32, 48, 63):
                addr = 65536 + (i * STEPS + n) * 4096
                view = self.data[addr : addr + 4096]
                self.assertEqual(scene(b.mode, 0, b.spec, n)[1], view[3984:4082])
                image = np.asarray(decode(view, palette(b.mode, 0), atlas))
                self.assertEqual(image.shape, (112, 160, 3))
                self.assertGreater(image.std(), 20)

    def test_replay(self):
        result = verify(self.data, self.boards, self.root, compact=True)
        self.assertEqual(sum(m["label"] == "clear" for m in result.markers), 5)
        self.assertEqual(len(result.pcm), 800 * len(result.frames))

    def test_score_restart(self):
        from pyboy import PyBoy

        def boot(save):
            p = PyBoy(BytesIO(self.data), window="null", ram_file=BytesIO(save))
            p.set_emulation_speed(0)
            p.tick(210, True)
            return p

        def tap(p, key):
            p.button_press(key)
            p.tick(4, True)
            p.button_release(key)
            p.tick(32, True)

        def save(p):
            f = BytesIO()
            p.stop(ram_file=f)
            return f.getvalue()

        def freight(data):
            p = boot(data)
            tap(p, "left")
            tap(p, "select")
            self.assertEqual(p.memory[0xC500], 7)
            self.assertEqual(p.memory[0xC503], 4)
            return p

        blank = bytes([255]) * 8192
        p = freight(blank)
        tap(p, "start")
        tap(p, "right")
        self.assertEqual(p.memory[0xC500], 2)
        raw = save(p)
        self.assertEqual(len(raw), 8192)
        self.assertEqual(raw[:1024], blank[:1024])
        self.assertEqual(raw[1280:], blank[1280:])
        for slot in (0, 128):
            damaged = bytearray(raw)
            damaged[1024 + slot] ^= 1
            p = freight(bytes(damaged))
            self.assertEqual(p.memory[0xC51F], 1)
            p.stop(False)
        p = freight(raw)
        tap(p, "select")
        tap(p, "b")
        self.assertEqual(save(p), raw)
        p = freight(raw)
        tap(p, "select")
        tap(p, "start")
        p = freight(save(p))
        self.assertEqual(p.memory[0xC51F], 0)
        p.stop(False)

    def test_benchmark_and_reel(self):
        from cadence import measure
        from reel import Camera

        rom = self.root / "Test.gbc"
        rom.write_bytes(self.data)
        report = measure(rom, self.root, 1)
        self.assertEqual(report["verified_views"], 128)
        self.assertEqual(report["camera"][0]["frames_per_step"], {2: 120})
        camera = Camera(self.data)
        self.assertEqual(len(camera.capture(self.data)), 900)
        self.assertEqual(len(camera.mix()), 900 * 800 * 4)
        self.assertFalse(rom.with_suffix(".sav").exists())

    def test_coach(self):
        class Guided(Driver):
            def stage(self, n, b, route):
                self.hit("start", 18)
                self.hit("a", 16)
                self.expect(
                    self.m[0xC51C] == 1 and self.m[0xCC00] == len(route), "guide"
                )
                if n == 0:
                    self.hit("right", 18)
                    self.expect(self.m[0xC504] == 0, "ignored off-route step")
                super().stage(n, b, route)

        run = Guided(self.data)
        run.compact = True
        run.featured = []
        try:
            run.run(self.boards)
        finally:
            run.gb.stop(False)


if __name__ == "__main__":
    unittest.main()
