"""A saved editor file and its verified ROM may share a directory with other races."""

import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from channel.course import defaults
from fieldwork import digest, read, write
from trials import recorded_game
from workshop import main


class RaceDownloads(unittest.TestCase):
    def test_exact_json_after_another_build(self):
        with TemporaryDirectory() as d, redirect_stdout(StringIO()):
            root = Path(d)
            downloads = root / "race downloads"
            downloads.mkdir()
            a = downloads / "courses (1).json"
            b = downloads / "courses (2).json"
            for path, name, seed in [(a, "HIDDEN COVE", 414), (b, "SEA GLASS", 101)]:
                courses = defaults(seed)
                courses[0]["name"] = name
                courses[0]["need"] = 4
                write(path, courses)
                main(["race-build", str(path)])
            one, two = recorded_game(a), recorded_game(b)
            self.assertEqual(one.parent.name, "run-001")
            self.assertEqual(two.parent.name, "run-002")
            self.assertNotEqual(digest(one), digest(two))
            main(["review", str(a), "-o", str(root / "review")])
            self.assertEqual(read(root / "review/review.json")["sha256"], digest(one))
            out = root / "A harder race"
            command = ["revise", str(downloads), "--focus", "tighter", "-o", str(out)]
            with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit):
                main(command)
            self.assertIn("exact file", error.getvalue())
            self.assertFalse(out.exists())
            stale = downloads / "courses.json"
            stale.write_bytes(a.read_bytes())
            with redirect_stderr(StringIO()) as error, self.assertRaises(SystemExit):
                main(command)
            self.assertIn("latest race differ", error.getvalue())
            self.assertFalse(out.exists())
            command[1] = str(a)
            main(command)
            self.assertEqual(read(out / "revision.json")["original"], digest(one))
            changed = read(out / "courses.json")[0]
            self.assertEqual((changed["name"], changed["need"]), ("HIDDEN COVE", 5))
            self.assertEqual(read(a)[0]["need"], 4)
            self.assertTrue((out / "comparison/judge/Judge.html").is_file())
            write(a, defaults(90))
            with self.assertRaisesRegex(ValueError, "race-build"):
                recorded_game(a)

    def test_board_source_does_not_get_treated_as_a_race(self):
        with TemporaryDirectory() as d:
            source = Path(d) / "project (2).json"
            write(source, [{"mode": "golf"}])
            with self.assertRaisesRegex(ValueError, "arcade.py build"):
                recorded_game(source)
