"""Follow editable flight and dungeon music from JSON to the emulated chip."""

import copy
import json
import unittest
import wave
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import chaptermix
from channel.link import checksums
from channel.rehearsal import fixture, record
from depths import build as vault
from depths import replay as walk
from firmament import build as sky
from firmament import replay as fly
from firmament import routes
from mixcheck import compare, remix
from soundtrack import compile_track
from studio import collect, write


def projects():
    """Use real geometry with all four combinations of the two sound switches."""
    flights = routes.generate()
    flights["routes"] *= 2
    flights["routes"] = [copy.deepcopy(route) for route in flights["routes"]]
    for i, route in enumerate(flights["routes"]):
        route.update(name=f"RINGS {i}", need=2, gates=route["gates"][:3])
    nights = [
        {
            "name": f"LAMP {i}",
            "light": ("dusk", "tide", "dawn")[i % 3],
            "rows": ["#########", "#>!M.O###"] + ["#########"] * 7,
        }
        for i in range(5)
    ]
    for stages in (flights["routes"], nights):
        stages[0]["music"] = "off"
        stages[1]["music"] = "effects"
        stages[2]["music"] = {"theme": "harbor", "sfx": False}
        stages[3].pop("music", None)
        stages[4]["music"] = {
            "transpose": -5,
            "notes": "C3 - E4 - A4 - F#4 -",
            "cues": {"pickup": "A5 C6"},
        }
    yield "flightway", "routes", flights, sky.cartridge, fly.play
    yield "depths", "nights", {"title": "TEST HALL", "nights": nights}, vault.cartridge, walk.play


