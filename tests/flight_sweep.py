"""Controller-only glider sweep for a Turntable cinema build.

    python tests/flight_sweep.py path/to/build new-output-directory

Walk the solution up to launch. Try a landing everywhere at both flight
altitudes, turn over water and gates, resume the walking route and win.
The output includes a replay even when a check fails. No SRAM or WRAM edits.
"""

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.cartridge import BANK, DATA_SIZE
from turntable.cinema import lenses
from turntable.pack import decode
from turntable.playtest import Controller, assert_landscape, check, orbit, verify_lcd
from turntable.render import render
from turntable.world import DIRECTIONS, STEPS, cells, load, route


class FlightController(Controller):
    """Watch the glider as it crosses the lower edge during a water orbit."""

    watch_shadow = False

    def act(self, n=1, buttons=""):
        super().act(n, buttons)
        if self.watch_shadow:
            y = self.m[0xC509] - self.m[0xC507]
            # Only rows 1..3 of the 16px sprite are inked. Its transparent
            # tail can cross the HUD while the visible shadow still fits.
            if 115 < y < 128:
                slot = 0xFE0C if self.m[0xC50C] else 0xFE08
                check(
                    self.m[slot + 2] in (10, 38) and self.m[slot] == y + 13,
                    f"glider shadow lost at y={y}, frame {self.frames}",
                )


def airfields(world):
    """Flood from home over walkable slopes, independent of the ROM's mask."""
    grid = cells(world)
    h = [int(n) for n in "".join(world["heights"])]
    fringe = [grid.index(">")]
    seen = set(fringe)
    while fringe:
        i = fringe.pop()
        for step in STEPS:
            j = i + step
            if j not in seen and grid[j] in ".+@=*>" and abs(h[j] - h[i]) <= 1:
                seen.add(j)
                fringe.append(j)
    return {i for i in seen if grid[i] in ".=@"}


def projections(rom, world, sites):
    """Check the linked projection tables, including the six in-between grades."""
    margins = []
    for bank, (angle, lens) in enumerate(lenses(world), 1):
        xy = np.frombuffer(rom, np.uint8, 450, bank * BANK + 5632).astype(int).reshape(225, 2)
        _, expected = render(world, angle, lens=lens)
        check(np.array_equal(xy, expected), f"anchor mismatch in bank {bank}")
        grade = int(4 * lens)
        mix = max(0, grade - 4)
        origin = ((xy - [80, 72]).clip(0, 96) * (4 - mix) + np.array([48, 32]) * mix + 2) // 4
        x, y = (xy - origin).T
        playable = sorted(sites) if grade < 4 else slice(None)
        height = 25 if grade >= 4 else 16
        margin = int(
            np.minimum.reduce([x - 8, 152 - x, y - height, (136 if grade >= 4 else 128) - y])[
                playable
            ].min()
        )
        check(margin >= 0, f"player clips in bank {bank} by {-margin}px")
        margins.append(margin)

    return {
        "views_checked": len(margins),
        "anchors_checked": 225 * len(margins),
        "min_actor_margin": min(margins),
    }


