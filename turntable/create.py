"""Generate connected islands with a river, two crossings and walkable ridges."""

import random
from math import hypot

from .cartridge import resources
from .world import STEPS, WALK, WorldError, directions, load, validate

EXAMPLES = ("moonfall", "willow", "north", "cinder", "last-orbit", "lighthouse")


def example(name):
    if name not in EXAMPLES:
        raise WorldError(f"Choose {', '.join(EXAMPLES)}")
    return load(resources("examples") / (name + ".json"))


def rows(data):
    return ["".join(str(c) for c in data[i : i + 15]) for i in range(0, 225, 15)]


def generate(seed, *, theme="meadow", title="RIVER RUN", rule="gather", count=3):
    """Produce a deterministic starter. Game logic depends only on the resulting JSON."""
    if type(seed) is not int or type(count) is not int or not 1 <= count <= 5:
        raise WorldError("Seed must be an integer and item count must be 1–5")
    rng = random.Random(seed)
    grid = ["~"] * 225
    heights = [0] * 225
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
    # Flood from the start to remove tiny isolated pockets and test
    # decoration choices. Only remove cells that leave all paths intact.
    start = 12 * 15 + rng.choice([4, 5, 9, 10])
    grid[start] = "@"
    goal = 2 * 15 + (10 if start % 15 < river else 4)
    grid[goal] = ">"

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
    candidates = [i for i, c in enumerate(grid) if c == "." and abs(i % 15 - river) > 1]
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

    def distance(a, b):
        return hypot(a % 15 - b % 15, a // 15 - b // 15)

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
    peaks = [rng.choice([3, 4, 10, 11]) + 15 * rng.choice([2, 3, 7, 11, 12]) for _ in range(3)]
    for i, c in enumerate(grid):
        if c in "~+":
            continue
        slope = max(0, 3 - int(min(distance(i, p) for p in peaks)))
        heights[i] = min(slope, abs(i % 15 - river))
    return validate(
        {
            "camera": "perspective",
            "map": rows(grid),
            "heights": rows(heights),
            "title": title,
            "theme": theme,
            "rule": rule,
        }
    )
