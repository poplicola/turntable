"""Rearrange a course from a text seed. Keep its mechanics, prove the par."""

from copy import deepcopy
from random import Random
from .rules import Board, cell
from .stages import project

# Shortest solutions, inclusive. Give the player a little room on the first board.
TARGETS = {
    "vault": ((11, 17), (18, 23), (24, 30)),
    "golf": ((2, 2), (3, 3), (4, 5)),
    "flight": ((9, 15), (16, 21), (22, 29)),
    "tactics": ((5, 9), (10, 15), (16, 23)),
    "slide": ((2, 5), (6, 13), (14, 24)),
}
SLACK = {
    "vault": (10, 8, 6),
    "golf": (4, 2, 1),
    "flight": (6, 5, 4),
    "tactics": (11, 9, 7),
    "slide": (12, 10, 8),
}


def point(n):
    return [n % 7, n // 7]


def candidate(mode, original, rng):
    spec = deepcopy(original)
    tiles = list("".join(spec["terrain"]))
    deck = [i for i, t in enumerate(tiles) if t not in "~#"]
    rng.shuffle(deck)
    if mode == "slide":
        # Shift the ice path or introduce a shortcut. Preserve a pushable
        # crate position instead of starting with a corner deadlock.
        protected = [cell(x) for x in spec["pads"] + spec["crates"]]
        deck = [n for n in deck if n not in protected]
        for n in deck[: rng.randint(1, 3)]:
            tiles[n] = "." if tiles[n] == "=" else "="
        spec["start"] = point(deck.pop())
    elif mode == "tactics":
        for n in deck[:2]:
            tiles[n] = "1" if tiles[n] == "." else "."
        spec["enemies"] = [point(deck.pop()) for _ in spec["enemies"]]
        if len(spec["enemies"]) > 1:
            spec["exit"] = point(deck.pop())
    elif mode == "golf":
        for n in deck[:4]:
            tiles[n] = rng.choice(["1", "1", ".", "2"])
        spec["start"] = point(deck.pop())
        spec["exit"] = point(deck.pop())
    elif mode == "vault":
        walkway = {cell(p) for patrol in spec["guards"] for p in patrol}
        deck = [n for n in deck if n not in walkway]
        spec["keys"] = [point(deck.pop()) for _ in spec["keys"]]
        spec["start"] = point(deck.pop())
        spec["exit"] = point(deck.pop())
        for n in deck[:2]:
            tiles[n] = "#" if rng.randrange(3) == 0 else "1"
    else:
        deck = [n for n in deck if n not in (cell(spec["start"]), cell(spec["exit"]))]
        for i, r in enumerate(spec["rings"]):
            n = deck.pop()
            spec["rings"][i] = point(n) + [1 if tiles[n] == "2" else r[2]]
        for n in deck[:2]:
            tiles[n] = "2"
    spec["terrain"] = ["".join(tiles[i : i + 7]) for i in range(0, 49, 7)]
    return spec


def remix(mode, seed):
    game = project(mode)
    for i, original in enumerate(game["stages"]):
        lo, hi = TARGETS[mode][i]
        rng = Random(f"turntable-1:{seed}:{mode}:{i}")
        for _ in range(120):
            s = candidate(mode, original, rng)
            s["limit"] = hi
            try:
                b = Board(mode, s)
                route = b.solve()
            except ValueError:
                continue
            if len(route) < lo:
                continue
            if mode == "vault" and i and 4 not in route:
                continue
            if mode == "slide" and not any(row.count("=") for row in s["terrain"]):
                continue
            s["limit"] = len(route) + SLACK[mode][i]
            game["stages"][i] = s
            break
        else:
            raise ValueError(
                f"Could not make a fair {mode} course {i + 1} for {seed!r}. Try another seed."
            )
    return game


TITLES = {
    "vault": "COPPER KEY|CATCH LIGHT|LOCK PICK|NARROW DOOR|HIDDEN HALL|BLUE SENTINEL|EAST TOWER|AFTER HOURS|NIGHT WATCH|THE LONG WAY|TWIN SHADOWS|HUSH|CROSS KEYS|TWO BY TWO|DUSK GATE",
    "golf": "DOGLEG|GREEN BANK|BUNKER|LOW TIDE|BAY WINDOW|STEP UP|HALF MOON|LEDGES|BOUNCE BACK|SUN DECK|FALL LINE|THE WEDGE|CRATER|DOUBLE CLIMB|LAST LIGHT",
    "flight": "POST RUN|AIR POCKET|RED LETTER|TOP FLOOR|OVER WATER|JET STREAM|ROOFTOPS|PARCEL DROP|THE NARROWS|AIR LIFT|NIGHT SHIFT|STAR ROUTE|DEAD LETTER|ORBIT|HOME FLIGHT",
    "tactics": "THE CROSSING|SWORD HILL|RED BANNER|THE FORD|LAST GUARD|FLANKING FIRE|VANGUARD|TWO TOWERS|TRUCE|EMBER GATE|ASHEN THRONE|SECOND WIND|HOLD FAST|THE RETREAT|DAWN",
    "slide": "FIRST FREIGHT|BLUE LINE|ICE BREAK|ICE HOUSE|SNOW BANK|COLD STORAGE|STEEL PLATE|FORKLIFT|SLICK|TURNAROUND|DRIFT ICE|HEAVY LOAD|SLIPSTREAM|PACK ICE|NORTH STAR",
}


def series(mode, count=3, seed=None):
    """Order a longer game in three acts, then by the cost of a perfect clear."""
    if type(count) != int or not 1 <= count <= 15:
        raise ValueError("Choose 1 to 15 stages")
    if count <= 3:
        game = project(mode) if seed is None else remix(mode, seed)
        game["stages"] = game["stages"][:count]
        return game
    original = project(mode)
    result = []
    seen = set()
    for tier, source in enumerate(original["stages"]):
        need = sum((i * 3) // count == tier for i in range(count))
        rng = Random(f"series:{mode}:{seed}:{tier}")
        lo, hi = TARGETS[mode][tier]
        group = []
        for _ in range(500):
            s = candidate(mode, source, rng)
            key = (tuple(s["terrain"]), tuple(s["start"]), tuple(s["exit"]))
            if key in seen:
                continue
            s["limit"] = hi
            try:
                route = Board(mode, s).solve()
            except ValueError:
                continue
            if len(route) < lo:
                continue
            if mode == "vault" and tier and 4 not in route:
                continue
            if mode == "slide" and not any("=" in row for row in s["terrain"]):
                continue
            group.append((len(route), s))
            seen.add(key)
            if len(group) == need:
                break
        if len(group) != need:
            raise ValueError(
                f"Try another seed for {mode}. Could not fill act {tier + 1}."
            )
        for pos, (par, s) in enumerate(sorted(group, key=lambda x: x[0])):
            s["name"] = TITLES[mode].split("|")[tier * 5 + pos]
            s["limit"] = par + max(1, SLACK[mode][tier] - pos)
            music = s["music"]
            music["frames"] = max(8, music["frames"] - pos // 2)
            result.append(s)
    return dict(original, stages=result)
