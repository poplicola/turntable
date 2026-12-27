"""Choose a local starting game from explicit genre phrases, or use --game."""

import re
from argparse import Namespace
from hashlib import sha256
from pathlib import Path

from cabinet.stages import MODES, NAMES
from pitch import NUMBER, has, parse

GAMES = ("island", "quest", "flightway", "depths", "race", "gallery", *MODES)
FOLDERS = {
    "race": "Wakebreak",
    "gallery": "Pocket-Worlds",
    "depths": "Mothlight",
    **{mode: title.title().replace(" ", "-") for mode, title in zip(MODES, NAMES, strict=True)},
}
NAME = re.compile(r'\b(?:called|named)\s+["“]([^"”]*)["”]', re.IGNORECASE)
PHRASES = {
    "quest": r"kitefall|(?:island )?quest (?:with|about) (?:two guides|a crew|companions)|(?:connected|branching) (?:island )?quest|island adventure with (?:two guides|a crew|companions)|(?:choose|pick) (?:between )?(?:your |two )?(?:guides|crew)",
    "flightway": (
        r"flightway|airlift|rescue (?:flight|flying|plane) (?:game|mission|simulator)|(?:fly|dive|race|soar|flying|diving) (?:through|between) (?:the )?(?:hoops|rings|towers)(?=.{0,80}\b(?:pilot|biplane|plane|airplane|glider|in 3d|3d flight)\b)"
        r"|(?:low altitude|3d|arcade|real time) (?:flight|flying|airplane|plane) (?:game|simulator|sim|race)"
        r"|(?:fly|flying|pilot|piloting) (?:a |an |the )?(?:plane|airplane|biplane|glider) (?:through|over|between)"
        r"|(?:plane|airplane|biplane) (?:game|race) (?:with|through) (?:the )?(?:hoops|rings)"
    ),
    "depths": r"first person (?:underground |3d |dark |haunted )?(?:dungeon|maze|labyrinth|cavern|catacombs?|crawler)|dungeon crawl(?:er|ing)?|mothlight",
    "race": (
        r"(?:speed ?boat|power ?boat|boat|river|water) (?:race|racer|racing)"
        r"|(?:race|racing) (?:a |the )?(?:speed ?boat|power ?boat|boat)s?"
        r"|(?:speed ?boat|river|water|boat) slalom|speed ?boat game|(?:race|racing) on (?:(?:the|a) )?(?:water|river)|wakebreak"
    ),
    "golf": r"(?:mini ?)?golf(?! (?:[ck]art|club|ball|resort)s?\b)|putt putt",
    "vault": (
        r"vault (?:puzzle|heist|game|full of (?:keys|secrets|treasure))|stealth (?:puzzle|game)"
        r"|(?:avoid|dodge|sneak past) (?:the )?guards (?:and|to) (?:get|find|collect) (?:the )?keys"
    ),
    "flight": (
        r"(?:fly|flying) through (?:the )?rings (?:on|over|above) (?:a |the )?(?:floating |rotating )?board"
        r"|(?:ring (?:flying|flight)|flight) (?:game|puzzle)"
        r"|(?:game|puzzle) (?:about|of) flying through rings"
    ),
    "tactics": r"turn based tactics|tactics (?:board )?(?:game|puzzle)|tactical (?:adventure|board game|puzzle)",
    "slide": (
        r"sliding puzzle|(?:ice|crate|box) (?:sliding|pushing) (?:game|puzzle)"
        r"|(?:slide|push|sliding|pushing) (?:the )?(?:crates|boxes) (?:on|across|over) (?:the )?ice"
    ),
}


def choose(text, game=None):
    """Flying, snow or a boat in an ordinary adventure should keep the island game."""
    if game is not None:
        if game not in GAMES:
            raise ValueError("Choose --game " + ", ".join(GAMES))
        return game
    words = re.sub(r"[^a-z0-9]+", " ", NAME.sub("", text.casefold())).strip()

    def mentions(pattern):
        for hit in re.finditer(r"\b(?:" + pattern + r")\b", words):
            if not re.search(
                r"\b(?:no|not|without|skip|instead of|except) (?:a |any |the )?$",
                words[: hit.start()],
            ):
                return True
        return False

    pocket = mentions("pocket worlds")
    found = {mode for mode, phrase in PHRASES.items() if mentions(phrase)}
    found.update(mode for mode, name in zip(MODES, NAMES, strict=True) if mentions(name.lower()))
    if "flightway" in found and not pocket and not mentions("flight puzzle"):
        found.discard("flight")
    if mentions(r"(?:arcade gallery|gallery of (?:five|5) (?:small |mini )?(?:arcade )?games)"):
        found.add("gallery")
    if pocket:
        found.update(mode for mode in MODES if mentions(mode))
        if has(words, "gallery|all (?:five|5) games") or not found:
            found.add("gallery")
    if found and "quest" not in found and has(words, "island (?:game|adventure) (?:with|and|plus)"):
        found.add("island")
    if len(found) > 1:
        raise ValueError(
            "Choose one starting game with --game " + " or --game ".join(sorted(found))
        )
    return next(iter(found), "island")


