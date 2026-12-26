"""Linked menu budgets, the local guide, and a customized opening."""

import base64
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import postcards
from fieldwork import evidence, first_task, read, write
from islands import B, verify_header
from pitch import ARCS, author, parse
from variant import adjust, source_maps
from workshop import main


class MenuTests(unittest.TestCase):
    def test_each_layout_fits_both_cartridge_sizes(self):
        template = read(Path(__file__).resolve().parents[1] / "island-runtime.json")
        with TemporaryDirectory() as d:
            root = Path(d)
            paths = [root / "maps" / f"{i}.json" for i in range(1, 6)]
            for count in range(2, 6):
                core = template["compact"] if count == 2 else template
                stock = bytearray(256 * B)
                for index, data in core["aux"].items():
                    n = int(index)
                    stock[n * B : (n + 1) * B] = base64.b64decode(data)
                for arc in ARCS:
                    with self.subTest(arc=arc, islands=count):
                        write(
                            root / "brief.json",
                            {
                                "arc": arc,
                                "missions": count,
                                "islands": count,
                                "voyages": 1,
                                "boss": False,
                            },
                        )
                        rom = stock.copy()
                        self.assertEqual(postcards.install(rom, B, paths[:count]), arc != "beacon")
                        self.assertEqual(len(rom), len(stock))
                        self.assertIn(
                            postcards.HEADLINES[arc][0].encode() + b"\0", rom[250 * B : 251 * B]
                        )
                        self.assertNotIn(b"START TO SAIL", rom[251 * B : 252 * B])
                        if arc != "beacon":
                            self.assertIn(postcards.icon(arc), rom[250 * B : 251 * B])

    def test_plain_maps_do_not_change(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            boards = [root / "maps" / "1.json", root / "maps" / "2.json"]
            rom = bytearray(256 * B)
            for brief in (None, {}, {"arc": "rail"}, []):
                if brief is not None:
                    write(root / "brief.json", brief)
                self.assertFalse(postcards.install(rom, B, boards))
                self.assertEqual(rom, bytearray(256 * B))

    def test_guide_rules(self):
        w = {"map": ["@****>"]}
        self.assertIn("4 pickups in any order", first_task(w))
        self.assertIn("4 pickups in order", first_task({**w, "rule": "sequence"}))
        self.assertIn("one at a time", first_task({**w, "rule": "ferry"}))
        self.assertIn("4 rings", first_task({**w, "encounter": {"storm": {}}}))

    def test_teaching_removes_old_gate_stop(self):
        with TemporaryDirectory() as d:
            brief = parse("Lunar train. Two missions.")
            files = source_maps(author(Path(d) / "Rail", brief))
            instructions = files["1.json"]["story"]["signals"]
            self.assertEqual(len(instructions), 1)
            instructions.append(["GATE OPEN", "FOLLOW THE ARROW"])
            adjust(files, brief, "teach")
            self.assertEqual(len(instructions), 1)

    def test_guide_after_edit(self):
        with TemporaryDirectory() as d:
            project = Path(d) / "Rail"
            maps = author(project, parse("A lunar train. Two levels.", seed=855))
            first = maps / "1.json"
            w = read(first)
            w["rule"] = "gather"
            lines = "".join(w["map"]).replace("=", "*", 1)
            w["map"] = [lines[i : i + 15] for i in range(0, len(lines), 15)]
            w["story"]["intro"][0] = "GET 3 PASSES"
            write(first, w)
            with redirect_stdout(StringIO()):
                main(["build", str(maps)])
            proof = evidence(project)
            cart = proof["rom"].read_bytes()
            verify_header(cart)
            self.assertNotIn(b"THE FLEET RETURNS", cart)
            self.assertIn(b"THE LINE REOPENS", cart)
            page = (proof["root"] / "Play.html").read_text()
            spec = json.loads(page.split("const build=", 1)[1].split(";\n", 1)[0])
            self.assertIn("3 passes in any order", spec["goal"])
            self.assertEqual(len(spec["code"]), 2)
