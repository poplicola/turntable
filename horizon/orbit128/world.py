"""Strict, portable input format and screen-independent walking routes."""

import json
import re
from collections import deque
from pathlib import Path

WALK = ".=+@*>"
TERRAIN = "~.=+^#TH@*>"
DIRECTIONS = ("right", "down", "left", "up")
STEPS = (1, 15, -1, -15)
DEFAULTS = {
    "rule": "gather",
    "theme": "meadow",
    "hero": "scout",
    "item": "gem",
    "views": 32,
    "camera": "orthographic",
    "auto_walk": True,
    "colors": {},
    "bridges": [],
    "story": {},
    "frequency": "",
    "heights": ["0" * 15] * 15,
}
COLORS = ("grass", "water", "path", "roof", "tree", "rock")


class WorldError(ValueError):
    """Actionable error in a user-defined scene."""


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise WorldError(f"Duplicate field {key!r}")
        obj[key] = value
    return obj


def load(path):
    path = Path(path)
    if path.stat().st_size > 131072:
        raise WorldError("World JSON must fit in 128 KiB")
    try:
        return validate(
            json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_pairs)
        )
    except (json.JSONDecodeError, RecursionError, UnicodeError) as exc:
        raise WorldError(f"Cannot read {path.name} as JSON: {exc}") from exc


def coord(i):
    return f"({i % 15},{i // 15})"


def cells(world):
    return "".join(world["map"])


def targets(world):
    grid = cells(world)
    return [i for i, ch in enumerate(grid) if ch == "*"] + [grid.index(">")]


def patrol_cells(world):
    """One straight lane. Zero is always water, so it can disable the patrol in ROM."""
    if "patrol" not in world:
        return ()
    pair = world["patrol"]
    if (
        not isinstance(pair, list)
        or len(pair) != 2
        or not all(
            isinstance(point, list)
            and len(point) == 2
            and all(type(n) is int and 1 <= n <= 13 for n in point)
            for point in pair
        )
    ):
        raise WorldError("patrol needs two [x, z] endpoints, each coordinate 1 to 13")
    (x, z), (u, v) = pair
    if (x == u) == (z == v):
        raise WorldError("patrol endpoints must differ along just one row or column")
    a, b = 15 * z + x, 15 * v + u
    sign = 1 if a < b else -1
    return tuple(range(a, b + sign, sign * (15 if x == u else 1)))


class _Paths:
    """A route node is a cell, or 225 + the crossing index for an upper deck."""

    def __init__(self, world):
        self.terrain = cells(world)
        self.height = list(map(int, "".join(world["heights"])))
        self.decks = {}
        self.cells = list(range(225))
        for crossing in world.get("crossings", []):
            cell = crossing["z"] * 15 + crossing["x"]
            self.decks[cell] = (len(self.cells), 1 if crossing["axis"] == "x" else 15)
            self.cells.append(cell)
            self.height.append(2)

    def node(self, cell, step):
        deck = self.decks.get(cell)
        return deck[0] if deck and abs(step) == deck[1] else cell

    def move(self, node, step, ignore_height=False):
        cell = self.cells[node]
        other = cell + step
        if self.terrain[other] not in WALK or self.node(cell, step) != node:
            return None
        dest = self.node(other, step)
        if not ignore_height and abs(self.height[node] - self.height[dest]) > 1:
            return None
        return dest

    def hints(self, goal, avoid=(), ignore_height=False):
        queue = deque([goal])
        result = [255] * len(self.cells)
        seen = {goal}
        while queue:
            current = queue.popleft()
            for direction, delta in enumerate(STEPS):
                neighbor = self.move(current, -delta, ignore_height)
                if (
                    neighbor is None
                    or neighbor in seen
                    or self.cells[neighbor] in avoid
                ):
                    continue
                seen.add(neighbor)
                result[neighbor] = direction
                queue.append(neighbor)
        return result


def directions(world, goal, avoid=()):
    """Reverse BFS. First 225 entries are ground cells, followed by decks in input order."""
    return _Paths(world).hints(goal, avoid)