def amount(text, mode, override=None):
    text = NAME.sub("", text).casefold().replace("–", "-").replace("‑", "-")
    units = "levels?|missions?|stages?"
    if mode == "quest":
        units = "islands?|zones?"
        if re.search(r"\b(?:[0-9]+|"+"|".join(NUMBER)+r") (?:missions?|stages?)\b",text):
            raise ValueError("For a connected quest, specify 2 to 5 islands. Each has three missions.")
    if mode == "flightway":
        units += "|routes?|runs?|flights?"
    if mode=="depths":
        units+="|nights?|floors?"
    if mode != "island":
        units += "|holes?|courses?|boards?|rounds?"
    words = NUMBER + [
        "sixteen",
        "seventeen",
        "eighteen",
        "nineteen",
        "twenty",
        "thirty",
        "forty",
        "fifty",
        "sixty",
        "seventy",
        "eighty",
        "ninety",
        "hundred",
    ]
    counts = set()
    if mode == "gallery":
        units += "|games?"
    for m in re.finditer(
        r"\b([0-9]+|"
        + "|".join(words)
        + r")[ -]+(?:(?:rocky|grassy|frozen|floating|small|volcanic|tropical|increasingly|progressively|gradually|more|even|very|easy|difficult|hard|harder|challenging|tricky|trickier|short|haunted|spooky|themed|miniature|mini ?golf|golf|racing|race|puzzle|arcade)[ -]+){0,5}(?:"
        + units
        + r")\b",
        text,
        re.IGNORECASE,
    ):
        token = m[1]
        if re.search(
            r"(?:(?:^|\s)-|\d[.-]|\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)[ -])$",
            text[: m.start()],
            re.IGNORECASE,
        ):
            raise ValueError("Use one whole number between 1 and 15 for the game length")
        n = int(token) if token.isnumeric() else words.index(token)
        if mode == "gallery":
            if m[0].endswith((" game", " games", "-game", "-games")):
                if n != 5:
                    raise ValueError("The gallery includes all five games. Choose --game for one.")
                continue
            if re.match(r" (?:each|per game)\b", text[m.end() :]):
                n *= 5
        counts.add(n)
    if override is not None:
        counts.add(override)
    if len(counts) > 1:
        raise ValueError(
            "The requested lengths disagree. Give the total once or match --missions."
        )
    n = next(iter(counts), None)
    if n is not None:
        if mode=="quest" and not 2<=n<=5:
            raise ValueError("Choose 2 to 5 islands for a connected quest.")
        if mode=="flightway" and not 1<=n<=6:
            raise ValueError("Choose 1 to 6 routes for a flight game.")
        if mode=="depths" and not 1<=n<=5:
            raise ValueError("Choose 1 to 5 nights for a dungeon.")
        if mode == "race" and n != 3:
            raise ValueError("A boat race uses exactly 3 courses. Try a three-course race.")
        if mode == "gallery" and n != 15:
            raise ValueError(
                "The gallery has 15 stages, three per game. Choose one game for a shorter set."
            )
        if mode in MODES and not 1 <= n <= 15:
            raise ValueError("Choose 1 to 15 stages for a Pocket Worlds game.")
    return n


