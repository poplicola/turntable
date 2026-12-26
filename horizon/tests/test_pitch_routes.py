"""Keep unusual island ideas intact and send only explicit genres to a second builder."""

import unittest
from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from cabinet.remix import series
from cabinet.stages import MODES, NAMES
from fieldwork import digest, evidence, read
from pitch_routes import choose, plan
from playtest import install
from workshop import main


def draft(premise, *flags):
    parser = ArgumentParser()
    install(parser.add_subparsers(dest="cmd"))
    return plan(parser.parse_args(["pitch", premise, *flags]))


class ChoiceTests(unittest.TestCase):
    def test_keep_an_adventure(self):
        for text, arc in [
            ("A cloud post office", "post"),
            ("A lunar train", "rail"),
            ("A hot volcano", "forge"),
            ("An alpine detective", "case"),
            ("A lighthouse keeper with a flying part", "beacon"),
            ("A lighthouse and a golf cart", "beacon"),
            ("A lighthouse without a boat race", "beacon"),
            ('A lunar train called "Echo Vault"', "rail"),
        ]:
            with self.subTest(premise=text):
                mode, _, brief = draft(text)
                self.assertEqual((mode, brief["arc"]), ("island", arc))
        self.assertEqual(draft("A lighthouse keeper with a flying part")[2]["voyages"], 3)

    def test_explicit_requests(self):
        for text, mode, count in [
            ("A speedboat race", "race", 3),
            ("Three courses of boat racing", "race", 3),
            ("Seven holes of mini golf", "golf", 7),
            ("A 12-hole mini-golf game", "golf", 12),
            ("Turn-based tactics", "tactics", 3),
            ("A ring flight game with just one level", "flight", 1),
            ("A stealth puzzle with fifteen stages", "vault", 15),
            ("Push crates on ice", "slide", 3),
            ("A Pocket Worlds gallery", "gallery", 15),
            ("Pocket Worlds. Five games, 3 stages each.", "gallery", 15),
        ]:
            with self.subTest(premise=text):
                chosen, _, brief = draft(text)
                self.assertEqual((chosen, brief["missions"]), (mode, count))
        for mode, name in zip(MODES, NAMES, strict=True):
            self.assertEqual(choose(name), mode)
            self.assertEqual(choose("Pocket Worlds " + mode), mode)
            for n in range(1, 16):
                self.assertEqual(draft(f"{name}, {n} stages")[2]["missions"], n)

    def test_board_titles(self):
        for mode in MODES:
            game, folder, brief = draft(
                "A short challenge", "--game", mode, "--title", "  Cold    Start 9  "
            )
            self.assertEqual(
                (game, folder, brief["title"]), (mode, Path("Cold-Start-9"), "COLD START 9")
            )
        self.assertEqual(draft('A golf game called "Echo Vault"')[0], "golf")
        self.assertEqual(draft("A stealth puzzle named “Field Nine”")[2]["title"], "FIELD NINE")
        self.assertEqual(
            draft('A golf game called "Echo Vault"', "--title", "Choice")[2]["title"], "CHOICE"
        )
        for title in ("", "   ", "BELOW!", "A" * 17):
            with self.assertRaises(ValueError):
                draft("Push crates on ice", "--title", title)

    def test_conflicts_and_overrides(self):
        mixed = "A golf game and a boat race"
        with self.assertRaisesRegex(ValueError, "--game"):
            choose(mixed)
        with self.assertRaisesRegex(ValueError, "--game"):
            choose("An island adventure with a boat race")
        self.assertEqual(
            draft(mixed, "--game", "golf", "--count", "4", "--seed", "spring")[2]["seed"], "spring"
        )
        self.assertEqual(draft(mixed, "--game", "race", "--seed", "17")[2]["seed"], 17)
        self.assertEqual(
            draft("A boat race", "--game", "island", "--arc", "frost")[2]["arc"], "frost"
        )
        self.assertEqual(draft("A moonlit putting green", "--game", "golf")[2]["missions"], 3)

    def test_incompatible_flags_or_counts_fail_early(self):
        cases = [
            ("Mini golf with two holes", "--count", "3"),
            ("a boat race", "--seed", "spring"),
            ("a lunar train", "--seed", "spring"),
            ("Mini golf", "--maps-only"),
            ("a boat race", "--pace", "gentle"),
            ("A boat race", "--title", "MOUNTAIN"),
            ("a flight game", "--arc", "rail"),
            ("A Pocket Worlds gallery", "--count", "10"),
            ("a boat race", "--missions", "0"),
        ]
        for text in [
            "A four-course speedboat race",
            "A seven-mission lighthouse game",
            "Golf, 16 holes",
            "Golf, eighteen holes",
            "A golf game with zero levels",
            "A golf game with thirty-two levels",
            "Push crates on ice with -3 boards",
            "A 2.5-stage golf puzzle",
            "A Pocket Worlds gallery of two games",
            "Pocket Worlds with 4 stages per game",
            'A Pocket Worlds gallery called "Cove"',
            "A speedboat race with no music",
        ]:
            cases.append((text,))
        for case in cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                draft(*case)


