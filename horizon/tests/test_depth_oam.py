"""Check that PyBoy never has to reject an object, even in a crowded atrium."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from depths import replay
from depths.build import cartridge


class DepthObjectBudget(unittest.TestCase):
    def test_six_moths_share_the_lamp(self):
        spec = {
            "title": "CROWD",
            "nights": [
                {
                    "name": "ATRIUM",
                    "light": "dusk",
                    "rows": [
                        "#########",
                        "#...O...#",
                        "#..MMM..#",
                        "#..MMM..#",
                        "#...^...#",
                        "#.......#",
                        "#########",
                        "#########",
                        "#########",
                    ],
                }
            ],
        }
        with TemporaryDirectory() as temp:
            rom = cartridge(spec, cache=Path(temp))

        result = replay.play(rom, spec)
        self.assertLessEqual(result["peak_objects_per_line"], 10)
