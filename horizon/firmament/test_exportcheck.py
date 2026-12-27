"""Catch mixed source, player and controller-tape exports before handoff."""

from argparse import ArgumentParser
from base64 import b64encode
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from consolekit import standalone
from firmament import build, install, rescue, routes, run
from firmament.exportcheck import verify


class ExportCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = rescue.generate()
        for route in cls.spec["routes"]:
            route.pop("world", None)
        cls.image = rescue.cartridge(cls.spec)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "rescue.json"
        self.source.write_text(json.dumps(self.spec))
        self.rom = self.root / "Game.gbc"
        self.rom.write_bytes(self.image)
        self.tape = self.root / "Run.json"
        self.record = dict(format="Turntable Run 1", sha256=sha256(self.image).hexdigest(),
                           frames=30, buttons=b64encode(bytes(30)).decode())
        self.tape.write_text(json.dumps(self.record))
        self.player = self.root / "Play.html"
        with redirect_stdout(StringIO()):
            standalone(self.rom, self.player, run=str(self.tape))

    def test_exact_export_and_receipt_preserves_existing_file(self):
        parser = ArgumentParser()
        install(parser.add_subparsers(dest="cmd", required=True))
        receipt = self.root / "Check.json"
        args = parser.parse_args(["flightway-check", str(self.root), str(self.rom),
                                  "--player", str(self.player), "--run", str(self.tape),
                                  "-o", str(receipt)])
        before = {p: p.read_bytes() for p in self.root.iterdir()}
        with redirect_stdout(StringIO()):
            report = run(args)
        self.assertTrue(report["rebuild_matches"] and report["player_matches"])
        self.assertEqual(report["player_recording_frames"], 30)
        self.assertEqual(report["native_replay"], "not run")
        self.assertEqual(report["player_runtime"], "not checked")
        self.assertIsNone(report["native_replay_kind"])
        self.assertFalse(report["hardware_verified"])
        self.assertEqual(json.loads(receipt.read_bytes()), report)
        original = receipt.read_bytes()
        with self.assertRaises(FileExistsError):
            run(args)
        self.assertEqual(receipt.read_bytes(), original)
        for path, data in before.items():
            self.assertEqual(path.read_bytes(), data)

    def test_changed_source_and_valid_but_different_player(self):
        other = deepcopy(self.spec)
        other["routes"][0]["rescues"][0]["raft"][0] = 10
        self.source.write_text(json.dumps(other))
        with self.assertRaisesRegex(ValueError, "Project rebuild differs"):
            verify(self.source, self.rom)
        self.source.write_text(json.dumps(self.spec))
        foreign = self.root / "Other.gbc"
        foreign.write_bytes(rescue.cartridge(other))
        page = self.root / "Other.html"
        with redirect_stdout(StringIO()):
            standalone(foreign, page)
        with self.assertRaisesRegex(ValueError, "different cartridge"):
            verify(self.source, self.rom, player=page)

    def test_run_identity_and_embedded_input_difference(self):
        self.record["sha256"] = "0" * 64
        self.tape.write_text(json.dumps(self.record))
        with self.assertRaisesRegex(ValueError, "original cartridge"):
            verify(self.source, self.rom, run=self.tape)
        self.record.update(sha256=sha256(self.image).hexdigest(),
                           buttons=b64encode(bytes([1]) * 30).decode())
        self.tape.write_text(json.dumps(self.record))
        with self.assertRaisesRegex(ValueError, "bundled recording"):
            verify(self.source, self.rom, player=self.player, run=self.tape)

    def test_no_demo_is_explicit_and_ambiguous_folder_rejected(self):
        plain = self.root / "Plain.html"
        with redirect_stdout(StringIO()):
            standalone(self.rom, plain)
        report = verify(self.source, self.rom, player=plain)
        self.assertIsNone(report["player_recording_frames"])
        with self.assertRaisesRegex(ValueError, "bundled recording"):
            verify(self.source, self.rom, player=plain, run=self.tape)
        (self.root / "flightway.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "explicitly"):
            verify(self.root, self.rom)

    def test_ring_export_and_damaged_cartridge(self):
        spec = routes.generate("exportcheck")
        self.source.write_text(json.dumps(spec))
        image = build.cartridge(spec)
        self.rom.write_bytes(image)
        self.assertEqual(verify(self.source, self.rom)["mission"], "rings")
        self.rom.write_bytes(image[:-1] + bytes([image[-1] ^ 1]))
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(self.source, self.rom)

    def test_damaged_player_and_duplicate_factories(self):
        page = self.player.read_text()
        for replacement in ("17", '"?"'):
            self.player.write_text(re.sub(r"(?<=/\*demostart\*/).*?(?=/\*demoend\*/)",
                                         replacement, page, count=1))
            with self.assertRaises(ValueError):
                verify(self.source, self.rom, player=self.player)
        self.player.write_text(page + "\n" + page)
        with self.assertRaisesRegex(ValueError, "unambiguous"):
            verify(self.source, self.rom, player=self.player)
        self.player.write_text(re.sub(r"decode\('[A-Za-z0-9+/=]+'\)",
                                     "decode('bm90LWd6aXA=')", page, count=1))
        with self.assertRaisesRegex(ValueError, "Damaged cartridge"):
            verify(self.source, self.rom, player=self.player)

    def test_edit_during_check_is_detected_without_overwriting_it(self):
        changed = deepcopy(self.spec)
        changed["title"] = "EDIT IN FLIGHT"
        replacement = json.dumps(changed).encode()
        original = rescue.cartridge

        def compile_then_edit(spec):
            image = original(spec)
            self.source.write_bytes(replacement)
            return image

        with patch.object(rescue, "cartridge", side_effect=compile_then_edit):
            with self.assertRaisesRegex(ValueError, "project changed during verification"):
                verify(self.source, self.rom, player=self.player)
        self.assertEqual(self.source.read_bytes(), replacement)


if __name__ == "__main__":
    unittest.main()
