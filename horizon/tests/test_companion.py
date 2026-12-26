import asyncio
import hashlib
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from companion import Cartridge, Desk, server


class ScopedProjects(unittest.TestCase):
    def test_only_known_handles_and_source_names(self):
        with TemporaryDirectory() as tmp:
            desk = Desk(tmp)
            for name in ("../other", "Far Vale.zip", None, "game", ""):
                with self.assertRaises(ValueError):
                    desk.example(name)
            p = desk.root / "game.gbc"
            p.write_bytes(b"first")
            game = Cartridge(
                p, hashlib.sha256(b"first").hexdigest(), {"project.json": {}}, {}
            )
            desk.games["local"] = game
            self.assertEqual(game.bytes(), b"first")
            for key in ("", "../local", str(p)):
                with self.assertRaises(ValueError):
                    desk.game(key)
            for edit in (
                {"../project.json": {}},
                {"other.json": {}},
                {},
                [],
                {"project.json": "Z" * 524289},
            ):
                with self.assertRaises(ValueError):
                    desk.edit("local", edit)
            self.assertEqual(list(desk.root.iterdir()), [p])
            p.write_bytes(b"second")
            with self.assertRaisesRegex(ValueError, "changed"):
                game.bytes()

    @unittest.skipUnless(importlib.util.find_spec("mcp"), "Optional MCP package")
    def test_client_tools(self):
        with TemporaryDirectory() as tmp:
            app = server(tmp)
            tools = asyncio.run(app.list_tools())
            self.assertEqual(
                {t.name for t in tools},
                {
                    "make_game",
                    "example_game",
                    "read_game",
                    "edit_game",
                    "play_game",
                    "blind_games",
                },
            )
            self.assertFalse(list(Path(tmp).iterdir()))
