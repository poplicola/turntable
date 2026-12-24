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
from turntable import cinema, toolchain
from turntable import kernel as k


def link(root, destination):
    from concurrent.futures import ThreadPoolExecutor
    from itertools import product

    views, shots, journeys = {}, {}, {}

    def compile_one(job):
        camera, n = job
        journey = camera == "journey"
        pages = journeys if journey else shots if camera else views
        count = 256 if journey else cinema.banks({"views": n, "cinema": {}}) if camera else 4
        with tempfile.TemporaryDirectory() as d:
            for p in k.resources("runtime").glob("*.[ch]"):
                shutil.copyfile(p, Path(d) / p.name)
            subprocess.run(
                [
                    str(root / "bin" / toolchain.EXE),
                    "-DTT_TEMPLATE",
                    f"-DVIEWS={n}",
                    f"-Wm-yo{count}",
                    *(["-DTT_CAMERA"] if camera else []),
                    *(["-DTT_JOURNEY"] if journey else []),
                    "-Wm-yC",
                    "-Wm-yt0x19",
                    "-Wm-ynTURNTABLE",
                    "-Wl-m",
                    "-o",
                    "core.gbc",
                    "main.c",
                    *(["director.c"] if camera else []),
                ],
                cwd=d,
                env={**os.environ, "GBDK_HOME": str(root) + os.sep},
                timeout=90,
                check=True,
            )
            data = (Path(d) / "core.gbc").read_bytes()
            bank = data[: k.BANK]
            if journey:
                if bank.count(b"TTROUTE1") != 1 or bank[bank.index(b"TTROUTE1") + 8] != n:
                    raise ValueError("Missing chapter table")
            elif (
                bank.count(k.MAGIC) != 1
                or bank[bank.index(k.MAGIC) + 8] != n
                or bank.index(k.MAGIC) + k.SIZE > k.BANK
            ):
                raise ValueError("World section misaligned")
            driver = data[-2 * k.BANK : -k.BANK] if camera else b""
            tail = data[k.BANK : -2 * k.BANK] + data[-k.BANK :] if camera else data[k.BANK :]
            if camera and (
                len(data) != k.BANK * count
                or (
                    not journey
                    and (
                        driver.count(cinema.MAGIC) != 1
                        or driver.index(cinema.MAGIC) + cinema.SIZE > k.BANK
                    )
                )
            ):
                raise ValueError("Director section misaligned")
            if any(v not in (0, 255) for v in tail):
                raise ValueError("Runtime spilled into a switchable bank")
            digest = hashlib.sha256(bank).hexdigest()
            pages[str(n)] = {"sha256": digest, "base64": b64encode(bank).decode("ascii")}
            if camera:
                pages[str(n)].update(
                    director=b64encode(driver).decode("ascii"),
                    director_sha256=hashlib.sha256(driver).hexdigest(),
                )
            print(
                n,
                "journey" if journey else "cinema" if camera else "classic",
                k.BANK - len(bank.rstrip(b"\xff\0")),
                "bytes free",
                digest,
                flush=True,
            )

    with ThreadPoolExecutor(max_workers=4) as workers:
        list(
            workers.map(
                compile_one, [*product((False, True), (16, 32, 64)), ("journey", 64), ("journey", 32)]
            )
        )
    out = (
        json.dumps(
            {
                "gbdk": toolchain.version(root),
                "runtime": k.runtime_sha(),
                "views": views,
                "cinema": shots,
                "journey": journeys,
            },
            indent=2,
            sort_keys=True,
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
