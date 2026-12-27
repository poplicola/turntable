import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from depths.layout import generate
from lantern import data,write

class AuthoredProject(unittest.TestCase):
    def test_exact_authored_project_and_folder(self):
        with TemporaryDirectory() as temp:
            root=Path(temp)
            for count in (1,5):
                project=generate('authored','MY ABBEY',count)
                (root/'depths.json').write_text(json.dumps(project))
                for source in (root,root/'depths.json'):
                    kit=data('unused',source)
                    self.assertEqual(kit['game'],project)
                    self.assertEqual(kit['initialCount'],count)
                out=root/f'Editor-{count}.html';write(out,project=root)
                self.assertIn('"initialCount":'+str(count),out.read_text())
    def test_default_keeps_three_night_opening_and_five_templates(self):
        kit=data('moon')
        self.assertEqual(kit['initialCount'],3)
        self.assertEqual(len(kit['game']['nights']),5)
    def test_invalid_authored_project_is_rejected(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)/'depths.json';path.write_text('{"title":"BAD","nights":[]}')
            with self.assertRaises(ValueError):data('moon',path)
