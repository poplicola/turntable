"""Exercise both levels in linked games using only PyBoy controller inputs.

    python tests/crossing_sweep.py fresh-output-dir [additional-build-dir ...]

The generated causeway visits each of three cells first on its deck and
later through its tunnel. Its transpose swaps the two movement axes.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.build import build
from turntable.cartridge import BANK, DATA_SIZE
from turntable.pack import decode
from turntable.playtest import Controller, assert_landscape, check, verify_build, verify_lcd
from turntable.world import DIRECTIONS, STEPS, cells, route


def fixture(axis, views=16, flight=False):
    grid = [list("~" * 15) for _ in range(15)]
    h = [list("0" * 15) for _ in range(15)]
    for x in range(1, 14):
        grid[7][x] = "="
        h[7][x] = "0" if x in (3, 7, 11) else "2"
    for x in (3, 7, 11, 13):
        for z in range(4, 8 if x == 13 else 11):
            grid[z][x] = "="
    for x in range(3, 8):
        grid[4][x] = grid[10][x + 4] = "="
    grid[4][12] = "="
    h[5][13], h[6][13] = "1", "2"
    grid[7][1], grid[7][13], grid[10][3] = "@", "*", ">"
    # Exercise both legal approach heights on each side.
    for x in (3, 7, 11):
        h[7][x - 1] = "3"
        h[8][x] = "1"
    if axis == "z":
        grid, h = zip(*grid), zip(*h)
    return {
        "title": "THREE ARCHES",
        "map": ["".join(row) for row in grid],
        "heights": ["".join(row) for row in h],
        "crossings": [
            {"x": n if axis == "x" else 7, "z": n if axis == "z" else 7, "axis": axis}
            for n in (7, 11, 3)
        ],
        "camera": "perspective",
        "views": views,
        **({"cinema": {"flight": 0}} if flight else {}),
    }


def exercise(folder, out, generated=False):
    world, rom, _ = verify_build(folder)
    n = world["views"]
    quarter = n // 4
    spans = {
        x["z"] * 15 + x["x"]: (i, int(x["axis"] == "z")) for i, x in enumerate(world["crossings"], 1)
    }
    check(spans, "expected at least one crossing")
    cinema = world.get("cinema", {})
    grid = cells(world)
    start = grid.index("@")
    path = route(world)
    locks = {b["z"] * 15 + b["x"]: b["bearing"] for b in world["bridges"]}
    out.mkdir()
    stats = Counter()
    r = Controller(folder / "game.gbc")
    m = r.m

    def tap(keys, settle=14):
        r.act(3, keys)
        r.act(settle)

    def button(face):
        return DIRECTIONS[(face + m[0xC502] // quarter) % 4]

    def state(at, deck, flying=False):
        check(m[0xC501] == at, f"expected cell {at}, got {m[0xC501]}")
        check(m[0xC51D] == deck, f"cell {at} expected deck {deck}, got {m[0xC51D]}")
        check(m[0xC510] == flying, f"unexpected flight state at {at}")

    def hud(row, message):
        # The HUD tile number contains the low four bits of each letter.
        address = 0x9800 + 32 * row
        actual = bytes(m[address : address + 20])
        expected = bytes(112 + (ord(c) & 15) for c in message)
        check(expected in actual, f"missing HUD {message!r}: {actual.hex()}")
        stats["hud"] += 1

    def capture(at, deck, grade):
        state(at, deck)
        angle = m[0xC502]
        check(m[0xC50F] == m[0xC511] == grade, "wrong camera height")
        bank = (1 + angle + n * (grade // 4)) * BANK
        data = rom[bank : bank + DATA_SIZE]
        x, y = data[5632 + 2 * at : 5634 + 2 * at]
        sprite = data[6146 + at]
        if deck:
            y = data[6146 + deck - 1]
            sprite = data[6146 + deck + 2]
            check(sprite in (0, 14, 28), "clipped deck actor")
        elif at in spans:
            check(sprite in (84, 98, 112), "missing tunnel stipple")
        latch = assert_landscape(r, np.asarray(decode(data)), (x, y), at)
        sx, sy, obj, _ = latch
        duck = at in spans and not deck and "cinema" in world
        if duck:
            check(obj[3] & 15 == obj[7] & 15 == 12, "missing tunnel sprite")
        check(
            obj[0] == obj[4] == y - sy + (4 if duck else 0), f"wrong OAM Y at {at}, bearing {angle}"
        )
        check(obj[1] == x - sx == obj[5] - 8, "wrong OAM X")
        check(set(obj[2:8:4]) == {sprite, sprite + 2}, f"wrong hero tiles {obj[:8]}")
        r.act()
        verify_lcd(r, latch)
        stats["lcd"] += 1

    def turn(at, deck, sign, grade=0):
        first = m[0xC502]
        check(first % quarter == 0, "turn began between cardinals")
        seen = 0
        begin = r.frames
        while seen < quarter and r.frames - begin < 5 * quarter + 20:
            keys = ("b right" if sign > 0 else "b left") if r.frames - begin < 3 else ""
            r.act(1, keys)
            if m[0xC502] != (first + sign * seen) % n:
                seen += 1
                check(m[0xC502] == (first + sign * seen) % n, "skipped rotation view")
                capture(at, deck, grade)
                stats["moving_views"] += 1
        r.act(6)
        check(seen == quarter and not m[0xC504], "turn never settled")
        check(m[0xC502] == (first + sign * quarter) % n, "turn overshot")

    def align(target):
        while m[0xC502] != quarter * target:
            delta = (target - m[0xC502] // quarter) % 4
            tap("b left" if delta == 3 else "b right", 4 * quarter + 12)
            check(not m[0xC504] and m[0xC502] % quarter == 0, "failed to turn")
            if (target - m[0xC502] // quarter) % 4 == delta:
                raise RuntimeError("rotation locked")

    def crossing(at, deck, face, next_face):
        layer = "over" if deck else "under"
        stats[layer] += 1
        capture(at, deck, 0)
        tap("start")
        check(m[0xC500] == 3, "help did not open")
        tap("b")
        check(m[0xC500] == 1, "help did not close")
        if cinema.get("flight") is not None:
            tap("b a", 24)
            state(at, deck)
            stats["launch_denied"] += 1
        grades = (0, 4, 8) if cinema.get("zoom") else (0,)
        for grade in grades:
            if grade:
                tap("b up", 24)
                capture(at, deck, grade)
            for _ in range(4):
                angle = m[0xC502]
                hud(1, "ON THE BRIDGE" if deck else "UNDER THE BRIDGE")
                if generated:
                    key = button(next_face)
                    check(m[0xC505] == (1, 8, 2, 4)[DIRECTIONS.index(key)], "wrong guide key")
                    hud(0, "GO " + key.upper())
                if grade == 0:
                    r.snap().save(out / f"{at}-{layer}-{angle}.png")
                for illegal in (face + 1, face - 1):
                    tap(button(illegal))
                    state(at, deck)
                    check(not m[0xC504] and m[0xC502] == angle, "illegal turn moved camera")
                    stats["blocked"] += 1
                if generated and not grade:
                    # Walk out and back from both ends at every cardinal.
                    # A deck ID must vanish on the very next square.
                    for move in (face, (face + 2) % 4):
                        tap(button(move))
                        capture(at + STEPS[move], 0, grade)
                        tap(button(move + 2))
                        capture(at, deck, grade)
                        stats["reentries"] += 1
                turn(at, deck, 1 if deck else -1, grade)
        for _ in grades[1:]:
            tap("b down", 24)
        capture(at, deck, 0)

    def fly():
        # Follow the upper trail from spawn. Each arch is a no-landing zone.
        tap("b a", 24)
        state(start, 0, True)
        travel = []
        for action in path:
            face = DIRECTIONS.index(action["button"])
            travel.append(face)
            tap(button(face))
            state(action["cell"], 0, True)
            if action["cell"] in spans:
                for grade in (4, 8):
                    if grade == 8:
                        tap("b up", 24)
                    tap("a", 24)
                    state(action["cell"], 0, True)
                    check(m[0xC50F] == grade and m[0xFE0A] == 10, "false landing ring")
                    hud(1, "FIND A CLEAR PATH")
                    stats["landing_denied"] += 1
                tap("b down", 24)
                if stats["landing_denied"] == 2 * len(spans):
                    break
        for face in reversed(travel):
            tap(button(face + 2))
        state(start, 0, True)
        tap("a", 28)
        state(start, 0)
        capture(start, 0, 0)

    try:
        r.act(180)
        tap("start", 26)
        for _ in range(2200):
            if m[0xC500] != 4:
                break
            r.act()
        check(m[0xC500] == 1, "game did not start")
        state(start, 0)
        if generated and cinema.get("flight") == 0:
            fly()
        tap("select")
        for index, action in enumerate(path):
            at = action["cell"]
            face = DIRECTIONS.index(action["button"])
            span, axis = spans.get(at, (0, -1))
            deck = span if axis == face % 2 else 0
            if at in locks:
                align(locks[at])
            tap(button(face))
            state(at, deck)
            stats["walked"] += 1
            if span:
                crossing(at, deck, face, DIRECTIONS.index(path[index + 1]["button"]))
            if m[0xC50D] and m[0xC500] == 1:
                tap("a")
        for letter in world["frequency"]:
            if letter in "AB":
                tap(letter.lower())
            else:
                align("NESW".index(letter))
                tap("a")
        check(m[0xC500] == 2, "missed victory")
        if generated:
            check(stats["over"] == stats["under"] == len(spans), "missing crossing")
            r.act(32)
            tap("start", 30)
            check(m[0xC500] == 0 and not m[0xC51D] and not m[0xC503], "stale state on restart")
            tap("start", 25)
            state(start, 0)
            if world["auto_walk"]:
                for _ in range(2):
                    r.act(12 * len(path) + 50, "a")
                    r.act(5)  # A pickup pauses auto-walk until release.
                check(m[0xC500] == 2 and not m[0xC51D], "auto walk missed victory")
                stats["auto_wins"] += 1
        stats["frames"] = r.frames
        return dict(stats)
    except Exception:
        r.snap().save(out / "failure.png")
        print(f"Frame {r.frames}, C500: {bytes(m[0xC500:0xC51E]).hex()}", file=sys.stderr)
        raise
    finally:
        (out / "replay.json").write_text(json.dumps(r.log, indent=2) + "\n")
        r.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("games", type=Path, nargs="*")
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    results = {}
    for axis, views, flight in [("x", 16, False), ("z", 32, True)]:
        folder = args.out / f"{axis}-build"
        build(fixture(axis, views, flight), folder)
        results[axis] = exercise(folder, args.out / axis, True)
        print(axis, results[axis], flush=True)
    for index, folder in enumerate(args.games):
        label = f"game-{index}"
        results[label] = exercise(folder.parent if folder.is_file() else folder, args.out / label)
        print(folder, results[label], flush=True)
    (args.out / "results.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