def exercise(folder, out):
    world = load(folder / "world.json")
    threshold = world["cinema"]["flight"]
    check(threshold is not None, "build must enable flight")
    n = world["views"]
    quarter = n // 4
    grid = cells(world)
    gates = {g["z"] * 15 + g["x"]: g["bearing"] for g in world["bridges"]}
    rom = (folder / "game.gbc").read_bytes()
    valid = airfields(world)
    stats = Counter()
    out.mkdir(parents=True, exist_ok=False)
    r = FlightController(folder / "game.gbc")
    m = r.m
    pages = {}

    def tap(key, rest=13):
        r.act(3, key)
        r.act(rest)

    def view(at, grade, flying):
        where = f"frame {r.frames}, cell {at}, grade {grade}, flying {flying}"
        check(m[0xC500] == 1 and m[0xC501] == at and not m[0xC504], f"unexpected state: {where}")
        check(m[0xC50F] == m[0xC511] == grade and m[0xC510] == flying, f"wrong altitude: {where}")
        bank = 1 + n * (grade // 4) + m[0xC502]
        if bank not in pages:
            data = rom[bank * BANK : bank * BANK + DATA_SIZE]
            pages[bank] = (np.asarray(decode(data)), data[5632:6082])
        image, xy = pages[bank]
        latch = assert_landscape(r, image, xy[at * 2 : at * 2 + 2], at)
        if flying:
            sprites = latch[2]
            if m[0xC50C]:
                check(sprites[10:12] == [8, 1], f"missing cargo: {where}")
            slot = 12 if m[0xC50C] else 8
            check(sprites[slot + 2] == (38 if at in valid else 10), f"landing ring mismatch: {where}")
            check(
                sprites[slot + 6] == 126
                and 8 <= sprites[slot + 5] <= 160
                and 16 <= sprites[slot + 4] <= 136,
                f"beacon outside view: {where}",
            )
            check(
                set(sprites[2:8:4]) == {6, 8} and min(sprites[0:8:4]) >= 16, f"missing wing: {where}"
            )
            check(
                sprites[1] >= 8 and sprites[5] <= 160 and sprites[0] <= 128, f"wing clipped: {where}"
            )
        r.act()
        verify_lcd(r, latch)
        stats["lcd_checks"] += 1

    def turn(sign):
        target = (m[0xC502] + sign * quarter) % n
        at = m[0xC501]
        tap("b right" if sign > 0 else "b left", 4 * quarter + 12)
        check(m[0xC502] == target and m[0xC501] == at and not m[0xC50B], "turn failed")
        stats["turns"] += 1

    def face(direction):
        while m[0xC502] // quarter != direction:
            turn(-1 if (direction - m[0xC502] // quarter) % 4 == 3 else 1)

    def move(to):
        at = m[0xC501]
        button = DIRECTIONS[(STEPS.index(to - at) + m[0xC502] // quarter) % 4]
        tap(button)
        check(m[0xC501] == to and not m[0xC504], f"stuck {at} to {to} via {button} at {r.frames}")
        stats["moves"] += 1

    def fly_to(goal):
        while m[0xC501] != goal:
            at = m[0xC501]
            dx = goal % 15 - at % 15
            if dx:
                move(at + (1 if dx > 0 else -1))
            else:
                move(at + (15 if at < goal else -15))

    def sweep():
        saved = m[0xC503], m[0xC50C], m[0xC502] // quarter
        tap("b a", 24)
        view(m[0xC501], 4, True)
        # Test both lower and upper stops, and orbit in both directions
        # with a blocked landing. The orbit helper checks every visible scanout.
        for grade in (4, 8):
            if grade == 8:
                tap("b up", 24)
            tap("b down" if grade == 4 else "b up", 24)
            fly_to(0)
            face(0)
            tap("a")
            view(0, grade, True)
            tape = [
                rom[b * BANK : b * BANK + DATA_SIZE]
                for b in range(1 + n * (grade // 4), 1 + n * (grade // 4 + 1))
            ]
            r.watch_shadow = True
            orbit(r, world, tape, 1 if grade == 4 else -1)
            r.watch_shadow = False
            # Start during a water turn should stop at a cardinal and open
            # help. Closing it must preserve both position and flight mode.
            r.act(3, "b right")
            r.act(7, "start")
            r.act(4 * quarter + 12)
            check(m[0xC500] == 3 and m[0xC502] == quarter, "lost Start during turn")
            tap("b")
            view(0, grade, True)
            turn(-1)
            stats["orbit_views"] += n
            for z in range(15):
                if z in (3, 7, 11):
                    turn(1 if grade == 4 else -1)
                for x in range(15) if z % 2 == 0 else reversed(range(15)):
                    at = 15 * z + x
                    fly_to(at)
                    view(at, grade, True)
                    for idx, edge in enumerate((x == 14, z == 14, x == 0, z == 0)):
                        if edge:
                            tap(DIRECTIONS[(idx + m[0xC502] // quarter) % 4])
                            check(m[0xC501] == at, f"escaped edge at {at}")
                            stats["edge_rejections"] += 1
                    if at in gates:
                        face(gates[at])
                        tap("a")
                        view(at, grade, True)
                        r.snap().save(out / f"bridge-open-{grade}-{at}.png")
                        turn(1)
                        stats["open_gate_rejections"] += 1
                    allowed = at in valid
                    tap("a", 42 if allowed else 6)
                    view(at, 0 if allowed else grade, not allowed)
                    check(
                        (m[0xC503], m[0xC50C]) == saved[:2] and not m[0xC50D], "flight altered quest"
                    )
                    if at in (0, 112, 224) or at in gates:
                        r.snap().save(out / f"flight-{grade}-{at}.png")
                    if allowed:
                        stats["landings"] += 1
                        tap("b a", 24)
                        if grade == 8:
                            tap("b up", 24)
                        view(at, grade, True)
                    else:
                        stats["blocked_" + grid[at]] += 1
        face(saved[2])
        home = grid.index("@")
        fly_to(home)
        tap("a", 42)
        view(home, 0, False)

    try:
        stats.update(projections(rom, world, valid))
        r.act(180)
        tap("start")
        for _ in range(600):
            if m[0xC500] != 4:
                break
            r.act(10)
        r.act(10)
        view(grid.index("@"), 0, False)
        if threshold:
            tap("b a", 24)
            view(grid.index("@"), 0, False)
        path = route(world)

        def walk(action):
            at = m[0xC501]
            dest = action["cell"]
            if dest in gates:
                face((gates[dest] + 1) % 4)
                tap(DIRECTIONS[(STEPS.index(dest - at) + m[0xC502] // quarter) % 4])
                check(m[0xC501] == at, "walked over a closed gate")
                face(gates[dest])
                stats["blocked_walks"] += 1
            move(dest)
            if dest in gates:
                old = m[0xC502]
                for key in ("b right", "b a", "b up"):
                    tap(key, 24)
                    view(dest, 0, False)
                    check(m[0xC502] == old, "turned on a gate")
            if m[0xC50D] and m[0xC500] == 1:
                tap("a")

        for action in path:
            if m[0xC503].bit_count() >= threshold:
                break
            walk(action)
        sweep()
        for action in path:
            if m[0xC500] == 2 or m[0xC50E]:
                break
            walk(action)
        for letter in world.get("frequency", ""):
            face("NESW".index(letter))
            tap("a")
        check(m[0xC500] == 2, "could not win after sweep")
        r.snap().save(out / "won.png")
        stats["frames"] = r.frames
        result = {"sha256": hashlib.sha256(rom).hexdigest(), **stats}
        (out / "summary.json").write_text(json.dumps(result, indent=2))
        print(result)
    except Exception:
        r.snap().save(out / "failure.png")
        print(r.frames, list(m[0xC500:0xC512]), r.log[-4:])
        raise
    finally:
        r.stop()
        (out / "buttons.json").write_text(json.dumps(r.log, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    exercise(args.folder, args.output)
