"""A complete offline first-person game editor and cartridge builder."""

import gzip
import json
import math
from base64 import b64encode
from pathlib import Path
from types import SimpleNamespace

from channel.editor import audio_kit
from depths import build, layout, lens, panels
from depths.link import runtime
from depths.objects import chart, sprites
from depths.stone import arch, colors, hardware, materials

HERE = Path(__file__).resolve().parent


def encoded(data):
    return b64encode(gzip.compress(bytes(data), compresslevel=4, mtime=0)).decode()


def template():
    """Only the program and static artwork. The browser builds every camera page."""
    prelude = bytearray(b"\xff") * (2 * build.BANK)
    prelude[: build.BANK] = runtime()
    prelude[0x148] = 8
    prelude[0x4030:0x4038] = build.MAGIC
    prelude[0x4800:0x5000] = chart(SimpleNamespace(cells=[]))
    atlas, inks = sprites()
    prelude[0x5000:0x5800] = atlas
    prelude[0x5800:0x5840] = inks
    license_text = (HERE.parent / "LICENSE").read_bytes()
    prelude[0x5900 : 0x5900 + len(license_text)] = license_text
    if len(prelude) != 2 * build.BANK:
        raise ValueError("Unexpected size for the Lantern runtime")
    return encoded(prelude)


def optics():
    # JS engines can disagree by one bit on trigonometry. Supply the exact
    # headings from the Python camera, including the four cardinal poses.
    headings = []
    for d in range(4):
        for step in range(layout.TURN):
            f = step / layout.TURN
            angle = (d + f - 0.036 * math.sin(2 * math.pi * f)) * math.pi / 2
            headings.append((math.sin(angle), -math.cos(angle)))
    rise = {
        walk: [0.014 * math.sin(2 * math.pi * (j / walk)) for j in range(walk)]
        for walk in range(1, 11)
    }
    cost, ink = lens.lookup()
    return {
        "textures": encoded(b"".join(x.tobytes() for x in (*materials(), arch()))),
        "cost": cost.ravel().tolist(),
        "ink": ink.ravel().tolist(),
        "headings": headings,
        "rise": rise,
        "eye": lens.EYE,
        "roof": lens.ROOF,
        "focus": lens.FOCUS,
        "walls": layout.WALLS,
        "vectors": layout.VECTORS,
    }


def data(seed):
    game = layout.generate(str(seed), count=5)
    for level in game["nights"]:
        level["rows"] = [
            "".join(
                "VWLVRVLVWWV"[(x * 13 + y * 7 + x * y * 5) % 11] if c == "#" else c
                for x, c in enumerate(row)
            )
            for y, row in enumerate(level["rows"])
        ]
    maze, _ = layout.parse(game)
    return {
        "game": game,
        "template": template(),
        "lens": optics(),
        "sound": audio_kit(),
        "cells": maze.cells,
        "adj": maze.edges,
        "background": maze.rows,
        "headings": layout.HEADINGS,
        "commands": layout.COMMANDS,
        "light": layout.LIGHTS,
        "turn": layout.TURN,
        "walk": maze.walk,
        "first": layout.FIRST_BANK * build.BANK,
        "special": layout.SPECIAL,
        "palette": {k: list(hardware(colors(k))) for k in layout.LIGHTS},
        "end": {k: encoded(panels.outside(k)) for k in layout.LIGHTS},
        "signs": [encoded(panels.plaque(" " * n)) for n in range(1, 13)],
        "letters": {
            c: panels.plaque(c)[9:24, 75:85].flatten().tolist()
            for c in " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
        },
    }


def write(out, seed="moon"):
    if out.exists():
        raise FileExistsError("Choose a new filename for Lantern.")
    config = json.dumps(data(seed), separators=(",", ":"), allow_nan=False).replace("<", r"\u003c")
    page = (HERE / "lantern.html").read_text(encoding="utf-8")
    for name in ["../channel/score.js", "maze.js", "paint.js", "brush.js", "workspace.js"]:
        if "/*" + name + "*/" not in page:
            continue
        script = (HERE / name).read_text(encoding="utf-8")
        if name == "maze.js":
            script = (HERE / "lens.js").read_text(encoding="utf-8") + "\n" + script
        page = page.replace("/*" + name + "*/", script)
    from consolekit import inject
    page = inject(page, '<button id="save">', "()=>{stopSound();return cartridge(copy(game))}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(page.replace("/*cartridge*/", config))
    print("Open", out.resolve())
