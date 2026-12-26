"""Editable paths, crew, cargo and encounters for a connected day voyage."""

import json
import re
from pathlib import Path

from orbit128 import world

BOOK = Path("quest") / "story.json"
OFFSET = 0x2D00
HEADER_SIZE = 1 + 2 * 5 + 2 * 9 + 2 * 21
STOP_SIZE = 9 + 10 + 17 + 2 + 2 * 2 * 2 * 21
CAST = ("skipper", "hare", "gull")
ENEMIES = ("none", "claw", "moth")

# The red hood makes the pilot visible even on the brightest snow.
PILOT = [
    "..oo........oo..",
    "..oxo.oooo.oxo..",
    "..oxoxxxxoxxxo..",
    "..oxxxxxxxxxxo..",
    ".oxxxooooooxxxo.",
    ".oxxo++++++oxxo.",
    ".oxo++o++o++oxo.",
    ".oxo++o++o++oxo.",
    "..oxo++oo++oxo..",
    "..ooxooooooxoo..",
    "ooooxxxxxxxxoo..",
    "oxxxooooooxooxo.",
    ".oooox+++oxoo+o.",
    "....oxxxxxxo.o..",
    "....o++oo++o....",
    "....oooo.ooo....",
]
KITE = [
    "...oo...",
    "..ox+o..",
    ".oxx++o.",
    ".o++xxo.",
    "..o+xo..",
    "...oo.o.",
    "..o..o..",
    "...oo...",
]
# Stage numbers are stable when the creator expands a two-island story.
NAMES = ("KITEFALL", "THE WIND MILL", "FROST LINE", "THE LONG GALE", "BRASS NEST")
NIGHTS = ("PAPER MOON", "THE OLD WHEEL", "WINTER POST", "LATE SQUALL", "THE LAST LIGHT")
STOPS = (
    {
        "npc": "NELL", "actor": "skipper", "enemy": "claw", "gift": "RED SPOOL",
        "talk": [
            ["LARK KNOWS THE WIND", "WATCH THE CLAW"],
            ["ROOK GUARDS THE LINE", "LET HIM TAKE A HIT"],
        ],
        "thanks": [
            ["LARK LIFTS A THREAD", "IT HUMS IN THE WIND"],
            ["ROOK TUGS THE LINE", "A KITE TUGS BACK"],
        ],
    },
    {
        "npc": "OTTO", "actor": "hare", "enemy": "moth", "gift": "WIND VANE",
        "talk": [
            ["MY MILL STANDS STILL", "FIND THE LOST KITES"],
            ["A MOTH CUT MY ROPES", "ROOK CAN YOU HELP"],
        ],
        "thanks": [
            ["THE SAILS TURN", "LARK TAKES THE LEAD"],
            ["THE MILL IS SINGING", "ROOK SINGS ALONG"],
        ],
    },
    {
        "npc": "KIPP", "actor": "gull", "enemy": "claw", "gift": "ICE PIN",
        "talk": [
            ["A CABLE RUNS UPHILL", "THE FROST HIDES IT"],
            ["ROOK LEFT THE LIFT", "ON THE FAR BANK"],
        ],
        "thanks": [
            ["AN ICE NEEDLE SPINS", "IT POINTS TO SEA"],
            ["A BROKEN KITE", "ROOK MENDS ITS WING"],
        ],
    },
    {
        "npc": "MOSS", "actor": "gull", "enemy": "none", "gift": "STORM EYE",
        "talk": [
            ["FLY THE HIGH ROUTE", "HOLD A IN A GUST"],
            ["KEEP YOUR WINGS LOW", "WATCH THE RINGS"],
        ],
        "thanks": [
            ["LARK RIDES THE GALE", "A NEST IN THE CLOUDS"],
            ["ROOK PARTS THE CLOUD", "GOLD SCALES BELOW"],
        ],
    },
    {
        "npc": "VALE", "actor": "skipper", "enemy": "moth", "gift": "SKY BELL",
        "talk": [
            ["THE WYRM STOLE THEM", "BRING OUR KITES HOME"],
            ["HE KEEPS EVERY KITE", "FREE THEM ALL"],
        ],
        "thanks": [
            ["LARK CUTS THE STRING", "OUR KITES RISE FREE"],
            ["ROOK RINGS THE BELL", "THE KITES FLY HOME"],
        ],
    },
)