def packed_directions(world, goal):
    """Four 2-bit moves per byte. The guide never steps from an unreachable square."""
    row = bytearray(57)
    guide = directions(world, goal)
    lane = patrol_cells(world)
    if lane:
        # Normal guidance still lets a human who took a shortcut leave it.
        safe = directions(world, goal, lane)
        guide = [
            d if d != 255 else fallback for d, fallback in zip(safe, guide, strict=True)
        ]
    for cell, direction in enumerate(guide):
        row[cell // 4] |= (direction & 3) << (2 * (cell % 4))
    return row


def obstruction(world, goal):
    """Identify the first steep step on a shortest land route, if one exists."""
    paths = _Paths(world)
    guide = paths.hints(goal, ignore_height=True)
    pos = paths.terrain.index("@")
    while pos != goal:
        if guide[pos] == 255:
            return "Connect it to the start by land or bridge. Flight is optional."
        other = paths.move(pos, STEPS[guide[pos]], ignore_height=True)
        if abs(paths.height[other] - paths.height[pos]) > 1:
            return (
                f"Steep step on a land route from {coord(paths.cells[pos])} height {paths.height[pos]} "
                f"to {coord(paths.cells[other])} height {paths.height[other]}. "
                "Change height by at most 1 per step."
            )
        pos = other
    return "Connect it to the start."


def route(world):
    """Find a shortest safe button solution through (position, items, carrying)."""
    lane = patrol_cells(world)
    paths = _Paths(world)
    terrain = paths.terrain
    items = targets(world)[:-1]
    goal = terrain.index(">")
    full = (1 << len(items)) - 1
    first = (terrain.index("@"), 0, False)
    prev = {first: None}
    queue = deque([first])
    while queue:
        state = queue.popleft()
        cell, collected, carrying = state
        if cell == goal and collected == full:
            result = []
            while state != first:
                prior, direction = prev[state]
                result.append(
                    {"button": DIRECTIONS[direction], "cell": paths.cells[state[0]]}
                )
                state = prior
            return result[::-1]
        for d, step in enumerate(STEPS):
            other = paths.move(cell, step)
            if other is None or other in lane:
                continue
            bits, held = collected, carrying
            if other == goal:
                held = False
            if other in items and not held:
                flag = 1 << items.index(other)
                if not bits & flag and (
                    world["rule"] != "sequence" or bits == flag - 1
                ):
                    bits |= flag
                    held = world["rule"] == "ferry"
            nxt = other, bits, held
            if nxt not in prev:
                prev[nxt] = state, d
                queue.append(nxt)
    raise WorldError("No solution found")


def _check_crossings(world):
    crossings = world.get("crossings", [])
    if not isinstance(crossings, list) or len(crossings) > 3:
        raise WorldError("crossings needs a list of up to three crossings")
    if not crossings:
        return
    if (
        world["camera"] != "perspective"
        or world.get("terrain", "terraced") != "terraced"
    ):
        raise WorldError("Crossings need perspective and terraced terrain")
    grid = cells(world)
    heights = "".join(world["heights"])
    lane = patrol_cells(world)
    used = set()
    for entry in crossings:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"x", "z", "axis"}
            or any(
                type(entry[k]) is not int or not 2 <= entry[k] <= 12 for k in ("x", "z")
            )
            or entry["axis"] not in ("x", "z")
        ):
            raise WorldError(
                "Each crossing needs integer x, z from 2 to 12 and axis 'x' or 'z'"
            )
        cell = 15 * entry["z"] + entry["x"]
        if grid[cell] != "=" or heights[cell] != "0":
            raise WorldError(f"Crossing at {coord(cell)} needs a path (=) at height 0")
        if cell in lane:
            raise WorldError(f"Keep patrol off the crossing at {coord(cell)}")
        if cell in used or any(cell + d in used for d in STEPS):
            raise WorldError("Leave a landing between crossings")
        used.add(cell)
    for entry in crossings:
        cell = 15 * entry["z"] + entry["x"]
        axis = 1 if entry["axis"] == "x" else 15
        for step in STEPS:
            other = cell + step
            allowed = "23" if abs(step) == axis else "01"
            if grid[other] not in WALK or heights[other] not in allowed:
                raise WorldError(
                    f"Crossing at {coord(cell)} needs walkable land at {coord(other)} "
                    f"at height {allowed[0]} or {allowed[1]}"
                )


