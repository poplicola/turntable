"""Fly by D-pad in PyBoy. Replays never write to cartridge RAM."""

import base64
import hashlib
import json
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from pyboy import PyBoy

folder = Path(sys.argv[1])


def game(data=b"\xff" * 8192):
    g = PyBoy(
        str(folder / "Wind Atlas.gbc"), window="null", ram_file=BytesIO(data), sound_emulated=False
    )
    g.set_emulation_speed(0)
    return g


buttons = ("a", "b", "select", "start", "right", "left", "up", "down")


def fly():
    g = game()
    m = g.memory
    spec = json.loads((folder / "path.json").read_text())
    rom = (folder / "Wind Atlas.gbc").read_bytes()
    tape = bytearray()
    held = set()
    history = []
    peaks = []
    at = 0

    def tick(keys=""):
        nonlocal held
        s = set(keys.split())

        for k in s - held:
            g.button_press(k)
        for k in held - s:
            g.button_release(k)
        held = s
        tape.append(sum(1 << buttons.index(k) for k in s))
        g.tick(1, True)

    try:
        for i in range(156):
            tick()
        g.screen.image.save(folder / "title.png")
        for i in range(7):
            tick("start" if spec.get("lessons") else "a")
        for i in range(5000):
            pos = m[0xC300] + 256 * m[0xC301]
            state = m[0xC302]
            score = m[0xC303]
            if state == 2:
                break
            if state != 1:
                tick()
                continue
            dx = (m[0xC304] + 128) % 256 - 128
            dy = (m[0xC305] + 128) % 256 - 128
            tx, ty = m[0xC306], m[0xC307]
            controls = []
            if spec.get("lessons") and m[0xc330]:
                controls.append("a")
            if tx != 255 and m[0xC311] <= 38:
                if abs(tx - 80 - dx) > 3:
                    controls += ["right" if tx > 80 + dx else "left"]
                if abs(ty - 89 - dy) > 3:
                    controls += ["down" if ty > 89 + dy else "up"]
            if tx == 255:
                if abs(dx) > 2:
                    controls += ["left" if dx > 0 else "right"]
                if abs(dy) > 2:
                    controls += ["up" if dy > 0 else "down"]
            if pos != at:
                history.append(
                    [len(tape), pos, score, dx, dy, tx, ty, m[0xC311], m[0xC308], m[0xC30A]]
                )
                if pos in [
                    44,
                    78,
                    113,
                    147,
                    224,
                    304,
                    332,
                    342,
                    370,
                    421,
                    462,
                    522,
                    586,
                    667,
                    720,
                    755,
                    825,
                    886,
                    898,
                    931,
                    1014,
                ]:
                    g.screen.image.save(folder / f"f{pos}.png")
                at = pos
            oy = np.array(m[0xFE00:0xFEA0][::4], int)
            peak = max(
                (np.count_nonzero((oy <= v) & (oy > v - 8)) for v in set(oy) if 8 < v < 160),
                default=0,
            )
            if peak > 10:
                peaks.append((pos, int(peak)))
            tick(" ".join(controls))
        print(
            "end",
            len(tape),
            pos,
            state,
            score,
            m[0xC308:0xC30B],
            "sprites >10",
            len(peaks),
            peaks[:10],
        )
        print([r[:7] for r in history if r[1] in [a[0] for a in spec["gates"]]])
        assert pos in (spec["keys"][-1][0],spec["keys"][-1][0]-2) and state == 2
        assert score >= spec["goal"] and not peaks and m[0xC309] <= 40
        assert not m[0xC308] and not m[0xC30A], "Camera missed the transfer window"
        for _ in range(80):
            tick()
        g.screen.image.save(folder / "finish.png")
        (folder / "history.json").write_text(json.dumps(history))
        (folder / "Run.json").write_text(
            json.dumps(
                {
                    "format": "Turntable Run 1",
                    "frames": len(tape),
                    "sha256": hashlib.sha256(rom).hexdigest(),
                    "buttons": base64.b64encode(tape).decode(),
                }
            )
        )
    finally:
        g.stop(False)


if __name__ == "__main__":
    fly()
