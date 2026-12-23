"""Check both full camera orbits from every reachable playable position.

Use normal controller inputs only. Every trip starts at the title. If a
shortest path passes the winning gate the game cannot keep walking, so
report terminal paths separately. The map and scenery must agree at every
angle. Failed builds retain their world, cartridge and controller log.
"""

import argparse
import json
import random
import shutil
import sys
import tempfile
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.build import build, dump
from turntable.create import EXAMPLES, example, generate
from turntable.pack import decode
from turntable.playtest import Controller, orbit, verify_build
from turntable.world import DIRECTIONS, STEPS, WALK, cells, directions, load


def walk_all(folder):
    w, _, banks = verify_build(folder)
    terrain = cells(w)
    levels = list(map(int, "".join(w["heights"])))
    start = terrain.index("@")
    reached = directions(w, start)
    views = [np.asarray(decode(bank)) for bank in banks]
    frames = checks = turns = blocked = 0
    locked_checks = 0
    locks = {a["x"] + 15 * a["z"]: a["bearing"] for a in w.get("bridges", [])}
    quarter = w["views"] // 4
    terminal = []
    for cell, symbol in enumerate(terrain):
        if cell != start and reached[cell] == 255:
            continue
        r = Controller(folder / "game.gbc")
        try:
            r.act(180)
            r.act(5, "start")
            r.act(26)
            if r.m[0xC500] == 4:
                r.act(4, "a")
                r.act(26)

            def face(target, r=r):
                for _ in range(2):
                    diff = (target - r.m[0xC502] // quarter) % 4
                    if not diff:
                        break
                    r.act(3, "b left" if diff == 3 else "b right")
                    r.act(quarter * 3 + 16)
                assert r.m[0xC502] == target * quarter

            def step(d, r=r):
                r.act(3, DIRECTIONS[(d + r.m[0xC502] // quarter) % 4])
                r.act(12)

            toward = directions(w, cell)
            at = start
            while at != cell and r.m[0xC500] == 1:
                d = toward[at]
                if at + STEPS[d] in locks:
                    face(locks[at + STEPS[d]])
                step(d)
                at += STEPS[d]
                if w.get("story") and r.m[0xC50D] and r.m[0xC500] == 1:
                    r.act(3, "a")
                    r.act(15)
                if r.m[0xC50E] and w.get("frequency"):
                    break
                if r.m[0xC501] != at:
                    raise RuntimeError(f"Expected {at}, got {r.m[0xC501]}")
            if r.m[0xC500] == 2 or (w.get("frequency") and r.m[0xC50E]):
                terminal.append(cell)
                continue
            if cell in locks:
                for key in ("b left", "b right"):
                    r.act(3, key)
                    r.act(quarter * 3 + 16)
                    assert r.m[0xC501] == cell and r.m[0xC502] == locks[cell] * quarter
                locked_checks += 2
                checks += 1
                continue
            for bit, delta in enumerate(STEPS):
                other = cell + delta
                if terrain[other] not in WALK or abs(levels[other] - levels[cell]) > 1:
                    step(bit)
                    if r.m[0xC501] != cell:
                        raise RuntimeError(f"Walked through obstacle from {cell} to {other}")
                    blocked += 1
                elif other in locks:
                    for q in range(4):
                        if q != locks[other]:
                            face(q)
                            step(bit)
                            assert r.m[0xC501] == cell, (cell, other, q)
                            locked_checks += 1
            for sign in (1, -1):
                turns += len(orbit(r, w, banks, sign, decoded=views))
            checks += 1
        except Exception:
            dump(folder / "failed-input.json", r.log)
            r.snap().save(folder / "failure.png")
            raise
        finally:
            frames += r.frames
            r.stop()
    return {
        "title": w["title"],
        "cells": checks,
        "frames": frames,
        "checked_views": turns,
        "blocked_moves": blocked,
        "lock_checks": locked_checks,
        "terminal": terminal,
    }


def run(job):
    case, output = job
    root = Path(tempfile.mkdtemp(dir=output))
    folder = root / "game"
    try:
        if isinstance(case, str):
            w = (
                load(Path(__file__).resolve().parents[1] / "docs/clockwork.json")
                if case == "clockwork"
                else example(case)
            )
        else:
            w = generate(
                case,
                count=1 + case % 5,
                theme=("meadow", "ember", "frost")[case // 5 % 3],
                rule=("ferry", "gather", "sequence")[case // 15 % 3],
                title=f"ISLE {case}",
            )
            w.update(
                views=(16, 32, 64)[case % 3],
                hero=("mage", "bot", "scout")[case // 3 % 3],
                item=("star", "key", "gem")[case // 7 % 3],
            )
            if case % 2:
                rng = random.Random(case)
                w["colors"] = {k: f"#{rng.randrange(1 << 24):06x}" for k in ("roof", "water", "path")}
        build(w, folder)
        result = walk_all(folder)
    except Exception:  # noqa: BLE001 - retain the run and traceback for every failed worker
        return {"case": case, "error": traceback.format_exc(), "folder": str(root)}
    shutil.rmtree(root)
    return dict(case=case, **result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--count", type=int, default=0)
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--jobs", type=int, default=2)
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    jobs = [*EXAMPLES, "clockwork", *range(args.start, args.start + args.count)]
    errors = 0
    with ProcessPoolExecutor(args.jobs) as pool, (args.output / "results.jsonl").open("x") as f:
        for result in pool.map(run, ((case, args.output) for case in jobs)):
            print(json.dumps(result), file=f, flush=True)
            print(result, flush=True)
            errors += int("error" in result)
    sys.exit(bool(errors))
