"""Run from the kit with Python 3.12 and the workshop dependencies."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import json
import shutil
from maker import make, expand
from islands import inspect_campaign, verify_header
from orbit128 import kernel
from workshop import next_build, cartridge_filename

KIT = Path(__file__).resolve().parents[1]


def contents(folder):
    return {str(f.relative_to(folder)): f.read_bytes() for f in folder.rglob("*.json")}


def check(folder):
    return inspect_campaign(sorted(folder.glob("*.json")))[1]


class Campaign(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.maps = self.root / "maps"
        shutil.copytree(KIT / "islands", self.maps)

    def edit(self, name, **changes):
        file = self.maps / name
        obj = json.loads(file.read_text())
        obj.update(changes)
        file.write_text(json.dumps(obj))

    def test_linked_source(self):
        self.assertEqual(
            kernel.runtime_sha(),
            json.loads((KIT / "island-runtime.json").read_text())["runtime"],
        )

    def test_bad_header(self):
        with self.assertRaisesRegex(ValueError, "MiB"):
            verify_header(bytes(128))

    def test_highwater(self):
        rows = check(self.maps)
        self.assertEqual(len(rows), 15)
        self.assertTrue(rows[2]["rides"])
        self.assertEqual([rows[i]["shots"] for i in (4, 9)], [4, 5])
        self.assertEqual(rows[14]["course"]["height"], "HLHLH")
        self.assertEqual(rows[13]["moves"], 42)

    def test_broken_camera(self):
        self.edit("3.json", cinema=None)
        with self.assertRaisesRegex(ValueError, "3.json.*cinema"):
            check(self.maps)

    def test_different_terrain(self):
        self.edit("night/1.json", colors={"grass": "#ffff00"})
        with self.assertRaisesRegex(ValueError, "colors|colour|color"):
            check(self.maps)

    def test_broken_tram(self):
        self.edit("3.json", tram=[[7, 8], [6, 5]])
        with self.assertRaises(ValueError):
            check(self.maps)

    def test_bad_ring(self):
        self.edit("sky/4.json", facing="NNXW")
        with self.assertRaisesRegex(ValueError, "facing"):
            check(self.maps)

    def test_bad_attack(self):
        self.edit("5.json", encounter={"wyrm": dict(directions="NE", frames=[80, 85])})
        with self.assertRaisesRegex(ValueError, "deadline"):
            check(self.maps)

    def test_day_only(self):
        (self.maps / "sky").rename(self.maps / "extra")
        (self.maps / "night").rename(self.maps / "dark")
        self.assertEqual(len(check(self.maps)), 5)

    def test_missing_chart(self):
        (self.maps / "night/2.json").rename(self.root / "night.json")
        with self.assertRaisesRegex(ValueError, "night file"):
            check(self.maps)

    def test_seeded_progression(self):
        for seed in [17, 1002, 1007, 2112]:
            small = self.root / f"new{seed}"
            rows = make(small, seed, "BAY")
            for i in (0, 5, 10):
                values = [d["moves"] for d in rows[i : i + 5]]
                self.assertTrue(all(a < b for a, b in zip(values, values[1:])), values)
            self.assertTrue(
                all(rows[i]["moves"] < rows[i + 5]["moves"] for i in range(5))
            )
            reroll = self.root / f"again{seed}"
            make(reroll, seed, "BAY")
            self.assertEqual(contents(small), contents(reroll))

    def test_grow_edited_maps(self):
        small = self.root / "start"
        make(small, 123, "TINY", 2)
        board = small / "1.json"
        board.write_text(board.read_text().replace("TINY", "EDITED"))
        before = contents(small)
        prev = small
        for n in [3, 4, 5]:
            grown = expand(prev, self.root / f"longer{n}", 104, n)
            self.assertEqual(len(check(grown)), 3 * n)
            for name, payload in before.items():
                self.assertEqual(
                    (grown / name.replace("2.json", f"{n}.json")).read_bytes(), payload
                )
            prev = grown
        self.assertEqual(contents(small), before)
        with self.assertRaises(ValueError):
            expand(small, small, 2, 4)
        with self.assertRaises(ValueError):
            expand(prev, self.root / "too many", 2, 5)

    def test_save_names(self):
        original = cartridge_filename("MY BAY", 2, "abcdaaaa")
        self.assertEqual(original, "My-Bay-2-Isles-abcdaaaa.gbc")
        self.assertNotEqual(original, cartridge_filename("MY BAY", 5, "abcdaaaa"))
        self.assertNotEqual(original, cartridge_filename("MY BAY", 2, "deadbeef"))

    def test_keep_previous_runs(self):
        old = next_build(self.root)
        f = old / "note"
        f.write_text("mine")
        self.assertNotEqual(next_build(self.root), old)
        self.assertEqual(f.read_text(), "mine")
