"""Generate connected island worlds with walkable ridges."""

import random
from math import hypot

from .cartridge import resources
from .world import STEPS, WALK, WorldError, directions, load, validate

LAYOUTS = ("river", "crater", "causeways")
EXAMPLES = (
    "moonfall",
    "willow",
    "north",
    "cinder",
    "last-orbit",
    "lighthouse",
    "watch",
    "overpass",
    "harbor",
)


def example(name):
    if name not in EXAMPLES:
        raise WorldError(f"Choose {', '.join(EXAMPLES)}")
    return load(resources("examples") / (name + ".json"))


def rows(data):
    return ["".join(str(c) for c in data[i : i + 15]) for i in range(0, 225, 15)]


def distance(a, b):
    return hypot(a % 15 - b % 15, a // 15 - b // 15)


def _river(rng, grid, heights):
    river = rng.randint(6, 8)
    for z in range(1, 14):
        width = min(6, 3 + min(z - 1, 13 - z))
        left = 7 - width + rng.randint(0, 1)
        right = 7 + width - rng.randint(0, 1)
        for x in range(left, right + 1):
            if x == river:
                grid[z * 15 + x] = "+" if z in (4, 10) else "~"
            else:
                grid[z * 15 + x] = "."
    start = 12 * 15 + rng.choice([4, 5, 9, 10])
    goal = 2 * 15 + (10 if start % 15 < river else 4)
    candidates = [
        i
        for i, c in enumerate(grid)
        if c == "." and i not in (start, goal) and abs(i % 15 - river) > 1
    ]
    return start, goal, candidates, river


def _crater(rng, grid, heights):
    # A low pass facing the player opens the view across the lake.
    center = 7 * 15 + 7
    radius = rng.choice((3.1, 3.4, 3.7))
    start = 12 * 15 + rng.randint(5, 9)
    goal = 2 * 15 + rng.randint(5, 9)
    candidates = []
    for z in range(1, 14):
        for x in range(1, 14):
            i = z * 15 + x
            r = distance(i, center)
            if radius <= r <= rng.uniform(6.1, 7.0):
                grid[i] = "."
                heights[i] = min(3, 7 - int(r), int(distance(start, i)))
                if i not in (start, goal) and r >= 5:
                    candidates.append(i)
    return start, goal, candidates, None


def _causeways(rng, grid, heights):
    # Link four separate hilltops in a loop, keeping both landings low.
    west, east = rng.randint(3, 4), rng.randint(10, 11)
    north, south = rng.randint(3, 4), rng.randint(10, 11)
    peaks = [z * 15 + x for z in (north, south) for x in (west, east)]
    candidates = []
    for index, peak in enumerate(peaks):
        radius = rng.uniform(2.2, 2.9)
        for i in range(225):
            r = distance(i, peak)
            if r <= radius:
                grid[i] = "."
                # Keep the foreground below the northbound spans.
                heights[i] = max(0, (2 if index < 2 else 1) - int(r))
                if i % 15 != peak % 15 and i // 15 != peak // 15:
                    candidates.append(i)
    for a, b, step in ((0, 1, 1), (2, 3, 1), (0, 2, 15), (1, 3, 15)):
        for i in range(peaks[a], peaks[b], step):
            if grid[i] == "~":
                grid[i] = "+"
    side = rng.randrange(2)
    return peaks[2 + side] + 15, peaks[1 - side], candidates, None


def generate(seed, *, theme="meadow", title=None, rule="gather", count=3, layout="river"):
    """Produce a deterministic starter. Game logic depends only on the resulting JSON."""
    if type(seed) is not int or type(count) is not int or not 1 <= count <= 5:
        raise WorldError("Seed must be an integer and item count must be 1–5")
    if layout not in LAYOUTS:
        raise WorldError(f"Choose a layout from {', '.join(LAYOUTS)}")
    rng = random.Random(seed)
    grid = ["~"] * 225
    heights = [0] * 225
    shape, name = {
        "river": (_river, "RIVER RUN"),
        "crater": (_crater, "CRATER LAKE"),
        "causeways": (_causeways, "CAUSEWAYS"),
    }[layout]
    start, goal, candidates, river = shape(rng, grid, heights)
    grid[start], grid[goal] = "@", ">"

    # Flood from the start to remove tiny isolated pockets and test
    # decoration choices. Only remove cells that leave all paths intact.
    def reached():
        q = [start]
        seen = {start}
        for i in q:
            for step in STEPS:
                if grid[i + step] in WALK and i + step not in seen:
                    seen.add(i + step)
                    q.append(i + step)
        return seen

    land = reached()
    for i in range(225):
        if i not in land:
            grid[i] = "~"
            heights[i] = 0
    candidates = [i for i in candidates if i in land]
    rng.shuffle(candidates)
    for deco in "THH#^#^^^^#^":
        while candidates:
            cell = candidates.pop()
            grid[cell] = deco
            trial = reached()
            if len(trial) == len(land) - 1:
                land = trial
                break
            grid[cell] = "."

    spots = [start, goal]
    for _ in range(count):
        site = max(
            (i for i, c in enumerate(grid) if c == "."),
            key=lambda i: min(distance(i, p) for p in spots) + rng.random() * 1.4,
        )
        grid[site] = "*"
        spots.append(site)
    # Mark a connecting trail on the ground, without replacing a bridge.
    for index, site in enumerate(spots[1:], 1):
        at = min(spots[:index], key=lambda p: distance(p, site))
        field = directions({"map": rows(grid), "heights": rows(heights)}, site)
        while at != site:
            at += STEPS[field[at]]
            if grid[at] == ".":
                grid[at] = "="
    if river is not None:
        peaks = [rng.choice([3, 4, 10, 11]) + 15 * rng.choice([2, 3, 7, 11, 12]) for _ in range(3)]
        for i, c in enumerate(grid):
            if c in "~+":
                continue
            slope = max(0, 3 - int(min(distance(i, p) for p in peaks)))
            heights[i] = min(slope, abs(i % 15 - river))
    extras = {} if layout == "river" else {"cinema": {"flight": 1}}
    return validate(
        {
            "camera": "perspective",
            "map": rows(grid),
            "heights": rows(heights),
            "title": name if title is None else title,
            **extras,
            "theme": theme,
            "rule": rule,
        }
    )
