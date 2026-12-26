"""Draft an original island game from an editable brief. The rules are local and deterministic."""

import hashlib
import itertools
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

import sky
import soundtrack
from adventures import ARCS, KEEPER
from islands import inspect_campaign
from maker import LAYOUT, choose
from orbit128 import world

# Five islands fit one cart. New objectives can reuse their geography at night
# and in flight. Do not silently pad out an impossible mission count.
TRIPS = {
    2: (2, 1),
    3: (3, 1),
    4: (4, 1),
    5: (5, 1),
    6: (3, 2),
    8: (4, 2),
    9: (3, 3),
    10: (5, 2),
    12: (4, 3),
    15: (5, 3),
}
NUMBER = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
]


def has(text, words):
    return re.search(r"\b(?:" + words + r")\b", text, re.IGNORECASE) is not None


def parse(text, name=None, seed=None, missions=None, arc=None, pace=None):
    text = " ".join(text.split())
    if not text or len(text) > 1200:
        raise ValueError("Describe the game in 1–1200 characters")
    matches = [
        k
        for k in ("case", "rail", "post", "forge", "garden", "frost", "beacon")
        if has(text, ARCS[k]["match"])
    ]
    chosen = "explicit" if arc else "keyword" if matches else "fallback"
    if not arc:
        arc = matches[0] if matches else "beacon"
    if arc not in ARCS:
        raise ValueError("Choose a story arc from " + ", ".join(ARCS))
    if not name:
        label = re.search(r'\b(?:called|named)\s+["“]([^"”]+)["”]', text, re.IGNORECASE)
        name = label.group(1) if label else ARCS[arc]["title"]
    name = " ".join(name.upper().split())
    if not re.fullmatch(r"[A-Z1-5 ]{1,16}", name):
        raise ValueError("Use A–Z, spaces and digits 1–5 for a title of 1–16 characters")
    if seed is None:
        seed = int.from_bytes(hashlib.sha256(text.casefold().encode()).digest()[:4], "big")
    if missions is None:
        quantity = re.search(
            r"\b([0-9]+|" + "|".join(NUMBER) + r")[ -]+(?:levels?|missions?|stages?)\b",
            text,
            re.IGNORECASE,
        )
        default = {"post": 9, "forge": 8, "case": 8}.get(arc, 6)
        token = quantity[1].lower() if quantity else str(default)
        missions = int(token) if token.isnumeric() else NUMBER.index(token)
    if missions not in TRIPS:
        raise ValueError("A cartridge holds 2, 3, 4, 5, 6, 8, 9, 10, 12 or 15 missions")
    count, trips = TRIPS[missions]
    if missions == 6 and has(text, "sky|flying|flight"):
        count, trips = 2, 3
    if not pace:
        pace = (
            "gentle"
            if has(text, "cozy|easy|gentle|relaxed|calm|kids")
            else "tight"
            if has(text, "hard|difficult|tough|tricky|intense")
            else "steady"
        )
    if pace not in ("gentle", "steady", "tight"):
        raise ValueError("Choose gentle, steady or tight")
    silent = (
        "off"
        if has(text, "silent|no sound|mute|quiet game")
        else "effects"
        if has(text, "no music|effects only")
        else None
    )
    return {
        "premise": text,
        "selection": chosen,
        "title": name,
        "seed": seed,
        "arc": arc,
        "pace": pace,
        "missions": missions,
        "islands": count,
        "voyages": trips,
        "sound": silent or "score",
        "boss": not (
            has(text, "no boss|without a boss|no fight|no combat|peaceful")
            or (has(text, "cozy|cosy") or arc in ("post", "rail", "case"))
            and not has(text, "boss|fight|combat")
        ),
    }


