"""Exercise the vault geometry, route choices, CGB double buffer and control timing."""

import json
import unittest
from collections import deque
from hashlib import sha256
from io import BytesIO
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

from pyboy import PyBoy

from depths.build import MAGIC, cartridge, validate
from depths.layout import COMMANDS, FIRST_BANK, SPECIAL, TURN, generate, parse
from depths.lens import Lens
from depths.panels import plaque
from depths.replay import camera_path, play


def puzzle(*rows, music="off"):
    return {
        "title": "NIGHT TIDE",
        "nights": [
            {
                "name": "PARLOR",
                "light": "tide",
                "music": music,
                "rows": ["#########", *rows] + ["#########"] * (8 - len(rows)),
            }
        ],
    }


class Routes(unittest.TestCase):
    def test_generator_and_every_reachable_hint(self):
        self.assertEqual(generate("rain"), generate("rain"))
        self.assertNotEqual(generate("rain"), generate("snow"))
        for seed in ("moon", "r4", "window", 855):
            maze, nights = parse(generate(seed, count=5))
            self.assertEqual(len(maze.cells), 33)
            self.assertEqual(maze.frames, 1932)
            for night in nights:
                # Count places reachable with the buttons, even on a detour.
                seen = {night.start}
                q = deque([night.start])
                policy = {}
                while q:
                    pose = q.popleft()
                    choices = dict(night.options(pose))
                    for other in choices.values():
                        if other not in seen:
                            q.append(other)
                            seen.add(other)
                    guide = COMMANDS[night.guide[pose.code]]
                    if night.won(pose):
                        self.assertFalse(guide)
                    else:
                        self.assertIn(guide, choices)
                        policy[pose] = choices[guide]
                self.assertEqual(len(seen), night.states)
                # Every hint chain must terminate at the lit arch.
                resolved = {p for p in seen if night.won(p)}
                for p in seen:
                    path = set()
                    while p not in resolved:
                        self.assertNotIn(p, path)
                        path.add(p)
                        p = policy[p]
                    resolved.update(path)
                self.assertEqual(resolved, seen)

    def test_unreachable_and_invalid_layouts(self):
        with self.assertRaisesRegex(ValueError, "no route"):
            parse(puzzle("#>O.M####"))
        with self.assertRaisesRegex(ValueError, "connect"):
            parse(puzzle("#>M.#.O##"))
        with self.assertRaisesRegex(ValueError, "one O"):
            parse(puzzle("#>M.M####"))
        with self.assertRaisesRegex(ValueError, "outside"):
            parse(puzzle("#>M.O...."))
        with self.assertRaisesRegex(ValueError, "at most six"):
            parse(puzzle("#>MMMMMM#", "#..!..O.#"))
        with self.assertRaisesRegex(ValueError, "theme"):
            parse(puzzle("#>M.O####", music="spooky"))
        stages = puzzle("#>M.O####")
        stages["nights"].extend(puzzle("#>M..O###")["nights"])
        with self.assertRaisesRegex(ValueError, "walls must match"):
            parse(stages)
        with self.assertRaisesRegex(ValueError, "1 to 12"):
            generate("a", "TITLE TOO LONG")

    def test_briar_intercepts_light_and_wall_stops_it(self):
        _, (night,) = parse(puzzle("#>!M.O###"))
        self.assertEqual(night.target(night.start), 2)
        first = dict(night.options(night.start))
        self.assertNotIn("up", first)
        self.assertNotIn("a", dict(night.options(first["right"])))
        self.assertEqual(night.target(first["a"]), 1)
        self.assertEqual(len(night.route), 5)

    def test_reversing_walk_or_turn_uses_the_same_camera(self):
        maze, (night,) = parse(puzzle("#>..MO###"))
        start = night.start
        for forward, back in (("up", "down"), ("right", "left"), ("left", "right")):
            other = dict(night.options(start))[forward]
            outbound = [start.frame, *camera_path(maze, start, forward, other, None)]
            inbound = [other.frame, *camera_path(maze, other, back, start, None)]
            self.assertEqual(outbound, inbound[::-1])
            self.assertEqual(len(outbound), TURN + 1)

    def test_no_ray_slips_between_pilasters(self):
        # The incoming diagonal at column 150 used to pass through the open
        # corner at (4.5,3.5) on the LIGHTKEEPER map.
        maze, nights = parse(generate("r4", "LIGHTKEEPER"))
        shot = next(islice(Lens(maze, nights).render(), 176, 177))
        self.assertEqual(len(shot), 4096)
        self.assertLess(max(shot[3840:4080]), 8)

    def test_atrium_reserves_distant_target_over_empty_side_paths(self):
        maze, (night,) = parse(
            puzzle(
                "#>.....M#",
                "#..!...M#",
                "#...!..M#",
                "#M......#",
                "#......O#",
            )
        )
        self.assertLess(maze.walk, 10)
        frame = Lens(maze).still(night.start)
        slots = [(frame[i], frame[i + 1] & 63) for i in range(4080, 4096, 2) if frame[i]]
        self.assertIn((96, night.objects[0]), slots)


class VaultCartridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = generate()
        cls.data = cartridge(cls.spec)

    def test_header_and_complete_run(self):
        validate(self.data)
        self.assertEqual(len(self.data), 8388608)
        self.assertEqual(self.data[0x4030:0x4038], MAGIC)
        self.assertEqual(self.data[0x4010], 3)
        self.assertEqual(plaque("MOTHLIGHT").shape, (32, 160))
        self.assertEqual(self.data[0x134:0x13D], b"MOTHLIGHT")
        self.assertGreater(FIRST_BANK + SPECIAL // 4, 255)
        corrupted = bytearray(self.data)
        corrupted[-20] ^= 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            validate(corrupted)
        with TemporaryDirectory() as temp:
            root = Path(temp)
            report = play(self.data, self.spec, root)
            self.assertEqual(report["sha256"], sha256(self.data).hexdigest())
            self.assertEqual(report["turn"], 10)
            self.assertEqual(report["walk"], 10)
            self.assertLessEqual(report["peak_objects_per_line"], 10)
            self.assertEqual(report["pixel_frames"], report["frames"] - 100)
            self.assertEqual(len(report["nights"]), 3)
            checks = json.loads((root / "checkpoints.json").read_text())
            self.assertEqual(len(checks), report["checks"])
            self.assertEqual(
                [c["state"][:2] for c in checks if c["label"] == "win"], [[2, i] for i in range(3)]
            )
            sounds = json.loads((root / "audio.json").read_text())
            self.assertTrue(all(s["audible"] for s in sounds))
            self.assertIn("ending", sounds[-1]["sections"])
            self.assertIn("pickup", {c["name"] for c in sounds[0]["cues"]})
            self.assertTrue((root / "play.png").is_file())

    def test_short_tap_queue_pause_and_retry(self):
        game = PyBoy(
            BytesIO(self.data), window="null", sound_emulated=True, sound_sample_rate=48000
        )
        game.set_emulation_speed(0)
        self.addCleanup(game.stop, False)
        m = game.memory

        def tick(n=1, key=""):
            if key:
                game.button_press(key)
            game.tick(n, True, True)
            if key:
                game.button_release(key)

        tick(205)
        tick(3, "a")
        tick(10)
        save = BytesIO()
        game.save_state(save)
        opening = tuple(m[0xC500:0xC507])
        for offset in range(1, TURN * 2 + 1):
            save.seek(0)
            game.load_state(save)
            tick(1, "up")
            if offset > 1:
                tick(offset - 1)
            tick(1, "right")
            tick(45)
            self.assertEqual((m[0xC503], m[0xC505]), (1, 2), f"tap at {offset}")
        tick(2, "b")
        tick(4)
        self.assertEqual(m[0xC50B], 1)
        tick(3, "start")
        tick(10)
        self.assertEqual(m[0xC500], 3)
        self.assertEqual(m[0xFF25], 0)
        tick(3, "start")
        tick(10)
        self.assertEqual(m[0xC500], 1)
        self.assertEqual(m[0xFF25], 255)
        tick(2, "start")
        tick(7)
        tick(2, "a")
        tick(10)
        self.assertEqual(tuple(m[0xC500:0xC507]), opening)
        tick(2, "down")  # The outer wall behind the first square.
        tick(25)
        self.assertEqual(tuple(m[0xC500:0xC507]), opening)
        self.assertEqual(m[0xC50D], 1)

    def test_silent_mixed_and_effects_only(self):
        spec = puzzle("#>!M.O###")
        for sound in ("effects", {"theme": "harbor", "sfx": False}):
            spec["nights"].extend(puzzle("#>!M.O###", music=sound)["nights"])
        with TemporaryDirectory() as temp:
            root = Path(temp)
            play(cartridge(spec), spec, root)
            quiet, effects, music = json.loads((root / "audio.json").read_text())
            self.assertEqual(quiet["audible"], 0)
            self.assertFalse(quiet["cues"])
            self.assertGreater(effects["audible"], 0)
            self.assertIn("hit", {c["name"] for c in effects["cues"]})
            self.assertGreater(music["audible"], 0)
            self.assertFalse(music["cues"])


if __name__ == "__main__":
    unittest.main()
