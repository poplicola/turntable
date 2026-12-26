import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from hashlib import sha256
from channel.course import defaults
from channel.build import cartridge, drive
from cartcheck import check, identify, differences, plan
import json


class Handheld(unittest.TestCase):
    def test_isolation(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            game = p / "First.gbc"
            data = cartridge(defaults())
            game.write_bytes(data)
            save = game.with_suffix(".sav")
            save.write_bytes(b"keep")
            report, shots = check(game, boot=True)
            self.assertEqual(len(shots), 1)
            self.assertEqual(report["kind"], "Race")
            self.assertEqual(report["frames"], 210)
            self.assertEqual(differences(report, report), [])
            self.assertEqual(differences(report, dict(report, banks=99)), ["banks"])
            with self.assertRaisesRegex(ValueError, "test mode"):
                differences(report, dict(report, mode="replay"))
            self.assertEqual(save.read_bytes(), b"keep")
            self.assertEqual(game.read_bytes(), data)
            with self.assertRaisesRegex(ValueError, "boot"):
                check(game)
            with self.assertRaisesRegex(ValueError, "checksum"):
                identify(data[:-1] + bytes([data[-1] ^ 2]))

    def test_wrong_replay(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            data = cartridge(defaults())
            game = p / "Race.gbc"
            game.write_bytes(data)
            (p / "SHA256.txt").write_text(sha256(data).hexdigest())
            drive(data, defaults(), p)
            report, _ = check(game)
            self.assertEqual(report["checks"], 7)
            (p / "inputs.json").write_text(
                json.dumps([dict(buttons="", frames=report["frames"])])
            )
            with self.assertRaisesRegex(ValueError, "race result"):
                check(game)
            for bad in [True, 0, -20, 400000]:
                (p / "inputs.json").write_text(
                    json.dumps([dict(buttons="", frames=bad)])
                )
                with self.assertRaisesRegex(ValueError, "input length"):
                    plan(p, "Race", report["sha256"], 3, False)
