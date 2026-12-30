"""Mothlight score, pulse/wave tuning and ROM packing contracts."""

import unittest

from panorama import nocturne


class NocturneTest(unittest.TestCase):
    def test_periods(self):
        self.assertEqual(nocturne.pitch("."), 0)
        self.assertEqual(nocturne.pitch("a4!"), 1750)
        self.assertEqual(nocturne.pitch("C#5"), nocturne.pitch("Db5"))
        with self.assertRaises(ValueError):
            nocturne.pitch("A0")

    def test_cues(self):
        score = nocturne.render()
        names = [piece[0] for piece in nocturne.PIECES]
        # The ending number is added to the first of these three offsets.
        i = names.index("sky")
        self.assertEqual(names[i : i + 3], ["sky", "warden", "sun"])
        tunes = set()
        for name, music, ticks, loop in nocturne.PIECES:
            self.assertIn("SONG_" + name.upper(), score)
            self.assertIn(name + "_part", score)
            self.assertGreater(ticks, 4)
            self.assertNotIn(music, tunes)
            tunes.add(music)
            self.assertEqual(loop, name in ("night", "second", "trial", "trail"))

    def test_music_placement(self):
        def room(count, start, end):
            return {"positions": count, "banks": [1, 2, 3, start, end]}

        candidate = room(57, 71, 79)
        self.assertEqual(nocturne.score_bank([room(18, 10, 13), candidate]), 78)
        for bad in (room(58, 71, 79), room(57, 71, 78), room(57, 249, 257)):
            with self.assertRaises(ValueError):
                nocturne.score_bank([bad])
