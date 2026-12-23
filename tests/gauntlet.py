"""Replay reproducible world variations. Only failed cases retain full output."""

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
from runtime_matrix import exercise

from turntable.build import build
from turntable.create import generate


def trial(job):
    seed, output, probe = job
    root = Path(tempfile.mkdtemp(dir=output))
    folder = root / "build"
    try:
        world = generate(
            seed,
            count=1 + seed % 5,
            rule=("gather", "sequence", "ferry")[seed // 5 % 3],
            theme=("ember", "frost", "meadow")[seed // 15 % 3],
            title=f"RUN {seed}",
        )
        world.update(
            views=(16, 32, 64)[seed // 45 % 3],
            auto_walk=bool(seed % 2),
            hero=("bot", "scout", "mage")[seed % 3],
            item=("key", "gem", "star")[seed // 3 % 3],
        )
        report = build(world, folder, verify=True)
        qa = report["gameplay"]
        result = {
            "seed": seed,
            "views": qa["checked_views"],
            "frames": qa["frames"],
            "steps": qa["steps"],
            "sha256": qa["sha256"],
            "peak": report["peak_patterns"],
        }
        if probe:
            result["mgba"] = replay(probe, folder)["frames"]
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
    p.add_argument("--probe", type=Path)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    failures = 0
    with ProcessPoolExecutor(args.jobs) as pool, (args.output / "results.jsonl").open("x") as log:
        for n, result in enumerate(
            pool.map(
                trial,
                ((i, args.output, args.probe) for i in range(args.start, args.start + args.count)),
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
