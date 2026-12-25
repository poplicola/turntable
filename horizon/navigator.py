"""Plan a safe, compass-aware route before baking any graphics.

The guide can take a detour. This independent solver models the rules themselves
including locked bearings, the upper deck and delivery back to the gate.
"""

from heapq import heappop, heappush
from orbit128 import world

COMPASS = "NESW"


def turns(a, b):
    d = (b - a) % 4
    return ["b left"] if d == 3 else ["b right"] * d


def path(w):
    if "storm" in w.get("encounter", {}):
        return air_route(w)
    cells = world.cells(w)
    tiles = world.encoded_heights(w)
    avoid = set(world.patrol_cells(w))
    graph = world._Paths(w)
    items = world.targets(w)[:-1]
    goal = cells.index(">")
    start = cells.index("@")
    budget_turns = w.get("medal") == "three_turns"
    full = (1 << len(items)) - 1
    seed = (start, 0, False, 0)
    best = {seed: (0, 0)}
    queue = [(0, 0, seed)]
    prev = {}
    while queue:
        first, second, state = heappop(queue)
        if best[state] != (first, second):
            continue
        here, collected, held, angle = state
        if here == goal and collected == full:
            route = []
            while state != seed:
                state, steps = prev[state]
                route.extend(reversed(steps))
            route.reverse()
            return route, angle
        for d, delta in enumerate(world.STEPS):
            to = graph.move(here, delta)
            if to is None:
                continue
            at = graph.cells[to]
            if at in avoid:
                continue
            need = tiles[at] - 4 if 4 <= tiles[at] < 8 else angle
            rotate = turns(angle, need)
            if rotate and 4 <= tiles[graph.cells[here]] < 8:
                continue
            seen = collected
            cargo = held and at != goal
            if at in items and not cargo:
                flag = 1 << items.index(at)
                if not seen & flag and (w["rule"] != "sequence" or seen == flag - 1):
                    seen |= flag
                    cargo = w["rule"] == "ferry"
            target = (to, seen, cargo, need)
            # Minimize steps, breaking ties by camera changes. For a turn
            # challenge the priorities are reversed.
            cost = (
                (first + len(rotate), second + 1)
                if budget_turns
                else (first + 1, second + len(rotate))
            )
            if target in best and cost >= best[target]:
                continue
            best[target] = cost
            prev[target] = (state, [*rotate, world.DIRECTIONS[(d + need) % 4]])
            heappush(queue, (*cost, target))
    raise ValueError(
        "No safe path through these locked spans. Leave a dry tile between turns."
    )


def air_route(w):
    here = world.cells(w).index("@")
    altitude = "L"
    steps = ["b a"]
    storm = w["encounter"]["storm"]
    for goal, level in zip(world.targets(w), storm["altitudes"] + "-", strict=True):
        if level != "-" and level != altitude:
            steps.append("b up" if level == "H" else "b down")
            altitude = level
        dx = goal % 15 - here % 15
        dz = goal // 15 - here // 15
        steps += ["right" if dx > 0 else "left"] * abs(dx) + [
            "down" if dz > 0 else "up"
        ] * abs(dz)
        here = goal
    return steps + ["a"], 0


def audit(w):
    steps, bearing = path(w)
    walk = sum(k in world.DIRECTIONS for k in steps)
    rotations = sum(k in ("b right", "b left") for k in steps)
    medal = w.get("medal")
    if medal == "three_turns" and rotations > 3:
        raise ValueError("Three turns cannot reach every key and the gate")
    if medal == "shortest" and walk != len(world.route(w)):
        raise ValueError("The shortest walk cannot cross the bridges in this order")
    detail = {
        "title": w["title"],
        "moves": walk,
        "quarter_turns": rotations,
        "pickups": world.cells(w).count("*"),
        "medal": medal or None,
    }
    if w.get("tram"):
        tram = world.cable(w)
        at = world.cells(w).index("@")
        angle = 0
        commands = []
        skip = 0
        for key in steps:
            if skip:
                skip -= 1
                continue
            if key not in world.DIRECTIONS:
                angle = (angle + (1 if key == "b right" else -1)) % 4
                commands.append(key)
                continue
            dest = at + world.STEPS[(world.DIRECTIONS.index(key) - angle) % 4]
            if dest in tram[1:-1]:
                at = tram[-1] if at == tram[0] else tram[0]
                commands.append("a")
                skip = len(tram) - 2
            else:
                commands.append(key)
                at = dest
        # A ride replaces every simulated step across the span.
        if at != world.cells(w).index(">"):
            raise ValueError("Unexpected tram route")
        detail["rides"] = commands.count("a")
        steps = commands
    code = w["frequency"]
    if code:
        detail["signal"] = code
        for c in code:
            if c in COMPASS:
                steps += turns(bearing, COMPASS.index(c)) + ["a"]
                bearing = COMPASS.index(c)
            else:
                steps.append(c.lower())
    if "storm" in w.get("encounter", {}):
        detail["height_changes"] = steps.count("b up") + steps.count("b down")
        detail["gust_period"] = w["encounter"]["storm"]["period"]
    if "wyrm" in w.get("encounter", {}):
        spec = w["encounter"]["wyrm"]
        detail["shots"] = len(spec["directions"])
        detail["shortest_deadline"] = min(spec["frames"])
        steps.append("a")
        for c in spec["directions"]:
            steps += turns(bearing, COMPASS.index(c)) + ["a"]
            bearing = COMPASS.index(c)
    # These are untimed instructions. Gusts and boss animations need a live controller.
    detail["actions"] = steps
    return detail
