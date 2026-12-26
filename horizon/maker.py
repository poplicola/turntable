"""Seeded archipelagos with playable, progressively more involved missions.

This runs offline. Hardware receives the selected maps and route tables only.
"""

import json
from pathlib import Path
from random import Random
from navigator import audit
from orbit128 import world
from bank import anchors
from islands import inspect_campaign

PROFILES = ("aerie", "garden", "glacier", "tempest", "caldera")
TITLES = ("FAR HARBOR", "THE SLUICE", "COLD STAIR", "WIND ROAD", "ASH CROWN")
NIGHT = ("MOON HARBOR", "THE WEIR", "BLUE ICE", "CROSSWINDS", "BLACK SUN")
DELTA = (1, 15, -1, -15)


def lines(grid):
    return ["".join(map(str, grid[i : i + 15])) for i in range(0, 225, 15)]


def trace(rng, count):
    """Grow a tree on a coarse lattice, then leave room to turn at each joint."""
    nodes = [15 * z + x for z in (3, 6, 9, 12) for x in (3, 6, 9, 12)]
    start = rng.choice([v for v in nodes if v >= 135])
    path = [start]
    deck = [start]
    floor = {start}
    spans = []
    while len(path) < count:
        v = deck[-1]
        choices = [a for a in DELTA if v + 3 * a in nodes and v + 3 * a not in path]
        if not choices:
            deck.pop()
            if not deck:
                break
            continue
        a = rng.choice(choices)
        spans.append(v + a)
        floor.update((v + a, v + 2 * a, v + 3 * a))
        deck.append(v + 3 * a)
        path.append(deck[-1])
    return path, floor, spans


