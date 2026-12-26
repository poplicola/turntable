"""Check the linked code and boot an in-memory race before the first project."""

import base64
import json
import shutil
import sys
import zlib
from io import BytesIO
from importlib.metadata import version
from start import ROOT, NEEDS, ready


def check():
    if not ready():
        raise RuntimeError("Move .workshop aside and run start.py prepare again.")
    from PIL import Image
    from pyboy import PyBoy
    from cabinet import build
    from channel import rehearsal
    from channel.build import cartridge
    from channel.course import defaults
    from orbit128 import kernel

    print("Python", sys.version.split()[0], *(f"{k} {version(k)}" for k in NEEDS))
    island = json.loads((ROOT / "island-runtime.json").read_text())
    for core in (island, island["compact"], island["solo"]):
        if core["runtime"] != kernel.runtime_sha():
            raise ValueError("Island runtime doesn't match the source files")
        kernel.base_page(core, 128, family="pocket")
        kernel.director(core, 128, family="pocket")
    for file, signature, variants in (
        (rehearsal.PLAYER, rehearsal.signature, ("ordinary", "race")),
        (build.ROOT / "runtime.json", build.signature, ("data",)),
    ):
        info = json.loads(file.read_text())
        if info["source"] != signature():
            raise ValueError(f"Runtime mismatch in {file}")
        for k in variants:
            if len(zlib.decompress(base64.b64decode(info[k], validate=True))) != 32768:
                raise ValueError(f"Incomplete runtime in {file}")
    race = cartridge(defaults())
    gb = PyBoy(BytesIO(race), window="null", sound_emulated=True)
    try:
        gb.set_emulation_speed(0)
        gb.tick(180, True)
        screen = Image.fromarray(gb.screen.ndarray[:, :, :3])
        if screen.size != (160, 144) or len(screen.getcolors(23040)) < 4:
            raise RuntimeError("Expected a color title screen when booting the race.")
    finally:
        gb.stop(save=False)
    print(
        "Checked island, board, race and sound templates. Wakebreak reached a color screen."
    )
    print(
        "MP4 recording available."
        if shutil.which("ffmpeg")
        else "No ffmpeg found. Use start.py reel for a GIF instead."
    )
    print("Ready. Try python3 arcade.py gallery -o Worlds")


if __name__ == "__main__":
    try:
        check()
    except (
        ImportError,
        OSError,
        RuntimeError,
        ValueError,
        KeyError,
        zlib.error,
    ) as exc:
        sys.exit(f"Setup check failed. {exc}")
