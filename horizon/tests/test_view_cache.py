"""A cache hit must be indistinguishable from drawing every page again."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from depths.build import cartridge
from depths.layout import parse
from depths.lens import Lens
from depths.pages import fingerprint


def hall(line="W>..M..OW"):
    return dict(
        title="OWL",
        nights=[
            dict(
                name="FIRST", light="tide", rows=["WWWWWWWWW", line] + ["WWWWWWWWW"] * 7
            )
        ],
    )


class Views(TestCase):
    def test_cache_hit_and_recovery(self):
        spec = hall()
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            data = cartridge(spec, cache=tmp)
            spec["title"] = "BIRDS"
            level = spec["nights"][0]
            level.update(
                music="off", light="dawn", rows=hall("W>M....OW")["nights"][0]["rows"]
            )
            expected = cartridge(spec)
            self.assertNotEqual(data, expected)
            with patch(
                "depths.pages.section", side_effect=AssertionError("Redrew the walls")
            ):
                self.assertEqual(cartridge(spec, cache=tmp), expected)
            (cache,) = Path(tmp).glob("*.bin")
            correct = cache.read_bytes()
            broken = bytearray(correct)
            broken[777] ^= 1
            cache.write_bytes(broken)
            self.assertEqual(cartridge(spec, cache=tmp), expected)
            self.assertEqual(cache.read_bytes(), correct)
            cache.write_bytes(correct[:32])
            self.assertEqual(cartridge(spec, cache=tmp), expected)
            self.assertEqual(cache.read_bytes(), correct)

    def test_authored_wall_and_automatic_perch_invalidate(self):
        def key(spec):
            return fingerprint(Lens(*parse(spec)))

        original = hall()
        self.assertNotEqual(key(original), key(hall("L>..M..OW")))
        first = hall("#M.>..O.#")
        last = hall("#O.>...M#")
        self.assertNotEqual(key(first), key(last))