def _require_keys(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ValueError(f"{label} needs exactly {', '.join(keys)}")


def _text(value, width, label):
    if (not isinstance(value, str) or not re.fullmatch("[A-Z1-5 ]+", value)
            or value.strip() != value or len(value) > width):
        raise ValueError(f"{label} needs 1 to {width} letters A-Z, spaces or digits 1 to 5")
    return value.encode("ascii").ljust(width + 1, b"\0")


def _pair(value, label):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{label} needs two entries")
    return value


def _page(value, label):
    return b"".join(_text(s, 20, label) for s in _pair(value, label))


def encode(spec, maps):
    """Build the byte-packed QuestBook read by the cartridge. Never clip text."""
    _require_keys(spec, ("routes", "partners", "hook", "stops"), "Quest")
    n = len(maps)
    if not 2 <= n <= 5:
        raise ValueError("A quest needs two to five islands")
    if "storm" in maps[0].get("encounter", {}):
        raise ValueError("Set the first meeting on a walking island")
    out = bytearray([1])
    for order in _pair(spec["routes"], "routes"):
        if (not isinstance(order, list) or any(type(i) is not int for i in order)
                or sorted(order) != list(range(1, n + 1)) or order[0] != 1 or order[-1] != n):
            raise ValueError(f"Each route must visit islands 1 to {n} once, starting at 1 and ending at {n}")
        out += bytes(v - 1 for v in order).ljust(5, b"\0")
    for partner in _pair(spec["partners"], "partners"):
        out += _text(partner, 8, "partner")
    if len(set(spec["partners"])) != 2:
        raise ValueError("Choose two different partners")
    out += _page(spec["hook"], "hook")
    if not isinstance(spec["stops"], list) or len(spec["stops"]) != n:
        raise ValueError("Provide one quest stop per day island, in filename order")
    rewards = set()
    for k, (obj, w) in enumerate(zip(spec["stops"], maps, strict=True), 1):
        where = f"quest stop {k}"
        _require_keys(obj, ("npc", "actor", "enemy", "gift", "talk", "thanks"), where)
        out += _text(obj["npc"], 8, where + " NPC")
        out += _text(obj["gift"], 9, where + " gift")
        if obj["gift"] in rewards:
            raise ValueError(f"Use a unique gift for {where}")
        rewards.add(obj["gift"])
        out += _text(w["title"], 16, where + " island")
        if obj["enemy"] not in ENEMIES or obj["actor"] not in CAST:
            raise ValueError(f"{where} needs an enemy from {ENEMIES} and actor from {CAST}")
        if obj["enemy"] != "none" and (
            "storm" in w.get("encounter", {}) or world.cells(w).count("*") < 2
        ):
            raise ValueError(f"Choose enemy none on {where} or provide two walking pickups")
        if w.get("seconds"):
            raise ValueError(f"Remove the day time limit on {where} to allow checkpoints")
        out += bytes([ENEMIES.index(obj["enemy"]), CAST.index(obj["actor"])])
        for field in ("talk", "thanks"):
            for page in _pair(obj[field], where + " " + field):
                out += _page(page, where + " " + field)
    assert len(out) == HEADER_SIZE + STOP_SIZE * n
    return out.ljust(HEADER_SIZE + STOP_SIZE * 5, b"\0")


def read(maps):
    path = Path(maps) / BOOK
    if not path.exists():
        return None
    if path.stat().st_size > 65536:
        raise ValueError(f"{path} must fit in 64 KiB")
    try:
        spec = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=world._pairs)
        if not isinstance(spec, dict):
            raise ValueError("Expected a quest object")
        return spec
    except (ValueError, RecursionError, UnicodeError) as exc:
        raise ValueError(f"Cannot read {path} as JSON. {exc}") from exc


