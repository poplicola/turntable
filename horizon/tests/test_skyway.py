"""Smoke checks for both Skyway page writers, independent of Wind Atlas."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class SkywayTest(unittest.TestCase):
    def test_model(self):
        subprocess.run([sys.executable, "-B", "skyway/check_steady.py"], cwd=ROOT, check=True)

    @unittest.skipUnless(shutil.which(os.environ.get("CXX", "c++")), "needs C++17")
    def test_preview(self):
        spec = {
            "name": "ISLAND",
            "start": [5, 26, -19],
            "speed": 0.75,
            "focal": 89,
            "seed": 216,
            "keys": [[0, 7, -3, 0], [55, -12, 0, 14], [120, 18, 4, -2]],
            "features": [[0, "BEND"]],
            "goal": 1,
            "gates": [[74, -5, 8, 3]],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            course = root / "short.json"
            course.write_text(json.dumps(spec))
            command = [sys.executable, "-B", "start.py", "skyway", str(course)]
            exports = []
            for mode, options in (("classic", []), ("steady", ["--scenery", "steady"])):
                out = root / mode
                subprocess.run([*command, *options, "--preview", str(out)], check=True, cwd=ROOT)
                with Image.open(out / "preview.png") as image:
                    image.verify()
                data = (out / "views.bin").read_bytes()
                self.assertEqual(len(data), 64 + 120 * 4096)
                views = np.frombuffer(data, "u1", offset=64).reshape(120, 4096)
                attrs = views[:, 3392:3968].reshape(120, 18, 32)[:, :, :20]
                self.assertFalse(np.any(attrs & 0x90))
                self.assertTrue(np.all((attrs & 8) == ((np.arange(120) % 2) * 8)[:, None, None]))
                exports.append((data[:64], views.copy()))
            self.assertEqual(exports[0][0], exports[1][0])
            np.testing.assert_array_equal(exports[0][1][:, 3968:], exports[1][1][:, 3968:])
            self.assertFalse((root / "classic/scenery.json").exists())
            report = json.loads((root / "steady/scenery.json").read_text())
            self.assertEqual(report["views"], 120)
            digest = hashlib.sha256(exports[1][1][:, :3968].tobytes()).hexdigest()
            self.assertEqual(report["graphics_sha256"], digest)
            for metric in ("color_error", "wrong_pixels"):
                self.assertLessEqual(report["steady"][metric], report["classic"][metric])
