"""Replay reproducible world variations. Only failed cases retain full output."""

import argparse
import json
import random
import shutil
import sys
import tempfile
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mgba_replay import replay
from runtime_matrix import exercise

from turntable.build import build
from turntable.create import LAYOUTS, generate


def cinematic(world, seed):
    """Cover arbitrary focus cells, rotations, zoom, skips and film size limits."""
    rng = random.Random(seed)
    n = world["views"]
    shots = []
    for j in range(1 + seed % 8):
        shot = {"x": rng.randrange(15), "z": rng.randrange(15), "lens": rng.randrange(3)}
        if (j + seed) % 3 != 2:
            shot["circle"] = "left" if rng.randrange(2) else "right"
            minimum = 2 * n + 1 + (48 if j else 0)
        else:
            minimum = 12
        shot["frames"] = (minimum, rng.randint(minimum, 240), 240)[(seed // 3) % 3]
        shots.append(shot)
    world["cinema"] = {"flight": seed % 2, "zoom": bool(seed % 3), "shots": shots}
    if seed % 7 == 0:
        world["theme"] = "orbit"
    return world


def trial(job):
    seed, output, probe, film, rolling, layout = job
    root = Path(tempfile.mkdtemp(dir=output))
    folder = root / "build"
    try:
        world = generate(
            seed,
            count=1 + seed % 5,
            rule=("gather", "sequence", "ferry")[seed // 5 % 3],
            theme=("ember", "frost", "meadow")[seed // 15 % 3],
            title=f"RUN {seed}",
            layout=layout,
        )
        world.update(
            views=(16, 32, 64)[seed // 45 % 3],
            auto_walk=bool(seed % 2),
            hero=("bot", "scout", "mage")[seed % 3],
            item=("key", "gem", "star")[seed // 3 % 3],
        )
        if film:
            cinematic(world, seed)
        if rolling:
            if world["theme"] == "orbit":
                world["theme"] = "meadow"
            world["terrain"] = "rolling"
            world["camera"] = "perspective"
        if rolling and film:
            world["cinema"]["light"] = ("mist", "dawn")[(seed // 2) % 2]
        report = build(world, folder, verify=True)
        qa = report["gameplay"]
        result = {
            "seed": seed,
            "layout": layout,
            "views": qa["checked_views"],
            "frames": qa["frames"],
            "steps": qa["steps"],
            "sha256": qa["sha256"],
            "peak": report["peak_patterns"],
        }
        if probe:
            measured = replay(probe, folder)
            result["mgba"] = measured["frames"]
            if film:
                result["mgba_opening"] = measured["opening_frames"]
                lag = measured["opening_frames"] - qa["camera"]["opening_ticks"]
                if abs(lag) > 3 or set(measured["intervals"]) != {2}:
                    raise RuntimeError(f"mGBA opening lag {lag}, cadence {measured['intervals']}")
        if film:
            result["camera"] = qa["camera"]
            result["intervals"] = qa["intervals"]
            delta = qa["camera"]["opening_frames"] - qa["camera"]["opening_ticks"]
            if abs(delta) > 3:
                raise RuntimeError(f"opening ran {delta} frames long")
        else:
            result["controls"] = exercise(folder, world, report["items"])
    except Exception:  # noqa: BLE001 - retain the run and traceback for every failed worker
        return {"seed": seed, "error": traceback.format_exc(), "folder": str(root)}
    shutil.rmtree(root)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--count", type=int, default=270)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument(
        "--cinematic",
        action="store_true",
        help="Replay multishot landmark orbits and glider controls",
    )
    p.add_argument(
        "--rolling", action="store_true", help="Exercise rounded slopes and shadowed paths"
    )
    p.add_argument("--layout", choices=LAYOUTS, default="river")
    p.add_argument("--probe", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    failures = 0
    with ProcessPoolExecutor(args.jobs) as pool, (args.output / "results.jsonl").open("x") as log:
        for n, result in enumerate(
            pool.map(
                trial,
                (
                    (i, args.output, args.probe, args.cinematic, args.rolling, args.layout)
                    for i in range(args.start, args.start + args.count)
                ),
            ),
            1,
        ):
            print(json.dumps(result), file=log, flush=True)
            if "error" in result:
                failures += 1
                print(result, flush=True)
            if n % 10 == 0:
                print(n, "games,", failures, "failures", flush=True)
    sys.exit(bool(failures))
