"""Headless checks for projects, editor inputs and the real CGB sound driver."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

import numpy as np

from channel.course import defaults
from channel.rehearsal import PLAYER, fixture, record, signature
from soundtrack import compile_track, island_track, racing
from studio import collect, write

ROOT = Path(__file__).resolve().parents[1]


class SoundEditor(unittest.TestCase):
    def test_all_islands_use_the_game_scores(self):
        maps = ROOT / "islands"
        boards = sorted(maps.glob("*.json"))
        kit = collect(maps)
        self.assertEqual(len(kit["tracks"]), len(boards) * 3)
        for i, entry in enumerate(kit["tracks"]):
            mode, index = divmod(i, len(boards))
            day = json.loads(boards[index].read_text())
            source = kit["files"][entry["file"]]["data"]
            table = island_track(day if mode == 2 else source, index, mode, source)
            self.assertEqual(table, bytes(entry["original"]))
            self.assertEqual(entry["path"], [])

    def test_custom_course_round_trip(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            path = base / "courses.json"
            courses = defaults()
            courses[0]["music"] = dict(
                theme="auto", transpose=-5, tone="pluck", groove="pulse",
                notes="C#3 A4 B6 - F#4 - - D4", variation=False,
            )
            courses[1]["music"] = "effects"
            courses[2]["music"] = "off"
            path.write_text(json.dumps(courses))
            original = path.read_bytes()
            kit = collect(base)
            for i, track in enumerate(kit["tracks"]):
                self.assertEqual(bytes(track["original"]), racing(courses[i]))
                self.assertEqual(track["path"], [i])
                self.assertEqual(track["file"], 0)
            out = base / "test"
            with redirect_stdout(StringIO()):
                page = write(base, out)
            self.assertEqual(page.name, "Sound.html")
            self.assertNotIn("/*KIT*/", page.read_text(encoding="utf-8"))
            self.assertNotIn("/*VOICE*/", page.read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                write(base, out)
            self.assertEqual(path.read_bytes(), original)

    @unittest.skipUnless((ROOT / "cabinet").is_dir(), "Arcade examples not installed")
    def test_stage_overrides_and_game_default(self):
        from cabinet.stages import MODES, THEMES, project

        with TemporaryDirectory() as tmp:
            games = [project(m) for m in MODES[:5]]
            for game in games:
                game["music"] = "effects"
                game["stages"][0]["music"] = "off"
                game["stages"][1].pop("music", None)
                game["stages"][2]["music"] = dict(notes="C3 - D3 E3 G3 - D3 -")
            path = Path(tmp) / "project.json"
            path.write_text(json.dumps(games))
            kit = collect(path.parent)
            self.assertEqual(len(kit["tracks"]), 15)
            for i, row in enumerate(kit["tracks"]):
                game, stage = divmod(i, 3)
                self.assertEqual(row["path"], [game, "stages", stage])
                expected = compile_track(row["setting"], THEMES[game], stage)
                self.assertEqual(bytes(row["original"]), expected)
                self.assertEqual(expected[0], (0, 2, 3)[stage])

    def test_bad_inputs_fail_before_writing(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "courses.json"
            out = path.parent / "preview"
            for value in [
                {"notes": "C3 G3"}, {"frames": 100}, {"variation": "yes"},
                {"cues": {"clear": "C3 C4 C5 C6 C7"}}, {"tone": {}}, "missing",
            ]:
                items = defaults()
                items[1]["music"] = value
                path.write_text(json.dumps(items))
                with self.assertRaises(ValueError):
                    write(path, out)
                self.assertFalse(out.exists())

    def test_script_like_text_stays_data(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "courses.json"
            courses = defaults()
            courses[0]["name"] = "</script><script>bad()</script>"
            path.write_text(json.dumps(courses))
            with redirect_stdout(StringIO()):
                page = write(path, path.parent / "preview")
            html = page.read_text(encoding="utf-8")
            self.assertEqual(html.count("</script>"), 1)
            self.assertNotIn("<script>bad()", html)


class Rehearsal(unittest.TestCase):
    def test_player_and_masks(self):
        self.assertEqual(json.loads(PLAYER.read_text())["source"], signature())
        for variant in (False, True):
            for setting, expected in [
                ("off", set()),
                ("effects", {"pickup", "clear", "hurt"}),
                (dict(sfx=False, variation=False), {"title", "run", "rush", "win", "ending"}),
            ]:
                if isinstance(setting, dict) and not variant:
                    expected.add("duel")
                _, takes = fixture(compile_track(setting, "regatta"), variant)
                self.assertEqual({name for name, *_ in takes}, expected)

    def test_recorded_wavs_use_real_output(self):
        table = compile_track(
            dict(frames=8, tone="flute", groove="skip", notes="C3 - - - E4 F4 B6 -"),
            "harbor",
        )
        with TemporaryDirectory() as tmp:
            for race in (False, True):
                base = Path(tmp) / ("race" if race else "island")
                clips = record(table, race, base)
                self.assertEqual(len(clips), 11 if race else 12)
                for kind, filename in clips.items():
                    with wave.open(str(base / filename), "rb") as sample:
                        self.assertEqual(sample.getframerate(), 24000)
                        self.assertEqual(sample.getnchannels(), 1)
                        if kind == "ending":
                            self.assertEqual(sample.getnframes(), (132 if race else 243) * 400)
                        values = np.frombuffer(sample.readframes(sample.getnframes()), "<i2")
                        self.assertGreater(float(values.std()), 100)
                        self.assertLess(np.abs(values.astype("i4")).max(), 32767)


if __name__ == "__main__":
    unittest.main()
