"""Exercise Flightway as an author and as a player with the same compiled ROM."""

import json
import unittest
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from pyboy import PyBoy

from firmament import HERE, build, routes
from firmament.display import Display
from firmament.replay import play, signed


def practice(xs, need, speed=3, radius=14):
    return {
        "title": "BANK AND RETURN",
        "routes": [
            dict(
                name="PRACTICE",
                light="sun",
                speed=speed,
                need=need,
                radius=radius,
                gates=[dict(x=x, height=26, bend=0) for x in xs],
            )
        ],
    }


def tap(game, key, frames=4):
    game.button(key, delay=2)
    game.tick(frames, True, True)


def word(memory, addr):
    return memory[addr] + 256 * memory[addr + 1]


class Authoring(unittest.TestCase):
    def test_seed_roundtrip(self):
        a = routes.generate("142")
        self.assertEqual(routes.generate(142), a)
        self.assertNotEqual(routes.generate("143"), a)
        self.assertEqual(json.loads(json.dumps(a)), a)
        self.assertEqual([r["light"] for r in a["routes"]], ["sun", "ember", "moon"])
        for i in range(96):
            routes.check(routes.generate(i))

    def test_bad_edits_fail_before_packing(self):
        for field, bad in [
            ("need", 4), ("speed", True), ("radius", 0), ("gates", []),
            ("name", " lower"), ("light", "noon"), ("unknown", "field"),
            ("music", {"theme": "cinder", "frames": 3}),
        ]:
            with self.subTest(field=field):
                spec = practice([3, 4, 5], need=2)
                spec["routes"][0][field] = bad
                with self.assertRaises(ValueError):
                    routes.check(spec)
        for field, bad in [("height", 47), ("x", -45), ("bend", 17), ("x", "0")]:
            spec = practice([3, 4, 5], need=2)
            spec["routes"][0]["gates"][0][field] = bad
            with self.assertRaisesRegex(ValueError, "Route 1 gate 1"):
                routes.check(spec)
        for title in ("", " A", "AA!", "ABCDEFGHIJKLMNOP"):
            with self.assertRaises(ValueError):
                routes.check(routes.generate("ice", title))

    def test_fixed_bank_and_route_boundaries(self):
        spec = practice([44, -44] * 14, 28)
        spec["routes"] = [deepcopy(spec["routes"][0]) for _ in range(6)]
        rom = build.cartridge(spec)
        build.validate(rom)
        self.assertEqual(rom[0x148], 4)
        self.assertEqual(rom[0x4010], 6)
        self.assertEqual(rom[0x134:0x143], b"BANK AND RETURN")
        self.assertEqual(rom[0x4600:0x4700], routes.encode(spec["routes"][-1]))
        self.assertEqual(rom[0x4671:0x4674], bytes([212, 26, 0]))
        self.assertIn((HERE.parent / "LICENSE").read_bytes(), rom)
        spec["routes"][5]["gates"][-1]["height"] = 45
        revised = build.cartridge(spec)
        differences = np.flatnonzero(np.frombuffer(rom, "u1") != np.frombuffer(revised, "u1"))
        self.assertEqual(set(differences) - {334, 335}, {0x4672})
        damaged = bytearray(rom)
        damaged[0x4672] += 1
        with self.assertRaisesRegex(ValueError, "checksum"):
            build.validate(damaged)


class Cartridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = routes.generate("142")
        cls.rom = build.cartridge(cls.spec)

    def boot(self, rom=None):
        gb = PyBoy(BytesIO(rom or self.rom), window="null", sound_emulated=True, sound_sample_rate=48000)
        self.addCleanup(gb.stop, False)
        gb.set_emulation_speed(0)
        gb.tick(165, True, True)
        self.assertEqual(gb.memory[0xC500], 0)
        self.assertTrue(gb.memory[0xFF4D] & 128)
        return gb

    def test_full_flight_and_audio(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            scores = play(self.rom, self.spec, folder)
            self.assertEqual([x["rings"] for x in scores], [8, 11, 14])
            self.assertTrue(all(x["boost"] and x["brake"] for x in scores))
            self.assertTrue(all(x["highest"] - x["lowest"] > 20 for x in scores))
            report = json.loads((folder / "results.json").read_text())
            self.assertEqual(report["pixel_frames"], report["frames"] - 100)
            self.assertEqual(report["terrain_maps"], 512)
            self.assertEqual(report["sha256"], sha256(self.rom).hexdigest())
            self.assertLessEqual(report["peak_objects_per_line"], 10)
            commands = json.loads((folder / "inputs.json").read_text())
            self.assertEqual(sum(c["frames"] for c in commands), report["frames"])
            self.assertTrue(all(isinstance(c["buttons"], str) for c in commands))
            audio = json.loads((folder / "audio.json").read_text())
            for entry in audio:
                self.assertGreater(entry["audible"], entry["frames"] // 2)
                self.assertIn("gate", [c["name"] for c in entry["cues"]])
            self.assertIn("ending", audio[-1]["sections"])

    def test_partial_award_on_intermediate_and_final_rings(self):
        # At frame 813 PyBoy samples check_gate with phase=3, gate=10
        # and rings=11. End here once, then add another turn to the left.
        track = [
            (35, 42, -1), (41, 19, 12), (-27, 37, 12), (-23, 10, 0),
            (29, 33, -8), (-42, 10, -12), (-41, 19, 3), (-31, 36, 9),
            (-32, 41, -8), (-39, 17, -9), (43, 22, 9), (-10, 15, 0),
        ]
        for total, duration, points in ((11, 607, 6615), (12, 658, 7560)):
            with self.subTest(total=total):
                gates = [dict(x=x, height=h, bend=b) for x, h, b in track[:total]]
                course = dict(name="FLIGHT 3", light="moon", speed=5, radius=15, need=total, gates=gates)
                spec = dict(title="FLIGHTWAY", routes=[course])
                result, = play(build.cartridge(spec), spec)
                self.assertEqual(result["rings"], total)
                self.assertEqual(result["flight_frames"], duration)
                self.assertEqual(result["points"], points)

    def test_replay_still_rejects_real_misses(self):
        rom = build.cartridge(practice([0, 0, 0], need=2))
        # A stale route steers clear of a real gate. The final miss would
        # still win the course, but a demonstration must clear every ring.
        for plan in ([44, 0, 0], [0, 0, 44]):
            with self.subTest(plan=plan):
                with self.assertRaisesRegex(RuntimeError, "Missed a gate|clear every ring"):
                    play(rom, practice(plan, need=2))

    def test_same_distance_two_live_cameras(self):
        high, low = self.boot(), self.boot()
        for pad, side, lift in [(high, "left", "up"), (low, "right", "down")]:
            tap(pad, "start")
            pad.button_press(side)
            pad.button_press(lift)
            pad.tick(32, True, True)
        a, b = high.memory, low.memory
        self.assertEqual(word(a, 0xC520), word(b, 0xC520))
        self.assertEqual(a[0, 0x9900:0x9A40], b[0, 0x9900:0x9A40])
        self.assertGreater(a[0xC502] - b[0xC502], 35)
        self.assertLess(signed(a[0xC501]), -40)
        self.assertGreater(signed(b[0xC501]), 40)
        ha, hb = a[0xC51B] * 256, b[0xC51B] * 256
        self.assertNotEqual(a[ha : ha + 128], b[hb : hb + 128])
        self.assertNotEqual(a[ha + 128 : ha + 256], b[hb + 128 : hb + 256])
        self.assertGreater(np.any(high.screen.ndarray != low.screen.ndarray, axis=2).sum(), 12000)

    def test_help_pause_resume_and_silent_mix(self):
        spec = deepcopy(self.spec)
        for route, choice in zip(spec["routes"], ["off", "effects", {"sfx": False}], strict=True):
            route["music"] = choice
        rom = build.cartridge(spec)
        gb = self.boot(rom)
        m = gb.memory
        self.assertEqual(m[0xC550], 0)
        tap(gb, "b")
        self.assertEqual(m[0xFF4A], 104)
        tap(gb, "b")
        self.assertEqual(m[0xFF4A], 112)
        for i, flags in [(1, 2), (2, 1), (0, 0)]:
            tap(gb, "right")
            self.assertEqual((m[0xC507], m[0xC550]), (i, flags))
        tap(gb, "left")
        tap(gb, "a")
        self.assertEqual((m[0xC500], m[0xC507]), (1, 2))
        gb.tick(30, True, True)
        tap(gb, "start")
        self.assertEqual((m[0xC500], m[0xFF25]), (2, 0))
        time = word(m, 0xC512)
        shot = gb.screen.ndarray.copy()
        gb.tick(30, True, True)
        self.assertEqual(time, word(m, 0xC512))
        self.assertTrue(np.array_equal(shot, gb.screen.ndarray))
        tap(gb, "start")
        self.assertEqual((m[0xC500], m[0xFF25]), (1, 255))
        tap(gb, "start")
        tap(gb, "b")
        self.assertEqual(m[0xC500], 0)
        # Reconstruct a title frame, including the priority window overlay.
        lcd = Display(rom)
        expected = lcd.predict(m)
        gb.tick(1, True, True)
        lcd.check(expected, gb.screen.ndarray, gb.frame_count)

    def test_radius_edges_and_miss_breaks_combo(self):
        gb = self.boot(build.cartridge(practice([14, 15, 0], need=2)))
        tap(gb, "start")
        gb.tick(270, True, True)
        m = gb.memory
        self.assertEqual((m[0xC500], m[0xC505], m[0xC509]), (3, 2, 1))
        self.assertEqual(word(m, 0xC510), 65 + 95)
        self.assertEqual(m[0xC514], 1)

    def test_retry_after_failure_and_keep_best(self):
        gb = self.boot(build.cartridge(practice([44] * 3, need=3)))
        m = gb.memory
        tap(gb, "a")
        gb.tick(270, True, True)
        self.assertEqual((m[0xC500], m[0xC505]), (4, 0))
        tap(gb, "a")
        self.assertEqual((m[0xC500], m[0xC509]), (1, 0))
        gb.button("right", delay=29)
        gb.tick(270, True, True)
        self.assertEqual((m[0xC500], m[0xC505]), (3, 3))
        high_score = word(m, 0xC510)
        self.assertGreater(high_score, 0)
        tap(gb, "b")
        self.assertEqual((m[0xC500], word(m, 0xC524)), (0, high_score))
        tap(gb, "a")
        self.assertEqual(word(m, 0xC510), 0)

    def test_full_width_slalom_can_be_cleared_with_braking(self):
        spec = practice([44, -44] * 5, need=10, radius=10, speed=5)
        for i, gate in enumerate(spec["routes"][0]["gates"]):
            gate.update(height=46 if i & 1 else 10, bend=16 if i & 1 else -16)
        result = play(build.cartridge(spec), spec)[0]
        self.assertEqual(result["rings"], 10)
        self.assertTrue(result["brake"])


if __name__ == "__main__":
    unittest.main()
