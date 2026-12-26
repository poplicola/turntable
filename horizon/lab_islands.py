"""Move one first-day destination. Protect named places, terrain and stored dialogue."""

from copy import deepcopy
from itertools import pairwise

from lab_history import signature
from orbit128 import world


def profile(w):
    """The test holds A. Match the packed guide at every step, including equal paths."""
    start = world.cells(w).index("@")
    goal = world.targets(w)[0]
    guide = world.packed_directions(w, goal)
    cells = [start]
    while cells[-1] != goal:
        p = cells[-1]
        d = guide[p // 4] >> (2 * (p % 4)) & 3
        nxt = p + world.STEPS[d]
        if nxt in cells or not 0 <= nxt < 225:
            raise ValueError("The guide couldn't reach the first pickup. Try another opening.")
        cells.append(nxt)
    heading = [b - a for a, b in pairwise(cells)]
    return {
        "name": w["title"],
        "trail": cells,
        "first": len(cells) - 1,
        "bends": sum(a != b for a, b in pairwise(heading)),
        "par": len(world.route(w)),
    }


def select(level, focus, skip=()):
    before = profile(level)
    origin = before["trail"][0]
    old = before["trail"][-1]
    grid = world.cells(level)
    pickup = world.targets(level)
    best = None
    tested = 0
    for pos, ch in enumerate(grid):
        if ch not in ".=" or (len(pickup) > 2 and pos >= pickup[1]):
            continue
        # Do not alter slopes, any later pickup, or a different map layer.
        if abs(origin % 15 - pos % 15) + abs(origin // 15 - pos // 15) > 9:
            continue
        trial = deepcopy(level)
        cells = list(grid)
        cells[old], cells[pos] = "=", "*"
        trial["map"] = ["".join(cells[j : j + 15]) for j in range(0, 225, 15)]
        for shot in trial["cinema"]["shots"]:
            if shot["x"] + shot["z"] * 15 == old:
                shot.update(x=pos % 15, z=pos // 15)
        if skip and signature(trial) in skip:
            continue
        try:
            after = profile(world.validate(trial))
        except ValueError:
            continue
        tested += 1
        if after["trail"][1] != before["trail"][1]:
            continue
        cost = after["first"] - before["first"]
        if after["first"] > min(10, before["first"] + 4):
            continue
        if focus == "harder" and not (cost > 0 and after["par"] >= before["par"]):
            continue
        if focus == "gentler" and not (cost < 0 and after["par"] <= before["par"]):
            continue
        if focus == "layout" and abs(cost) > 2:
            continue
        score = (
            after["bends"] > before["bends"]
            if focus != "gentler"
            else after["bends"] <= before["bends"],
            -abs(cost - {"layout": 0, "harder": 2, "gentler": -2}[focus]),
            -abs(after["par"] - before["par"]),
            -abs(old % 15 - pos % 15) - abs(old // 15 - pos // 15),
        )
        if best is None or score > best[0]:
            best = (score, trial, after)
    if not best:
        raise ValueError(
            "No safe first destination meets that goal and keeps the opening instruction true. Try --focus lesson."
        )
    return best[1], before, best[2], tested


def propose(data, run, plan):
    level = data["maps"]["1.json"]
    candidate, before, after, tried = select(level, plan["focus"], plan.get("skip", []))
    if before["trail"] != run["trail"]:
        raise ValueError(
            "The guide took an unexpected route. Keep this recording and inspect the map."
        )
    name = (
        data["maps"]["quest/story.json"]["stops"][0]["npc"]
        if "quest/story.json" in data["maps"]
        else "the first pickup"
    )
    level.update(candidate)

    def point(p):
        return (p % 15, p // 15)

    old = point(before["trail"][-1])
    new = point(after["trail"][-1])
    return {
        "question": f"Can you find {name} after the camera turns?",
        "observation": f"The first walk took {run['walk'] / 60:.2f} seconds. The guide covered {before['first']} steps.",
        "change": f"Move {name} from {old} to {new}. Keep the same opening direction and follow the target with the camera.",
        "tradeoff": "A turn early in the walk can help teach the compass. Check whether the player loses sight of the destination.",
        "field": "maps/1.json · (column, row) from zero",
        "before": old,
        "after": new,
        "predicted_trail": after["trail"],
        "positions_tested": tried,
        "check": "Verify the guided path and replay every route.",
    }