def inspect(maps, worlds, details):
    spec = read(maps)
    if spec is None:
        return None
    encode(spec, worlds)
    for i, obj in enumerate(spec["stops"]):
        details[i]["quest"] = {
            "npc": obj["npc"], "gift": obj["gift"], "enemy": obj["enemy"],
            "partners": spec["partners"],
            "routes": [r.index(i + 1) + 1 for r in spec["routes"]],
        }
    return spec


def _write(path, data):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(data, indent=2) + "\n")


def default(maps):
    from maker import LAYOUT

    n = len(maps)
    if n not in LAYOUT:
        raise ValueError("A quest needs two to five islands")
    kitefall = maps[0].get("art", {}).get("hero") == PILOT
    order = list(range(1, n + 1))
    detour = list(order)
    if n >= 4:
        detour[1:3] = reversed(detour[1:3])
    stops = []
    for stage, w in zip(LAYOUT[n], maps, strict=True):
        stop = dict(STOPS[stage])
        if not kitefall:
            # Neither the inventory nor the cast assumes that the base
            # game has kites, a cable car or a particular final challenge.
            if not stage:
                stop["talk"] = [
                    ["LARK BUYS YOU TIME", "WATCH FOR A DIVE"],
                    ["ROOK GUARDS YOU", "ONE FREE BLOCK"],
                ]
            elif stage == 4:
                stop["talk"] = [
                    ["ONE LAST CROSSING", "BRING THE FLEET HOME"],
                    ["THE HARBOR IS CLOSE", "KEEP YOUR GUARD UP"],
                ]
                stop["thanks"] = [
                    ["LARK LEADS THE WAY", "THE DOCKS ARE FULL"],
                    ["ROOK RINGS THE BELL", "THE FLEET IS HOME"],
                ]
            else:
                stop["talk"] = [
                    ["THE CHANNEL IS SHUT", "HELP OPEN THE GATE"],
                    ["ROOK KNOWS THE WAY", "LOOK FOR THE GATE"],
                ]
                stop["thanks"] = [
                    ["LARK SIGHTS A SAIL", "A SHIP MAKES PORT"],
                    ["ROOK SPIES A LIGHT", "THE WAY IS OPEN"],
                ]
        if "storm" in w.get("encounter", {}) or world.cells(w).count("*") < 2:
            stop["enemy"] = "none"
        stops.append(stop)
    return dict(
        routes=[order, detour], partners=["LARK", "ROOK"],
        hook=["THE KITES ARE GONE" if kitefall else "OUR FLEET IS LOST", "TAKE A GUIDE TO SEA"],
        stops=stops,
    )


def attach(maps, spec=None):
    """Opt in without altering the terrain files or replacing an edited quest."""
    maps = Path(maps)
    boards = [world.load(p) for p in sorted(maps.glob("*.json"))]
    if spec is None:
        spec = default(boards)
    encode(spec, boards)
    path = maps / BOOK
    path.parent.mkdir(exist_ok=True)
    _write(path, spec)
    return path


