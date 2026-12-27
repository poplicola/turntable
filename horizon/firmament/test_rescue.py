"""Rescue flights on a real cartridge image, with ordinary controller input."""

from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pyboy import PyBoy

from firmament import HERE, build, install, link, replay, rescue, run


class Rescue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = rescue.generate()
        cls.rom = rescue.cartridge(cls.spec)

    def test_course_and_payload(self):
        build.validate(self.rom)
        self.assertEqual(self.rom[0x4028:0x4030], b"RESCUE01")
        with self.assertRaisesRegex(ValueError, "mission"):
            link.runtime(HERE / "rescue-runtime.json")
        with self.assertRaisesRegex(ValueError, "mission"):
            link.runtime(rescue=True)
        runs = replay.play(self.rom, rescue.flight(self.spec))
        self.assertTrue(all("rings" not in row for row in runs))
        self.assertEqual([row["pilots"] for row in runs], [2, 3, 4])
        self.assertTrue(all(row["peak_objects_per_line"] <= 10 for row in runs))

    def test_author_and_rebuild(self):
        parser = ArgumentParser()
        install(parser.add_subparsers(dest="cmd", required=True))
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            folder = Path(tmp) / "New Mission"
            path = run(parser.parse_args(["flightway", str(folder), "--mission", "rescue", "--no-play"]))
            self.assertEqual(path.read_bytes(), self.rom)
            source = folder / "rescue.json"
            spec = json.loads(source.read_bytes())
            spec["routes"][0]["rescues"][0]["raft"][0] = -12
            source.write_text(json.dumps(spec), encoding="utf-8")
            revision = run(parser.parse_args(["flightway-build", str(folder), "--no-play"]))
            self.assertNotEqual(path.parent, revision.parent)
            self.assertEqual(revision.read_bytes()[0x4120], 244)
            self.assertEqual(path.read_bytes(), self.rom)

    def test_author_errors(self):
        for key, value in (("raft", [45, 10]), ("raft", [0, 22]),
                           ("pad", [0, 22]), ("pad", [True, 29]), ("pad", [0])):
            spec = rescue.generate()
            spec["routes"][0]["rescues"][1][key] = value
            with self.assertRaisesRegex(ValueError, "rescue 2"):
                rescue.flight(spec)
        for count in (1, 15):
            spec = rescue.generate()
            r = spec["routes"][0]
            r["rescues"] = [r["rescues"][0]] * count
            with self.assertRaisesRegex(ValueError, "2–14"):
                rescue.flight(spec)

    def launch(self):
        self.game = PyBoy(BytesIO(self.rom), window="null", sound_emulated=True)
        self.addCleanup(self.game.stop, False)
        self.game.set_emulation_speed(0)
        self.held = set()
        self.memory = self.game.memory
        self.fly(205)
        self.fly(4, "start")
        self.fly(4)
        self.assertEqual(self.memory[0xC500], 1)

    def fly(self, frames, *buttons):
        keys = set(buttons)
        for key in self.held - keys:
            self.game.button_release(key)
        for key in keys - self.held:
            self.game.button_press(key)
        self.held = keys
        for _ in range(frames):
            self.game.tick(1, True, True)

    def test_flying_level_is_not_a_pickup_then_retry_and_exit(self):
        self.launch()
        # The training raft sits exactly one radius below cruising height.
        self.fly(400, "b")
        self.assertEqual((self.memory[0xC500], self.memory[0xC504], self.memory[0xC509]), (4, 0, 3))
        self.fly(4, "a")
        self.fly(4)
        self.assertEqual((self.memory[0xC500], self.memory[0xC509]), (1, 0))
        self.fly(4, "start")
        self.assertEqual(self.memory[0xC500], 2)
        self.fly(4, "b")
        self.assertEqual(self.memory[0xC500], 0)

    def test_wrong_button_keeps_passenger(self):
        self.launch()
        self.fly(13, "b", "down")
        self.fly(120, "b")
        self.assertEqual(self.memory[0xC504], 1)
        points = self.memory[0xC510]
        self.fly(16, "b", "up")
        self.fly(110, "b")
        self.assertEqual((self.memory[0xC504], self.memory[0xC509]), (1, 1))
        self.assertEqual(self.memory[0xC510], points)
        self.fly(88, "a")
        self.assertEqual((self.memory[0xC504], self.memory[0xC509]), (2, 1))
        self.assertEqual(self.memory[0xC519], 0)
