"""Test the lamp by using it down every open sightline, even away from par."""

from copy import deepcopy

from depths.layout import COMMANDS, Night, parse
from lab_capture import recording
from lab_history import signature


def path(night):
    """Always call before moving. Rejoin the optimal guide from the resulting state."""
    pose = night.start
    route = []
    while not night.won(pose):
        key = "a" if night.target(pose) else COMMANDS[night.guide[pose.code]]
        nxt = dict(night.options(pose))[key]
        route.append((key, nxt))
        pose = nxt
        if len(route) > 255:
            raise ValueError("Choose a shorter route for the lamp test.")
    return route


def remaining(night, pose):
    """Follow the solver's shortest path from this pose, including the object mask."""
    steps = 0
    while not night.won(pose):
        key = COMMANDS[night.guide[pose.code]]
        pose = dict(night.options(pose))[key]
        steps += 1
        if steps > 255:
            raise ValueError("The route to the arch is too long.")
    return steps


def fork(night, pose, after_call, distance):
    """Compare two choices from the same square without changing the running game."""
    walk = pose
    for _ in range(distance):
        walk = dict(night.options(walk)).get("up")
        if walk is None:
            return None
    if walk.mask != after_call.mask:
        return None
    return {"call": 1 + remaining(night, after_call), "walk": distance + remaining(night, walk)}


def profile(night):
    route = path(night)
    changes = []
    turns = 0
    pose = night.start
    for j, (button, nxt) in enumerate(route, 1):
        turns += int(button in ("left", "right"))
        if button == "a":
            seen = night.maze.corridor(pose.cell, pose.direction)
            bit = pose.mask ^ nxt.mask
            cell = night.objects[bit.bit_length() - 1]
            distance = seen.index(cell) + 1
            choice = fork(night, pose, nxt, distance) if bit & night.goals else None
            changes.append(
                {
                    "move": j,
                    "type": "Moth" if bit & night.goals else "Briar",
                    "distance": distance,
                    "rescued": night.count - (pose.mask & night.goals).bit_count(),
                    "choice": choice,
                }
            )
        pose = nxt
    first = next(
        (i for i, (_, nxt) in enumerate(route, 1) if nxt.mask & night.goals != night.goals),
        None,
    )
    opening = [c["type"] for c in changes if c["move"] <= 2]
    decisions = [c["choice"] for c in changes if c["choice"]]
    return {
        "favor_walk": sum(x["walk"] < x["call"] for x in decisions),
        "favor_call": sum(x["call"] < x["walk"] for x in decisions),
        "briars_after_rescue": sum(
            c["type"] == "Briar" and 0 < c["rescued"] < night.count for c in changes
        ),
        "name": night.spec["name"],
        "par": len(night.route),
        "states": night.states,
        "calls": changes,
        "first": first,
        "turns": turns,
        "moves": len(route),
        "opening": opening,
        "actions": [key for key, _ in route],
    }


def walk_to_par(pad, maze, night):
    """Start again with B. Leave the on-screen guide off on both runs."""
    pad.hit("b", 48)
    pad.expect(pad.m[0xC500] == 1 and pad.m[0xC505] == 0, "The arch retry failed")
    pad.mark("Retry")
    here = night.start
    for i, (key, nxt) in enumerate(night.route, 1):
        pad.expect(
            tuple(pad.m[0xC502:0xC505]) == (here.cell, here.direction, here.mask),
            "Wrong retry position",
        )
        pad.expect(pad.m[0xC510] == night.target(here), "Wrong retry sightline")
        if key == "a":
            pad.pad(12)
            pad.hit("a", 40)
        else:
            pad.hit(key, 24 if key in ("left", "right") else 2 * maze.walk + 4)
        pad.expect(
            tuple(pad.m[0xC502:0xC506]) == (nxt.cell, nxt.direction, nxt.mask, i),
            f"Retry diverged on move {i}",
        )
        if (here.mask ^ nxt.mask) & night.goals:
            pad.marks.append(
                {
                    "name": "Rescue " + str(night.count - (nxt.mask & night.goals).bit_count()),
                    "frame": pad.frames - 1,
                }
            )
        here = nxt
    pad.expect(
        pad.m[0xC500] == 2 and pad.m[0xC505] == len(night.route), "Missed par on the retry"
    )
    pad.pad(40)
    pad.mark("At par")
    pad.pad(48)


