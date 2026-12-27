"""Rescue authoring keeps pilot counts through native review and reopening."""

from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import fieldwork
import instruments
import lab_flight
import playlab
import remix
import studio
from firmament import run
from workshop import main


class RescueTools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.project = cls.root / "Airlift"
        with redirect_stdout(StringIO()):
            cls.rom = run(Namespace(cmd="flightway", folder=cls.project,
                mission="rescue", seed="142", title="AIRLIFT", no_play=False))
        cls.proof = fieldwork.evidence(cls.rom)

    def test_native_review_counts_pilots(self):
        self.assertEqual(self.proof["mission"], "rescue")
        self.assertEqual([r["pilots"] for r in self.proof["rows"]], [2, 3, 4])
        report = fieldwork.notes(self.proof)
        text = json.dumps(report)
        self.assertIn("pilots saved", text)
        self.assertNotIn("rings", text)
        self.assertTrue(all("raft" in pictures for pictures in fieldwork.pictures(self.proof)))
        out = fieldwork.review(self.rom, self.root / "review")
        self.assertTrue(out.is_file())

    def test_rejects_forged_pilot_or_target_counts(self):
        original = fieldwork.read(self.rom.parent / "results.json")
        for field, value in (("pilots", 4), ("rings", 4)):
            report = deepcopy(original)
            report["routes"][0][field] = value
            with self.assertRaisesRegex(ValueError, "targets or scores"):
                lab_flight.evidence(dict(self.proof), self.rom.read_bytes(), report)
        report = deepcopy(original)
        next(m for m in report["marks"] if m["label"] == "clear")["state"][5] = 2
        with self.assertRaisesRegex(ValueError, "targets or scores"):
            lab_flight.evidence(dict(self.proof), self.rom.read_bytes(), report)

    def test_benchmark_and_reopen(self):
        folder = self.root / "benchmark"
        folder.mkdir()
        with redirect_stdout(StringIO()) as log:
            instruments.bench(self.rom, folder)
        self.assertIn("pilots saved", log.getvalue())
        self.assertNotIn("rings,", log.getvalue())
        command, docs = remix.read(self.project)
        self.assertEqual(command, "flightway-build")
        self.assertEqual(set(docs), {"rescue.json"})
        archive = self.root / "Rescue.zip"
        with ZipFile(archive, "x") as z:
            z.write(self.project / "rescue.json", "Airlift/rescue.json")
        self.assertEqual(remix.read(archive), (command, docs))
        kit = studio.collect(self.project)
        self.assertEqual(len(kit["tracks"]), 3)
        self.assertEqual(kit["files"][0]["name"], "rescue.json")
        self.assertEqual(kit["files"][0]["data"], docs["rescue.json"])

    def test_standalone_winch_benchmark_keeps_hold_duration(self):
        from firmament import rescue
        spec = rescue.generate()
        spec["routes"] = [spec["routes"][0]]
        route = spec["routes"][0]
        route.pop("world")
        route["hover"] = 90
        route["rescues"] *= 7
        data = rescue.cartridge(spec)
        self.assertEqual(instruments.flights(data)["routes"][0]["hover"], 90)
        standalone = self.root / "Winch.gbc"
        standalone.write_bytes(data)
        folder = self.root / "winch-benchmark"
        folder.mkdir()
        with redirect_stdout(StringIO()):
            instruments.bench(standalone, folder)
        result = json.loads((folder / "camera.json").read_text())["routes"][0]
        self.assertEqual(result["pilots"], 14)
        self.assertGreater(result["flight_frames"], 4096)

    def test_default_recorder_uses_rescue_buttons(self):
        from firmament import rescue
        from reel import Camera
        spec = rescue.generate()
        spec["routes"] = [spec["routes"][0]]
        spec["routes"][0].pop("world")
        spec["routes"][0]["hover"] = 48
        data = rescue.cartridge(spec)
        class Observed(Camera):
            hold = gate = missed = 0
            def pad(self, *args, **kwargs):
                super().pad(*args, **kwargs)
                self.hold = max(self.hold, self.m[0xC567])
                self.gate = max(self.gate, self.m[0xC504])
                self.missed = max(self.missed, self.m[0xC509])
        camera = Observed(data)
        try:
            instruments.take(camera, data)
            self.assertEqual(len(camera.shots), 900)
            self.assertGreater(camera.hold, 0)
            self.assertGreater(camera.gate, 0)
            self.assertEqual(camera.missed, 0)
        finally:
            camera.gb.stop(False)

    def test_iteration_does_not_apply_ring_model(self):
        with self.assertRaisesRegex(ValueError, "Edit rescue targets in Hangar"):
            playlab.project(self.project)

    def test_prompt_creates_editable_rescues_and_preserves_races(self):
        from firmament.rescue import flight
        from pitch_routes import choose
        self.assertEqual(choose("A rescue flight game"), "flightway")
        self.assertEqual(choose("An airlift with six routes"), "flightway")
        for count in (1, 6):
            folder = self.root / ("Prompt" + str(count))
            with redirect_stdout(StringIO()):
                main(["pitch", f"A silent airlift with {count} routes", "--maps-only", "-o", str(folder)])
            spec = fieldwork.read(folder / "rescue.json")
            flight(spec)
            self.assertEqual(len(spec["routes"]), count)
            self.assertTrue(all(r["music"] == "off" for r in spec["routes"]))
            self.assertFalse((folder / "flightway.json").exists())
        folder = self.root / "Race"
        with redirect_stdout(StringIO()):
            main(["pitch", "A flightway with no rescue missions", "--maps-only", "-o", str(folder)])
        self.assertTrue((folder / "flightway.json").exists())


if __name__ == "__main__":
    unittest.main()
