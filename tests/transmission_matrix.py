"""Generated story, bridge and radio coverage in real emulators.

One matrix covers 3 view counts x 3 rules x 5 item counts x 4 ending
lengths x 2 projections. Rotation locks, code and input settings vary too.
Retain evidence if a trial fails. Summaries are JSON lines for comparison.
"""

import argparse
import json
import shutil
import sys
import tempfile
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mgba_replay import replay

from turntable.build import build
from turntable.create import generate
from turntable.pad import replay_to
from turntable.playtest import Controller
from turntable.world import validate


def mission(i):
    n = i % 5 + 1
    rule = ["sequence", "ferry", "gather"][(i // 5) % 3]
    views = [16, 32, 64][(i // 15) % 3]
    count = (i // 45) % 4
    mode = ["perspective", "orthographic"][(i // 180) % 2]
    world = generate(1037 + i, count=n, theme="orbit", title="MATRIX " + str(i), rule=rule)
    count_letters = (i + i // 5 + i // 9) % 6
    code = ("WNESN", "ESWNE", "WSSWN", "NNENS")[i % 4][:count_letters]
    story = {
        "signals": [["PICKUP " + str(j + 1), "LISTEN TO THE STARS"] for j in range(n)],
        "ending": [["MESSAGE " + str(j + 1), "THE STARS ARE BRIGHT"] for j in range(count)],
    }
    if i % 3:
        story["intro"] = ["IN THE BEGINNING", "THERE WAS A STAR"]
    if i % 8 == 0:
        story.pop("signals")
    gates = [
        {"x": x, "z": z, "bearing": (i + z // 2) % 4}
        for z, row in enumerate(world["map"])
        for x, t in enumerate(row)
        if t == "+"
    ]
    world.update(
        views=views,
        camera=mode,
        auto_walk=bool(i % 2),
        hero="astronaut",
        story=story,
        frequency=code,
        bridges=gates,
    )
    return validate(world)


def run(job):
    i, dest, probe, cinema = job
    root = Path(tempfile.mkdtemp(dir=dest))
    try:
        world = mission(i)
        if cinema:
            shots = [
                {"x": 7, "z": 7, "lens": 2, "frames": 2 * world["views"] + 1},
                {"x": i % 15, "z": 5, "lens": 0, "frames": 12},
                {"x": 9, "z": 1, "lens": i % 3, "frames": 33},
            ]
            world["camera"] = "perspective"
            world["cinema"] = {
                "shots": shots if i % 4 else [],
                "orbit": bool(i % 4 and i % 3),
                "flight": [None, 0, 1, i % 5 + 1][(i // 2) % 4],
                "zoom": bool(i % 2),
            }
            world = validate(world)
        folder = root / "build"
        result = build(world, folder, verify=True)
        qa = result["gameplay"]
        if probe:
            replay(probe, folder)
        if world["frequency"]:
            p = Controller(folder / "game.gbc")
            try:
                replay_to(p, folder / "test", "receiver", qa["sha256"])
                wanted = "NESW".index(world["frequency"][0])
                if p.m[0xC502] == wanted * (world["views"] // 4):
                    p.act(3, "b right")
                    p.act(world["views"] + 15)
                p.act(5, "a")
                p.act(35)
                assert p.m[0xC500] == 1 and p.m[0xC50E] == 1, "Incorrect heading was accepted"
            finally:
                p.stop()
        out = {
            "seed": i,
            "steps": qa["steps"],
            "frames": qa["frames"],
            "turn_checks": qa["checked_views"],
            "signal_count": qa["signals"],
            "radio": qa["radio_steps"],
            "ending": qa["ending_pages"],
            "bridge_visits": sum(1 for x in qa["checkpoints"] if x.startswith("bridge-")),
        }
    except Exception:  # noqa: BLE001 - preserve every failing ROM and its traceback
        return {"seed": i, "error": traceback.format_exc(), "folder": str(root)}
    shutil.rmtree(root)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--count", type=int, default=360)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--probe", type=Path)
    p.add_argument("--cinema", action="store_true")
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    failed = 0
    with ProcessPoolExecutor(args.jobs) as pool, (args.output / "trials.jsonl").open("x") as f:
        jobs = (
            (i, args.output, args.probe, args.cinema)
            for i in range(args.start, args.start + args.count)
        )
        for n, r in enumerate(pool.map(run, jobs), 1):
            print(json.dumps(r), file=f, flush=True)
            if "error" in r:
                if not failed:
                    print(r, flush=True)
                failed += 1
            if n % 20 == 0 or n == args.count:
                print(n, "trials,", failed, "failures", flush=True)
    sys.exit(bool(failed))
