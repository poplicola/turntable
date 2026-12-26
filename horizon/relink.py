"""Recreate the 128-view linked template from the supplied C sources."""

import argparse
import base64
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from orbit128 import cinema, kernel

HEADER = b"TTRUN128"


def link_size(gbdk, banks, *, solo=False):
    shift = 256 - banks
    root = gbdk.resolve()
    compiler = root / "bin" / ("lcc.exe" if os.name == "nt" else "lcc")
    with tempfile.TemporaryDirectory() as directory:
        d = Path(directory)
        for p in kernel.resources("runtime").glob("*.[ch]"):
            shutil.copyfile(p, d / p.name)
        subprocess.run(
            [
                str(compiler),
                "-DTT_TEMPLATE",
                "-DTT_EXTENDED",
                "-DVIEWS=128",
                f"-Wm-yo{banks}",
                *(["-DTT_SMALL"] if shift else []),
                *(["-DTT_SOLO"] if solo else []),
                "-DTT_POCKET",
                "-DTT_CAMERA",
                "-Wm-yC",
                "-Wm-yt0x1b",
                "-Wm-ya1",
                "-Wm-ynTURNTABLE",
                "-Wl-m",
                "-o",
                "core.gbc",
                "main.c",
                "director.c",
                "hud.c",
                "progress.c",
                "encounter.c",
            ],
            cwd=d,
            env={**os.environ, "GBDK_HOME": str(root) + os.sep},
            timeout=120,
            check=True,
        )
        if os.environ.get("TT_MAP"):
            shutil.copyfile(
                d / "core.map", os.environ["TT_MAP"] + (".solo" if solo else ".small" if shift else "")
            )
        data = (d / "core.gbc").read_bytes()
    n = kernel.BANK
    base = data[:n]
    driver = data[-2 * n : -n]
    if len(data) != banks * n or any(
        c not in (0, 255)
        for c in data[n : (250 - shift) * n]
        + data[(253 - shift) * n : (254 - shift) * n]
        + data[-n:]
    ):
        raise RuntimeError("Unexpected runtime size or bank overflow")
    if (
        base.count(HEADER) != 1
        or base[base.index(HEADER) + 8] != 128
        or base.index(HEADER) + 10 > n
    ):
        raise RuntimeError("Missing or misaligned game configuration")
    if driver.count(cinema.MAGIC) != 1 or driver.index(cinema.MAGIC) + cinema.SIZE > n:
        raise RuntimeError("Missing or misaligned director")
    item = {
        "base64": base64.b64encode(base).decode(),
        "sha256": hashlib.sha256(base).hexdigest(),
        "director": base64.b64encode(driver).decode(),
        "director_sha256": hashlib.sha256(driver).hexdigest(),
    }
    return {
        "aux": {
            str(i): base64.b64encode(
                data[(i - shift) * n : (i + 1 - shift) * n]
            ).decode()
            for i in (250, 251, 252)
        },
        "gbdk": (root / "ChangeLog")
        .read_text(errors="replace")
        .strip()
        .splitlines()[0]
        .strip(),
        "runtime": kernel.runtime_sha(),
        "pocket": {"128": item},
        "cinema": {},
        "journey": {},
        "views": {},
    }


def relink(gbdk):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(3) as pool:
        small = pool.submit(link_size, gbdk, 128)
        solo = pool.submit(link_size, gbdk, 128, solo=True)
        full = link_size(gbdk, 256)
        full["compact"] = small.result()
        full["solo"] = solo.result()
    return full


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gbdk", type=Path, required=True)
    p.add_argument("-o", "--output", type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        p.error("Choose a fresh filename.")
    linked = relink(args.gbdk)
    with args.output.open("x", encoding="ascii") as f:
        f.write(json.dumps(linked, indent=2, sort_keys=True) + "\n")
    print("Template fixed bank", linked["pocket"]["128"]["sha256"])
