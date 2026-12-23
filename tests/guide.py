"""Compare the exact cell-by-cell direction guide on device code and in the studio."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.playtest import Controller, verify_build


def guide(folder):
    world, _, _ = verify_build(folder)
    if not world["auto_walk"]:
        raise ValueError("Guide replay requires auto_walk")
    r = Controller(folder / "game.gbc")
    try:
        r.act(180)
        r.act(5, "start")
        r.act(26)
        if r.m[0xC500] == 4:
            r.act(4, "a")
            r.act(26)
        visits = [r.m[0xC501]]
        previous = None
        for _ in range(18000):
            status = (r.m[0xC503], r.m[0xC50C])
            r.act(1, "a" if status == previous else "")
            previous = status
            if visits[-1] != r.m[0xC501]:
                visits.append(r.m[0xC501])
            if r.m[0xC500] == 2:
                return visits
        raise RuntimeError("Automatic route did not finish")
    finally:
        r.stop()


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        root = Path(arg)
        with (root / "guide.json").open("x") as dest:
            cells = guide(root)
            json.dump(cells, dest)
            print(root.name, len(cells) - 1, "guide steps")
