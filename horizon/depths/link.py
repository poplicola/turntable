"""Link the fixed-bank runtime, keeping the rest of the game editable."""

import argparse
import base64
import json
import os
import subprocess
import tempfile
import zlib
from hashlib import sha256
from pathlib import Path

from .layout import HERE


def signature():
    return sha256(
        (HERE / "vault.c").read_bytes() + (HERE.parent / "runtime/score.h").read_bytes()
    ).hexdigest()


def link(gbdk, out):
    lcc = (Path(gbdk) / "bin" / ("lcc.exe" if os.name == "nt" else "lcc")).resolve()
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        for f in (HERE / "vault.c", HERE.parent / "runtime/score.h"):
            (tmp / f.name).write_bytes(f.read_bytes())
        subprocess.run(
            [
                str(lcc),
                "-Wl-m",
                "-Wm-yC",
                "-Wm-yt0x19",
                "-Wm-ynMOTHLIGHT",
                "-o",
                "game.gbc",
                "vault.c",
            ],
            cwd=tmp,
            check=True,
        )
        raw = (tmp / "game.gbc").read_bytes()
        if len(raw) != 32768 or raw[327] != 25 or raw[323] != 192 or set(raw[16384:]) != {255}:
            raise ValueError("All executable code must stay below 0x4000 on a CGB MBC5 cartridge")
        payload = {
            "source": signature(),
            "data": base64.b64encode(zlib.compress(raw[:16384], 9)).decode("ascii"),
        }
        with Path(out).open("x", encoding="utf-8") as stream:
            json.dump(payload, stream)


def runtime(path=HERE / "runtime.json"):
    payload = json.loads(Path(path).read_text())
    if payload["source"] != signature():
        raise ValueError("Vault C source changed. Relink depths/runtime.json with GBDK.")
    raw = zlib.decompress(base64.b64decode(payload["data"]))
    if len(raw) != 16384 or raw[327] != 25 or raw[323] != 192:
        raise ValueError("Expected a 16 KiB fixed bank for CGB and MBC5")
    return raw


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("gbdk", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    link(args.gbdk, args.output)
