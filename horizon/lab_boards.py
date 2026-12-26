"""Find a new decision on the maker's board. Keep the same controls and move cap."""

import itertools
from copy import copy, deepcopy

from cabinet.rules import Board, distance, neighbor
from lab_history import signature
from play_probes import first_contact, placements, recovery, stages

SKILL = {
    "golf": "Diagonal putts",
    "vault": "Waits",
    "slide": "Long slides",
    "flight": "Height changes",
    "tactics": "Turns losing HP",
}

QUESTIONS = {
    "golf": "Can you spot a shortcut after turning the green?",
    "vault": "Is there a second route to the keys?",
    "slide": "Can you tell where the crate will stop?",
    "flight": "How soon can you tell when to change height?",
    "tactics": "Can you draw one opponent out before the others close in?",
}


def profile(b, route=None):
    if route is None:
        route = b.solve()
    prev = b.init
    events = []
    pushes = []
    changes = []
    last = {}
    for i, cmd in enumerate(route, 1):
        state = b.step(prev, cmd)
        if b.mode == "golf":
            event = cmd[0] >= 4
        elif b.mode == "slide":
            event = False
            for box, (p, q) in enumerate(zip(prev[3], state[3], strict=True)):
                if p == q:
                    continue
                event = distance(p, q) > 1
                pushes.append((box, cmd))
                if box in last and last[box] != cmd:
                    changes.append(i)
                last[box] = cmd
        elif b.mode == "tactics":
            event = state[4] < prev[4]
        else:
            event = cmd == 4
        if event:
            events.append(i)
        prev = state
    # Consecutive pushes along the same line form a single decision.
    lines = [push for i, push in enumerate(pushes) if not i or push != pushes[i - 1]]
    swaps = sum(a[0] != b[0] for a, b in itertools.pairwise(lines))
    return {
        "name": b.spec["name"],
        "par": len(route),
        "first": first_contact(b, route),
        "lines": lines,
        "corners": changes,
        "switches": swaps,
        "pushes": len(pushes),
        "limit": b.spec["limit"],
        "skill": SKILL[b.mode],
        "events": events,
        "actions": route,
        "mode": b.mode,
    }


def choices(b, par):
    """Count distinct states after the first move that still permit par.

    Several putt powers can reach the same square. Count it once.
    """
    commands = (
        range({"vault": 5, "tactics": 6, "slide": 4, "flight": 5}[b.mode])
        if b.mode != "golf"
        else [(d, p) for d in range(8) for p in range(1, 7)]
    )
    states = {b.step(b.init, cmd) for cmd in commands}
    viable = 0
    for state in states - {None}:
        if b.won(state):
            viable += 1
        elif par > 1:
            other = copy(b)
            other.init = state
            other.spec = dict(b.spec, limit=par - 1)
            try:
                other.solve()
            except ValueError:
                continue
            viable += 1
    return viable


def inspect(board):
    row = profile(board)
    row["openings"] = choices(board, row["par"])
    return row


def trace(b, path):
    state = b.init
    squares = []
    for cmd in path:
        state = b.step(state, cmd)
        squares.append(state[0])
    return squares


def fits_replay(original, other, prefix):
    # Reserve room for two turns, the results, the menu and the longest
    # possible stage-picker journey in a 15-board collection.
    per_move = {"golf": 152, "slide": 23}.get(original.mode, 18)
    reserve = 1550 if original.mode == "golf" else 1200
    return all(
        reserve + per_move * (len(b.solve()) + len(recovery(b, prefix))) <= 3600
        for b in (original, other)
    )


def _terrain(board):
    """One slope, opening or ice patch. Don't drop actors or move patrols."""
    mode = board.mode
    if mode == "flight":
        return
    protected = {board.a, board.b, *board.keys, *board.enemies, *board.pads, *board.crates}
    protected.update(p for patrol in board.guards for p in patrol)
    # Prioritize the tested route and its neighbors over far-off decorations.
    seen = []
    state = board.init
    for key in board.solve():
        state = board.step(state, key)
        seen.extend([state[0], *(neighbor(state[0], d) for d in range(4))])
        if mode == "slide":
            seen.extend(state[3])
    for p in dict.fromkeys(seen):
        if p < 0 or p in protected or board.h[p] == "~":
            continue
        old = board.h[p]
        if mode == "golf":
            options = (".", "1", "2", "#") if old != "#" else (".",)
            if p == neighbor(board.b, 1):
                options = tuple(ch for ch in options if ch != "#")
        elif mode == "slide":
            options = ("." if old == "=" else "=",) if old != "#" else ()
        else:
            options = ("." if old == "#" else "#",)
        for value in options:
            if value == old or (old == "0" and value == "."):
                continue
            spec = deepcopy(board.spec)
            x, y = p % 7, p // 7
            row = spec["terrain"][y]
            spec["terrain"][y] = row[:x] + value + row[x + 1 :]
            label = {
                ".": "level ground",
                "1": "a low rise",
                "2": "a high rise",
                "=": "ice",
                "#": "a block",
            }[value]
            yield spec, f"Set ({x}, {y}) to {label}.", "terrain", old, value


