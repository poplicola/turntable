"""Player-facing checks from a premise through two ROMs and a blind vote."""

import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from fieldwork import digest, evidence, inline, read, resolve, write
from jury import QUESTIONS, blind, verdict
from orbit128 import world
from pitch import ARCS, TRIPS, author, parse
from variant import FOCUS, adjust, revise, source_maps
from workshop import main


class BriefTests(unittest.TestCase):
    def test_read_prompt(self):
        b = parse('A gentle ten-level game called "Sea Ward" about a lighthouse. No boss.')
        self.assertEqual(b["title"], "SEA WARD")
        self.assertEqual(b["arc"], "beacon")
        self.assertEqual(
            (b["pace"], b["missions"], b["islands"], b["voyages"]), ("gentle", 10, 5, 2)
        )
        self.assertFalse(b["boss"])
        self.assertEqual(parse("6 stages of flight")["voyages"], 3)
        self.assertEqual(parse("hard mining challenge, no music")["sound"], "effects")
        self.assertEqual(parse("a silent orchard")["arc"], "garden")
        self.assertFalse(parse("a cozy orchard")["boss"])
        self.assertTrue(parse("cozy orchard with a boss")["boss"])
        for missions, (count, trips) in TRIPS.items():
            self.assertEqual(missions, count * trips)
            self.assertEqual(parse(f"{missions} missions")["missions"], missions)
        for prompt in (
            "",
            "seven missions",
            "0 levels",
            'called "../Bad"',
            'called "A TITLE THAT IS MUCH TOO LONG"',
        ):
            with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                parse(prompt)

    def test_authored_routes(self):
        with TemporaryDirectory() as d:
            for arc in ARCS:
                b = parse("Ten missions with a boss", arc=arc, seed=855)
                maps = author(Path(d) / arc, b)
                files = source_maps(maps)
                self.assertEqual(len(files), 10)
                opening = files["1.json"]
                early = files["2.json"]
                self.assertIn(ARCS[arc]["noun"], opening["story"]["intro"][0])
                self.assertIn("tram", files["3.json"])
                self.assertIn("storm", files["4.json"]["encounter"])
                self.assertIn("wyrm", files["5.json"]["encounter"])
                self.assertEqual(len(files["night/5.json"]["story"]["ending"]), 3)
                self.assertEqual(world.cells(opening).count("*"), 2)
                for i in range(1, 6):
                    self.assertTrue(world.validate(files[f"{i}.json"]))
                if arc == "beacon":
                    self.assertTrue(early["tides"])
                    self.assertEqual(
                        "".join(
                            files[f"{i}.json"]["story"]["ending"][0][0][0] for i in range(1, 6)
                        ),
                        "LIGHT",
                    )
                if arc == "garden":
                    self.assertEqual(early["rule"], "gather")
                if arc == "forge":
                    self.assertEqual(early["frequency"], "AB")
                if arc == "frost":
                    self.assertEqual(early["frequency"], "NE")

    def test_distinct_defaults(self):
        prompts = {
            "a cloud post office": ("post", 9, "meadow"),
            "a lunar train": ("rail", 6, "orbit"),
            "a hot volcano": ("forge", 8, "ember"),
            "an alpine detective": ("case", 8, "frost"),
        }
        with TemporaryDirectory() as d:
            for text, (arc, count, theme) in prompts.items():
                b = parse(text)
                self.assertEqual((b["arc"], b["missions"]), (arc, count))
                maps = source_maps(author(Path(d) / arc, b))
                self.assertEqual(maps["1.json"]["theme"], theme)
                if arc == "rail":
                    self.assertIn("tram", maps["2.json"])
                    self.assertIn("seconds", maps["night/3.json"])
                if arc == "post":
                    self.assertIn("sky/3.json", maps)
                    self.assertEqual(maps["3.json"]["rule"], "ferry")
                if arc == "case":
                    self.assertEqual(maps["4.json"]["rule"], "gather")
                    self.assertEqual(maps["4.json"]["frequency"], "SEEN")
                if arc == "forge":
                    self.assertIn("wyrm", maps["4.json"]["encounter"])

    def test_all_full_campaigns_fit_chart(self):
        import chart

        budget = len(chart.compress(chart.chart()[0])[0])
        with TemporaryDirectory() as d:
            for arc in ARCS:
                maps = author(Path(d) / arc, parse("five missions", seed=855, arc=arc))
                scenes = [read(f)["scenery"] for f in sorted(maps.glob("*.json"))]
                icons = [
                    chart.ICONS.index(n) if n in chart.ICONS else i for i, n in enumerate(scenes)
                ]
                self.assertLessEqual(
                    len(chart.compress(chart.chart(chart.PORTS[5], icons)[0])[0]), budget, arc
                )

    def test_source_files_are_reproducible_and_kept(self):
        with TemporaryDirectory() as d:
            path = Path(d) / "made"
            b = parse("an icy rescue, no combat, no music. Four levels.", seed=0)
            files = source_maps(author(path, b))
            other = source_maps(author(Path(d) / "again", b))
            self.assertEqual(files, other)
            with self.assertRaises(FileExistsError):
                author(path, b)
            self.assertEqual(files, source_maps(path / "maps"))
            self.assertFalse(files["4.json"].get("encounter"))
            self.assertTrue(files["4.json"]["frequency"])
            self.assertTrue(all(w["music"] == "effects" for w in files.values()))

    def test_inline_data_cannot_close_script(self):
        self.assertNotIn("<", inline({"name": "</script><script>alert(1)</script>"}))


class PlaytestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.game = cls.root / "First"
        cls.alternative = cls.root / "Second"
        with redirect_stdout(StringIO()) as transcript:
            main(
                [
                    "pitch",
                    "A lighthouse keeper. Two missions.",
                    "--seed",
                    "855",
                    "-o",
                    str(cls.game),
                ]
            )
            cls.a = evidence(cls.game)
            name = read(cls.a["root"] / "design/review.json")["scenes"][0]["name"]
            cls.note = cls.root / "note.json"
            write(
                cls.note,
                {
                    "sha256": cls.a["sha256"],
                    "scene": name,
                    "observed": "Fixture",
                    "change": "Help",
                },
            )
            main(
                [
                    "revise",
                    str(cls.game),
                    "--focus",
                    "teach",
                    "--note",
                    str(cls.note),
                    "-o",
                    str(cls.alternative),
                ]
            )
        cls.transcript = transcript.getvalue()
        cls.b = evidence(cls.alternative)
        cls.packet = cls.alternative / "comparison"
        cls.judge = cls.packet / "judge"
        cls.key = read(cls.packet / "key.json")

    def test_review_and_guide(self):
        for proof in self.a, self.b:
            build = proof["root"]
            self.assertEqual(resolve(build), proof["rom"])
            self.assertEqual(len(proof["audio"]), 2)
            review = read(build / "design/review.json")
            self.assertEqual(review["sha256"], digest(proof["rom"]))
            self.assertEqual(len(review["scenes"]), 2)
            for s in review["scenes"]:
                self.assertTrue((build / "design" / s["file"]).is_file())
                for frame in s["stills"]:
                    self.assertTrue((build / "design" / frame["file"]).is_file())
            for page in [build / "Play.html", build / "design/Review.html"]:
                self.assertNotIn("/*DATA*/", page.read_text())
                self.assertNotIn("/*STYLE*/", page.read_text())
            self.assertIn(proof["rom"].name, (build / "Play.html").read_text())

    def test_controlled_revision(self):
        self.assertNotEqual(self.a["sha256"], self.b["sha256"])
        self.assertIn("Reusing 2 rendered islands", self.transcript)
        one = read(self.game / "maps/1.json")["story"]["intro"]
        two = read(self.alternative / "maps/1.json")["story"]["intro"]
        self.assertEqual(one[0], "GET 2 LAMPS TO EXIT")
        self.assertRegex(one[1], r"^HOLD A OR WALK (UP|DOWN|LEFT|RIGHT)$")
        self.assertEqual(two, ["2 LAMPS THEN EXIT", f"WALK {one[1].split()[-1]} OR HOLD A"])
        report = read(self.alternative / "revision.json")
        self.assertEqual(report["changes"], ["1.json"])
        self.assertEqual(report["note"], read(self.note))
        for option in FOCUS:
            files = source_maps(self.game / "maps")
            brief = read(self.game / "brief.json")
            self.assertTrue(adjust(files, brief, option))
            for value in files.values():
                world.validate(value)
        with self.assertRaises(FileExistsError):
            revise(self.game, self.alternative, "teach")
        with self.assertRaisesRegex(ValueError, "note"):
            revise(self.alternative, self.root / "unrelated", "opening", self.note)
        self.assertFalse((self.root / "unrelated").exists())

    def test_only_public_artifacts(self):
        self.assertFalse((self.judge / "key.json").exists())
        self.assertNotIn(self.a["rom"].name, (self.judge / "Judge.html").read_text())
        self.assertNotIn(self.b["rom"].name, (self.judge / "Judge.html").read_text())
        self.assertEqual({d["input"] for d in self.key["entries"].values()}, {1, 2})
        for letter in "AB":
            source = self.key["entries"][letter]
            self.assertEqual(digest(self.judge / letter / "Game.gbc"), source["sha256"])
            self.assertTrue((self.judge / letter / "0.wav").exists())
            self.assertTrue((self.judge / letter / "0-start.png").exists())
        with self.assertRaisesRegex(ValueError, "same game"):
            blind(self.game, self.game, self.root / "duplicate")

    def test_tally(self):
        # Synthetic ballots exercise parsing only. A human or independent judge supplies real ones.
        with TemporaryDirectory() as d:
            paths = []
            for k, pick in enumerate(["A", "B", "A"]):
                v = read(self.judge / "Ballot.json")
                v.update(
                    choices={q: pick for q in QUESTIONS},
                    pick=pick,
                    evidence={"A": "Fixture a", "B": "Fixture b"},
                    next=f"Test {k}",
                )
                p = Path(d) / f"{k}.json"
                write(p, v)
                paths.append(p)
            self.assertIsNone(verdict(self.packet, paths[:2])["winner_input"])
            self.assertEqual(
                verdict(self.packet, paths)["winner_input"], self.key["entries"]["A"]["input"]
            )
            with self.assertRaisesRegex(ValueError, "already"):
                verdict(self.packet, paths * 2)
            for bad in (
                {"id": "other"},
                {"pick": ""},
                {"evidence": {"A": " "}},
                {"choices": {q: "Not tested" for q in QUESTIONS}},
            ):
                write(paths[-1], {**v, **bad})
                with self.assertRaises(ValueError):
                    verdict(self.packet, paths)

    def test_modified_packet(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "judge").mkdir()
            write(root / "key.json", self.key)
            with self.assertRaisesRegex(ValueError, "changed"):
                verdict(root, [])