def surface(rng, stage):
    path, floor, spans = trace(rng, (8, 10, 12, 14, 15)[stage])
    grid = ["~"] * 225
    if stage == 3:
        floor = set(path)
    for at in floor:
        grid[at] = "="
    for node in path:
        for dx, dz in ((-1, 0), (0, -1), (-1, -1)):
            n = node + 15 * dz + dx
            if n in floor:
                continue
            if dx == dz and rng.random() < 0.75:
                grid[n] = rng.choice(("^", "H", "T", "#"))
            elif stage == 3 or rng.random() < 0.42:
                if stage != 3 and any(n + u in floor and n + u != node for u in DELTA):
                    continue
                grid[n] = "."
    # High ground toward the back. Every road step changes height by at most one.
    elevation = [min(3, max(0, 7 - i // 15)) if c != "~" else 0 for i, c in enumerate(grid)]
    candidates = [i for i in spans if elevation[i] == 0 and all(elevation[i + d] <= 1 for d in DELTA)]
    rng.shuffle(candidates)
    bridges = []
    for cell in candidates:
        if len(bridges) >= (0, 1, 2, 0, 3)[stage]:
            break
        if any(grid[cell + d] == "+" for d in DELTA):
            continue
        grid[cell] = "+"
        bridges.append(dict(x=cell % 15, z=cell // 15, bearing=(1, 3, 2)[len(bridges)]))
    return dict(map=lines(grid), heights=lines(elevation), bridges=bridges), path


def place(base, nodes, rng, stage, dark, title):
    grid = list("".join(base["map"]))
    start = nodes[-1] if dark else nodes[0]
    targets = rng.sample([x for x in nodes if x != start], min(5, stage + 2 + int(dark)) + 1)
    if stage == 3 and not dark:
        targets = targets[:5]
    goal = targets.pop()
    grid[start] = "@"
    grid[goal] = ">"
    for n in targets:
        grid[n] = "*"
    cine = dict(zoom=True, shots=[], flight=None, smooth=True, pocket=True)
    intro = ["KEYS IN ORDER", "THEN ENTER THE GATE"]
    ending = ["THE CHANNEL CLEARS", "SET SAIL"]
    data = dict(
        base,
        cinema=cine,
        hero="scout",
        item="key",
        title=NIGHT[stage] if dark else title,
        theme=("meadow", "meadow", "frost", "frost", "ember")[stage],
        scenery=PROFILES[stage],
        camera="perspective",
        views=128,
        reflections=True,
        cutaway=True,
        framing="sweep",
        music="auto",
        rule="sequence",
        auto_walk=False,
        medal="shortest",
        story=dict(intro=intro, ending=[ending]),
    )
    data["map"] = lines(grid)
    if stage == 0 and not dark:
        data.update(auto_walk=True, medal="land")
        cine.update(
            flight=1,
            dive=True,
            light="dawn",
            shots=[
                dict(
                    x=start % 15,
                    z=start // 15,
                    lens=0,
                    frames=257,
                    circle="swing-right",
                ),
                dict(x=goal % 15, z=goal // 15, lens=2, frames=46),
            ],
        )
        intro[:] = ["GET TWO KEYS", "THEN REACH THE GATE"]
    elif stage == 0:
        data.update(rule="ferry")
        intro[:] = ["TAKE EACH KEY HOME", "RETURN TO THE GATE"]
    elif stage == 1:
        intro[:] = ["FOLLOW THE KEYS", "TURN FOR THE BRIDGE"]
        if dark:
            data["frequency"] = "ABA"
    elif stage == 2:
        intro[:] = ["TURN FOR BRIDGES", "THEN SEND A SIGNAL"]
        data["frequency"] = "WESN" if dark else "BAA"
    elif stage == 3:
        cine["flight"] = 0
        data.update(
            encounter={
                "storm": dict(period=116 if dark else 188, altitudes="HLHLH" if dark else "LHLH")
            },
            medal="calm",
        )
        intro[:] = ["FLY THROUGH RINGS", "B AND A TO LAUNCH"]
    else:
        data.update(
            encounter={
                "wyrm": dict(
                    directions="WSEWN" if dark else "NWES",
                    frames=[175, 150, 140, 145, 124] if dark else [240, 200, 185, 155],
                )
            },
            medal="perfect",
        )
        intro[:] = ["FIND ALL FIVE KEYS", "FACE THE WYRM"]
        ending[:] = ["THE WYRM IS GONE", "THE FLEET SAILS HOME"]
    return world.validate(data)


def ropeway(day, night):
    """Find a straight stretch used in both solutions without cutting a branch."""
    terrain = [world.cells(w) for w in (day, night)]
    routes = [[step["cell"] for step in world.route(w)] for w in (day, night)]
    for span in (4, 3, 2):
        for j in range(len(routes[0]) - span):
            seq = routes[0][j : j + span + 1]
            if (seq[-1] - seq[0]) not in (span, 15 * span, -span, -15 * span):
                continue
            if any(a - b != seq[0] - seq[1] for a, b in zip(seq, seq[1:])):
                continue
            if any(cells[t] not in ".=" for t in seq for cells in terrain):
                continue
            if not all(n in routes[1] for n in seq):
                continue
            if any(
                k + d not in seq and terrain[0][k + d] in world.WALK for k in seq[1:-1] for d in DELTA
            ):
                continue
            stops = [[i % 15, i // 15] for i in (seq[0], seq[-1])]
            for w in (day, night):
                w["tram"] = stops
                w["story"]["intro"][0] = "RIDE THE CABLE CAR"
                world.validate(w)
            return True
    return False


def choose(seed, stage, title):
    rng = Random(f"{seed}:{stage}")
    low, high = [(12, 20), (24, 32), (36, 42), (44, 50), (53, 65)][stage]
    for attempt in range(200):
        base, nodes = surface(rng, stage)
        for j in range(12):
            day = place(base, nodes, rng, stage, False, title)
            report = audit(day)
            if not low <= report["moves"] <= high or report["quarter_turns"] < (0, 1, 2, 0, 3)[stage]:
                continue
            anchors(day)
            for k in range(32):
                night = place(base, nodes, rng, stage, True, title)
                hard = audit(night)
                lo, hi = ((21, 32), (33, 44), (45, 52), (53, 65), (66, 93))[stage]
                if not lo <= hard["moves"] <= hi or hard["quarter_turns"] < report["quarter_turns"]:
                    continue
                if stage == 2 and not ropeway(day, night):
                    continue
                return day, night
    raise ValueError(f"Unable to meet difficulty targets for {title} with seed {seed}")


LAYOUT = {2: [0, 4], 3: [0, 1, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 3, 4]}


def make(out, seed, name, count=5, *, terrain=None):
    out = Path(out)
    from soundtrack import signature, score_pair

    identity = signature(seed, name)
    stages = LAYOUT[count]
    if out.exists():
        raise FileExistsError(f"Choose a new folder. {out} already exists")
    pairs = [choose(seed, n, name if not n else TITLES[n]) for n in stages]
    out.mkdir(parents=True, exist_ok=False)
    import sky

    (out / "night").mkdir()
    (out / "sky").mkdir()
    for i, pair in enumerate(pairs, 1):
        course = sky.generate(pair[0], stages[i - 1], seed)
        score_pair(pair, course, stages[i - 1], identity)
        (out / "sky" / f"{i}.json").write_text(json.dumps(course, indent=2) + "\n")
        for root, w in zip((out, out / "night"), pair, strict=True):
            if terrain:
                w["terrain"] = terrain
            (root / f"{i}.json").write_text(json.dumps(w, indent=2) + "\n")
    return inspect_campaign(sorted(out.glob("*.json")))[1]


def expand(source, destination, seed, count=5):
    """Grow a generated voyage by inserting stages before the finale.
    Copy existing boards byte for byte. Validate the new set before delivery.
    """
    from tempfile import TemporaryDirectory
    import shutil
    import sky

    source = Path(source).resolve()
    target = Path(destination).resolve()
    if target.exists() or source in target.parents:
        raise ValueError("Choose a fresh sibling folder for your longer campaign")
    originals = sorted(source.glob("*.json"))
    night, rows = inspect_campaign(originals)
    size = len(originals)
    if size >= count:
        raise ValueError("Pick a larger island count. A cartridge holds up to five islands.")
    old = dict(zip(LAYOUT[size], originals, strict=True))
    first = world.load(originals[0])
    from soundtrack import match_signature, score_pair

    identity = match_signature(first.get("music"))
    folders = [""]
    if night:
        folders.append("night")
    if any(row["voyage"] == "sky" for row in rows):
        folders.append("sky")
    target.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        root = Path(temp) / "maps"
        for folder in folders:
            (root / folder).mkdir()
        for slot, stage in enumerate(LAYOUT[count], 1):
            board = f"{slot}.json"
            if stage in old:
                for folder in folders:
                    shutil.copyfile(source / folder / old[stage].name, root / folder / board)
                continue
            day, dark = choose(seed, stage, TITLES[stage])
            for level in [day, dark]:
                for key in ("hero", "item", "art", "terrain", "shading"):
                    if key in first:
                        level[key] = first[key]
            fresh = {"": day, "night": dark, "sky": sky.generate(day, stage, seed)}
            if identity is not None:
                score_pair((day, dark), fresh["sky"], stage, identity)
            elif first.get("music") in ("off", "effects"):
                for entry in fresh.values():
                    entry["music"] = first["music"]
            for folder in folders:
                (root / folder / board).write_text(json.dumps(fresh[folder], indent=2) + "\n")
        import quest
        quest.grow(source, root)
        inspect_campaign(sorted(root.glob("*.json")))
        target.mkdir()
        root.rename(target / "maps")
    return target / "maps"