def _positions(board):
    mode = board.mode
    if mode == "slide":
        for i, point in enumerate(board.spec["crates"]):
            x, y = point
            for dx, dy in (
                (0, 1),
                (0, -1),
                (1, 0),
                (-1, 0),
                (1, 1),
                (-1, -1),
                (1, -1),
                (-1, 1),
                (2, 0),
                (-2, 0),
                (0, 2),
                (0, -2),
            ):
                new = [x + dx, y + dy]
                if not (0 <= new[0] < 7 and 0 <= new[1] < 7):
                    continue
                spec = deepcopy(board.spec)
                spec["crates"][i] = new
                yield (
                    spec,
                    f"Move crate {i + 1} from {tuple(point)} to {tuple(new)}.",
                    f"crate {i + 1}",
                    point,
                    new,
                )
    if mode == "flight":
        for i, ring in enumerate(board.spec["rings"]):
            spec = deepcopy(board.spec)
            spec["rings"][i][2] ^= 1
            value = spec["rings"][i][2]
            yield (
                spec,
                f"{'Raise' if value else 'Lower'} ring {i + 1}.",
                f"ring {i + 1} height",
                ring[2],
                value,
            )
            if i:
                spec = deepcopy(board.spec)
                pair = spec["rings"][i - 1 : i + 1]
                spec["rings"][i - 1 : i + 1] = pair[::-1]
                yield (
                    spec,
                    f"Swap rings {i} and {i + 1} in the flight order.",
                    "rings",
                    pair,
                    pair[::-1],
                )
    labels = {
        "exit": "cup",
        "pads": "pad",
        "enemies": "opponent",
        "keys": "key",
        "rings": "ring",
    }
    for key, n, old, new, spec in placements(board):
        label = labels[key] + (f" {n + 1}" if key != "exit" else "")
        if mode == "golf":
            # Avoid placing the flag immediately behind a tall block after
            # the test's right turn. A reviewer still has to check the view.
            x, y = new
            if x < 6 and spec["terrain"][y][x + 1] == "#":
                continue
        obj = "the cup" if label == "cup" else label
        yield spec, f"Move {obj} from {tuple(old)} to {tuple(new)}.", label, old, new


def designs(board):
    from itertools import zip_longest

    for pair in zip_longest(_positions(board), _terrain(board)):
        yield from (item for item in pair if item is not None)


