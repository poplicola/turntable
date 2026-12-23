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
    if path.stat().st_size > 65536:
        raise WorldError("World JSON must fit in 64 KiB")
    try:
        return validate(json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_pairs))
    except (json.JSONDecodeError, RecursionError, UnicodeError) as exc:
        raise WorldError(f"Cannot read {path.name} as JSON: {exc}") from exc


def coord(i):
    return f"({i % 15},{i // 15})"


def cells(world):
    return "".join(world["map"])


def targets(world):
    grid = cells(world)
    return [i for i, ch in enumerate(grid) if ch == "*"] + [grid.index(">")]


def directions(world, goal):
    """Reverse BFS from a goal. Edge cells must be sea."""
    terrain = cells(world)
    elevation = list(map(int, "".join(world["heights"])))
    queue = deque([goal])
    result = [255] * 225
    seen = {goal}
    while queue:
        current = queue.popleft()
        for direction, delta in enumerate(STEPS):
            neighbor = current - delta
            if neighbor in seen or terrain[neighbor] not in WALK:
                continue
            if abs(elevation[current] - elevation[neighbor]) <= 1:
                seen.add(neighbor)
                result[neighbor] = direction
                queue.append(neighbor)
    return result


def packed_directions(world, goal):
    """Four 2-bit moves per byte. The guide never steps from an unreachable square."""
    row = bytearray(57)
    for cell, direction in enumerate(directions(world, goal)):
        row[cell // 4] |= (direction & 3) << (2 * (cell % 4))
    return row


def obstruction(world, goal):
    """Identify the first steep step on a shortest land route, if one exists."""
    flat = {**world, "heights": DEFAULTS["heights"]}
    grid = cells(world)
    guide = directions(flat, goal)
    pos = grid.index("@")
    heights = "".join(world["heights"])
    while pos != goal:
        if guide[pos] == 255:
            return "Connect it to the start by land or bridge. Flight is optional."
        other = pos + STEPS[guide[pos]]
        if abs(int(heights[other]) - int(heights[pos])) > 1:
            return (
                f"Steep step on a land route from {coord(pos)} height {heights[pos]} "
                f"to {coord(other)} height {heights[other]}. Change height by at most 1 per step."
            )
        pos = other
    return "Connect it to the start."


def route(world):
    """Find a shortest button solution through (position, items, carrying)."""
    terrain = cells(world)
    height = list(map(int, "".join(world["heights"])))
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
                result.append({"button": DIRECTIONS[direction], "cell": state[0]})
                state = prior
            return result[::-1]
        for d, step in enumerate(STEPS):
            other = cell + step
            if terrain[other] not in WALK or abs(height[cell] - height[other]) > 1:
                continue
            bits, held = collected, carrying
            if other == goal:
                held = False
            if other in items and not held:
                flag = 1 << items.index(other)
                if not bits & flag and (world["rule"] != "sequence" or bits == flag - 1):
                    bits |= flag
                    held = world["rule"] == "ferry"
            nxt = other, bits, held
            if nxt not in prev:
                prev[nxt] = state, d
                queue.append(nxt)
    raise WorldError("No solution found")


def validate(value):
    if not isinstance(value, dict):
        raise WorldError("Expected one JSON object")
    extra = value.keys() - DEFAULTS.keys() - {"map", "title", "cinema", "art", "seconds"}
    if extra:
        raise WorldError(f"Unknown field(s): {', '.join(sorted(extra))}")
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
            raise WorldError("art.goal needs 1-20 uppercase letters, spaces or digits 1-5, trimmed")
    for role, width in SPRITES:
        if role not in art:
            continue
        rows = art[role]
        if not isinstance(rows, list) or len(rows) != width:
            raise WorldError(f"art.{role} needs {width} rows")
        for y, row in enumerate(rows, 1):
            if not isinstance(row, str) or len(row) != width or set(row) - set(".o+x"):
                raise WorldError(f"art.{role} row {y} needs {width} pixels using . o + x")
        if not "".join(rows).strip("."):
            raise WorldError(f"art.{role} needs visible pixels")
    if "wing" in art and (not isinstance(w.get("cinema"), dict) or w["cinema"].get("flight") is None):
        raise WorldError("art.wing needs flight enabled in cinema")
    if (
        not isinstance(w.get("title"), str)
        or not re.fullmatch("[A-Z0-9 ]{1,16}", w["title"])
        or w["title"] != w["title"].strip()
    ):
        raise WorldError("Title must be 1-16 uppercase letters, digits and spaces, trimmed")
    for key, opts in (
        ("rule", ("gather", "sequence", "ferry")),
        ("camera", ("orthographic", "perspective")),
        ("theme", ("meadow", "ember", "frost", "orbit")),
        ("hero", ("scout", "mage", "bot", "astronaut")),
        ("item", ("gem", "star", "key")),
    ):
        if w[key] not in opts:
            raise WorldError(f"{key} must be one of {', '.join(opts)}")
    if type(w["views"]) is not int or w["views"] not in (16, 32, 64):
        raise WorldError("views must be 16, 32 or 64")
    if "seconds" in w and (type(w["seconds"]) is not int or not 1 <= w["seconds"] <= 255):
        raise WorldError("seconds must be an integer from 1 to 255. Omit it for untimed play.")
    if not isinstance(w["auto_walk"], bool):
        raise WorldError("auto_walk must be true or false")
    if not isinstance(w["colors"], dict):
        raise WorldError("colors must be an object")
    for key, v in w["colors"].items():
        if key not in COLORS or not isinstance(v, str) or not re.fullmatch("#[0-9a-fA-F]{6}", v):
            raise WorldError(f"Invalid color {key!r}. Use #RRGGBB for {', '.join(COLORS)}")
    for key, alphabet in (("map", TERRAIN), ("heights", "0123")):
        if not isinstance(w.get(key), list) or len(w[key]) != 15:
            raise WorldError(f"{key} needs 15 rows")
        for z, line in enumerate(w[key]):
            if not isinstance(line, str) or len(line) != 15:
                raise WorldError(f"{key} row z={z} needs exactly 15 characters")
            for x, c in enumerate(line):
                if c not in alphabet:
                    raise WorldError(f"Invalid {key} cell {c!r} at ({x},{z}). Use {alphabet}")
                if key == "map" and (x in (0, 14) or z in (0, 14)) and c != "~":
                    raise WorldError(f"Leave a water border (~) at ({x},{z})")
                if key == "heights" and w["map"][z][x] in "~+" and c != "0":
                    raise WorldError(f"Water and bridges need height 0 at ({x},{z})")
    if not isinstance(w["frequency"], str) or not re.fullmatch("[NESW]{0,5}", w["frequency"]):
        raise WorldError("Use up to five compass letters N E S W for frequency")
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
                    problems.append(f"{loc} needs A-Z, spaces and digits 1-5 only, trimmed")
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
    reach = directions(w, grid.index("@"))
    for goal in targets(w):
        if reach[goal] == 255:
            raise WorldError(f"Unreachable {grid[goal]} at {coord(goal)}. {obstruction(w, goal)}")
    if "cinema" in w:
        from .cinema import settings

        if w["camera"] != "perspective":
            raise WorldError("Camera shots, zoom and flight need perspective")
        w["cinema"] = settings(w["cinema"], grid.count("*"), w["views"])
    return json.loads(json.dumps(w))


def encoded_heights(w):
    """The cartridge uses the high bit of a three-bit value for locks."""
    heights = [int(h) if c in WALK else 255 for h, c in zip("".join(w["heights"]), cells(w))]
    for a in w.get("bridges", []):
        heights[15 * a["z"] + a["x"]] = 4 + a["bearing"]
    return heights


SPRITES = (("hero", 16), ("item", 8), ("wing", 16))
ART_MAGIC = b"TTART001"
ART_SIZE = len(ART_MAGIC) + 21 + sum(width * width for _, width in SPRITES)


def art_bytes(world):
    """Fixed-size art record in bank zero, readable even during camera setup."""
    art = world.get("art", {})
    buf = bytearray(ART_MAGIC + art.get("goal", "").encode("ascii").ljust(21, b"\0"))
    for role, width in SPRITES:
        buf.extend("".join(art.get(role, [])).encode("ascii").ljust(width * width, b"\0"))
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
