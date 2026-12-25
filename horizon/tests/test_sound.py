"""Exercise actual sound tables, playback and the mix comparison tool."""

import json
import unittest
import wave
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from channel.build import cartridge, drive
from channel.course import defaults
from channel.link import validate as validate_race
from islands import build, verify_header
from maker import expand, make
from mixcheck import compare, remix
from pyboy import PyBoy
from soundtrack import (
    CONTOURS,
    RACE_OFFSET,
    THEMES,
    arrange,
    compile_track,
    island_setting,
    pitch,
    signature,
    spelling,
    validate,
)


class Composition(unittest.TestCase):
    def test_pair_boundary(self):
        from soundcheck import mark_pairs

        events = [
            {"name": "pickup", "frame": 1},
            {"name": "takeoff", "frame": 8},
            {"name": "turn", "frame": 23},
            {"name": "step", "frame": 37},
        ]
        mark_pairs({"cues": events})
        self.assertEqual(events[0]["gap_frames"], 7)
        self.assertEqual(events[0]["followed_by"], "takeoff")
        self.assertNotIn("gap_frames", events[1])
        self.assertEqual(events[2]["gap_frames"], 14)
        self.assertNotIn("gap_frames", events[3])

    def test_driver_range(self):
        self.assertEqual([pitch(x) for x in ("-", "C3", "C#3", "B6")], [0, 13, 14, 60])
        for i in range(13, 61):
            self.assertEqual(pitch(spelling(i)), i)
        for theme in THEMES:
            for steps in range(-5, 6):
                for variant in range(12):
                    table = compile_track({"transpose": steps}, theme, variant)
                    self.assertEqual(len(table), 128)
                    self.assertLessEqual(max(table[4:]), 60)

    def test_signatures(self):
        for contour in range(len(CONTOURS)):
            for theme in THEMES:
                obj = arrange(contour, theme)
                table = compile_track(obj, theme)
                self.assertEqual(list(table[4:7]), [p + 12 for p in table[8:11]])
                self.assertEqual([n for n in table[16:24] if n][:3], list(table[8:11]))
                self.assertGreater(table[4], table[12])
        variations = {signature(seed, "BAY") for seed in range(150)}
        self.assertEqual(len(variations), len(CONTOURS))

    def test_explicit_notes_keep_pitch(self):
        obj = dict(
            theme="crystal",
            transpose=5,
            notes="C3 - B6 D#4 - - - G4",
            cues=dict(pickup="C4", hurt="B3"),
            sfx=False,
        )
        table = compile_track(obj, "harbor")
        self.assertEqual(table[0], 1)
        self.assertEqual(table[4:8], bytes([25, 0, 0, 0]))
        self.assertEqual(table[12:16], bytes([24, 0, 0, 0]))
        self.assertEqual(table[16:80], bytes([13, 0, 60, 28, 0, 0, 0, 32]) * 8)
        self.assertFalse(island_setting({"music": obj}, 2)["sfx"])
        for mode in ("off", "effects"):
            self.assertEqual(island_setting({"music": mode}, 2), mode)
            self.assertEqual(
                island_setting({"music": mode}, 2, {"music": "drift"}), "drift"
            )

    def test_bad_scores(self):
        for item in [
            False,
            None,
            {},
            {"typo": 1},
            {"theme": "unknown"},
            {"frames": 7},
            {"frames": 29},
            {"frames": 15.5},
            {"frames": True},
            {"transpose": -6},
            {"transpose": 6},
            {"sfx": 1},
            {"notes": "E4 D4"},
            {"notes": "C3 C3 - - - - - B#6"},
            {"notes": "- - - - - - - F7"},
            {"notes": ["G3"]},
            {"cues": {"pickup": "-"}},
            {"cues": {"hurt": "D4 D4 D4 D4 D4"}},
            {"cues": {"hit": "A3"}},
            {"cues": {"clear": ""}},
        ]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                validate(item)

    def test_expand_retains_call_and_save(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            maps = root / "boards"
            make(maps, 87, "BAY", 2)
            larger = expand(maps, root / "long", 115, 5)
            original = signature(87, "BAY")
            for f in larger.rglob("*.json"):
                music = json.loads(f.read_text())["music"]
                self.assertEqual(
                    music["cues"], arrange(original, music["theme"])["cues"]
                )
            files = sorted(maps.glob("*.json"))

            def game():
                return bytes(
                    build(
                        files,
                        Path(__file__).resolve().parents[1] / "island-runtime.json",
                        root / "cache",
                    )
                )

            first = game()
            for f in maps.rglob("*.json"):
                data = json.loads(f.read_text())
                data["music"] = "off"
                f.write_text(json.dumps(data))
            silent = game()
            self.assertNotEqual(first, silent)
            # Save identifier, graphics and every byte outside music and
            # checksum stay the same, even after editing all three voyages.
            from soundtrack import MAGIC

            at = first.index(MAGIC) + len(MAGIC)
            self.assertEqual(
                first[:334] + first[336:at] + first[at + 1920 :],
                silent[:334] + silent[336:at] + silent[at + 1920 :],
            )
            verify_header(remix(first, 1))
            self.assertEqual(remix(first, 3), first)


class Playback(unittest.TestCase):
    def test_pause_resume_and_silence(self):
        for mode, flags in [
            ("auto", 3),
            ("off", 0),
            ("effects", 2),
            ({"sfx": False}, 1),
        ]:
            tracks = defaults()
            tracks[0]["music"] = mode
            game = PyBoy(
                BytesIO(cartridge(tracks)),
                window="null",
                sound_emulated=True,
                sound_sample_rate=48000,
            )
            game.set_emulation_speed(0)
            try:
                game.tick(205, True, True)

                def tap(game=game):
                    game.button("start", 4)
                    game.tick(14, True, True)

                tap()
                self.assertEqual(game.memory[0xC550], flags)
                self.assertEqual(game.memory[0xC500], 1)
                tap()
                self.assertEqual(game.memory[0xC553], 4)
                game.tick(32, True, True)
                self.assertEqual(game.memory[0xFF26] & 15, 0)
                self.assertEqual(game.memory[0xFF25], 0)
                tap()
                self.assertEqual(game.memory[0xC500], 1)
                self.assertEqual(game.memory[0xFF25], 255 if flags else 0)
                heard = []
                for _ in range(48):
                    game.tick(1, True, True)
                    heard.append(int(np.ptp(game.sound.ndarray[:, 0])))
                self.assertEqual(bool(max(heard)), bool(flags))
            finally:
                game.stop(False)

    def test_three_takes(self):
        tracks = defaults()
        raw = cartridge(tracks)
        for mask in (1, 2, 3):
            alt = remix(raw, mask)
            validate_race(alt)
            self.assertEqual(
                list(alt[RACE_OFFSET : RACE_OFFSET + 384 : 128]), [mask] * 3
            )
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "race.gbc"
            path.write_bytes(raw)
            (root / "SHA256.txt").write_text(sha256(raw).hexdigest())
            drive(raw, tracks, root)
            dest = root / "compare"
            dest.mkdir()
            self.assertTrue(compare(path, dest).is_file())
            self.assertEqual(path.read_bytes(), raw)
            rows = json.loads((dest / "audio.json").read_text())
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows[-1]["replay"], "retry.json")
            self.assertIn("pause", rows[-1]["sections"])
            self.assertEqual(
                sum(c["name"] == "miss" for c in rows[-1]["cues"]),
                len(tracks[0]["gates"]),
            )
            for recording in rows:
                takes = recording["takes"]
                self.assertEqual(set(takes), {"music", "effects", "full"})
                distinct = set()
                for t in takes.values():
                    self.assertEqual(t["changed_frames"], 0)
                    self.assertGreater(max(t["levels"]), 0)
                    with wave.open(str(dest / t["file"])) as data:
                        self.assertEqual(data.getframerate(), 24000)
                        self.assertEqual(data.getnframes(), 400 * recording["frames"])
                        distinct.add(
                            sha256(data.readframes(data.getnframes())).digest()
                        )
                self.assertEqual(len(distinct), 3)
            path.write_bytes(raw[:-1])
            with self.assertRaisesRegex(ValueError, "match"):
                compare(path, dest)


if __name__ == "__main__":
    unittest.main()