def _check_tides(world, bridges):
    """One shared tide means the entire sandbar is safe without turning on it."""
    tides = world.get("tides", [])
    if not isinstance(tides, list) or len(tides) > 16:
        raise WorldError("tides needs a list of up to 16 tiles")
    if not tides:
        return
    blocked = bridges | {15 * c["z"] + c["x"] for c in world.get("crossings", [])}
    lane = patrol_cells(world)
    seen = set()
    for entry in tides:
        if (
            not isinstance(entry, dict)
            or set(entry) != {"x", "z", "bearing"}
            or any(type(v) is not int for v in entry.values())
        ):
            raise WorldError("Each tide needs integer x, z and bearing")
        x, z, bearing = entry["x"], entry["z"], entry["bearing"]
        if not (1 <= x <= 13 and 1 <= z <= 13 and 0 <= bearing <= 3):
            raise WorldError(
                "Use tide coordinates from 1 to 13 and a bearing from 0 to 3"
            )
        cell = 15 * z + x
        if world["map"][z][x] != "=" or world["heights"][z][x] != "0":
            raise WorldError(f"Tide at {coord(cell)} needs a path (=) at height 0")
        if bearing != tides[0]["bearing"]:
            raise WorldError("Use one bearing for all tides on an island")
        if cell in seen:
            raise WorldError(f"Duplicate tide at {coord(cell)}")
        if cell in blocked or any(cell + d in blocked for d in STEPS):
            raise WorldError(
                "Leave a landing between tides and rotating bridges or crossings"
            )
        if cell in lane:
            raise WorldError(f"Keep patrol off the tide at {coord(cell)}")
        seen.add(cell)


def cable(w):
    if "tram" not in w:
        return []
    stations = w["tram"]
    if (
        not isinstance(stations, list)
        or len(stations) != 2
        or not all(
            isinstance(p, list)
            and len(p) == 2
            and all(type(c) == int and 1 <= c <= 13 for c in p)
            for p in stations
        )
    ):
        raise WorldError("Use two [x, z] tram stops")
    (a, b), (x, z) = stations
    if (x != a and z != b) or not 2 <= abs(x - a) + abs(z - b) <= 5:
        raise WorldError("Tram stops must be 2 to 5 steps apart on a straight line")
    start = 15 * b + a
    end = 15 * z + x
    step = (end - start) // (abs(x - a) + abs(z - b))
    return list(range(start, end + step, step))


