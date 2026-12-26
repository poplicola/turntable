"""Read the real two VRAM planes after controller-only island play."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from islands import build
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]


def line(pad, row):
    a = 0x9800 + 32 * row
    tiles, colors = (pad.m[bank, a : a + 20] for bank in (0, 1))
    return "".join(
        " ABCDEFGHIJKLMNOPQRSTUVWXYZ12345"[(t & 15) + ((c & 8) << 1)]
        for t, c in zip(tiles, colors)
    ).strip()


class SoloHUD(unittest.TestCase):
    def start(self, name="far-vale", *, arc=None, **options):
        with TemporaryDirectory() as d:
            board = Path(d) / "maps" / "1.json"
            board.parent.mkdir()
            data = json.loads((ROOT / "examples" / (name + ".json")).read_text())
            board.write_text(json.dumps({**data, **options}))
            if arc:
                brief = dict(arc=arc, islands=1, voyages=1, missions=1, boss=False)
                (Path(d) / "brief.json").write_text(json.dumps(brief))
            pad = Pad(build([board], ROOT / "island-runtime.json", Path(d) / "cache"))
        self.addCleanup(pad.gb.stop, False)
        pad.act(205)
        pad.tap("start", 32)
        pad.tap("start", 30)
        return pad

    def test_endings(self):
        # Walk past the optional flying medal to cover the story headline.
        for pad, heading, summary in (
            (self.start(medal=""), "MISSION CLEAR", ["FAR VALE", "4 STARS COLLECTED", "WELL DONE"]),
            (self.start("ice-harbor"), "MEDAL EARNED", ["ICE HARBOR", "3 STARS DELIVERED", "MEDAL EARNED"]),
            (self.start(arc="rail", medal=""), "LAST STOP", ["THE LINE REOPENS", "ALL STOPS CLEAR", "THE END"]),
        ):
            with self.subTest(heading=heading):
                pad.walk()
                pad.act(35)
                self.assertEqual(line(pad, 0), heading)
                pad.tap("start", 56)
                self.assertEqual([line(pad, r) for r in range(4)], summary + ["START FOR TITLE"])

    def test_pickup_while_following(self):
        pad = self.start(story={"signals": [["FIRST STAR", "KEEP GOING"]]})
        pad.act(180, "a")
        self.assertTrue(pad.m[0xC50D])
        self.assertEqual(line(pad, 3), "PRESS A TO CONTINUE")
        pad.act(20)
        pad.tap("a")
        self.assertFalse(pad.m[0xC50D])

    def test_unlaunchable_bridge(self):
        pad = self.start(medal="land")
        pad.tap("up")
        self.assertIn("FLY", line(pad, 1))
        pad.tap("right")
        self.assertEqual((pad.m[0xC501], pad.m[0xC700 + 992 + 111]), (111, 0))
        self.assertEqual(line(pad, 1), "HOLD A TO FOLLOW")
        pad.tap("start", 32)
        self.assertEqual(line(pad, 2), "WALK TO A CLEAR PATH")
        pad.tap("b", 30)
        pad.tap("b a", 30)
        self.assertFalse(pad.m[0xC510])
        pad.tap("left")
        pad.tap("b a", 30)
        self.assertTrue(pad.m[0xC510])