def grow(maps, dest):
    """Keep all authored stops and both orders. Insert new stops before the finale."""
    from maker import LAYOUT

    spec = read(maps)
    if spec is None:
        return
    worlds = [world.load(f) for f in sorted(dest.glob("*.json"))]
    n = len(worlds)
    before, after = LAYOUT[len(spec["stops"])], LAYOUT[n]
    positions = {j: after.index(stage) + 1 for j, stage in enumerate(before, 1)}
    expanded = default(worlds)
    for old, new in positions.items():
        expanded["stops"][new - 1] = spec["stops"][old - 1]
    expanded.update(partners=spec["partners"], hook=spec["hook"])
    for i, sequence in enumerate(spec["routes"]):
        # Maintain the designer's relative order and fit new stops into the
        # default route's empty slots. Keep custom branch identities intact.
        existing = iter(positions[x] for x in sequence)
        expanded["routes"][i] = [
            next(existing) if pos in positions.values() else pos
            for pos in expanded["routes"][i]
        ]
    if worlds[0].get("art", {}).get("hero") == PILOT:
        for slot, stage in enumerate(after, 1):
            if slot not in positions.values():
                _dress_island(dest / f"{slot}.json", stage)
    attach(dest, expanded)


def _harbor(w):
    """Give the opening village a grassy bank around its walking paths.

    The six deck indices and five combat anchors always stay available.
    Day and night see the same layout, regardless of objective order.
    """
    from bank import anchors, INLINE_ANCHORS
    from maker import lines

    shape = world.cells(w)
    terrain, rise = list(shape), list("".join(w["heights"]))
    # Preserve the original village size even on imported, wider maps.
    room = max(0, INLINE_ANCHORS - len(anchors(w)[0]))
    for i, kind in enumerate(shape):
        if kind != "~" or not (1 <= i % 15 <= 13 and 1 <= i // 15 <= 13):
            continue
        near = sum(shape[i + j] in ".=@*>" for j in (1, 15, -1, -15))
        if not near or not room:
            continue
        if near == 1 and i // 15 % 4 == 3 and i % 3 == 1:
            terrain[i] = "T"
        else:
            terrain[i] = "."
            room -= 1
        rise[i] = str(max(0, min(3, 7 - i // 15)))
    w.update(map=lines(terrain), heights=lines(rise))


def dress(maps):
    """Apply the original Kitefall story and sprites to freshly generated islands."""
    from maker import LAYOUT

    paths = sorted(maps.glob("*.json"))
    for p, stage in zip(paths, LAYOUT[len(paths)], strict=True):
        _dress_island(p, stage)
    return attach(maps)


def _dress_island(p, stage):
    from bank import anchors

    maps = p.parent
    for dark, file in enumerate((p, maps / "night" / p.name)):
        if not file.is_file():
            continue
        w = world.load(file)
        w["art"] = dict(hero=PILOT, item=KITE, goal="FIND THE KITES")
        if dark or stage:
            w["title"] = (NIGHTS if dark else NAMES)[stage]
        if not stage:
            _harbor(w)
            w["colors"] = dict(roof="#e74731", grass="#80c565", path="#ffe09d", water="#288cbd")
        if dark:
            for key, page in w["story"].items():
                if key == "intro":
                    w["story"][key] = [line.replace("KEY", "KITE") for line in page]
            if not stage:
                w["story"]["intro"] = ["TAKE ONE KITE HOME", "RETURN TO THE GATE"]
            if stage == 4:
                w["story"]["intro"] = ["FIND ALL FIVE KITES", "FACE THE WYRM"]
        else:
            w["story"] = dict(intro=[
                ["MEET NELL AT THE BAY", "HOLD A OR WALK"],
                ["MEET OTTO", "TURN FOR THE BRIDGE"],
                ["KIPP NEEDS A LIFT", "A TO RIDE THE CABLE"],
                ["FLY THE GALE", "B AND A TO LAUNCH"],
                ["MEET VALE AT SEA", "THEN FACE THE WYRM"],
            ][stage])
            if not stage:
                w["cinema"]["shots"] = [
                    dict(x=i % 15, z=i // 15, lens=lens, frames=frames)
                    for i, lens, frames in (
                        (world.targets(w)[0], 0, 78),
                        (world.cells(w).index("@"), 2, 44),
                    )
                ]
                w["cinema"].update(dive=True, light="dawn")
        world.validate(w)
        anchors(w)
        file.write_text(json.dumps(w, indent=2) + "\n", encoding="utf-8")