def validate(value):
    if not isinstance(value, dict):
        raise WorldError("Expected one JSON object")
    extra = (
        value.keys()
        - DEFAULTS.keys()
        - {
            "map",
            "encounter",
            "medal",
            "title",
            "cinema",
            "art",
            "seconds",
            "patrol",
            "tram",
            "music",
            "terrain",
            "shading",
            "waterfalls",
            "water_motion",
            "landmarks",
            "scenery",
            "inkSets",
            "reflections",
            "framing",
            "cutaway",
            "crossings",
            "tides",
            "postcards",
            "backdrop",
        }
    )
    if extra:
        raise WorldError(f"Unknown field(s): {', '.join(sorted(extra))}")
    if "cinema" in value and not isinstance(value["cinema"], dict):
        raise WorldError("cinema must be a JSON object. Use {} for the default camera.")
    from soundtrack import validate as validate_music
    try:
        validate_music(value.get("music", "auto"))
    except ValueError as error:
        raise WorldError(str(error)) from error
    w = {**DEFAULTS, **value}
    art = w.get("art", {})
    if not isinstance(art, dict) or art.keys() - {"hero", "item", "wing", "goal"}:
        raise WorldError("art accepts hero, item, wing and goal")
    if "goal" in art:
        goal = art["goal"]
        if (
            not isinstance(goal, str)
            or not re.fullmatch("[A-Z1-5 ]{1,20}", goal)
            or goal != goal.strip()
        ):
            raise WorldError(
                "art.goal needs 1-20 uppercase letters, spaces or digits 1-5, trimmed"
            )
    for role, width in SPRITES:
        if role not in art:
            continue
        rows = art[role]
        if not isinstance(rows, list) or len(rows) != width:
            raise WorldError(f"art.{role} needs {width} rows")
        for y, row in enumerate(rows, 1):
            if not isinstance(row, str) or len(row) != width or set(row) - set(".o+x"):
                raise WorldError(
                    f"art.{role} row {y} needs {width} pixels using . o + x"
                )
        if not "".join(rows).strip("."):
            raise WorldError(f"art.{role} needs visible pixels")
    if "wing" in art and (
        not isinstance(w.get("cinema"), dict) or w["cinema"].get("flight") is None
    ):
        raise WorldError("art.wing needs flight enabled in cinema")
    if (
        not isinstance(w.get("title"), str)
        or not re.fullmatch("[A-Z0-9 ]{1,16}", w["title"])
        or w["title"] != w["title"].strip()
    ):
        raise WorldError(
            "Title must be 1-16 uppercase letters, digits and spaces, trimmed"
        )
    for key, opts in (
        ("rule", ("gather", "sequence", "ferry")),
        ("camera", ("orthographic", "perspective")),
        ("theme", ("meadow", "ember", "frost", "orbit")),
        ("hero", ("scout", "mage", "bot", "astronaut")),
        ("item", ("gem", "star", "key")),
    ):
        if w[key] not in opts:
            raise WorldError(f"{key} must be one of {', '.join(opts)}")
    if "framing" in w and (w["framing"] != "sweep" or w["camera"] != "perspective"):
        raise WorldError("Use framing=sweep with a perspective camera or omit framing")
    if "cutaway" in w:
        if type(w["cutaway"]) is not bool:
            raise WorldError("cutaway must be true or false")
        if w["cutaway"] and (
            w["camera"] != "perspective"
            or (w["theme"] == "orbit" and w.get("scenery") != "city")
        ):
            raise WorldError(
                "Cutaway needs perspective and a city, meadow, frost or ember map"
            )
    if "reflections" in w:
        if type(w["reflections"]) is not bool:
            raise WorldError("reflections must be true or false")
        if w["reflections"] and (
            w["camera"] != "perspective"
            or (w["theme"] == "orbit" and w.get("scenery") != "city")
        ):
            raise WorldError("Water reflections need a perspective map with water")
    if "inkSets" in w:
        sets = w["inkSets"]
        if (
            not isinstance(sets, list)
            or len(sets) != 7
            or not all(
                isinstance(row, list)
                and len(row) == 4
                and all(type(i) is int and 0 <= i <= 12 for i in row)
                for row in sets
            )
        ):
            raise WorldError(
                "inkSets needs seven rows of four ink numbers from 0 to 12"
            )
    if "scenery" in w:
        if w["scenery"] in ("aerie", "garden", "glacier", "tempest", "caldera"):
            if w["camera"] != "perspective" or w["theme"] == "orbit":
                raise WorldError(
                    "Aerie needs perspective and a meadow, frost or ember theme"
                )
        elif w["scenery"] != "city":
            raise WorldError(
                "scenery must be city, aerie, garden, glacier, tempest, caldera or omitted"
            )
        elif w["camera"] != "perspective" or w.get("terrain", "terraced") != "terraced":
            raise WorldError("City scenery needs perspective and terraced terrain")
    if "water_motion" in w and (
        w["water_motion"] != "swell" or w["camera"] != "perspective"
        or w.get("scenery") not in ("aerie", "garden", "glacier", "tempest", "caldera")
        or "inkSets" in w
    ):
        raise WorldError("Use water_motion=swell with perspective coastal scenery and no inkSets")
    if "landmarks" in w and (w["landmarks"] != "ruins" or w.get("terrain") != "highlands"):
        raise WorldError("Use landmarks=ruins on highlands terrain or omit landmarks")
    if "shading" in w and (
        w["shading"] not in ("fields", "vista", "strata") or w.get("terrain") != "highlands"
    ):
        raise WorldError("Use shading=fields, shading=vista or shading=strata on highlands terrain or omit shading")
    if w.get("terrain", "terraced") not in ("terraced", "rolling", "highlands"):
        raise WorldError("terrain must be terraced, rolling or highlands")
    if w.get("terrain") in ("rolling", "highlands") and (
        w["camera"] != "perspective" or w["theme"] == "orbit"
    ):
        raise WorldError(
            "Rolling or highlands terrain needs perspective and a meadow, frost or ember theme"
        )
    if type(w["views"]) is not int or w["views"] not in (16, 32, 64, 128):
        raise WorldError("views must be 16, 32, 64 or 128")
    w["music"] = value.get("music", "auto")
    if "seconds" in w and (
        type(w["seconds"]) is not int or not 1 <= w["seconds"] <= 255
    ):
        raise WorldError(
            "seconds must be an integer from 1 to 255. Omit it for untimed play."
        )
    if not isinstance(w["auto_walk"], bool):
        raise WorldError("auto_walk must be true or false")
    if not isinstance(w["colors"], dict):
        raise WorldError("colors must be an object")
    for key, v in w["colors"].items():
        if (
            key not in COLORS
            or not isinstance(v, str)
            or not re.fullmatch("#[0-9a-fA-F]{6}", v)
        ):
            raise WorldError(
                f"Invalid color {key!r}. Use #RRGGBB for {', '.join(COLORS)}"
            )
    for key, alphabet in (("map", TERRAIN), ("heights", "0123")):
        if not isinstance(w.get(key), list) or len(w[key]) != 15:
            raise WorldError(f"{key} needs 15 rows")
        for z, line in enumerate(w[key]):
            if not isinstance(line, str) or len(line) != 15:
                raise WorldError(f"{key} row z={z} needs exactly 15 characters")
            for x, c in enumerate(line):
                if c not in alphabet:
                    raise WorldError(
                        f"Invalid {key} cell {c!r} at ({x},{z}). Use {alphabet}"
                    )
                if key == "map" and (x in (0, 14) or z in (0, 14)) and c != "~":
                    raise WorldError(f"Leave a water border (~) at ({x},{z})")
                if key == "heights" and w["map"][z][x] in "~+" and c != "0":
                    raise WorldError(f"Water and bridges need height 0 at ({x},{z})")
    if not isinstance(w["frequency"], str) or not re.fullmatch(
        "(?:[NESW]{0,5}|[AB]{1,5})", w["frequency"]
    ):
        raise WorldError(
            "Use up to five compass letters N E S W or signal buttons A B for frequency"
        )
    story = w["story"]
    if not isinstance(story, dict) or story.keys() - {"intro", "signals", "ending"}:
        raise WorldError("Story accepts intro, signals and ending")
    problems = []
    for key, limit in (("intro", 1), ("signals", cells(w).count("*")), ("ending", 3)):
        if key not in story:
            continue
        pages = [story[key]] if key == "intro" else story[key]
        if not isinstance(pages, list) or len(pages) > limit:
            raise WorldError(f"story.{key} takes up to {limit} two-line pages")
        for i, page in enumerate(pages, 1):
            label = f"story.{key} page {i}"
            if not isinstance(page, list) or len(page) != 2:
                problems.append(f"{label} needs exactly two lines")
                continue
            for j, line in enumerate(page, 1):
                loc = f"{label} line {j}"
                if not isinstance(line, str) or not line:
                    problems.append(f"{loc} needs text")
                elif len(line) > 20:
                    problems.append(f"{loc} has {len(line)} characters (max 20)")
                elif line.strip() != line or not re.fullmatch("[A-Z1-5 ]+", line):
                    problems.append(
                        f"{loc} needs A-Z, spaces and digits 1-5 only, trimmed"
                    )
    if problems:
        raise WorldError(". ".join(problems))
    grid = cells(w)
    if not isinstance(w["bridges"], list):
        raise WorldError("bridges must be a list")
    used = set()
    for lock in w["bridges"]:
        if (
            not isinstance(lock, dict)
            or set(lock) != {"x", "z", "bearing"}
            or any(type(v) is not int for v in lock.values())
        ):
            raise WorldError("Each bridge needs integer x, z and bearing")
        x, z, b = lock["x"], lock["z"], lock["bearing"]
        if not (0 < x < 14 and 0 < z < 14 and 0 <= b < 4 and w["map"][z][x] == "+"):
            raise WorldError("Use a + tile and a bridge bearing from 0 to 3")
        i = z * 15 + x
        if i in used or any(i + d in used for d in STEPS):
            raise WorldError("Leave a landing between rotating bridges")
        used.add(i)
    if grid.count("@") != 1 or grid.count(">") != 1 or not 1 <= grid.count("*") <= 5:
        raise WorldError("Place one start (@), one exit (>) and 1 to 5 pickups (*)")
    from .cascades import validate as validate_cascades
    validate_cascades(w, WorldError)
    _check_crossings(w)
    _check_tides(w, used)
    tram = cable(w)
    if tram:
        if (
            w.get("cinema", {}).get("flight") is not None
            or w.get("patrol")
            or w.get("auto_walk")
        ):
            raise WorldError("Trams require manual walking with no patrol")
        terrain = encoded_heights(w)
        graph = _Paths(w)
        for j, at in enumerate(tram):
            if grid[at] not in ".=" or terrain[at] >= 4:
                raise WorldError("Tram tiles must be clear, dry path cells")
            if j and graph.move(tram[j - 1], at - tram[j - 1]) != at:
                raise WorldError("Tram route steps must be walkable")
            if (
                j
                and j + 1 < len(tram)
                and any(
                    graph.move(at, d) is not None and at + d not in tram for d in STEPS
                )
            ):
                raise WorldError(f"Keep side paths away from the tram at {coord(at)}")
    event = w.get("encounter", {})
    if (
        not isinstance(event, dict)
        or event.keys() - {"wyrm", "storm"}
        or len(event) > 1
    ):
        raise WorldError("Choose a single storm or wyrm encounter")
    medal = w.get("medal", "")
    if medal not in ("", "land", "three_turns", "shortest", "calm", "perfect"):
        raise WorldError("Use land, three_turns, shortest, calm or perfect for medal")
    if (medal == "perfect" and "wyrm" not in event) or (
        medal == "calm" and "storm" not in event
    ):
        raise WorldError("Perfect requires the wyrm, calm requires a storm")
    if medal == "land" and (
        w.get("cinema", {}).get("flight") is None or "storm" in event
    ):
        raise WorldError("The landing medal needs free flight")
    if medal == "shortest" and w.get("cinema", {}).get("flight") is not None:
        raise WorldError("Shortest walk requires a walking island")
    if "storm" in event:
        storm = event["storm"]
        if not isinstance(storm, dict) or set(storm) != {"altitudes", "period"}:
            raise WorldError("Supply an altitude per ring and a gust period")
        if (
            not isinstance(storm["altitudes"], str)
            or len(storm["altitudes"]) != grid.count("*")
            or set(storm["altitudes"]) - set("LH")
        ):
            raise WorldError("Use L or H for each ring, in reading order")
        if type(storm["period"]) != int or not 96 <= storm["period"] <= 255:
            raise WorldError("Use 96 to 255 action ticks between gusts")
        if (
            w["rule"] != "sequence"
            or w.get("frequency")
            or w.get("cinema", {}).get("flight") != 0
            or w.get("patrol")
            or w.get("seconds")
            or w.get("bridges")
            or w.get("tides")
            or w.get("crossings")
        ):
            raise WorldError(
                "A storm needs immediate flight, sequence and no land challenges"
            )
    reach = directions(w, grid.index("@"))
    for goal in targets(w):
        if reach[goal] == 255 and "storm" not in event:
            raise WorldError(
                f"Unreachable {grid[goal]} at {coord(goal)}. {obstruction(w, goal)}"
            )
    if "cinema" in w:
        from .cinema import settings

        if w["camera"] != "perspective":
            raise WorldError("Camera shots, zoom and flight need perspective")
        w["cinema"] = settings(w["cinema"], grid.count("*"), w["views"])
    if "postcards" in w:
        raise WorldError("Remove postcards and use a story ending for Islands.")
    lane = patrol_cells(w)
    if lane:
        if "cinema" not in w:
            raise WorldError(
                "patrol needs a perspective camera and cinema ({} is enough)"
            )
        heights = "".join(w["heights"])
        for i in lane:
            if grid[i] not in ".=" or heights[i] != heights[lane[0]] or reach[i] == 255:
                raise WorldError(
                    f"patrol needs a level, reachable lane of grass (.) or path (=) at {coord(i)}"
                )
        safe = directions(w, grid.index("@"), lane)
        for goal in targets(w):
            if safe[goal] == 255:
                raise WorldError(
                    f"Leave a safe path around the patrol to {coord(goal)}"
                )
    if "backdrop" in w:
        # A fixed ground painting can serve many different pickup layouts.
        # Only the starting cell and pickups can move between open squares.
        original = dict(w)
        original["map"] = original.pop("backdrop")
        try:
            painting = cells(validate(original))
        except WorldError as error:
            raise WorldError(f"Backdrop is invalid. {error}") from error
        shape = str.maketrans(".@*=", "====")
        if painting.translate(shape) != grid.translate(shape) or painting.count("*") != grid.count("*"):
            raise WorldError("Backdrop must keep the same terrain, exit and pickup count")
    return json.loads(json.dumps(w))


