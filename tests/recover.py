"""Press ordinary and overlapping buttons at random, then recover a win by playing.

Use fresh emulator sessions and button checkpoints. Consult the map to find a safe
landing when stranded in flight. Once grounded, follow only visible LCD cues.
Failed trials retain the button sequence and screen for reproduction.
"""

import argparse
import hashlib
import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.lcd import decide, font, hud
from turntable.pad import observe, replay_to
from turntable.playtest import Controller
from turntable.world import DIRECTIONS, WALK, cells, directions, load

KEYS = (
    "up",
    "down",
    "left",
    "right",
    "a",
    "b",
    "start",
    "select",
    "b up",
    "b down",
    "b left",
    "b right",
    "b a",
    "right up",
    "down left",
    "a right",
    "a down",
    "a start",
    "b select",
    "a b left",
    "b start right",
    "a select up",
    "",
)


def run(job):
    folder, out, seed = job
    rng = random.Random(seed)
    w = load(folder / "world.json")
    grid = cells(w)
    rom = folder / "game.gbc"
    digest = hashlib.sha256(rom.read_bytes()).hexdigest()
    marks = json.loads((folder / "test/checkpoints.json").read_text())["points"]
    mark = rng.choice([k for k in marks if not k.startswith(("ending", "won"))])
    r = Controller(rom)
    m = r.m
    info = {"seed": seed, "title": w["title"], "sha256": digest, "checkpoint": mark}
    try:
        replay_to(r, folder / "test", mark, digest)
        for _ in range(rng.randint(30, 90)):
            r.act(rng.choice([1, 2, 3, 5, 9, 15, 24, 45]), rng.choice(KEYS))
            if rng.randrange(2):
                r.act(rng.choice([1, 3, 10, 25]))
        r.act(100)
        info["after"] = observe(r, w)
        alphabet = font()
        reachable = directions(w, grid.index(">"))
        for _ in range(1200):
            scene, cell, bearing = m[0xC500:0xC503]
            if scene == 3:
                key = "start"
            elif scene == 1 and "cinema" in w and m[0xC510]:

                def distance(i, cell=cell):
                    return abs(cell % 15 - i % 15) + abs(cell // 15 - i // 15)

                site = min(
                    (i for i, c in enumerate(grid) if c in ".=@" and reachable[i] != 255),
                    key=distance,
                )
                if cell == site:
                    key = "a"
                else:
                    dx = site % 15 - cell % 15
                    face = (0 if dx > 0 else 2) if dx else (1 if site > cell else 3)
                    key = DIRECTIONS[(face + bearing * 4 // w["views"]) % 4]
            else:
                if scene == 1 and grid[cell] not in WALK:
                    raise RuntimeError("Walked off the map")
                key = decide(hud(r.gb, alphabet))
                if key == "won":
                    info["frames"] = r.frames
                    return info
            r.act(3, key)
            r.act(55 if key.startswith("b ") or key in ("start", "a") else 24)
        raise RuntimeError("No win after recovery")
    except Exception as exc:  # noqa: BLE001 - keep a reproducible input trace on every failure
        info.update(error=repr(exc), last=observe(r, w))
        r.snap().save(out / f"{seed}.png")
        (out / f"{seed}.json").write_text(json.dumps(r.log))
        return info
    finally:
        r.stop()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("builds", type=Path, nargs="+")
    p.add_argument("--count", type=int, default=60)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    a.out.mkdir(exist_ok=False)
    fails = 0
    with (a.out / "results.jsonl").open("x") as file, ProcessPoolExecutor(a.jobs) as pool:
        for row in pool.map(
            run, ((a.builds[i % len(a.builds)], a.out, i) for i in range(a.start, a.start + a.count))
        ):
            print(json.dumps(row), file=file, flush=True)
            if "error" in row:
                fails += 1
                if fails <= 3:
                    print(row, flush=True)
    print(a.count, "trials,", fails, "failures")
    sys.exit(bool(fails))