def plan_route(seed, stage, title, trips):
    """Audition alternate routes. Keep a short walk to the first reward,
    then favour seeing new terrain over retracing the same long corridor."""
    options = []
    for n in range(3):
        value = seed if not n else seed + n * 92821
        try:
            pair = choose(value, stage, title)
        except ValueError:
            continue
        lines = []
        for w in pair[: min(2, trips)]:
            if stage == 3:
                cells = [world.cells(w).index("@"), *world.targets(w)]
                lengths = [
                    abs(a % 15 - b % 15) + abs(a // 15 - b // 15)
                    for a, b in itertools.pairwise(cells)
                ]
                lines.append((lengths[0], max(lengths), 0))
            else:
                cells = [step["cell"] for step in world.route(w)]
                first = (
                    cells.index(world.targets(w)[0]) + 1
                    if w["rule"] == "sequence"
                    else next(i for i, t in enumerate(cells, 1) if world.cells(w)[t] == "*")
                )
                lines.append((first, len(cells) - len(set(cells)), len(set(cells))))
        penalty = sum(2 * first + length - unique for first, length, unique in lines)
        if stage == 0:
            penalty += 6 * lines[0][0]
        options.append((penalty, n, value, pair, lines))
    if not options:
        raise ValueError("No playable route found. Try another seed.")
    best = min(options)
    return best[3], {
        "layout": best[2],
        "tested": len(options),
        "first_move_to_pickup": best[4][0][0],
    }


def write_json(p, data):
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def first_lesson(board, noun, walking_first=False):
    # Read the north-facing guide field used by the cartridge. Barricades
    # and unordered goals need different instructions on custom maps.
    grid = world.cells(board)
    start = grid.index("@")
    guide = world.packed_directions(board, world.targets(board)[0])
    key = (guide[start // 4] >> (2 * (start % 4))) & 3
    direction = world.DIRECTIONS[key].upper()
    count = grid.count("*")
    if walking_first:
        return [f"{count} {noun} THEN EXIT", f"WALK {direction} OR HOLD A"]
    return [f"GET {count} {noun} TO EXIT", f"HOLD A OR WALK {direction}"]


def approach(board, target):
    start = world.cells(board).index("@")
    return [
        {"x": target % 15, "z": target // 15, "lens": 0, "frames": 84},
        {"x": start % 15, "z": start // 15, "lens": 2, "frames": 54},
    ]


def shape_mission(level, stage, dark, brief, final):
    arc = ARCS[brief["arc"]]
    noun = arc["noun"]
    if dark or stage:
        level["title"] = arc["title_night" if dark else "title_day"][stage]
    level["hero"] = arc["hero"]
    level["item"] = "gem"
    level["art"] = {"item": arc["item"], "goal": "FIND THE " + noun}
    if brief["arc"] == "beacon":
        level["art"]["hero"] = KEEPER
    elif "sprite" in arc:
        level["art"]["hero"] = arc["sprite"]
    theme, scenery = {
        "rail": ("orbit", "city"),
        "case": ("frost", "glacier"),
        "forge": ("ember", "caldera"),
        "post": ("meadow", "aerie"),
        "garden": ("meadow", "garden"),
        "frost": ("frost", "glacier"),
    }.get(brief["arc"], (level["theme"], level["scenery"]))
    # Vary the skyline on a crossing. Keep within the 130-tile campaign chart.
    if stage == 1 and brief["arc"] in ("forge", "frost"):
        scenery = "aerie"
    if stage == 1 and brief["arc"] in ("post", "case"):
        scenery = "garden"
    if stage == 2 and brief["arc"] == "garden":
        scenery = "glacier"
    if brief.get("terrain"):
        level["terrain"]=brief["terrain"]
    level.update(theme=theme, scenery="tempest" if stage == 3 and theme != "orbit" else scenery)
    if not stage and not dark and brief["arc"] == "beacon":
        # Keep the pier and first lamp together in the approach.
        level["cinema"].update(shots=approach(level, world.targets(level)[0]), dive=True, orbit=False)
    elif not stage and not dark:
        shot = level["cinema"]["shots"][0]
        shot["circle"] = {
            "garden": "swing-left",
            "forge": "right",
            "frost": "left",
            "post": "swing-left",
            "rail": "right",
            "case": "swing-right",
        }[brief["arc"]]
    level["colors"] = dict(arc["colors"])
    # Keep each chapter readable in the two lines above the start prompt.
    count = world.cells(level).count("*")
    objective = f"GET {count} {noun}"
    teaching = None
    if stage == 0:
        if dark:
            intro = ["TAKE ONE AT A TIME", "BACK TO THE GATE"]
            teaching = ["BACK TO THE GATE", "SELECT FOR GUIDE"]
        else:
            name = {
                "post": "AIR MAIL READY",
                "rail": "JET PACK READY",
                "case": "GLIDER FOUND",
                "forge": "WINGS ONLINE",
                "garden": "WINGS HAVE SPROUTED",
                "frost": "GLIDER REPAIRED",
            }.get(brief["arc"], "GLIDER READY")
            intro = first_lesson(level, noun)
            teaching = [name, "B AND A TO LAUNCH"]
    elif stage == 1:
        intro = [objective, "TURN FOR THE BRIDGE"]
        teaching = ["HOLD B TO TURN", "TAP LEFT OR RIGHT"]
        if brief["arc"] == "beacon":
            # Replace the fixed span with a sandbar exposed at one bearing.
            level["tides"] = level["bridges"]
            level["bridges"] = []
            level["map"] = [row.replace("+", "=") for row in level["map"]]
            intro = [objective, "TURN TO LOW TIDE"]
            teaching = ["WHEN THE SEA PARTS", "CROSS THE SANDBAR"]
        elif brief["arc"] == "garden" and not dark:
            level["rule"] = "gather"
            intro = [objective, "CHOOSE ANY ORDER"]
        elif brief["arc"] == "frost":
            level["frequency"] = "NSW" if dark else "NE"
            teaching = ["RADIO THE CAMP", "TURN AND PRESS A"]
        elif brief["arc"] == "forge":
            level["frequency"] = "ABBAB" if dark else "AB"
            teaching = ["AT THE GATE", "REPEAT THE PULSES"]
    elif stage == 2:
        intro = [objective, "A TO RIDE THE CAR"]
        teaching = ["TAKE THE CABLE CAR", "SIGNAL AT THE GATE"]
        if brief["arc"] == "forge":
            level["frequency"] = "BAABA" if dark else "ABB"
        elif brief["arc"] == "frost":
            level["frequency"] = "NWES" if dark else "SWE"
    elif stage == 3:
        intro = ["FLY THROUGH RINGS", "B AND A TO LAUNCH"]
        delta = {"gentle": 32, "steady": 0, "tight": -16}[brief["pace"]]
        level["encounter"]["storm"]["period"] += delta
    elif brief["boss"]:
        intro = [objective, "THEN FACE THE WYRM"]
        delta = {"gentle": 36, "steady": 0, "tight": -14}[brief["pace"]]
        boss = level["encounter"]["wyrm"]
        boss["frames"] = [min(255, t + delta) for t in boss["frames"]]
        teaching = ["TURN TO AIM", "A TO FIRE ON GOLD"]
    else:
        # Use a signal puzzle in place of combat.
        del level["encounter"]
        level["medal"] = "shortest"
        level["frequency"] = "NEWS" if dark else "ABA"
        intro = [objective, "SIGNAL AT THE GATE"]
        teaching = ["FOLLOW THE SIGNAL", "AT THE GATE"]
    page = arc["night" if dark else "day"][stage]
    story = {"intro": intro, "ending": [list(page)]}
    if final:
        story["ending"].extend([list(p) for p in arc["end"]])
    if teaching:
        story["signals"] = [teaching]
    level["story"] = story
    if brief["arc"] == "post" and stage in (1, 4) and "wyrm" not in level.get("encounter", {}):
        # Carry individual envelopes without turning a delivery into five
        # repeated round trips. Leave the original land and gate untouched.
        remaining = 2 + int(dark)
        chosen = sorted(
            world.targets(level)[:-1],
            key=lambda n: (
                abs(n % 15 - world.targets(level)[-1] % 15)
                + abs(n // 15 - world.targets(level)[-1] // 15)
            ),
        )
        grid = list(world.cells(level))
        for at in chosen[remaining:]:
            grid[at] = "="
        level["map"] = ["".join(grid[i : i + 15]) for i in range(0, len(grid), 15)]
        level["rule"] = "ferry"
        level["frequency"] = ""
        story["intro"] = [f"POST {remaining} CARDS", "ONE AT A TIME"]
        story["signals"] = [["BACK TO THE GATE", "ONE CARD AT A TIME"]]
    elif (
        brief["arc"] == "case" and stage in (1, 2, 4) and "wyrm" not in level.get("encounter", {})
    ):
        if stage != 2:
            level["rule"] = "gather"
            level["frequency"] = "SEEN" if stage == 4 else "NE"
            story["intro"] = [objective, "CHECK THE COMPASS"]
        clues = [
            ["A PAW PRINT", "SMALLER THAN A BOOT"],
            ["CUT ROPE", "TWO SHARP MARKS"],
            ["RED FUR", "IN A COAT POCKET"],
            ["STOP AND LISTEN", "THE BELL MOVED WEST"],
            ["THE LAST TRACK", "BACK TO THE GATE"],
        ]
        story["signals"] = [
            clues[(i + stage + dark) % len(clues)] for i in range(min(count, 2 + int(dark)))
        ]
    elif brief["arc"] == "rail":
        if stage == 2:
            story["intro"] = ["RIDE THE CABLE CAR", "A AT THE STATION"]
            story["signals"] = [["PUNCH YOUR PASS", "AT THE GATE"]]
            level["frequency"] = "ABBA" if dark else "AB"
        if final and stage == 4 and not brief["boss"]:
            # The timer shares the two rows used by the introduction.
            level["seconds"] = {"gentle": 180, "steady": 120, "tight": 90}[brief["pace"]]
            level["frequency"] = ""
            del story["intro"]
            story["signals"] = [["LAST TRAIN LEAVES", "GET TO THE GATE"]]
    return world.validate(level)


def voice(level, brief, dark, stage, flight=False):
    setting = level["music"]
    if brief["sound"] != "score":
        level["music"] = brief["sound"]
        return
    tempo = {"gentle": 2, "steady": 0, "tight": -1}[brief["pace"]]
    if dark and stage < 3:
        tempo += 2
    palette = {
        "rail": ("drift", "undertow"),
        "forge": ("cinder", "undertow"),
        "case": ("crystal", "lantern"),
        "frost": ("crystal", "drift"),
        "garden": ("orchard", "lantern"),
        "post": ("orchard", "drift"),
    }
    theme = None
    if not flight and stage != 3 and brief["arc"] in palette:
        theme = palette[brief["arc"]][int(dark)]
    if stage == 4 and not flight and brief["boss"]:
        theme = "cinder"
    elif not brief["boss"] and stage == 4 and not flight and not theme:
        theme = "lantern"
    if theme:
        setting = soundtrack.arrange(
            soundtrack.signature(brief["seed"], brief["title"]), theme, stage
        )
    # Choose instruments to fit the job even when two islands use the same harmony.
    styles = {
        "beacon": (("flute", "lilt"), ("bell", "none")),
        "garden": (("pluck", "skip"), ("flute", "lilt")),
        "frost": (("bell", "lilt"), ("flute", "none")),
        "forge": (("reed", "march"), ("pluck", "pulse")),
        "post": (("flute", "skip"), ("bell", "lilt")),
        "rail": (("reed", "pulse"), ("bell", "march")),
        "case": (("bell", "none"), ("pluck", "none")),
    }
    tone, groove = styles[brief["arc"]][int(dark)]
    if flight or stage == 3:
        tone, groove = "pluck", "skip"
    elif stage == 4 and brief["boss"]:
        tone, groove = "reed", "march"
    if hasattr(soundtrack, "TONES"):
        setting.update(tone=tone, groove=groove, variation=True)
    setting["frames"] = max(8, min(28, setting["frames"] + tempo))
    level["music"] = setting


def author(folder, brief):
    """Generate, solve and validate every map before creating the project."""
    folder = Path(folder)
    if folder.exists():
        raise FileExistsError(f"Choose a fresh project folder. {folder} exists")
    seed = brief["seed"]
    identity = soundtrack.signature(seed, brief["title"])
    trips = brief["voyages"]
    arc = ARCS[brief["arc"]]
    folder.parent.mkdir(parents=True, exist_ok=True)
    variants = []
    with TemporaryDirectory(dir=folder.parent) as tmp:
        project = Path(tmp) / "draft"
        maps = project / "maps"
        maps.mkdir(parents=True)
        for mode in ("night", "sky")[: trips - 1]:
            (maps / mode).mkdir()
        stages = LAYOUT[brief["islands"]]
        if brief["arc"] in ("rail", "case"):
            stages = {3: [0, 2, 4], 4: [0, 1, 2, 4]}.get(brief["islands"], stages)
        if brief["arc"] == "rail" and len(stages) == 2 and not brief["boss"]:
            stages = [0, 2]
        if brief["arc"] == "post" and len(stages) == 3:
            stages = [0, 3, 4]
        for i, stage in enumerate(stages, 1):
            pair, details = plan_route(seed, stage, brief["title"], trips)
            variants.append(details)
            course = sky.generate(pair[0], stage, seed)
            soundtrack.score_pair(pair, course, stage, identity)
            for dark in range(min(trips, 2)):
                w = shape_mission(
                    pair[dark], stage, dark, brief, i == len(stages) and (dark or trips == 1)
                )
                voice(w, brief, dark, stage)
                write_json((maps / "night" if dark else maps) / f"{i}.json", w)
            if trips == 3:
                voice(course, brief, False, stage, True)
                write_json(maps / "sky" / f"{i}.json", course)
        _, rows = inspect_campaign(sorted(maps.glob("*.json")))
        if len(rows) != brief["missions"]:
            raise ValueError("Mission count did not match the brief")
        write_json(project / "brief.json", {**brief, "layouts": variants})
        sound = (
            arc["sound"]
            if brief["sound"] == "score"
            else ("Effects only." if brief["sound"] == "effects" else "Play in silence.")
        )
        lines = [
            brief["title"],
            "",
            brief["premise"],
            "",
            f"The {brief['arc']} story uses {len(rows)} missions on {brief['islands']} islands.",
            "Each island uses one of three candidate routes. Look for the first reward and any long stretches you walk twice.",
            "",
            "Sound",
            sound,
            "",
            "First play",
            "Hand the game to someone who hasn’t seen it. Say nothing until they make their first move.",
            "Ask what they think they’re trying to do, when they felt lost, and whether they want another island.",
            "",
            "Keep the maps folder. Edit the numbered files there, then build the folder again.",
            "The prompt is saved here and in brief.json. Review it before sharing your project.",
        ]
        (project / "Notes.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        # Reserve the target first. Never replace a user's existing project.
        folder.mkdir()
        for f in project.iterdir():
            f.rename(folder / f.name)
    return folder / "maps"
