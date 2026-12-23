"""Regenerate the three fixed banks for library and single-file editor builds."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable import kernel as k
from turntable import toolchain


def link(root, destination):
    pages = {}
    for n in (16, 32, 64):
        with tempfile.TemporaryDirectory() as d:
            for p in k.resources("runtime").glob("*.[ch]"):
                shutil.copyfile(p, Path(d) / p.name)
            subprocess.run(
                [
                    str(root / "bin" / toolchain.EXE),
                    "-DTT_TEMPLATE",
                    f"-DVIEWS={n}",
                    "-Wm-yo4",
                    "-Wm-yC",
                    "-Wm-yt0x19",
                    "-Wm-ynTURNTABLE",
                    "-Wl-m",
                    "-o",
                    "core.gbc",
                    "main.c",
                ],
                cwd=d,
                env={**os.environ, "GBDK_HOME": str(root) + os.sep},
                timeout=90,
                check=True,
            )
            data = (Path(d) / "core.gbc").read_bytes()
            bank = data[: k.BANK]
            if (
                bank.count(k.MAGIC) != 1
                or bank[bank.index(k.MAGIC) + 8] != n
                or bank.index(k.MAGIC) + k.SIZE > k.BANK
            ):
                raise ValueError("World section misaligned")
            if any(v not in (0, 255) for v in data[k.BANK :]):
                raise ValueError("Runtime spilled into a switchable bank")
            digest = hashlib.sha256(bank).hexdigest()
            pages[str(n)] = {"sha256": digest, "base64": b64encode(bank).decode("ascii")}
            print(n, bank.index(k.MAGIC), digest)
    out = (
        json.dumps(
            {"gbdk": toolchain.version(root), "runtime": k.runtime_sha(), "views": pages}, indent=2
        )
        + "\n"
    )
    with destination.open("x", encoding="ascii") as f:
        f.write(out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gbdk", type=Path)
    p.add_argument("-o", "--output", type=Path, default=k.TEMPLATES)
    args = p.parse_args()
    link(toolchain.locate(args.gbdk), args.output)