def grade(before, after, focus):
    delta = after["par"] - before["par"]
    if before["mode"] == "slide" and focus in ("harder", "layout"):
        # A farther pad can force more copies of the same push. Require
        # a change of direction, an alternate crate or a different order.
        new_turn = len(after["corners"]) > len(before["corners"])
        more_switches = after["switches"] > before["switches"]
        if before["lines"] == after["lines"] or (
            focus == "harder" and not (new_turn or more_switches)
        ):
            return None
    if focus == "recovery" and delta:
        return None
    if focus == "lesson" and after["par"] == 1 and delta < 0:
        return None
    budget = max(4 if before["mode"] == "slide" else 2, before["par"] // 3)
    if focus == "harder" and not 1 <= delta <= budget:
        return None
    if focus == "gentler" and not -max(2, before["par"] // 3) <= delta <= -1:
        return None
    if focus in ("lesson", "layout") and abs(delta) > max(1, before["par"] // 5):
        return None
    changed = sum(a != b for a, b in zip(before["actions"], after["actions"], strict=False))
    if not changed and not delta:
        return None
    early = before["first"] - after["first"]
    if focus in ("lesson", "gentler") and before["mode"] != "golf" and early < 0:
        return None
    visible = after["events"][0] if after["events"] else 100
    introduces = bool(after["events"]) and (
        not before["events"] or visible < before["events"][0]
    )
    if before["mode"] == "tactics":
        introduces = len(after["events"]) < len(before["events"])
        visible = len(after["events"])
    # When the lesson is a slide or a climb, retain it after editing.
    if before["mode"] in ("flight", "slide") and before["events"] and not after["events"]:
        return None
    if before["mode"] == "slide" and focus == "harder":
        return (
            len(after["corners"]) > len(before["corners"]),
            changed >= 3,
            -abs(delta - 3),
            early,
            changed,
        )
    if focus == "recovery":
        return (early >= 0, changed > 1, introduces, changed)
    if focus == "lesson":
        return (early > 0 or introduces, early, introduces, -visible, -abs(delta), changed)
    if focus == "layout":
        return (changed >= 2, not delta, early >= 0, introduces, changed, early)
    return (
        changed > 1,
        -abs(abs(delta) - (1 if before["mode"] == "golf" else 2)),
        early >= 0,
        changed,
    )


def select(data, plan, run=None):
    index = plan["stage"] - 1
    mode, s = stages(data)[index]
    original = Board(mode, s)
    base = profile(original)
    if run is None:
        route = recovery(original, plan["prefix"])[: s["limit"]]
        states = trace(original, route)
        openings = choices(original, base["par"])
    else:
        states = run["positions"]
        openings = run["openings"]
    focus = plan["focus"]
    shortlist = []
    tested = 0
    for spec, description, label, old, new in designs(original):
        if plan.get("skip") and signature(spec) in plan["skip"]:
            continue
        try:
            b = Board(mode, spec)
            tested += 1
            candidate = profile(b)
        except ValueError:
            continue
        fit = grade(base, candidate, focus)
        if fit is not None:
            shortlist.append((fit, b, candidate, description, label, old, new))
    best = None
    viable = 0
    for fit, b, stats, description, label, old, new in sorted(
        shortlist, key=lambda v: v[0], reverse=True
    ):
        path = recovery(b, plan["prefix"])
        if not path or len(path) > s["limit"]:
            continue
        # Compare with the actual route, including the deliberate detour.
        # Two valid opening positions keep par possible on a replay.
        squares = trace(b, path)
        different = sum(a != b for a, b in zip(states, squares, strict=False))
        delta = len(squares) - len(states)
        if (focus == "harder" and delta < 0) or (
            focus in ("gentler", "recovery") and delta > 0
        ):
            continue
        count = choices(b, stats["par"])
        if focus == "recovery" and delta == 0 and count <= openings and different == 0:
            continue
        viable += 1
        score = (
            count >= min(2, openings),
            fit[0],
            count >= 2 if focus in ("layout", "lesson") else True,
            different >= 2,
            *fit[1:],
            different,
            count,
        )
        if best is None or score > best[0]:
            best = score, b, stats, description, label, old, new, count
        if viable == 16 or (viable >= 8 and best[0][0]):
            break
    if best is None:
        raise ValueError(
            f"No {focus} edit keeps {s['name']} playable after this opening. Try another stage."
        )
    return best, tested


def propose(data, run, plan):
    index = plan["stage"] - 1
    mode, s = stages(data)[index]
    best, tested = select(data, plan, run)
    _, winner, stats, description, label, old, new, count = best
    s.update(winner.spec)
    detail = {
        "golf": "Compare the line to the cup after the turn.",
        "flight": "Watch the height indicator as you line up the next ring.",
        "vault": "Check whether a second way to the keys still gets past the patrol.",
        "slide": "Follow the crate after a push. Can you tell where it will stop?",
        "tactics": "Watch the life counter as the first opponent approaches.",
    }[mode]
    if mode == "slide":
        prior = run["outline"]
        if len(stats["corners"]) > len(prior["corners"]):
            description += f" The shortest route now needs a change of pushing direction on move {stats['corners'][0]}."
        elif stats["switches"] > prior["switches"]:
            description += " The shortest route now switches between crates more often."
    if count < run["openings"]:
        detail += " Fewer first moves now leave a route to par."
    return {
        "question": QUESTIONS[mode],
        "observation": f"The best route took {run['par']} moves. The test player used {run['moves']} of {s['limit']}.",
        "change": f"{description} Keep the move cap at {s['limit']}.",
        "tradeoff": detail,
        "field": f"project.json · stage {index + 1} · {label} · (column, row) from zero",
        "before": old,
        "after": new,
        "positions_tested": tested,
        "predicted_par": stats["par"],
        "predicted_openings": count,
        "check": "Replay a second route and check the opening choices against the solver.",
    }
