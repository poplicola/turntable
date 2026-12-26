from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

import maker
import quest
import storybook


class Storybook(unittest.TestCase):
    def test_project_from_browser(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            maps = root / "old" / "maps"
            maker.make(maps, 707, "KITEFALL", 3)
            quest.dress(maps)
            kit = storybook.pack(maps.parent)
            self.assertEqual(len(kit["titles"]), 3)
            data = kit["docs"]
            data[storybook.BOOK] = kit["spec"]
            data[storybook.BOOK]["stops"][0]["npc"] = "ALEX"
            story = root / "project.json"
            story.write_text(json.dumps({"format": "Turntable Story 1", "maps": data}))
            restored = storybook.restore(story, root / "new")
            self.assertEqual(quest.read(restored)["stops"][0]["npc"], "ALEX")
            with self.assertRaises(FileExistsError):
                storybook.restore(story, root / "new")

    def test_saves_with_unrelated_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            story = root / "project.json"
            for name in ("", "../5.json", "1.json\n", "X/1.json", "/2.json", "6.json"):
                data = {storybook.BOOK: {}, name: {}}
                story.write_text(
                    json.dumps({"format": "Turntable Story 1", "maps": data})
                )
                with self.assertRaisesRegex(ValueError, "Unknown map"):
                    storybook.restore(story, root / "out")
                self.assertFalse((root / "out").exists())
