import unittest
from argparse import ArgumentParser
from cabinet.build import background, check, grade
from cabinet.remix import series
from cabinet.scenery import scene
from cabinet.places import requested, dress, PLACES
from cabinet.stages import MODES
from pitch_routes import plan
from playtest import install
import numpy as np


class Places(unittest.TestCase):
    def test_pitch(self):
        p = ArgumentParser()
        install(p.add_subparsers(dest="cmd"))
        text = "Make me a haunted miniature golf game set on floating islands, with nine increasingly difficult holes and a spooky soundtrack."
        mode, folder, brief = plan(p.parse_args(["pitch", text]))
        self.assertEqual(
            (mode, brief["place"], brief["missions"]), ("golf", "haunted", 9)
        )
        self.assertIsNone(requested("without ghosts"))
        self.assertEqual(requested("floating islands"), "clouds")

    def test_art_and_score(self):
        for mode in MODES:
            for place in PLACES:
                game = series(mode, 3, "apple")
                dress(game, place, "apple")
                for j, (b, _, _) in enumerate(check([game])):
                    self.assertEqual(b.spec["place"], place)
                    raw = background(mode, j, place)
                    self.assertEqual(len(raw), 56)
                    self.assertNotEqual(raw, background(mode, j))
                    self.assertEqual(grade(raw, "original"), raw)
                    art, xy = scene(mode, j, b.spec, 9)
                    other, otherxy = scene(mode, j, dict(b.spec, place=None), 9)
                    self.assertEqual(xy, otherxy)
                    self.assertFalse(np.array_equal(art, other))
        game["stages"][0]["place"] = "missing"
        with self.assertRaisesRegex(ValueError, "backdrop"):
            check([game])
