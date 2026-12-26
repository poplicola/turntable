"""The qualifying gate adds spray to the existing notes on channel four."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from channel.build import cartridge
from channel.course import defaults
from verify import Tester as Pad


class TargetGate(unittest.TestCase):
    def crossings(self, setting):
        courses = defaults()
        courses[0].update(need=2, gates=[2, 2, 2], bends=[0] * 4, speed=28, music=setting)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "qualify.gbc"
            path.write_bytes(cartridge(courses))
            pad = Pad(path, monitor=True)
            try:
                pad.act(205)
                pad.act(1, "start")
                states, crossings = [], []
                for frame in range(250):
                    pad.act(1)
                    m = pad.m
                    if m[0xC505] > len(crossings):
                        crossings.append(frame)
                    states.append((m[0xC555], m[0xFF22]))  # Last cue, noise frequency.
                self.assertEqual(len(crossings), 3)
                return crossings, states
            finally:
                pad.gb.stop(False)

    def test_extra_splash_only_on_qualifying_gate(self):
        frames, states = self.crossings("auto")
        for setting in ("auto", "effects", "off", {"theme": "harbor", "sfx": False}):
            with self.subTest(music=setting):
                if setting != "auto":
                    actual, states = self.crossings(setting)
                    self.assertEqual(actual, frames)
                spray = [i for i, (_, color) in enumerate(states)
                         if color in (0x56, 0x23) and states[i - 1][1] != color]
                if setting in ("auto", "effects"):
                    hit = frames[1]
                    self.assertEqual([states[i][0] for i in frames], [9, 2, 9])
                    self.assertEqual(spray, [hit, hit + 5])
                    self.assertEqual([states[i][1] for i in spray], [0x56, 0x23])
                else:
                    self.assertFalse(spray)
                    self.assertFalse(any(cue for cue, _ in states))
