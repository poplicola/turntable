"""Rebuild a blind pick from test fixtures. Synthetic ballots never leave the test folder."""

import json
import unittest
import wave
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cabinet.remix import series
from cabinet.rules import Board
from fieldwork import digest, read, resolve, write
from jury import verdict
from play_probes import challenge, edit_board, first_contact, recovery
from playlab import choose
from workshop import main


class PlaylabTests(unittest.TestCase):
    def test_every_board_keeps_par_and_identity(self):
        for mode in ("golf", "vault", "flight", "slide", "tactics"):
            with self.subTest(mode=mode):
                data = [series(mode, 1, "spring")]
                before = deepcopy(data)
                stage = data[0]["stages"][0]
                board = Board(mode, stage)
                plan = challenge("pocket", data, 1)
                path = recovery(board, plan["prefix"])
                par = len(board.solve())
                run = {
                    "par": par,
                    "first": first_contact(board, path),
                    "moves": len(path),
                    "clear": len(path) <= stage["limit"],
                    "route": path,
                }
                edit_board(data, run, plan)
                self.assertNotEqual(data, before)
                self.assertEqual(len(Board(mode, stage).solve()), par)
                for key in ("music", "terrain", "start", "name"):
                    self.assertEqual(stage[key], before[0]["stages"][0][key])

    def test_offline_pair_and_rebuild(self):
        with (
            TemporaryDirectory() as tmp,
            redirect_stdout(StringIO()),
            patch("lab_capture.shutil.which", return_value=None),
        ):
            root = Path(tmp)
            game, pair = root / "game", root / "pair"
            main(["pitch", "A golf game", "--seed", "74", "--count", "1", "-o", str(game)])
            original = digest(resolve(game))
            paths = set(game.rglob("*"))
            with redirect_stdout(StringIO()) as assessment:
                main(["assess", str(game), "--json"])
            self.assertEqual(set(game.rglob("*")), paths)
            self.assertEqual(json.loads(assessment.getvalue())["stage"], 1)
            main(["iterate", str(game), "-o", str(pair)])
            self.assertEqual(digest(resolve(game)), original)
            session = read(pair / "session.json")
            self.assertEqual(session["runs"][0]["sha256"], original)
            self.assertNotEqual(session["runs"][1]["sha256"], original)
            case = pair / "comparison"
            judge = case / "judge"
            self.assertFalse((judge / "key.json").exists())
            html = (judge / "Compare.html").read_text()
            self.assertNotIn(original, html)
            self.assertNotIn(session["edit"]["change"], html)
            self.assertNotIn(str(root), html)
            self.assertNotIn(session["plan"]["reason"], html)
            self.assertIn("test_putt", session["plan"])
            self.assertTrue(all("putt" in run for run in session["runs"]))
            self.assertIn("next_focus", read(judge / "Ballot.json"))
            for i, label in enumerate(("Current", "Revision")):
                run = session["runs"][i]
                with wave.open(str(pair / label / "Trial/Take.wav"), "rb") as f:
                    self.assertEqual(f.getnframes(), run["take"]["frames"] * 400)
                self.assertFalse((judge / "AB"[i] / "Take.mp4").exists())
                self.assertTrue((judge / "AB"[i] / "Page-0.png").is_file())

            ballot = read(judge / "Ballot.json")
            ballot.update(
                pick="Neither",
                evidence={"A": "Test marker A", "B": "Test marker B"},
                next="Synthetic test fixture",
            )
            ballot["choices"] = {k: "Not tested" for k in ballot["choices"]}
            ballot["choices"]["replay"] = "Neither"
            f = root / "fixture.json"
            write(f, ballot)
            kept = root / "kept"
            select = ["select", str(pair), str(f), "-o", str(kept)]
            main(select)
            self.assertFalse(kept.exists())
            self.assertIsNone(verdict(case, [f])["winner_input"])
            ballot["pick"] = "A"
            ballot["next_focus"] = "unknown"
            write(f, ballot)
            with self.assertRaisesRegex(ValueError, "next_focus"):
                verdict(case, [f])
            ballot["next_focus"] = "lesson"
            write(f, ballot)
            second = root / "another.json"
            write(
                second, {**ballot, "pick": "B", "next": "Another test", "next_focus": "layout"}
            )
            self.assertIsNone(verdict(case, [f, second])["next_focus"])
            self.assertIsNone(verdict(case, [f, second])["winner_input"])
            main(select)
            self.assertEqual(digest(resolve(kept)), digest(judge / "A/Game.gbc"))
            self.assertTrue((kept / "project.json").is_file())
            self.assertTrue((kept / "selection.json").is_file())
            decision = read(kept / "selection.json")
            show = decision["verdict"]["winner_input"] - 1
            self.assertEqual(decision["verdict"]["next_focus"], "lesson")
            self.assertEqual(decision["replay"], session["runs"][show]["replay"])
            self.assertEqual(decision["replay"], read(kept / "Trial/run.json")["replay"])
            self.assertEqual(
                decision["history"][0]["skip"], session["runs"][1 - show]["layout"]
            )
            original_inputs = pair / ("Current", "Revision")[show] / "Trial/inputs.json"
            original_inputs.write_bytes(b"[]")
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                choose(pair, [f], root / "invalid", None, None)
            self.assertFalse((root / "invalid").exists())
            with self.assertRaisesRegex(ValueError, "already been counted"):
                verdict(case, [f, f])
            (judge / "A/Take.wav").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "changed"):
                verdict(case, [f])