class ChapterSound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.cases = []
        for mode, key, doc, build, play in projects():
            directory = Path(tmp.name) / mode
            folder = directory / "builds" / "run-001"
            folder.mkdir(parents=True)
            source = directory / (mode + ".json")
            source.write_text(json.dumps(doc))
            (directory / "prompt.json").write_text('{"title":"Notes","music":"ignore this"}')
            rom = build(doc)
            play(rom, doc, folder)
            path = folder / f"{mode}.gbc"
            path.write_bytes(rom)
            (folder / "SHA256.txt").write_text(f"{sha256(rom).hexdigest()}  {path.name}\n")
            cls.cases.append((mode, key, source, rom, path))

    def test_folder_and_renamed_download_match_the_cartridge(self):
        for mode, key, source, rom, _ in self.cases:
            kit = collect(source.parent)
            self.assertEqual(kit, collect(source))
            self.assertEqual(len(kit["files"]), 1)
            renamed = source.with_name("Saved music (2).json")
            renamed.write_bytes(source.read_bytes())
            self.assertEqual(kit["tracks"], collect(renamed)["tracks"])
            self.assertEqual(len(kit["tracks"]), 6 if mode == "flightway" else 5)
            for i, track in enumerate(kit["tracks"]):
                self.assertEqual(track["mode"], mode)
                self.assertEqual(track["path"], [key, i])
                at = (0x4180 if mode == "flightway" else 0x4380) + i * 256
                self.assertEqual(bytes(track["original"]), rom[at : at + 128])
            self.assertNotIn(
                "ignore this", write(source.parent, source.parent / "studio").read_text()
            )
            self.assertEqual(source.read_bytes(), renamed.read_bytes())

    def test_preserves_landscapes_and_rejects_bad_track_lists(self):
        for mode, key, source, _, _ in self.cases:
            copy_path = source.with_name("game.json")
            doc = json.loads(source.read_text())
            if mode == "flightway":
                doc[key][0]["world"] = {"sky": "#35a7bb", "trees": 4}
                copy_path.write_text(json.dumps(doc))
                self.assertEqual(collect(copy_path)["files"][0]["data"], doc)
            for invalid in [None, [], doc[key] * 2, [{}], [{"name": "A", "light": "winter"}]]:
                copy_path.write_text(json.dumps({**doc, key: invalid}))
                with self.assertRaises(ValueError):
                    collect(copy_path)

    def test_mask_only_changes_flags_and_checksum(self):
        for mode, _, _, original, _ in self.cases:
            roms = [original]
            if mode == "flightway" and len(original) == 512 * 1024:
                extended = bytearray(original + b"\xff" * len(original))
                extended[328] = 5
                checksums(extended)
                roms.append(bytes(extended))
            for rom in roms:
                for mask in range(4):
                    expected = bytearray(rom)
                    for i in range(rom[0x4010]):
                        expected[(0x4180 if mode == "flightway" else 0x4380) + i * 256] &= mask
                    checksums(expected)
                    self.assertEqual(sha256(remix(rom, mask)).digest(), sha256(expected).digest())
                broken = bytearray(rom)
                broken[0x4010] += 1
                checksums(broken)
                with self.assertRaises(ValueError):
                    remix(broken, 3)

    def test_recorded_effects_and_arrangements(self):
        for mode, _, source, _, _ in self.cases:
            flight = mode == "flightway"
            _, takes = fixture(compile_track("auto", "crystal"), flight, mode=mode)
            clips = {name: (frames, mix, cue) for name, frames, mix, cue in takes}
            self.assertEqual(clips["ending"][0], 132 if flight else 243)
            self.assertEqual("duel" in clips, not flight)
            self.assertEqual(clips["hurt"][2], 14)
            activity = {}
            out = source.parent / "effects"
            files = record(
                compile_track("effects", "crystal"), flight, out, mode=mode, activity=activity
            )
            self.assertEqual(set(files), set(activity))
            self.assertEqual(
                set(files),
                {
                    "pickup",
                    "clear",
                    "hurt",
                    "start",
                    *({"boost", "brake", "loss"} if flight else {"briar", "turn", "lamp", "step"}),
                },
            )
            for name, filename in files.items():
                with wave.open(str(out / filename)) as wav:
                    self.assertEqual(wav.getparams()[:4], (1, 2, 24000, 400 * len(activity[name])))
                    self.assertGreater(
                        np.ptp(np.frombuffer(wav.readframes(wav.getnframes()), "<i2")), 0
                    )
                # Isolated signals can use only pulse one and noise.
                self.assertTrue(set(activity[name]) <= set("0189"))
            self.assertIn("9", activity["hurt"])

    def test_mix_matches_every_original_and_respects_silence(self):
        for mode, _, _, rom, path in self.cases:
            dest = path.parent / "mix"
            dest.mkdir()
            save = path.with_suffix(".sav")
            save.write_bytes(b"Existing save")
            result = compare(path, dest)
            self.assertTrue(result.is_file())
            self.assertEqual(save.read_bytes(), b"Existing save")
            self.assertEqual(path.read_bytes(), rom)
            rows = json.loads((dest / "audio.json").read_text())
            self.assertEqual(len(rows), rom[0x4010] + 1)
            for i, row in enumerate(rows[:-1]):
                self.assertEqual(
                    (dest / row["file"]).read_bytes(),
                    (path.parent / "audio" / f"{i + 1:02d}.wav").read_bytes(),
                )
            retry = rows[-1]
            self.assertIn("pause", retry["sections"])
            self.assertEqual(retry["chapter"], 1)
            names = {cue["name"] for cue in retry["cues"]}
            self.assertTrue(
                ({"miss", "loss", "ring"} if mode == "flightway" else {"blocked"}) <= names
            )
            for row in rows:
                slot = (0x4180 if mode == "flightway" else 0x4380) + 256 * row["chapter"]
                for part, mask in (("full", 3), ("music", 1), ("effects", 2)):
                    take = row["takes"][part]
                    self.assertEqual(take["changed_frames"], 0)
                    self.assertEqual(take["mask"], rom[slot] & mask)
                    self.assertEqual(bool(take["audible"]), bool(take["mask"]))
                    self.assertEqual(len(take["apu"]), row["frames"])
                    self.assertEqual(bool(max(take["levels"])), bool(take["mask"]))

    def test_reject_wrong_sources_and_mismatched_replays(self):
        for _, _, _, rom, path in self.cases:
            for name, bad in (
                ("inputs.json", [{"buttons": "a", "frames": -1}]),
                ("audio.json", []),
            ):
                target = path.parent / name
                prior = target.read_bytes()
                try:
                    target.write_text(json.dumps(bad))
                    with self.assertRaises(ValueError):
                        chaptermix.verified(path.parent, rom, sha256(rom).hexdigest())
                finally:
                    target.write_bytes(prior)

    def test_reject_changed_wav(self):
        for mode, _, _, _, path in self.cases:
            target = path.parent / ("audio.wav" if mode == "flightway" else "audio/02.wav")
            prior = target.read_bytes()
            out = path.parent / "mismatched"
            out.mkdir()
            try:
                target.write_bytes(prior[:-2])
                with self.assertRaisesRegex(ValueError, "Recorded mix differs"):
                    compare(path, out)
                self.assertFalse((out / "Listen.html").exists())
            finally:
                target.write_bytes(prior)


if __name__ == "__main__":
    unittest.main()
