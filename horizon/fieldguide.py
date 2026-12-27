"""Handle connected quests and flight courses in a local design brief."""

import re
from hashlib import sha256
from pathlib import Path
from argparse import Namespace

from pitch import has


def plan(mode, text, seed, args, count, name):
    quest = mode == "quest"
    clean = text.replace(name[0], "") if name else text
    rescue = (not quest and has(clean.casefold(), "rescue|airlift")
              and not has(clean.casefold(), "no rescue|without rescue|no airlift|without airlift"))
    if args.pace or args.arc:
        raise ValueError("Use --game island to choose an arc or pace")
    terrain = getattr(args, "terrain", None)
    if terrain and not quest:
        raise ValueError("Terrain choices apply to islands")
    title = (
        args.title
        if args.title is not None
        else name[1]
        if name
        else "KITEFALL"
        if quest
        else "AIRLIFT"
        if rescue
        else "FLIGHTWAY"
    )
    title = title.strip().upper()
    number = int.from_bytes(sha256(text.casefold().encode()).digest()[:4], "big")
    if seed is None:
        seed = number
    if not str(seed).strip():
        raise ValueError("Choose a seed")
    units = count or (5 if quest else 3)
    if quest:
        if not re.fullmatch("[A-Z1-5 ]{1,16}", title):
            raise ValueError(
                "Use 1 to 16 letters, spaces and the digits 1 to 5 in your title"
            )
        seed = int(seed)
        if (
            not terrain
            and has(clean.casefold(), "highlands|grassy slopes|rolling hills")
            and not has(clean.casefold(), "no highlands|without highlands")
        ):
            terrain = "highlands"
    elif not re.fullmatch("[A-Z0-9 ]{1,15}", title):
        raise ValueError("Choose 1 to 15 letters, digits or spaces for Flightway")
    sound = (
        "off"
        if has(clean.casefold(), "silent|no sound|mute")
        else "effects"
        if has(clean.casefold(), "no music|effects only")
        else None
    )
    brief = dict(
        premise=text,
        game=mode,
        title=title,
        seed=seed,
        missions=units * 3 if quest else units,
        count=units,
        maps_only=args.maps_only,
        terrain=terrain,
        music=sound,
    )
    if rescue:
        brief["mission"] = "rescue"
    return mode, args.out or Path("-".join(title.title().split())), brief


def route_plan(brief):
    from firmament.routes import check, generate

    rescue = brief.get("mission") == "rescue"
    if rescue:
        from firmament.rescue import flight as check, generate
    spec = generate(str(brief["seed"]), brief["title"])
    count = brief["count"]
    if count > 3:
        more = generate(str(brief["seed"]) + " return", brief["title"])
        for i, route in enumerate(more["routes"]):
            route["name"] = ("WIND LINE", "COPPER ROAD", "POLAR LIGHT")[i]
            if rescue:
                route["rescues"].reverse()
            else:
                route["gates"].reverse()
                route["need"] = min(len(route["gates"]), route["need"] + 2)
            spec["routes"].append(route)
    spec["routes"] = spec["routes"][:count]
    if brief["music"]:
        for route in spec["routes"]:
            route["music"] = brief["music"]
    check(spec)
    return spec


def create(folder, brief):
    from fieldwork import write, review

    if brief["game"] == "quest":
        from workshop import compile_game, HERE
        import maker, quest, json

        maps = folder / "maps"
        maker.make(
            maps,
            brief["seed"],
            brief["title"],
            brief["count"],
            terrain=brief["terrain"],
        )
        quest.dress(maps)
        if brief["music"]:
            for path in maps.rglob("[1-5].json"):
                item = json.loads(path.read_bytes())
                item["music"] = brief["music"]
                write(path, item)
        print("Quest maps", maps.resolve())
        write(folder / "prompt.json", brief)
        if brief["maps_only"]:
            return
        rom = compile_game(maps, folder / "builds", HERE / "island-runtime.json", True)
    else:
        import firmament

        spec = route_plan(brief)
        folder.mkdir(exist_ok=False, parents=True)
        source = folder / ("rescue.json" if spec.get("mission") == "rescue" else "flightway.json")
        write(source, spec)
        write(folder / "prompt.json", brief)
        print("Flight plan", source.resolve())
        if brief["maps_only"]:
            return
        rom = firmament.run(
            Namespace(cmd="flightway-build", folder=folder, no_play=False)
        )
    print("Review", review(rom, rom.parent / "design").resolve())
