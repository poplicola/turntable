import base64
import hashlib
import unittest
from consolekit.runs import export,from_buttons
from consolekit import player


class RunFormat(unittest.TestCase):
    def test_recording(self):
        raw = from_buttons([dict(frames=200,buttons=""),dict(frames=3,buttons="start up b")])
        self.assertEqual(raw,bytes(200)+bytes([74])*3)
        doc = dict(format="Turntable Run 1",sha256=hashlib.sha256(b"original").hexdigest(),frames=203,buttons=base64.b64encode(raw).decode())
        self.assertEqual(export(b"original",doc),raw)
        with self.assertRaises(ValueError):
            export(b"changed",doc)
        for extra in [dict(frames=True),dict(frames=100),dict(buttons="***"),dict(buttons="A"*400001),dict(format=None)]:
            with self.assertRaises(ValueError):
                export(b"original",dict(doc,**extra))

    def test_invalid_actions(self):
        for row in [dict(frames=300001,buttons=""),dict(frames=2,buttons="turn"),dict(buttons="b"),None]:
            with self.assertRaises(ValueError):
                from_buttons([row])

    def test_plain_player(self):
        code=player("async()=>null")
        self.assertIn("/*demostart*/null/*demoend*/",code)
        self.assertNotIn("/*timeline*/",code)
        self.assertNotIn("/*creator*/",code)

    def test_cut(self):
        from reel import from_run
        from tempfile import TemporaryDirectory
        import json
        from pathlib import Path
        from unittest.mock import Mock
        with TemporaryDirectory() as temp:
            root=Path(temp)
            game=root/"Game.gbc"
            game.write_bytes(b"game")
            tape=root/"Run.json"
            raw=bytes(400)+bytes([3])*700
            tape.write_text(json.dumps(dict(format="Turntable Run 1",sha256=hashlib.sha256(b"game").hexdigest(),frames=len(raw),buttons=base64.b64encode(raw).decode())))
            camera=Mock()
            from_run(camera,game,str(tape),1000)
            self.assertEqual([a.args for a in camera.pad.call_args_list],[(100,"",False),(300,"",True),(600,"a b",True)])
            self.assertEqual(camera.gb.stop.call_count,1)
            for end in [0,-1,1101]:
                with self.assertRaises(ValueError):
                    from_run(camera,game,str(tape),end)