def plan(args):
    text = " ".join(args.premise.split())
    if not text or len(text) > 1200:
        raise ValueError("Describe the game in 1–1200 characters")
    mode = choose(text, args.game)
    n = amount(text, mode, args.missions)
    seed = args.seed
    if seed is not None and mode in {"island", "race"}:
        try:
            seed = int(seed)
        except ValueError as exc:
            raise ValueError(f"Use an integer for --seed with --game {mode}") from exc
    if mode == "island":
        brief = parse(text, args.title, seed, n, args.arc, args.pace)
        terrain = getattr(args,"terrain",None)
        if not terrain and has(NAME.sub("", text),"highlands|rolling hills|grassy slopes") and not has(text,"no highlands|without (?:the )?highlands"):
            terrain = "highlands"
        if terrain:
            if terrain != "terraced" and brief["arc"] == "rail":
                raise ValueError("The rail template needs terraced city blocks. Try --arc garden for slopes.")
            brief["terrain"]=terrain
        return mode, args.out or Path(brief["title"].title().replace(" ", "-")), brief
    if mode in ("quest","flightway"):
        import fieldguide
        return fieldguide.plan(mode,text,seed,args,n,NAME.search(text))
    if mode=="depths":
        if args.arc or args.pace or getattr(args,"terrain",None):
            raise ValueError("Island arcs, terrain choices and pacing don't apply to a dungeon.")
        from depths.layout import generate
        label=NAME.search(text)
        title=args.title if args.title is not None else label[1] if label else "MOTHLIGHT"
        if seed is None:
            seed=sha256(text.casefold().encode()).hexdigest()[:12]
        if not str(seed).strip():
            raise ValueError("Choose a word or number for --seed")
        spec=generate(str(seed),title,n or 3)
        if has(NAME.sub("",text),"silent|no sound|mute|no music|effects only"):
            raise ValueError("Use depths --maps-only and set music to off or effects on each night.")
        return mode,args.out or Path(spec["title"].title().replace(" ","-")),dict(
            premise=text,game=mode,seed=str(seed),title=spec["title"],missions=n or 3,maps_only=args.maps_only)
    unsupported = [
        f"--{key.replace('_', '-')}"
        for key in ("arc", "pace", "maps_only")
        if getattr(args, key) not in (None, False)
    ]
    if getattr(args,"terrain",None):
        unsupported.append("--terrain")
    if unsupported:
        raise ValueError(
            f"{', '.join(unsupported)} only works with --game island. Remove it for {mode}."
        )
    label = NAME.search(text)
    title = args.title if args.title is not None else label[1] if label else None
    from cabinet.places import PLACES, requested
    place = requested(NAME.sub("",text)) if mode in MODES else None
    if place and title is None:
        title = PLACES[place][0]
    folder = FOLDERS[mode]
    if title is not None:
        if mode not in MODES:
            raise ValueError(
                f"The {mode} template has a fixed title. Remove the name or choose a single board game."
            )
        from arcade import board_title

        title = board_title(title)
        folder = title.title().replace(" ", "-")
    if has(text, "silent|no sound|mute|quiet game|no music|effects only"):
        raise ValueError(
            f"The {mode} template starts with music. Remove that instruction and use revise --focus effects for effects only."
        )
    if seed is None:
        seed = int.from_bytes(sha256(text.casefold().encode()).digest()[:4], "big")
    if isinstance(seed, str) and not seed.strip():
        raise ValueError("Choose a word or number for --seed")
    return (
        mode,
        args.out or Path(folder),
        {
            "premise": text,
            "game": mode,
            **({"place":place} if place else {}),
            **({"title": title} if title is not None else {}),
            "missions": n or (15 if mode == "gallery" else 3),
            "seed": seed,
        },
    )


def launch(mode, folder, brief):
    import fieldwork

    if folder.exists():
        raise FileExistsError(f"Choose a fresh folder. {folder} exists")
    count = brief["missions"]
    seed = brief["seed"]
    if mode in ("quest","flightway"):
        import fieldguide
        return fieldguide.create(folder,brief)
    print(
        f"Local template · {mode} · {count} {'courses' if mode == 'race' else 'nights' if mode=='depths' else 'stages'} · seed {seed}",
        flush=True,
    )
    if mode=="depths":
        import depths
        rom = depths.run(Namespace(cmd="depths",folder=folder,seed=seed,count=count,
                             title=brief["title"],maps_only=brief["maps_only"],no_play=False))
        fieldwork.write(folder / "prompt.json", brief)
        if rom is not None:
            print("Review", fieldwork.review(rom, rom.parent / "design").resolve())
        return
    if mode == "race":
        from channel.build import run

        run(Namespace(cmd="race", folder=folder, seed=seed))
    else:
        import arcade

        flags = ["gallery"] if mode == "gallery" else ["new", mode, "--count", str(count)]
        if "place" in brief:
            flags.extend(["--place",brief["place"]])
        if "title" in brief:
            flags.extend(["--title", brief["title"]])
        flags.extend([f"--seed={seed}", f"--out={folder}"])
        arcade.run(arcade.parser().parse_args(flags))
        print("Editor", (folder / "Boards.html").resolve())
    fieldwork.write(folder / "prompt.json", brief)
    rom = fieldwork.resolve(folder)
    print("Review", fieldwork.review(rom, rom.parent / "design").resolve())
