from argparse import ArgumentParser
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import unittest

from pitch_routes import choose, plan
from playtest import install
from workshop import main


class Brief(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(choose("Flightway"), "flightway")
        self.assertEqual(choose("A low-altitude flight game"), "flightway")
        self.assertEqual(choose("Fly a plane over a river"), "flightway")
        self.assertEqual(choose("A puzzle about flying through rings"), "flight")
        self.assertEqual(choose("A connected island quest"), "quest")
        self.assertEqual(choose("A lighthouse without a branching quest"), "island")
        self.assertEqual(choose("A plane called “Kitefall”"), "island")
        self.assertEqual(choose("A first-person dungeon over three nights"), "depths")

    def test_brief_limits(self):
        p = ArgumentParser()
        install(p.add_subparsers(dest="cmd"))
        for s in [
            "Flightway with seven routes",
            "A connected quest with one island",
            "A connected quest with six islands",
        ]:
            with self.assertRaises(ValueError):
                plan(p.parse_args(["pitch", s]))
        with TemporaryDirectory() as d:
            dst = Path(d) / "Flight"
            main(
                [
                    "pitch",
                    "A silent 3D flight game with six routes called “TIDE”",
                    "--maps-only",
                    "-o",
                    str(dst),
                ]
            )
            spec = json.loads((dst / "flightway.json").read_bytes())
            self.assertEqual(spec["title"], "TIDE")
            self.assertEqual(len(spec["routes"]), 6)
            self.assertTrue(all(r["music"] == "off" for r in spec["routes"]))
            self.assertFalse(list(dst.rglob("*.gbc")))
            dst = Path(d) / "Quest"
            main(
                [
                    "pitch",
                    "A branching island quest on two islands. Effects only.",
                    "--maps-only",
                    "-o",
                    str(dst),
                ]
            )
            self.assertTrue((dst / "maps/quest/story.json").is_file())
            self.assertEqual(len(list((dst / "maps").glob("*.json"))), 2)
            for f in (dst / "maps").rglob("[1-5].json"):
                self.assertEqual(json.loads(f.read_bytes())["music"], "effects")