def encoded_heights(w):
    """Heights 0–3, locks 4–7, crossings 8–13 (index and axis), obstacles 255."""
    heights = [
        int(h) if c in WALK else 255 for h, c in zip("".join(w["heights"]), cells(w))
    ]
    for a in w.get("bridges", []) + w.get("tides", []):
        heights[15 * a["z"] + a["x"]] = 4 + a["bearing"]
    for index, crossing in enumerate(w.get("crossings", [])):
        cell = 15 * crossing["z"] + crossing["x"]
        heights[cell] = 8 + 2 * index + (crossing["axis"] == "z")
    return heights


SPRITES = (("hero", 16), ("item", 8), ("wing", 16))
ART_MAGIC = b"TTART001"
ART_SIZE = len(ART_MAGIC) + 21 + sum(width * width for _, width in SPRITES)


def art_bytes(world):
    """Fixed-size art record in bank zero, readable even during camera setup."""
    art = world.get("art", {})
    buf = bytearray(ART_MAGIC + art.get("goal", "").encode("ascii").ljust(21, b"\0"))
    for role, width in SPRITES:
        buf.extend(
            "".join(art.get(role, [])).encode("ascii").ljust(width * width, b"\0")
        )
    return bytes(buf)


def story_bytes(world):
    """Fixed slots shared with the C runtime and the offline cartridge writer."""
    data = bytearray([int(world["theme"] == "orbit")])
    data.extend(world.get("frequency", "").encode("ascii").ljust(6, b"\0"))
    story = world.get("story", {})
    pages = [story.get("intro")] + [None] * 8
    for k, start in (("signals", 1), ("ending", 6)):
        for i, pair in enumerate(story.get(k, [])):
            pages[start + i] = pair
    for pair in pages:
        for line in pair or ("", ""):
            data.extend(line.encode("ascii").ljust(21, b"\0"))
    return bytes(data)
