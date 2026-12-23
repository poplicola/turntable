"""Compile 24 boundary cases and play them through pad input only.

Run from the source checkout with GBDK available.
    python tests/runtime_matrix.py /new/output/folder
Append --probe /path/to/mgba-probe to replay each build in mGBA too.
"""

import argparse
import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from turntable.build import build
from turntable.playtest import Controller
from turntable.world import DIRECTIONS, cells, directions, load, route

CASES = (("willow", "gather"), ("north", "sequence"), ("cinder", "ferry"))


def expect(ok, message):
    if not ok:
        raise RuntimeError(message)


def variant(name, rule, count, views, auto):
    world = load(ROOT / "examples" / f"{name}.json")
    # Put many sprites close to the start to stress the busiest scanlines.
    terrain = list(cells(world).replace("*", "."))
    start = terrain.index("@")
    reachable = directions(world, start)
    floor = [i for i, c in enumerate(terrain) if c == "." and reachable[i] != 255]
    floor.sort(key=lambda i: abs(i % 15 - start % 15) + abs(i // 15 - start // 15))
    expect(len(floor) >= count, f"Not enough reachable floor cells for {name}")
    for i in floor[:count]:
        terrain[i] = "*"
    world.update(
        title="MWX 9876543210 A",
        views=views,
        auto_walk=auto,
        rule=rule,
        map=["".join(terrain[i : i + 15]) for i in range(0, 225, 15)],
    )
    return world


def exercise(folder, world, count):
    r = Controller(folder / "game.gbc")
    m = r.m
    views = world["views"]
    start = cells(world).index("@")

    def quarter(sign, facing):
        r.act(2, "b right" if sign > 0 else "b left")
        r.act(views // 2 + 28)
        expect(
            m[0xC502] == facing * (views // 4) and not m[0xC504],
            f"Failed to face direction {facing} at frame {r.frames}",
        )

    try:
        r.act(180)
        r.snap().save(folder / "title.png")
        r.act(5, "start")
        r.act(35)
        if m[0xC500] == 4:
            r.act(4, "a")
            r.act(26)
        for sign in (1, -1):
            for n in range(1, 5):
                quarter(sign, (n * sign) % 4)
                if not world["auto_walk"]:
                    r.act(20, "a")
                    r.act(7)
                expect(m[0xC501] == start, "Unexpected movement")
                r.act(5, "select")
                r.act(6)

        if world["auto_walk"]:
            # Each pickup or delivery requires a fresh press.
            for n in range(count * 2 + 1):
                r.act(400, "a")
                if m[0xC500] == 2:
                    break
                if n == 0:
                    r.snap().save(folder / "release.png")
                expect(m[0xC503].bit_count() <= n + 1, "One press took extra items")
                r.act(20)
        else:
            # Turn before every step in the independent shortest-path solution.
            facing = 0
            for i, action in enumerate(route(world)):
                sign = -1 if i % 3 else 1
                facing = (facing + sign) % 4
                quarter(sign, facing)
                key = (DIRECTIONS.index(action["button"]) + facing) % 4
                r.act(3, DIRECTIONS[key])
                r.act(18)
                expect(m[0xC501] == action["cell"], f"Wrong cell after step {i}")
        expect(
            m[0xC500] == 2 and m[0xC503] == (1 << count) - 1 and not m[0xC50C],
            "Playthrough did not finish",
        )
        return r.frames
    finally:
        r.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--probe", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    frames = 0
    combos = itertools.product(CASES, (1, 5), (16, 64), (False, True))
    for (name, rule), count, views, auto in combos:
        world = variant(name, rule, count, views, auto)
        out = args.output / f"{name}-{count}-{views}-{'auto' if auto else 'manual'}"
        result = build(world, out, verify=True)
        qa = result["gameplay"]
        expect(qa["intervals"] == {"2": 2 * views - 2}, f"Unexpected timing {qa}")
        frames += qa["frames"] + exercise(out, world, count)
        if args.probe:
            from mgba_replay import replay

            second = replay(args.probe, out)
            expect(second["intervals"] == {2: 2 * views - 2}, f"mGBA timing {second}")
        print("PASS", out.name, flush=True)
    print("24 variants passed,", frames, "PyBoy frames")


if __name__ == "__main__":
    main()
