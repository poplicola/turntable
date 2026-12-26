"""The launcher must never install game packages into the caller's Python."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import os
import sys
import start
import preflight


class Setup(TestCase):
    def test_templates_and_boot(self):
        with redirect_stdout(StringIO()) as captured:
            preflight.check()
        self.assertIn("Wakebreak", captured.getvalue())

    def test_old_versions_are_not_reused(self):
        for package, old in [("numpy", "1.26"), ("pyboy", "2.9.0"), ("Pillow", "10.4")]:
            with self.subTest(package=package):
                versions = {
                    "numpy": "2.3",
                    "pyboy": "2.9.1",
                    "Pillow": "12.0",
                    package: old,
                }
                with mock.patch("importlib.metadata.version", side_effect=versions.get):
                    self.assertFalse(start.ready())

    def test_existing_environment_offline(self):
        with (
            TemporaryDirectory() as folder,
            mock.patch.object(start, "ROOT", Path(folder)),
        ):
            env = Path(folder) / ".workshop"
            exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            exe.parent.mkdir(parents=True)
            exe.touch()
            (env / "pyvenv.cfg").touch()
            (env / "installed.txt").write_bytes(b"requirements")
            (Path(folder) / "requirements.txt").write_bytes(b"requirements")
            with mock.patch("subprocess.run", side_effect=AssertionError):
                self.assertEqual(start.local(), exe)

    def test_protect_existing_directory(self):
        with (
            TemporaryDirectory() as folder,
            mock.patch.object(start, "ROOT", Path(folder)),
        ):
            env = Path(folder) / ".workshop"
            env.mkdir()
            (env / "notes").write_text("hello")
            with self.assertRaisesRegex(RuntimeError, "Move"):
                start.local()
            self.assertEqual((env / "notes").read_text(), "hello")

    def test_failed_setup_does_not_loop(self):
        with (
            mock.patch.dict(os.environ, HORIZON_BOOTSTRAP="1"),
            mock.patch.object(sys, "argv", ["arcade.py", "gallery"]),
        ):
            with self.assertRaisesRegex(SystemExit, "start.py prepare"):
                start.run("arcade.py")