class ArcadeAndRaceTests(unittest.TestCase):
    def test_race_revision(self):
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            a = Path(d) / "River"
            b = Path(d) / "Harbor"
            main(["race", str(a), "--seed", "74"])
            original = read(a / "courses.json")
            main(["revise", str(a), "--focus", "gentler", "-o", str(b)])
            changed = read(b / "courses.json")
            self.assertEqual(read(a / "courses.json"), original)
            self.assertLess(changed[0]["need"], original[0]["need"])
            self.assertTrue((b / "comparison/judge/A/0-start.png").is_file())
            self.assertEqual(len(evidence(b)["rows"]), 3)

    @unittest.skipUnless(
        (Path(__file__).resolve().parents[1] / "arcade.py").is_file(),
        "Pocket Worlds kit not installed",
    )
    def test_pocket_revision(self):
        import wave

        import arcade

        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            a = Path(d) / "Spring"
            b = Path(d) / "Summer"
            flags = [
                "new",
                "golf",
                "--seed",
                "spring",
                "--no-video",
                "-o",
                str(a),
                "--cache",
                str(Path(d) / "cache"),
            ]
            arcade.run(arcade.parser().parse_args(flags))
            original = read(a / "project.json")
            main(["revise", str(a), "--focus", "tighter", "-o", str(b)])
            self.assertEqual(read(a / "project.json"), original)
            self.assertTrue((b / "comparison/judge/A/0-start.png").is_file())
            result = evidence(b)
            self.assertEqual(len(result["rows"]), 3)
            for i, r in enumerate(result["rows"]):
                self.assertGreaterEqual(r["limit"], len(r["route"]))
                self.assertLessEqual(r["limit"], original[0]["stages"][i]["limit"])
                with wave.open(str(b / "design" / f"{i + 1:02d}.wav")) as sound:
                    self.assertEqual(sound.getnframes(), (r["end"] - r["start"]) * 400)
            changed = b / "project.json"
            changed.write_text(changed.read_text() + " ")
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                main(["revise", str(b), "--focus", "gentler", "-o", str(Path(d) / "Fall")])
            self.assertFalse((Path(d) / "Fall").exists())


if __name__ == "__main__":
    unittest.main()