class PitchPlayTests(unittest.TestCase):
    def test_single_game_title_matches_the_native_builder(self):
        import arcade

        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            root = Path(d)
            a = root / "First"
            b = root / "Direct"
            main(
                [
                    "pitch",
                    'A ring flight game called "Stellar Route 99"',
                    "--seed",
                    "855",
                    "-o",
                    str(a),
                ]
            )
            args = arcade.parser().parse_args(
                [
                    "new",
                    "flight",
                    "--title",
                    "stellar route 99",
                    "--seed",
                    "855",
                    "--no-video",
                    "-o",
                    str(b),
                ]
            )
            arcade.run(args)
            self.assertEqual(read(a / "project.json")[0]["title"], "STELLAR ROUTE 99")
            self.assertEqual(read(a / "project.json"), read(b / "project.json"))
            self.assertEqual(evidence(a)["sha256"], evidence(b)["sha256"])
            rom = evidence(a)["rom"].read_bytes()
            self.assertEqual(rom[308:323], b"STELLAR ROUTE 9")
            self.assertIn(b"STELLAR ROUTE 99", rom)
            args.out = root / "Invalid"
            args.title = "bad?"
            with self.assertRaises(ValueError):
                arcade.run(args)
            self.assertFalse(args.out.exists())

    def test_seeded_boards_and_gentler_rematch(self):
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            project = Path(d) / "First draft"
            main(["pitch", "Four holes of mini golf", "--seed", "spring", "-o", str(project)])
            game = evidence(project)
            self.assertEqual(game["kind"], "pocket")
            self.assertEqual(read(project / "project.json"), [series("golf", 4, "spring")])
            self.assertEqual(len(read(project / "design/review.json")["scenes"]), 4)
            self.assertTrue((project / "Boards.html").is_file())
            self.assertEqual(read(project / "prompt.json")["missions"], 4)
            other = Path(d) / "Second"
            main(["revise", str(project), "--focus", "gentler", "-o", str(other)])
            revision = evidence(other)
            self.assertNotEqual(revision["sha256"], game["sha256"])
            self.assertEqual(digest(game["rom"]), game["sha256"])
            self.assertTrue((other / "comparison/judge/Judge.html").is_file())
            self.assertEqual(len(revision["rows"]), 4)
            for changed, old in zip(revision["rows"], game["rows"], strict=True):
                self.assertGreater(changed["limit"], old["limit"])
                self.assertEqual(changed["route"], old["route"])

    def test_boat_race_includes_course_editor_and_review(self):
        from channel.course import defaults

        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            project = Path(d) / "River"
            main(["pitch", "A boat race", "--seed", "141", "-o", str(project)])
            game = evidence(project)
            self.assertEqual(game["kind"], "race")
            self.assertEqual(len(read(game["root"] / "design/review.json")["scenes"]), 3)
            self.assertTrue((game["root"] / "Water Race.html").is_file())
            for course, spec in zip(read(project / "courses.json"), defaults(141), strict=True):
                for key, value in spec.items():
                    if key != "music":
                        self.assertEqual(course[key], value)
