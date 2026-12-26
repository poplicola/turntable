"""Relink Flightway's fixed bank with GBDK. Normal builds use the prelinked snapshot."""

import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile
import zlib

from . import HERE

SOURCES = [HERE / "air.c", HERE.parent / "runtime/score.h", HERE.parent / "runtime/glyphs.h"]


def signature():
    digest = sha256()
    for f in SOURCES:
        digest.update(f.read_bytes())
    return digest.hexdigest()


def link(gbdk, out):
    lcc = (Path(gbdk) / "bin" / ("lcc.exe" if os.name == "nt" else "lcc")).resolve()
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        for path in SOURCES:
            (tmp / path.name).write_bytes(path.read_bytes())
        subprocess.run(
            [
                str(lcc),
                "-Wl-m",
                "-Wm-yC",
                "-Wm-yt0x19",
                "-Wm-ynFLIGHTWAY",
                "-o",
                "air.gbc",
                "air.c",
            ],
            cwd=tmp,
            check=True,
        )
        rom = (tmp / "air.gbc").read_bytes()
    if len(rom) != 32768 or rom[327] != 25 or rom[323] != 192 or set(rom[16384:]) != {255}:
        raise ValueError("Keep all executable code in the first 16 KiB of the MBC5 cartridge")
    payload = dict(source=signature(), data=base64.b64encode(zlib.compress(rom[:16384], 9)).decode())
    with Path(out).open("x", encoding="utf-8") as stream:
        json.dump(payload, stream)


def runtime(path=HERE / "runtime.json"):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload["source"] != signature():
        raise ValueError("Flightway source changed. Relink firmament/runtime.json with GBDK.")
    raw = zlib.decompress(base64.b64decode(payload["data"]))
    if len(raw) != 16384 or raw[327] != 25 or raw[323] != 192:
        raise ValueError("Expected 16 KiB of CGB code for MBC5")
    return raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("gbdk", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    link(args.gbdk, args.output)
