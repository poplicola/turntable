"""Check tide locks using controller inputs. Run python tests/tide_sweep.py fresh-dir."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.build import build
from turntable.playtest import Controller, check
from turntable.world import DIRECTIONS


def fixture(bearing):
    return {
        "title": "SHOAL RUN",
        "views": (16, 32, 64, 16)[bearing],
        "camera": "perspective",
        "terrain": "rolling" if bearing % 2 else "terraced",
        "cinema": {"flight": 0, "zoom": True},
        "map": ["~" * 15] * 7 + ["~~@.===.*.+.>~~"] + ["~" * 15] * 7,
        "bridges": [{"x": 10, "z": 7, "bearing": (bearing + 1) % 4}],
        "tides": [{"x": x, "z": 7, "bearing": bearing} for x in (4, 5, 6)],
    }


def exercise(folder, bearing):
    world = fixture(bearing)
    quarter = world["views"] // 4
    check(build(world, folder, verify=True)["gameplay"]["won"], "did not reach the exit")
    r = Controller(folder / "game.gbc")
    m = r.m

    def tap(key, settle=20):
        r.act(3, key)
        r.act(settle)

    def state(cell, heading, air=False):
        expected = (cell, heading * quarter, air, 4 if air else 0)
        actual = (m[0xC501], m[0xC502], m[0xC510], m[0xC50F])
        check(expected == actual, f"expected {expected}, saw {actual} at frame {r.frames}")

    def turn_to(heading):
        while m[0xC502] != heading * quarter:
            start = m[0xC502]
            tap("b right", quarter * 3 + 12)
            check(m[0xC502] == (start + quarter) % world["views"], "missed turn")

    def walk(direction):
        tap(DIRECTIONS[(direction + m[0xC502] // quarter) % 4])

    try:
        r.act(180)
        tap("start")
        walk(0)
        state(108, 0)
        # At high tide the first step should fail from every locked view.
        for heading in range(4):
            if heading != bearing:
                turn_to(heading)
                walk(0)
                state(108, heading)
        r.snap().save(folder / "high.png")
        # Only air travel can pass the submerged shoal. Landing stays disabled
        # on all three tidal tiles, even if a midflight turn exposes them.
        tap("b a")
        walk(0)
        for heading in range(4):
            turn_to(heading)
            tap("a")
            state(109, heading, True)
        turn_to(bearing)
        for cell in (110, 111):
            walk(0)
            tap("a")
            state(cell, bearing, True)
        walk(0)
        tap("a")
        state(112, bearing)
        # Return on foot. Deny turn, zoom and launch mid-crossing. A missed
        # lock here could strand the player over water at the wrong bearing.
        for cell in (111, 110, 109):
            walk(2)
            state(cell, bearing)
            for key in ("b left", "b right", "b up", "b a"):
                tap(key, quarter * 3 + 12)
                state(cell, bearing)
        walk(2)
        state(108, bearing)
        r.snap().save(folder / "low.png")
        turn_to((bearing + 1) % 4)
        walk(0)
        state(108, (bearing + 1) % 4)
        return {"bearing": bearing, "views": world["views"], "frames": r.frames}
    finally:
        r.stop()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(parents=True)
    results = [exercise(root / str(i), i) for i in range(4)]
    (root / "summary.json").write_text(json.dumps(results, indent=2))
    print(results)
