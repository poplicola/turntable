"""Test the real Pocket Worlds mix workflow, including a muted first stage."""

import argparse
import json
import tempfile
import unittest
import wave
from itertools import pairwise
from pathlib import Path

import numpy as np

from arcade import run
from cabinet.stages import project
from mixcheck import compare, remix


class PocketMix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.folder = Path(tmp.name)
        golf, vault = project("golf"), project("vault")
        golf["stages"][0]["music"] = "off"
        golf["stages"][1]["music"] = {"theme": "cinder", "sfx": False}
        vault["stages"] = vault["stages"][:1]
        vault["stages"][0]["music"] = "effects"
        source = cls.folder / "project.json"
        source.write_text(json.dumps([golf, vault]))
        out = cls.folder / "build"
        run(
            argparse.Namespace(
                command="build",
                source=source,
                out=out,
                no_video=True,
                cache=cls.folder / "cache",
            )
        )
        cls.path = next(out.glob("*.gbc"))
        cls.rom = cls.path.read_bytes()

    def test_only_mask_the_score_slots_and_checksum(self):
        self.assertEqual(remix(self.rom, 3), self.rom)
        for mask in (0, 1, 2):
            isolated = remix(self.rom, mask)
            expected = bytearray(self.rom)
            for i in range(4):
                expected[0x8180 + i * 256] &= mask
            expected[334:336] = isolated[334:336]
            self.assertEqual(expected, isolated)

    def test_verified_mix_and_untouched_save(self):
        dest = self.folder / "mix"
        dest.mkdir()
        save = self.path.with_suffix(".sav")
        original = b"records!" * 1024
        save.write_bytes(original)
        page = compare(self.path, dest)
        self.assertEqual(save.read_bytes(), original)
        self.assertEqual(self.path.read_bytes(), self.rom)
        self.assertNotIn("/*AUDIO*/", page.read_text())
        rows = json.loads((dest / "audio.json").read_text())
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[-1]["replay"], "retry.json")
        self.assertIn("pause", rows[-1]["sections"])
        self.assertIn("blocked", [e["name"] for e in rows[-1]["cues"]])
        self.assertIn("putt", [e["name"] for e in rows[-1]["cues"]])
        self.assertTrue((dest / "retry.json").is_file())
        # A cartridge switches back to its first stage number before drawing
        # the title. The first clip must never eat the rest of that game.
        for first, second in pairwise(rows[:4]):
            self.assertLessEqual(first["frame"] + first["frames"], second["frame"])
        for row, mask in zip(rows, (0, 1, 3, 2, 3), strict=True):
            for key, part in (("full", 3), ("music", 1), ("effects", 2)):
                take = row["takes"][key]
                self.assertEqual(take["changed_frames"], 0)
                with wave.open(str(dest / take["file"]), "rb") as wav:
                    self.assertEqual(
                        wav.getparams()[:4], (1, 2, 24000, row["frames"] * 400)
                    )
                    samples = np.frombuffer(wav.readframes(wav.getnframes()), "<i2")
                self.assertEqual(bool(np.any(samples)), bool(mask & part))

    def test_reject_changed_source_and_inputs(self):
        for name, content in [
            ("project.json", b"[]"),
            ("inputs.json", b'[{"frames":-1,"buttons":"a"}]'),
            ("checkpoints.json", b"[]"),
        ]:
            with self.subTest(name=name):
                path = self.path.parent / name
                original = path.read_bytes()
                try:
                    path.write_bytes(content)
                    with self.assertRaises(ValueError):
                        compare(self.path, self.folder)
                finally:
                    path.write_bytes(original)

    def test_reject_replaced_recording(self):
        dest = self.folder / "changed"
        dest.mkdir()
        audio = self.path.parent / "audio.wav"
        original = audio.read_bytes()
        try:
            audio.write_bytes(original[:-2])
            with self.assertRaisesRegex(ValueError, "Recorded mix differs"):
                compare(self.path, dest)
            self.assertFalse((dest / "Listen.html").exists())
        finally:
            audio.write_bytes(original)
