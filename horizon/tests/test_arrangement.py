"""Exercise the audible parts of a score, including notes added by the C player."""

import re
import unittest
from pathlib import Path

from channel.editor import preview_tables, write
from channel.tables import header
from soundtrack import (
    GROOVES,
    THEMES,
    TONES,
    compile_track,
    validate,
)


class Arrangement(unittest.TestCase):
    def test_instrument_header(self):
        reference = compile_track("harbor", "harbor")
        for tone_id, tone in enumerate(TONES):
            for groove_id, groove in enumerate(GROOVES):
                for vary in (True, False):
                    config = dict(tone=tone, groove=groove, variation=vary)
                    score = compile_track(config, "harbor")
                    self.assertEqual(score[4:], reference[4:])
                    self.assertEqual(score[2] >> 2 & 3, tone_id)
                    self.assertEqual(score[3] >> 1 & 7, groove_id)
                    self.assertEqual(bool(score[3] & 16), not vary)

        for value in [
            dict(tone=""), dict(tone=None), dict(groove="piano"),
            dict(groove=0), dict(variation="true"), dict(variation=1),
        ]:
            with self.assertRaises(ValueError):
                validate(value)

    def test_player_pitch_range(self):
        # The last pass adds an octave to some bass notes. Pulse replies
        # can also climb that high, independently of a custom melody.
        for theme in THEMES:
            for shift in range(-5, 6):
                for variant in range(3):
                    score = compile_track(dict(transpose=shift), theme, variant)
                    root = 1 + (score[2] >> 4)
                    self.assertGreaterEqual(root, 1)
                    self.assertLessEqual(root + 40, 60)
                    self.assertLessEqual(max(score[80:112]) + 12, 60)
                    self.assertGreaterEqual(min(score[112:]), 1)
                    self.assertLessEqual(max(score[112:]) + 12, 60)
                    self.assertLessEqual(max(score[4:80]), 60)

    def test_preview_tables(self):
        data = preview_tables()
        self.assertEqual(len(data["pitches"]), 61)
        self.assertEqual(len(data["waves"]), 16 * len(TONES))
        self.assertEqual(len(data["timbres"]), 3 * len(TONES))
        self.assertEqual(len(data["beats"]), 16 * len(GROOVES))
        self.assertEqual(data["beats"][-16:], [0] * 16)
        self.assertEqual(len(data["ending"]), 14)
        self.assertEqual(len(data["win"][:8]), 8)
        self.assertEqual(data["ending"][10], 4)

    def test_exported_editor_includes_current_rom_and_tables(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            editor = write(Path(tmp) / "editor.html")
            bundled = Path(__file__).resolve().parents[1] / "Water Race.html"
            self.assertEqual(editor.read_bytes(), bundled.read_bytes())

    def test_banking_table_still_traces_the_whole_river(self):
        # Removing the tail of each bend makes room for the player.
        raw = re.search(r"banking\[\]=\{([^}]+)\}", header())[1]
        bends = list(map(int, raw.split(",")))
        self.assertEqual(len(bends), 49 * 48)
        for bend in range(49):
            short = bends[48 * bend:48 * (bend + 1)]
            full = [round(bend * max(0, 1 - h / 48) ** 2) for h in range(88)]
            self.assertEqual(short + [0] * 40, full)


if __name__ == "__main__":
    unittest.main()
