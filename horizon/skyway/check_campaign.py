"""Regression against the original Wind Atlas campaign and its recorded inputs."""

import hashlib
import json
import sys
from io import BytesIO
from pathlib import Path

from pyboy import PyBoy

built, checkpoint = map(Path, sys.argv[1:])
blank = b"\xff" * 8192
completed = (checkpoint / "completed-save.ram").read_bytes()


def console(path, save):
    ram = BytesIO(save)
    g = PyBoy(BytesIO(path.read_bytes()), window="null", ram_file=ram, sound_emulated=False)
    g.set_emulation_speed(0)
    return g, BytesIO()


def tap(g, button, after=10):
    g.button_press(button)
    g.tick(8, False)
    g.button_release(button)
    g.tick(after, True)


def controls():
    g, ram = console(built / "Wind Atlas.gbc", completed)
    m = g.memory
    g.tick(156, False)
    tap(g, "a", 138)
    assert m[0xC302] == 1
    tap(g, "start")
    frame = m[0xC300:0xC302]
    g.tick(60, True)
    assert m[0xC300:0xC302] == frame
    g.screen.image.save(built / "paused.png")
    tap(g, "start", 40)
    if json.loads((built / "path.json").read_text()).get("lessons"):
        assert m[0xC330] and m[0xC300:0xC302] == frame
        tap(g, "b", 40)
    assert m[0xC300:0xC302] != frame
    g.tick(3200, True)
    assert m[0xC302] == 2 and m[0xC303] < json.loads((built / "path.json").read_text())["goal"]
    g.screen.image.save(built / "retry.png")
    tap(g, "a", 80)
    assert m[0xC302] == 1 and m[0xC303] == 0
    tap(g, "start")
    tap(g, "b", 80)
    assert m[0xC302] == 0
    g.stop(True, ram_file=ram)
    assert ram.getvalue()[:8192] == completed
    print("Pause, resume, miss, retry, exit and unchanged save passed")


def campaign(new, save, rows, label):
    g, ram = console(built / "Wind Atlas.gbc" if new else checkpoint / "Wind-Atlas.gbc", save)
    m = g.memory
    if new:
        g.tick(156, False)
        tap(g, "b", 1)
    for _ in range(140):
        g.tick(1, False)
        if m[0xFF40] == 0xE7:
            break
    else:
        raise RuntimeError("Map did not appear")
    start = g.frame_count
    # Synchronize at the first appearance of the map, after cartridge startup.
    held = set()
    for i, r in enumerate(rows):
        current = set(r["buttons"].split())
        for b in held - current:
            g.button_release(b)
        for b in current - held:
            g.button_press(b)
        held = current
        g.tick(r["frames"] - (stock_boot if i == 0 else 0), False)
    g.tick(5, True)
    name = label + ("-new" if new else "-ref")
    g.screen.image.save(built / (name + ".png"))
    result = bytes(m[0xC568:0xC56D]), g.screen.image.tobytes()
    g.stop(True, ram_file=ram)
    data = ram.getvalue()[:8192]
    print(name, "map at", start, "status", list(result[0]), "SRAM", hashlib.sha256(data).hexdigest())
    return start, result, data


controls()
stock_boot = 0
stock_boot = campaign(False, blank, [], "boot")[0]
for label, save, rows in [
    ("load", completed, [{"buttons": "", "frames": 205}]),
    ("campaign", blank, json.loads((checkpoint / "complete-inputs.json").read_text())),
]:
    old, new = (campaign(mode, save, rows, label) for mode in (False, True))
    assert old[2] == new[2], "Save difference"
    assert old[1] == new[1], "State or visible screen difference"
    if label == "campaign":
        assert new[1][0][2] >= 30 and new[2] != blank
    print(label, "identical", sum(r["frames"] for r in rows), "source frames")
