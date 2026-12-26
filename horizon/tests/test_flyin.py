"""Exercise the real camera and controller route on a bridge crossing."""

from base64 import b64decode
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image

from consolekit.runs import opening
from islands import build
from orbit128 import render
import sculpt
from verify import Tester as Pad

ROOT = Path(__file__).resolve().parents[1]


class FieldCamera(TestCase):
    def test_turn_dial_points_same_way_at_every_height(self):
        data = json.loads((ROOT / "examples/far-vale.json").read_bytes())
        world = sculpt.check(data)
        for lens in range(3):
            for angle in (0, 32, 64, 96, 111):
                with self.subTest(lens=lens, angle=angle):
                    preview = sculpt.view(dict(world=data, angle=angle, lens=lens))
                    image, points = render.render(world, angle, lens=lens)
                    with Image.open(BytesIO(b64decode(preview["image"]))) as im:
                        self.assertEqual(image.tobytes(), im.tobytes())
                    for mark in preview["markers"]:
                        self.assertEqual(
                            list(points[mark["cell"]]), [mark["x"], mark["y"]]
                        )

    def test_launch_before_bridge(self):
        data = json.loads((ROOT / "examples/far-vale.json").read_bytes())
        rows = data["map"]
        rows[8] = rows[8].replace("@", ".")
        rows[7] = rows[7][:5] + "@" + rows[7][6:]
        rows[:] = [row.replace("*", ".") for row in rows]
        rows[7] = rows[7][:10] + "*" + rows[7][11:]
        data.pop("story")
        with TemporaryDirectory() as name:
            folder = Path(name)
            src = folder / "1.json"
            src.write_text(json.dumps(data))
            rom = build([src], ROOT / "island-runtime.json", folder / "cache")
            tape = opening(rom)
            self.assertTrue(tape)
            self.assertEqual(tape.strip(bytes([0])), bytes([8]) * 4)
            pad = Pad(rom)
            try:
                pad.campaign([src], [], [])
                self.assertEqual(pad.m[0xC521] & 1, 1)
                glide = next(row for row in pad.shots if row["label"] == "glide")
                self.assertEqual(glide["state"][1], 110)
                self.assertTrue(any(e["buttons"] == "b a" for e in pad.log))
            finally:
                pad.gb.stop(save=False)