def fits_replay(maze, night):
    """Conservatively budget the two controller runs in a 60-second recording."""
    cost = 320
    for key, _ in [*path(night), *night.route]:
        cost += 55 if key == "a" else 24 if key in ("left", "right") else 2 * maze.walk + 4
    return cost <= 3600


def probe(rom, out, data, plan):
    index = plan["stage"] - 1
    maze, nights = parse(data)
    night = nights[index]
    metrics = profile(night)
    with recording(rom, out) as (pad, run):
        m = pad.m
        pad.pad(205)
        for _ in range(index):
            pad.hit("right", 42)
        pad.expect(m[0xC500] == 0 and m[0xC501] == index, "Wrong night")
        pad.roll()
        pad.pad(30)
        pad.mark("Night")
        pad.hit("start", 34)
        pad.expect(m[0xC500] == 1, "Dungeon did not open")
        pad.mark("Entry")
        pad.pad(20)
        pose = night.start
        marks = set()
        decisions = []
        for i, (key, nxt) in enumerate(path(night), 1):
            pad.expect(
                tuple(m[0xC502:0xC505]) == (pose.cell, pose.direction, pose.mask),
                "Wrong position",
            )
            pad.expect(m[0xC510] == night.target(pose), "The lamp and line of sight disagree")
            if key == "a":
                decision = next(c for c in metrics["calls"] if c["move"] == i)
                if decision["choice"]:
                    name = "Sightline " + str(len(decisions) + 1)
                    pad.marks.append({"name": name, "frame": pad.frames - 1})
                    decisions.append(
                        {"name": name, "move": i, "frame": pad.frames - 1, **decision["choice"]}
                    )
                pad.pad(18)
                pad.hit("a", 12)
                event = "First moth" if (nxt.mask ^ pose.mask) & night.goals else "First briar"
                if event not in marks:
                    pad.mark(event)
                    marks.add(event)
                pad.pad(25)
            else:
                pad.hit(key, 24 if key in ("left", "right") else 2 * maze.walk + 4)
                if key in ("left", "right") and "Turn" not in marks:
                    pad.mark("Turn")
                    marks.add("Turn")
            pad.expect(
                tuple(m[0xC502:0xC506]) == (nxt.cell, nxt.direction, nxt.mask, i),
                f"Night {index + 1} diverged on move {i}",
            )
            pose = nxt
        pad.expect(m[0xC500] == 2 and m[0xC506] == night.count, "The arch stayed locked")
        pad.pad(40)
        pad.mark("Arch")
        pad.pad(48)
        run.update(
            metrics,
            title=night.spec["name"],
            clear=True,
            measures={
                "Shortest route": metrics["par"],
                "Lamp-first route": m[0xC505],
                "Successful calls": len(metrics["calls"]),
                "First moth": f"Move {metrics['first']}",
                "Quarter turns": metrics["turns"],
                "States with a way out": night.states,
            },
        )
        if plan.get("walk_test"):
            run["advice"] = decisions
            run["measures"].update(
                {
                    "Faster on foot": metrics["favor_walk"],
                    "Faster by lamp": metrics["favor_call"],
                }
            )
        if plan.get("play_par"):
            walk_to_par(pad, maze, night)
            run["measures"]["Moves on retry"] = pad.m[0xC505]
    return run


def placements(night):
    """Try a short line-of-sight lesson, then placements along the guide's path."""
    maze = night.maze
    start = night.start
    line = maze.corridor(start.cell, start.direction)
    # Test a briar that reveals a moth, or two moths from a single landing.
    spots = list(
        dict.fromkeys(line + [p.cell for _, p in night.route] + list(range(len(maze.cells))))
    )
    dots = [i for i in spots if i not in [start.cell, night.exit, *night.objects]]
    objects = sorted(
        night.objects, key=lambda p: (p in line, p in night.objects[: night.count])
    )
    for j, to in enumerate(dots):
        for k in range(len(objects)):
            old = objects[(j + k) % len(objects)]
            x, y = maze.cells[old]
            u, v = maze.cells[to]
            rows = night.spec["rows"].copy()
            mark = rows[y][x]
            rows[y] = rows[y][:x] + "." + rows[y][x + 1 :]
            rows[v] = rows[v][:u] + mark + rows[v][u + 1 :]
            yield rows, mark, (x, y), (u, v)


