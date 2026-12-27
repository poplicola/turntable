"""Winch help keeps alignment and completion advice on the native screen."""
import unittest
from firmament import rescue
from reel import Camera


class RescueHelp(unittest.TestCase):
    def assert_row(self, cam, row, text):
        expected = [82] * 20
        start = (20 - len(text)) // 2
        expected[start:start + len(text)] = [82 + (ord(c) - 64 if c != ' ' else 0) for c in text]
        self.assertEqual(list(cam.m[0x9C00 + row * 32:0x9C00 + row * 32 + 20]), expected)

    def test_winch_help_and_legacy_help(self):
        for hold in (0, 24, 90):
            spec = rescue.generate()
            spec['routes'] = spec['routes'][:1]
            spec['routes'][0].pop('world')
            spec['routes'][0]['hover'] = hold
            cam = Camera(rescue.cartridge(spec))
            try:
                cam.pad(205)
                cam.pad(4, 'b')
                cam.pad(4)
                self.assert_row(cam, 0, 'FOLLOW THE ARROW' if hold else 'RESCUE FLIGHT')
                self.assert_row(cam, 1, 'HOLD UNTIL COMPLETE' if hold else 'FOLLOW THE ARROW')
                self.assert_row(cam, 2, 'DIVE TO RAFT HOLD B')
                self.assert_row(cam, 3, 'CLIMB TO H   HOLD A')
                self.assert_row(cam, 4, 'START FLY   B BACK')
                cam.pad(4, 'start')
                cam.pad(4)
                cam.pad(4, 'start')
                cam.pad(4)
                self.assert_row(cam, 0, 'PAUSED')
                self.assert_row(cam, 4, 'START FLY   B EXIT')
            finally:
                cam.gb.stop(False)


if __name__ == '__main__':
    unittest.main()
