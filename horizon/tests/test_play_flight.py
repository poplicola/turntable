"""Flightway integration with the optional full workshop and desktop player."""

import gzip
import re
import unittest
from argparse import Namespace
from base64 import b64decode
from contextlib import redirect_stdout
from copy import deepcopy
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import lab_design
import lab_flight
import playlab
from fieldwork import evidence, read


@unittest.skipUnless(find_spec("firmament") and find_spec("instruments"), "Flightway kit")
class Flights(unittest.TestCase):
    def test_geometry_preserves_early_flight_and_authored_route(self):
        from firmament.routes import check, generate

        data = generate("142")
        for focus in ("lesson", "harder", "gentler", "recovery"):
            with self.subTest(focus=focus):
                spec = deepcopy(data)
                plan = lab_design.assess("flightway", spec, focus)
                index = plan["stage"] - 1
                course = spec["routes"][index]
                run = lab_flight.inspect(course)["forecast"]
                edit = lab_flight.propose(spec, run, plan)
                check(spec)
                self.assertEqual(edit["predicted_early"]["missed"], [])
                late = edit["predicted_late"]
                if focus == "harder":
                    self.assertLess(late["score"], run["score"])
                elif focus in ("gentler", "recovery"):
                    self.assertLess(set(late["missed"]), set(run["missed"]))
                else:
                    self.assertIsNotNone(edit["motif"])
                old = data["routes"][index]
                self.assertEqual(course["gates"][0], old["gates"][0])
                self.assertEqual(course["gates"][-1], old["gates"][-1])
                for key in ("name", "light", "music", "radius", "speed", "need"):
                    self.assertEqual(course[key], old[key])
                self.assertEqual(
                    [r["bend"] for r in course["gates"]], [r["bend"] for r in old["gates"]]
                )
                course["gates"] = deepcopy(old["gates"])
                self.assertEqual(spec, data)

    def test_review_and_rebuild_actual_flight(self):
        from firmament import run

        with (
            TemporaryDirectory() as tmp,
            redirect_stdout(StringIO()),
            patch("lab_capture.shutil.which", return_value=None),
        ):
            root = Path(tmp)
            source = root / "flight"
            rom = run(
                Namespace(
                    cmd="flightway",
                    folder=source,
                    seed="142",
                    title="TEST FLIGHT",
                    no_play=False,
                )
            )
            proof = evidence(rom)
            self.assertEqual(proof["kind"], "flightway")
            self.assertEqual(len(proof["rows"]), 3)
            session = playlab.iterate(source, root / "pair", None, None, None, "harder")
            for game, record in zip(("Current", "Revision"), session["runs"], strict=True):
                self.assertFalse(record["early"]["missed"])
                marks = {m["name"] for m in record["take"]["marks"]}
                for note in record["corrections"]:
                    self.assertTrue(note["recovered"])
                    self.assertIn(note["first"], marks)
                    self.assertIn(note["second"], marks)
                self.assertEqual(len(record["corrections"]), len(record["missed"]))
                self.assertEqual(len(record["gates"]), record["measures"]["Rings"])
                self.assertEqual(record["points"], record["awards"][-1])
                self.assertEqual(record["score"] + len(record["missed"]), len(record["gates"]))
                out = root / "pair" / game / "builds/run-001/design"
                scenes = read(out / "review.json")["scenes"]
                self.assertEqual(len(scenes), 3)
                for scene in scenes:
                    self.assertTrue((out / scene["file"]).is_file())
                    self.assertEqual(len(scene["stills"]), 4)
            self.assertLess(session["runs"][1]["score"], session["runs"][0]["score"])
            if (Path(playlab.__file__).parent / "consolekit").is_dir():
                packet = root / "pair/comparison/judge"
                for label in "AB":
                    html = (packet / label / "Play.html").read_text()
                    self.assertIn("<title>Game " + label, html)
                    self.assertNotIn(str(root), html)
                    encoded = re.search(r"Blob\(\[decode\('([a-zA-Z0-9+/=]+)'\)", html)[1]
                    self.assertEqual(
                        gzip.decompress(b64decode(encoded)),
                        (packet / label / "Game.gbc").read_bytes(),
                    )
