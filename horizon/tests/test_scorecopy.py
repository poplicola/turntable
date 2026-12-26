"""Changing the music must not replace the rest of the game."""

from pathlib import Path
from tempfile import TemporaryDirectory
import copy
import json
import unittest

import scorecopy
from channel.course import defaults


class Scores(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.file = Path(work.name) / "draft.score.json"
        self.docs = {"courses.json": defaults()}
        self.kit = scorecopy.collect(self.docs)
        self.changes = [
            {
                "target": scorecopy.target(self.kit, t),
                "music": {"theme": "harbor", "tone": "reed"},
            }
            for t in self.kit["tracks"]
        ]

    def apply(self, updates):
        self.file.write_text(json.dumps(dict(format=scorecopy.FORMAT, changes=updates)))
        return scorecopy.apply(self.docs, self.file)

    def test_carries_edits_across_a_renamed_course_and_leaves_the_source(self):
        self.docs["courses.json"][1]["name"] = "NIGHT RUN"
        original = copy.deepcopy(self.docs)
        actual = self.apply(self.changes[1:])
        self.assertEqual(original, self.docs)
        for i in (1, 2):
            original["courses.json"][i]["music"] = self.changes[i]["music"]
        self.assertEqual(original, actual)

    def test_rejects_wrong_format_and_extra_targets(self):
        self.file.write_text(json.dumps(self.docs))
        with self.assertRaises(ValueError):
            scorecopy.apply(self.docs, self.file)
        for bad in [
            [],
            [self.changes[0]] * 2,
            [dict(self.changes[0], music={"frames": 1024})],
            [dict(self.changes[0], target=["../course.json", "race", [0]])],
            [dict(self.changes[0], target=["courses.json", "race", [0, "gates"]])],
            [dict(self.changes[0], story="do not import")],
        ]:
            with self.subTest(update=bad), self.assertRaises(ValueError):
                self.apply(bad)

    def test_island_score_leaves_terrain_and_art_alone(self):
        source = Path(__file__).resolve().parents[1] / "examples" / "ember-wood.json"
        world = json.loads(source.read_bytes())
        self.docs = {"maps/1.json": world}
        change = {
            "target": ["maps/1.json", "island", []],
            "music": {"theme": "orchard", "tone": "reed"},
        }
        result = self.apply([change])
        self.assertEqual(result, {"maps/1.json": dict(world, music=change["music"])})

    def test_browser_save_preserves_both_islands(self):
        import remix
        import studio

        maps = Path(__file__).resolve().parents[1] / "mosswater"
        save = self.file.parent / "Islands.json"
        levels = [json.loads((maps / f"{i}.json").read_bytes()) for i in (1, 2)]
        save.write_text(json.dumps(levels))
        self.assertTrue(studio.collect(save)["islandSave"])
        cmd, docs = remix.read(save)
        self.assertEqual(cmd, "build")
        self.assertEqual(list(docs.values()), levels)
        self.docs = docs
        for setting in (
            "auto",
            "effects",
            "off",
            {"theme": "orchard", "cues": {"pickup": "G6 B4"}},
        ):
            result = self.apply(
                [{"target": ["maps/1.json", "island", []], "music": setting}]
            )
            self.assertEqual(
                list(result.values()), [dict(levels[0], music=setting), levels[1]]
            )
        save.write_text("[{}, {}]")
        with self.assertRaises(ValueError):
            remix.read(save)
