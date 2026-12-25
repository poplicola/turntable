"""Build a five-island, 4 MiB cartridge from editable Turntable maps."""

import sky
import base64, json, hashlib
from pathlib import Path
from orbit128.cartridge import BANK as B, DATA_SIZE, NOTICE
from orbit128 import world, cinema, kernel
from bank import prepare, poses, remap, anchors, tail_offset

HERE = Path(__file__).parent.resolve()


def frame(blob, slot, w, *, lookup=None):
    """Decode the camera representation to ordinary CGB patterns and maps."""
    if slot >= 192:
        off = B * 43 + (slot - 192) * 8192
        return blob[off : off + DATA_SIZE]
    z = 0 if slot < 128 else (slot - 96) // 32
    quarter = 8 if z else 32
    idx = 4 if slot % 2 else (slot // quarter) % 4
    ink = blob[42 * B + 15872 : 42 * B + 15936]
    if z == 2:
        j = slot - 160
        off = j * B + 14336
        src = blob[off : off + 2035]
        ext = tail_offset(j)
        di = 42 * B + 2816 * idx
        return (
            src[:336]
            + blob[ext : ext + 688]
            + blob[di : di + 2816]
            + bytes(128)
            + src[336:848]
            + bytes(384)
            + src[848:1360]
            + bytes(256)
            + src[1360:1810]
            + ink
            + src[1810:]
        )
    start = slot // 4 * B + (slot % 4) * (4096 if z else 3584)
    di = (40 + z) * B + 2304 * idx
    prefix = (
        blob[start : start + 1536]
        + blob[di : di + 2304]
        + blob[start + 1536 : start + 3328]
    )
    if z:
        return prefix + blob[start + 3328 : start + 4067]
    if lookup is None:
        table = anchors(w)[0]
    else:
        table = sorted(
            (i for i, k in enumerate(lookup) if k != 255), key=lookup.__getitem__
        )
        if len(table) > 85 or any(lookup[i] != j for j, i in enumerate(table)):
            raise ValueError("Invalid ground anchor order")
    xy = bytearray(450)
    sprites = bytearray(225)
    for j, cell in enumerate(table):
        at = start + 3328 + j * 2
        xy[cell * 2 : cell * 2 + 2] = blob[at : at + 2]
        sprites[cell] = blob[start + 3498 + j]
    return prefix + xy + ink + sprites


def film(w, data):
    if not w["cinema"]["shots"]:
        return cinema.program(w, [])
    ordered = list(poses(True)) + (cinema.dive(w) if w["cinema"].get("dive") else [])
    by_pose = {key: frame(data, i, w) for i, key in enumerate(ordered)}
    # The path needs only actual opening angles, not unused Sky and Survey projections.
    return cinema.program(w, [by_pose.get(p, b"") for p in cinema.lenses(w)])


def extra(w, options):
    if "storm" in options:
        event = options["storm"]
        return bytes(
            [1, event["period"], *[4 if v == "L" else 8 for v in event["altitudes"]]]
        ).ljust(63, b"\0")
    spec = options.get("wyrm")
    if not spec:
        return bytes(63)
    sequence = spec["directions"]
    times = spec["frames"]
    if (
        not 2 <= len(sequence) <= 5
        or len(sequence) != len(times)
        or not set(sequence) <= set("NESW")
        or any(type(t) != int or not 90 <= t <= 255 for t in times)
    ):
        raise ValueError(
            "Choose 2..5 compass targets and a deadline of 90..255 frames per target"
        )
    if w.get("seconds") or w.get("frequency"):
        raise ValueError("The duel replaces the radio and clock")
    angles = bytes("NESW".index(c) for c in sequence)
    return (
        bytes([2, len(sequence)])
        + angles.ljust(5, b"\0")
        + bytes([52, 108, 172, 116])
        + bytes(times).ljust(5, b"\0")
        + bytes([112])
    ).ljust(63, b"\0")


def moonlit(inks):
    # Preserve the HUD palette and separate highlights from deep water.
    out = bytearray()
    for i in range(0, 56, 2):
        c = int.from_bytes(inks[i : i + 2], "little")
        r, g, b = c & 31, c >> 5 & 31, c >> 10 & 31
        light = (r * 3 + g * 6 + b) // 10
        r, g, b = (
            min(31, r * 4 // 7 + light // 5),
            min(31, g * 2 // 3 + light // 6),
            min(31, b * 2 // 3 + light // 3 + 4),
        )
        out += (r + (g << 5) + (b << 10)).to_bytes(2, "little")
    return bytes(out) + inks[56:]


def check_pair(w, alt):
    # A second trip can change objectives anywhere on the same walkable surface.
    shape = lambda level: world.cells(level).translate(str.maketrans(".@*>", "===="))
    if shape(w) != shape(alt):
        raise ValueError("Night paths must match the day terrain")
    for field in (
        "bridges",
        "heights",
        "crossings",
        "tides",
        "art",
        "hero",
        "item",
        "scenery",
        "theme",
        "views",
        "camera",
        "tram",
        "inkSets",
        "colors",
        "cutaway",
        "framing",
        "reflections",
        "terrain",
    ):
        if w.get(field) != alt.get(field):
            raise ValueError(f"Night terrain must retain {field}")
    if alt["cinema"]["shots"]:
        raise ValueError("Only the first day supports an opening")


def itinerary(w):
    """Put the first efficient pickup first. Preserve strict sequence order."""
    goals = world.targets(w)
    if w["rule"] == "sequence":
        return goals
    order = []
    carrying = False
    for step in world.route(w):
        at = step["cell"]
        if at == goals[-1]:
            carrying = False
        if not carrying and at in goals[:-1] and at not in order:
            order.append(at)
            carrying = w["rule"] == "ferry"
    if len(order) + 1 != len(goals):
        raise ValueError("Incomplete pickup route")
    return order + [goals[-1]]


def mission(w, f, binary, night=False):
    record = kernel.configuration(w, itinerary(w)) + f[9:10] + f[12:237]
    if "storm" in w.get("encounter", {}):
        terrain = world.cells(w)
        record = record[:992] + bytes(2 if ch in ".=@*>" else 0 for ch in terrain)
    record += extra(w, w.get("encounter", {}))
    medal = ["", "land", "three_turns", "shortest", "calm", "perfect"].index(
        w.get("medal", "")
    )
    budget = len(world.route(w)) if medal == 3 else 0
    if budget > 254:
        raise ValueError("Shortest route exceeds the step counter")
    record = record[:1234] + bytes([medal, budget]) + record[1236:]
    assert len(record) == 1280
    record += anchors(w)[1] + b"\0" + binary[42 * B + 15872 : 42 * B + 15936]
    record = record[:1240] + f[-3:] + bytes([f[8] & 1]) + record[1244:]
    tides = bytes(15 * t["z"] + t["x"] for t in w.get("tides", []))
    if len(tides) > 28:
        raise ValueError("Use at most 28 tide tiles")
    record = record[:1244] + bytes([len(tides)]) + tides + record[1245 + len(tides) :]
    tram = world.cable(w)
    if tram:
        record = (
            record[:1274]
            + bytes([tram[0], tram[-1], tram[1], tram[-2], len(tram) - 1, 0])
            + record[1280:]
        )
    if night:
        record = record[:1506] + moonlit(record[1506:])
    ground = list(world.cells(w))
    for i in tram[1:-1]:
        ground[i] = "~"
    record += "".join(ground).encode("ascii")
    return record


def inspect_campaign(boards):
    """Check every input, including the optional second voyage, before rendering."""
    from navigator import audit

    if not 2 <= len(boards) <= 5:
        raise ValueError("Choose two to five islands")
    night = [p.parent / "night" / p.name for p in boards]
    supplied = set((boards[0].parent / "night").glob("*.json"))
    if not supplied:
        night = []
    elif set(night) != supplied:
        raise ValueError(
            "Provide one night file for every day island with the same filename"
        )
    details = []
    maps = []
    for i, source in enumerate(boards + night):
        try:
            w = world.load(source)
            cine = w.get("cinema", {})
            if w["views"] != 128 or w["camera"] != "perspective" or not cine:
                raise ValueError("Use 128 views, perspective and a cinema object")
            if cine.get("orbit"):
                raise ValueError("Use a ground circle or a sky dive instead of orbit")
            shots = cine.get("shots", [])
            if shots and (i or shots[0]["lens"] != 0):
                raise ValueError(
                    "Only the first island supports a movie. Start it at ground level"
                )
            table, _ = anchors(w)
            for shot in shots:
                if shot.get("circle") and shot["lens"]:
                    raise ValueError(
                        "Record circles at ground level. End at lens 2 for a dive"
                    )
                if 15 * shot["z"] + shot["x"] not in table:
                    raise ValueError("Anchor the camera over a walkable tile")
            if i and any(maps[0].get(k) != w.get(k) for k in ("hero", "item", "art")):
                raise ValueError(
                    "The hero, item and custom sprite sheet are shared across the campaign"
                )
            if any(ch in "06789" for ch in w["title"]):
                raise ValueError("Island labels support A to Z and 1 to 5")
            event = w.get("encounter", {})
            if "wyrm" in event:
                spec = event["wyrm"]
                if (
                    not isinstance(spec, dict)
                    or set(spec) != {"directions", "frames"}
                    or not isinstance(spec["directions"], str)
                    or not isinstance(spec["frames"], list)
                ):
                    raise ValueError(
                        "A wyrm needs directions and a list of frame deadlines"
                    )
                if w.get("patrol") or w.get("cinema", {}).get("flight") is not None:
                    raise ValueError(
                        "The Wyrm arena needs a walking approach without a patrol"
                    )
            if event and w.get("medal") not in (
                None,
                "",
                "perfect" if "wyrm" in event else "calm",
            ):
                raise ValueError("Use calm for a storm or perfect for the Wyrm")
            if w.get("seconds") and w.get("story", {}).get("intro"):
                raise ValueError(
                    "A timer shares the story prompt. Omit the intro for a timed stage"
                )
            extra(w, event)
            if i >= len(boards):
                check_pair(maps[i - len(boards)], w)
            details.append(
                dict(
                    voyage="night" if i >= len(boards) else "day",
                    file=source.name,
                    **audit(w),
                )
            )
            maps.append(w)
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            raise ValueError(f"{source}: {exc}") from exc
    trials = [p.parent / "sky" / p.name for p in boards]
    available = set((boards[0].parent / "sky").glob("*.json"))
    if available:
        if not night or available != set(trials):
            raise ValueError(
                "Sky Trials require day, night and sky files with matching names"
            )
        for i, src in enumerate(trials):
            detail = sky.describe(sky.read(src, maps[i]), maps[i])
            details.append(dict(voyage="sky", file=src.name, **detail))
    return night, details


def verify_header(rom):
    if (
        len(rom) not in (128 * B, 256 * B)
        or rom[323] != 192
        or rom[327:330] != bytes([27, 6 if len(rom) == 128 * B else 7, 2])
    ):
        raise ValueError(
            "Expected a 2 or 4 MiB CGB cartridge with 8 KiB of battery RAM"
        )
    if rom[333] != (-sum(rom[308:333]) - 25) & 255:
        raise ValueError("Header checksum mismatch")
    if int.from_bytes(rom[334:336], "big") != (sum(rom) - sum(rom[334:336])) & 65535:
        raise ValueError("Cartridge checksum mismatch")


def build(boards, template, cache):
    night, details = inspect_campaign(boards)
    trials = [d["course"] for d in details if d["voyage"] == "sky"]
    rom = bytearray(256 * B)
    core = json.loads(template.read_text())
    compact = len(boards) == 2
    if compact:
        core = core["compact"]
    if core["runtime"] != kernel.runtime_sha():
        raise ValueError("Relink the C runtime")
    page = bytearray(kernel.base_page(core, 128, family="pocket"))
    page[page.index(b"TTRUN128") + 9] = len(boards)
    driver = bytearray(kernel.director(core, 128, family="pocket"))
    worlds = [world.load(source) for source in boards]
    pages = prepare(worlds, cache)
    for i, w in enumerate(worlds):
        binary = pages[i].read_bytes()
        start = (1 + 47 * i) * B
        rom[start : start + 47 * B] = binary[: 47 * B]
        f = film(w, binary)
        if i == 0:
            lights = cinema.lighting(w, frame(binary, 0, w))
            if lights:
                offset = 253 * B + 5 * 2048
                rom[offset : offset + len(lights)] = lights
            art = page.index(kernel.ART_MAGIC)
            page[art : art + kernel.ART_SIZE] = kernel.art_bytes(w)
            off = driver.index(cinema.MAGIC)
            driver[off : off + cinema.SIZE] = f
            rom[236 * B : 249 * B] = binary[47 * B :]
            for j in (0, 1):
                offset = B * 249 + j * 8192
                rom[offset : offset + DATA_SIZE] = remap(
                    frame(binary, 192 + 4 * j, w), 0
                )
        record = mission(w, f, binary)
        if night:
            remix = world.load(night[i])
            check_pair(w, remix)
            alt = mission(remix, film(remix, binary), binary, True)
            offset = 255 * B + 2048 * (i + 1)
            rom[offset : offset + len(alt)] = alt
        if trials:
            assert len(record) == 1795
            record += sky.overlay(trials[i], record[1506:1570])
        start = 253 * B + i * 2048
        rom[start : start + len(record)] = record
    for n, block in core["aux"].items():
        rom[int(n) * B : (int(n) + 1) * B] = base64.b64decode(block)
    from chart import adapt

    adapt(rom, B, [world.load(path).get("scenery") for path in boards])
    # The lookout reads the original mission palettes directly. The byte
    # after the dawn keys tells it which voyages exist on this cartridge.
    rom[253 * B + 0x2C00] = 2 if trials else int(bool(night))
    at = rom.index(b"TTATLAS0", 250 * B, 251 * B) + 8
    rom[at + 180] = 2 if trials else int(bool(night))
    save = hashlib.sha256()
    for mode, levels in enumerate((boards, night)):
        for j, source in enumerate(levels):
            w = world.load(source)
            save.update(json.dumps(w, sort_keys=True, separators=(",", ":")).encode())
            label = w["title"].encode("ascii")
            if any(n in label for n in b"06789"):
                raise ValueError("Use the HUD alphabet for island titles")
            start = at + 90 * mode
            rom[start + 17 * j : start + 17 * (j + 1)] = label.ljust(17, b"\0")
            rom[start + 85 + j] = rom[
                (255 * B + 2048 if mode else 253 * B) + j * 2048 + 1234
            ]
    if trials:
        save.update(json.dumps(trials, sort_keys=True).encode())
    version = rom.index(b"TIDES001", 250 * B, 251 * B)
    rom[version : version + 8] = save.digest()[:8]
    rom[:B] = page
    rom[254 * B : 255 * B] = driver
    rom[-B : -B + len(NOTICE)] = NOTICE
    rom[308:323] = world.load(boards[0])["title"][:15].encode("ascii").ljust(15, b"\0")
    rom[333] = (-sum(rom[308:333]) - 25) & 255
    # Assembly uses logical bank numbers for both layouts. Preserve the
    # first 108 banks, then slide the linked tail down by exactly 128.
    if compact:
        if any(rom[108 * B : 236 * B]):
            raise ValueError("Compact bank collision")
        rom = rom[: 108 * B] + rom[236 * B :]
    assert len(rom) == (128 if compact else 256) * B and rom[328] == (
        6 if compact else 7
    )
    rom[334:336] = (sum(rom[:334] + rom[336:]) & 65535).to_bytes(2, "big")
    verify_header(rom)
    return rom