def propose(data, run, plan):
    index = plan["stage"] - 1
    maze, nights = parse(data)
    night = nights[index]
    count = 0
    best = None
    focus = plan["focus"]
    seen = {tuple(n.spec["rows"]) for n in nights}
    for rows, mark, old, new in placements(night):
        if tuple(rows) in seen or (plan.get("skip") and signature(rows) in plan["skip"]):
            continue
        if count >= (72 if focus == "lesson" else 36) and best is not None:
            break
        try:
            candidate = Night(maze, dict(night.spec, rows=rows))
        except ValueError:
            continue
        count += 1
        stats = profile(candidate)
        step = stats["par"] - run["par"]
        if stats["first"] > max(3, run["first"]) or stats["actions"] == run["actions"]:
            continue
        # Don't erase the opening call if the game already teaches it.
        if run["opening"] and not stats["opening"]:
            continue
        if focus == "harder" and not 1 <= step <= 8:
            continue
        if focus == "gentler" and not -8 <= step <= -1:
            continue
        if focus in ("layout", "lesson") and abs(step) > max(4, run["par"] // 4):
            continue
        # A visible briar midway through the night gets the player to
        # stop walking. Don't spend that surprise at the entrance.
        if run["briars_after_rescue"] and not stats["briars_after_rescue"]:
            continue
        double = any(
            a["type"] == "Briar" and b["type"] == "Moth" and b["move"] == a["move"] + 1
            for a, b in zip(stats["calls"], stats["calls"][1:], strict=False)
        )
        split = bool(stats["favor_walk"] and stats["favor_call"])
        different = sum(x != y for x, y in zip(stats["actions"], run["actions"], strict=False))
        reach = max((event["distance"] for event in stats["calls"]), default=0)
        if focus == "lesson":
            rank = (
                split,
                stats["briars_after_rescue"] > 0,
                len(stats["opening"]) == 1,
                double,
                stats["favor_walk"],
                -stats["first"],
                min(3, reach),
                -abs(step),
            )
        elif focus == "layout":
            rank = (different > 3, split, double, different, reach, -abs(step))
        else:
            rank = (-abs(abs(step) - 4), double, len(stats["opening"]), different)
        if best is None or rank > best[0]:
            best = (rank, deepcopy(rows), mark, old, new, stats)
    if not best:
        raise ValueError(
            "No safe placement matched the requested difficulty. Try a different night or --focus layout."
        )
    _, rows, mark, old, new, stats = best
    data["nights"][index]["rows"] = rows
    what = "a moth" if mark == "M" else "a briar"
    if stats["favor_walk"] and stats["favor_call"]:
        purpose = "Walking through one moth saves a move. A distant call saves a trip down another hall."
        if stats["briars_after_rescue"]:
            purpose += " Watch for the briar after the first rescue."
    elif stats["opening"] == ["Briar", "Moth"]:
        purpose = "Burn the briar, then shine again down the same hall to rescue the moth."
    elif len(stats["opening"]) == 2:
        purpose = "A second lamp call reaches a new target from the same landing."
    else:
        purpose = "Watch where you have to turn to line up the next lamp call."
    return {
        "question": "Do you walk through a moth or call it from here?",
        "observation": f"Calling every visible target took {run['moves']} moves. The shortest escape took {run['par']}.",
        "change": f"Move {what} from {old} to {new}. {purpose}",
        "tradeoff": "A longer sightline rewards careful aim. It can also let you bypass a branch of the maze.",
        "field": f"depths.json · night {index + 1} · (column, row) from zero",
        "before": old,
        "after": new,
        "positions_tested": count,
        "predicted_par": stats["par"],
        "planned_route": stats["actions"],
        "check": "Replay the new lamp route. Check the arch and every reachable state.",
    }
