import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
import remix


class Remixes(unittest.TestCase):
    def test_whole_project_or_inputs(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            for n, (name, cmd) in enumerate(remix.FILES.items()):
                path = root / str(n) / name
                path.parent.mkdir(parents=True)
                path.write_text('{"title":"PINE"}')
                archive = root / f"{n}.zip"
                with ZipFile(archive, "x") as z:
                    z.writestr("test/BUILD.txt", "Use start.py")
                    z.write(path, "test/" + name)
                self.assertEqual(remix.read(root / str(n)), remix.read(archive))
                self.assertEqual(
                    remix.read(archive), (cmd, {name: json.loads(path.read_text())})
                )

    def test_only_load_original_project_files(self):
        with TemporaryDirectory() as td:
            root = Path(td)
            for n, name in enumerate(
                (
                    "test/../bad",
                    "test/flightway.json",
                    "second/project.json",
                    "test/other.json",
                    "test/maps/5.json",
                )
            ):
                archive = root / f"{n}.zip"
                with ZipFile(archive, "x") as z:
                    z.writestr("test/project.json", "{}")
                    z.writestr(name, "{}")
                with self.assertRaises(ValueError):
                    remix.read(archive)
                self.assertFalse((root / "bad").exists())
