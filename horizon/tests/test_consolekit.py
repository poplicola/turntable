"""Keep the browser cartridge identical to the downloadable game."""

from base64 import b64decode
import gzip
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import consolekit
from channel.build import cartridge
from channel.course import defaults


class Console(unittest.TestCase):
    def test_player_includes_source_and_never_changes_the_image(self):
        rom = bytes(cartridge(defaults()))
        with TemporaryDirectory() as td:
            path = Path(td) / "boat.gbc"
            output = Path(td) / "Play.html"
            path.write_bytes(rom)
            consolekit.standalone(path, output)
            page = output.read_text(encoding="utf-8")
            data = re.search(r"Blob\(\[decode\('([a-zA-Z0-9+/=]+)'\)", page)[1]
            self.assertEqual(gzip.decompress(b64decode(data)), rom)
            for field, name in (
                ("wasmPayload", "handheld.wasm"),
                ("sourcePayload", "source.zip"),
            ):
                payload = re.search(field + r"='([a-zA-Z0-9+/=]+)'", page)[1]
                self.assertEqual(
                    b64decode(payload), (consolekit.HERE / name).read_bytes()
                )
            self.assertEqual(page.count("</script>"), 1)
            with self.assertRaises(FileExistsError):
                consolekit.standalone(path, output)
            path.write_bytes(rom[:-1] + bytes([rom[-1] ^ 1]))
            with self.assertRaisesRegex(ValueError, "checksum"):
                consolekit.standalone(path)
        with ZipFile(consolekit.HERE / "source.zip") as z:
            self.assertIsNone(z.testzip())
            self.assertTrue(
                {
                    "LICENSE",
                    "inih.txt",
                    "blip_buf.txt",
                    "build.sh",
                    "local.c",
                    "version.c",
                    "src/third-party/blip_buf/blip_buf.c",
                    "src/gb/core.c",
                }
                <= set(z.namelist())
            )
            for token in z.read("build.sh").decode().split():
                if token.endswith(".c"):
                    self.assertIn(token, z.namelist())

    @unittest.skipUnless(shutil.which("node"), "Optional local WebAssembly check")
    def test_embedded_race_picture_and_sound(self):
        with TemporaryDirectory() as td:
            rom = Path(td) / "boat.gbc"
            rom.write_bytes(bytes(cartridge(defaults())))
            script = Path(td) / "smoke.cjs"
            script.write_text(
                (consolekit.HERE / "device.js").read_text(encoding="utf-8")
                + r"""
const fs=require('fs'),assert=require('node:assert/strict');
const moduleData=new WebAssembly.Module(fs.readFileSync(process.argv[2]));
const data=fs.readFileSync(process.argv[3]);
const game=machine(moduleData,data);
const frames=[];let peak=0, samples=0;
for(let i=0;i<600;i++){
 const n=game.step(i>204 && i<211 ? 8 : i>250 ? 1:0);
 samples+=n;
 for(let j=0;j<2*n;j++)peak=Math.max(peak,Math.abs(game.audio[j]));
 if(i===200||i===580)frames.push(Buffer.from(game.frame));
}
assert.notDeepEqual(frames[0],frames[1]);
assert(new Set(frames[0]).size>10);
assert(peak>500&&samples>450000);
assert.throws(()=>machine(moduleData,data.slice(0,512)));
assert.throws(()=>machine(moduleData,data,new Uint8Array(8192)));
""",
                encoding="utf-8",
            )
            subprocess.run(
                ["node", script, consolekit.HERE / "handheld.wasm", rom],
                check=True,
                timeout=30,
            )
