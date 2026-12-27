"""Check native editable title tiles, including word boundaries and odd centering."""
import re
import unittest
import numpy as np
from firmament import build, HERE
from firmament.land import encode
from firmament.test_flightway import practice
from reel import Camera


class NativeTitles(unittest.TestCase):
    def test_word_boundaries_and_single_word_fallback(self):
        alphabet = [list(map(int, row.split(','))) for row in re.findall(
            r'\{([0-9,]+)\}', (HERE.parent / 'runtime/glyphs.h').read_text())]
        cases = {
            '12345 67890': ('12345', '67890'),
            'CASCADE CREW': ('CASCADE', 'CREW'),
            'BANK AND RETURN': ('BANK AND', 'RETURN'),
            'ABCDEFGHIJK': ('ABCDEF', 'GHIJK'),
            'ABCDEFGHIJKLMNO': ('ABCDEFGH', 'IJKLMNO'),
            'A BCDEFGHIJ': ('A', 'BCDEFGHIJ'),
            'ABCDEFGHIJ K': ('ABCDEFGHIJ', 'K'),
            'ABCD EFGHI JKLM': ('ABCD', 'EFGHI JKLM'),
            'AB CDEFGHIJKLMN': ('AB CDEFG', 'HIJKLMN'),
            'A B C D E F G H': ('A B C D', 'E F G H'),
        }
        for title, lines in cases.items():
            with self.subTest(title=title):
                spec = practice([0, 0, 0], 2)
                spec['title'] = title
                camera = Camera(build.cartridge(spec))
                try:
                    camera.pad(205)
                    self.assertEqual(camera.m[0xC500], 0)
                    width = max(map(len, lines))
                    self.assertLessEqual(width, 10)
                    expected = np.zeros((16, width * 8), np.uint8)
                    for row, line in enumerate(lines):
                        left = (width - len(line)) * 4
                        for column, char in enumerate(line):
                            glyph = 0 if char == ' ' else (36 if char == '0' else int(char) + 26) if char.isdigit() else ord(char) - 64
                            for y, bits in enumerate(alphabet[glyph]):
                                for x in range(5):
                                    if bits & (16 >> x):
                                        expected[row * 8 + y, left + column * 8 + x + 1] = 3 if y < 4 else 2
                    for row in range(2):
                        glyph = expected[row*8:row*8+8].copy()
                        mask = glyph > 0
                        halo = mask.copy()
                        halo[1:] |= mask[:-1]
                        halo[:-1] |= mask[1:]
                        halo[:,1:] |= mask[:,:-1]
                        halo[:,:-1] |= mask[:,1:]
                        expected[row*8:row*8+8][halo & ~mask] = 1
                    packed = b''.join(encode(expected[:, x:x + 8]) for x in range(0, width * 8, 8))
                    self.assertEqual(bytes(camera.m[1, 0x86C0:0x86C0 + len(packed)]), packed)
                finally:
                    camera.gb.stop(False)
