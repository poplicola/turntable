"""Stress-test complete chapter chains through PyBoy and optional mGBA."""

import argparse
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gauntlet import cinematic
from mgba_replay import require

from turntable.create import example, generate
from turntable.journey import journey


def replay_chain(folder, probe):
    """Read the actual combined ROM's state, once per LCD frame in a second emulator."""
    report = json.loads((folder / "report.json").read_text())
    tape = json.loads((folder / "test/buttons.json").read_text())
    rom = folder / "game.gbc"
    require(sha256(rom.read_bytes()).hexdigest() == report["rom"]["sha256"], "Combined ROM changed")
    keys = ["a", "b", "select", "start", "right", "left", "up", "down"]
    commands = bytearray()
    for c in tape:
        mask = sum(1 << keys.index(k) for k in c["buttons"].split())
        commands.extend(bytes([mask]) * c["frames"])
    require(len(commands) == report["chapters"][-1]["end_frame"], "Missing inputs")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.gbc"
        shutil.copyfile(rom, path)
        trace = subprocess.run(
            [probe.resolve(), path],
            input=commands,
            cwd=directory,
            stdout=subprocess.PIPE,
            check=True,
            timeout=120,
        ).stdout
    require(len(trace) == 14 * len(commands), "Missing mGBA frames")
    rows = [trace[i : i + 14] for i in range(0, len(trace), 14)]
    start = 0
    cadence = Counter()
    for j, chapter in enumerate(report["chapters"], 1):
        end = chapter["end_frame"]
        world = json.loads((folder / f"island-{j}" / "world.json").read_text())
        grid = "".join(world["map"])
        n = world["views"]
        states = rows[start + 179 : end]
        require(states[0][1:4] == bytes([0, grid.index("@"), 0]), f"Unexpected spawn in chapter {j}")
        require(all(r[0] & 128 for r in states), "Double speed lost")
        scenes = [s for s, _ in itertools.groupby(r[1] for r in states)]
        require(
            scenes in ([0, 4, 1, 3, 1, 2, 0], [0, 1, 3, 1, 2, 0], [0, 1, 2, 0], [0, 4, 1, 2, 0]),
            f"Chapter {j}: {scenes}",
        )
        win = next(r for r in states if r[1] == 2)
        require(
            win[2] == grid.index(">") and win[4] == (1 << grid.count("*")) - 1 and win[13] == 0,
            "Gate/loot mismatch",
        )
        turns = [
            i for i, (a, b) in enumerate(itertools.pairwise(states)) if b[1] == 1 and b[3] != a[3]
        ]
        if "seconds" not in world:
            require(len(turns) >= 2 * n, "Not enough camera samples")
            for lap in (turns[:n], turns[n : 2 * n]):
                cadence.update(b - a for a, b in itertools.pairwise(lap))
        start = end
    require(not set(cadence) - {2}, f"Turn cadence changed: {cadence}")
    return dict(cadence)


def levels(seed):
    count = 2 + seed % 3
    result = []
    for slot in range(count):
        k = 5000 + 4 * seed + slot
        w = generate(
            k,
            count=1 + k % 5,
            rule=("gather", "sequence", "ferry")[(k // 5) % 3],
            theme=("meadow", "ember", "frost", "orbit")[(k // 7) % 4],
            title=f"RUN {k}",
        )
        w.update(
            views=64 if count == 2 else 32,
            auto_walk=bool(k % 2),
            hero=("mage", "scout", "bot", "astronaut")[k % 4],
        )
        cinematic(w, k)
        w["cinema"]["shots"] = w["cinema"]["shots"][:3]
        if slot == seed % count:
            w = example(
                ("watch", "last-orbit", "lighthouse", "moonfall", "north", "willow", "cinder")[
                    seed % 7
                ]
            )
        w["music"] = ("coast", "chase", "off", "dusk", "orbit")[k % 5]
        if k % 3 != 1 and w.get("cinema", {}).get("shots"):
            w["cinema"]["light"] = "dawn" if (k // 3) % 2 else "mist"
        if k % 2 and w.get("theme") != "orbit" and w.get("camera") == "perspective":
            w["terrain"] = "rolling"
        result.append(w)
    return result


def trial(job):
    seed, output, probe = job
    root = Path(tempfile.mkdtemp(dir=output))
    folder = root / "build"
    try:
        result = journey(levels(seed), folder)
        result["seed"] = seed
        if probe:
            result["cadence"] = replay_chain(folder, probe)
    except Exception:  # noqa: BLE001 - preserve every failing run and traceback
        return {"seed": seed, "error": traceback.format_exc(), "folder": str(root)}
    shutil.rmtree(root)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--probe", type=Path)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--jobs", type=int, default=2)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    errors = 0
    with (
        ProcessPoolExecutor(max_workers=args.jobs) as pool,
        (args.output / "results.jsonl").open("x") as log,
    ):
        for i, result in enumerate(
            pool.map(
                trial,
                ((n, args.output, args.probe) for n in range(args.start, args.start + args.count)),
            ),
            1,
        ):
            print(json.dumps(result), file=log, flush=True)
            if "error" in result:
                errors += 1
                print(result, flush=True)
            if i % 5 == 0:
                print(i, "journeys,", errors, "failures", flush=True)
    sys.exit(bool(errors))
