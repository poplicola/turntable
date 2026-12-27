"""Build a five-island, 4 MiB cartridge from editable Turntable maps."""

import sky
import base64, json, hashlib
from pathlib import Path

import numpy as np

from orbit128.cartridge import BANK as B, DATA_SIZE, NOTICE
from orbit128 import world, cinema, kernel
from bank import (
    DIRECT_ANCHORS,
    GROUND_ANCHORS,
    INLINE_ANCHORS,
    TRACK_START,
    anchors,
    atomic_write,
    cached,
    key,
    poses,
    prepare,
    remap,
    tail_offset,
    track_offset,
)

HERE = Path(__file__).parent.resolve()

# Every upper lens on a single-island cart gets 32 banks. Choose 64
# complete pages or 128 packed ones independently, using the same bytes.
FINE_TAG = b"TTUPPER5"
FINE_AT = 32 * B + 8180
FINE_BANKS = 103


def fine_key(w):
    # Each integer upper lens covers its whole frame. A film edit can
    # change the Ground window or the descent without moving these tiles.
    # Keep its lighting, which does change the panorama.
    scene = {**w, "cinema": {"light": w["cinema"].get("light")}}
    return hashlib.sha256(FINE_TAG + key(scene, True).encode()).hexdigest()


def cropped_sky(blob, base=0):
    """Moving Sky views use 16 visible rows on the newer solo cartridges."""
    at = base + FINE_AT
    return blob[at : at + 8] == FINE_TAG


def upper_counts(blob, base=0):
    at = base + FINE_AT
    if blob[at : at + 8] in (FINE_TAG, b"TTUPPER4"):
        steps = blob[at + 8 : at + 10]
        if len(steps) != 2 or not all(s in (1, 2) for s in steps):
            raise ValueError("Invalid upper camera steps")
        return tuple(128 // s for s in steps)
    at = base + 32 * B
    if blob[at + DATA_SIZE : at + DATA_SIZE + 8] == b"TTUPPER1":
        return 64, 64
    return 32, 32


def choose_views(w, lens):
    from collections import Counter
    import numpy as np
    from orbit128 import pack

    # Keep an exact full-page fallback at every second angle. A packed
    # turn streams 112 patterns in Survey or 128 in Sky, and keeps
    # the remaining patterns in a shared dictionary.
    prefix = 128 if lens == 2 else 112
    offset = lens * 128
    data, frames, stats = ([None] * (offset + 128) for _ in range(3))
    originals, patterns = [], []
    mask = np.ones((28, 32), dtype=bool)
    mask[4:20, 6:26] = False
    for parity in (0, 1):
        for angle in range(parity, 128, 2):
            page, picture, summary = pack.pack_view(w, angle, lens)
            if not parity:
                originals.append(page)
            if angle % 32:
                if lens == 2:
                    # Sky always shows the same 20 x 16 tiles. Ignore the
                    # rest only on moving pages, never during a movie pan.
                    page = bytearray(page)
                    for a in (3840, 4736):
                        cells = np.frombuffer(page, np.uint8, 896, a).reshape(28, 32)
                        cells[mask] = page[a]
                    page = bytes(page)
                tiles = [page[a : a + 16] for a in range(0, 3840, 16)]
                patterns.append({tiles[k ^ 128] for k in page[3840:4736]})
            i = offset + angle
            data[i], frames[i], stats[i] = page, picture, summary
        if not parity:
            counts = Counter(tile for view in patterns for tile in view)
            common = set(sorted(counts, key=lambda t: (-counts[t], t))[: 240 - prefix])
            # Skip the second pass on very dense maps.
            if max(len(view - common) for view in patterns) > prefix + 32:
                return originals

    packed, packed_frames = pack.smooth_turns(
        w,
        data,
        frames,
        stats,
        starts=(offset,),
        count=128,
        prefix=prefix,
        share=True,
    )
    errors = []
    for i in range(offset, offset + 128):
        a, b = frames[i][0], packed_frames[i][0]
        changed = (np.asarray(a) != np.asarray(b)).any(axis=2)
        if lens == 2:
            changed = changed[4 * 8 : 20 * 8, 6 * 8 : 26 * 8]
        errors.append(int(changed.sum()))
    # Limit the visible difference from full pages to one 8x8 tile
    # worth of pixels in any view and half that on average.
    return originals if max(errors) > 64 or sum(errors) > 128 * 32 else packed[offset:]


def fine_lenses(w, folder):
    fingerprint = fine_key(w)
    saved = cached(folder, fingerprint)
    if saved and saved.stat().st_size == 66 * B:
        return saved.read_bytes()
    pages = bytearray(66 * B)
    steps = []
    for lens in (1, 2):
        views = choose_views(w, lens)
        base = (lens - 1) * 32 * B
        steps.append(128 // len(views))
        if len(views) == 64:
            for i, page in enumerate(views):
                at = base + i * 8192
                pages[at : at + DATA_SIZE] = remap(page, i & 1)
            continue
        for angle, page in enumerate(views):
            at = base + angle * 4096
            if lens == 2 and angle % 32:
                # The Sky viewport starts at row four. Keep only the
                # visible map rows plus padding needed to align attributes.
                visual = page[:2048] + page[3968:4608]
            else:
                visual = page[:1792] + page[3840:4736]
            stored = bytearray(visual + page[4736:6082] + page[6146:6149])
            for actor, tile in enumerate(page[6149:]):
                code, remainder = divmod(tile, 14)
                if remainder or code > 8:
                    raise ValueError("Invalid upper sprite base")
                for bit in range(4):
                    pos = 2688 + 4 * actor + bit
                    stored[pos] = (stored[pos] & 239) | ((code >> (3 - bit) & 1) << 4)
            assert len(stored) == 4037
            pages[at : at + 4037] = stored
        for group, angle in enumerate((0, 32, 64, 96, 1)):
            at = (63 + lens) * B + group * 2304
            pages[at : at + 2304] = views[angle][1536:3840]
    pages[8180:8190] = FINE_TAG + bytes(steps)
    assert len(pages) == 66 * B
    path = folder / f"{fingerprint}.bin"
    report = dict(
        key=fingerprint, bytes=len(pages), sha256=hashlib.sha256(pages).hexdigest()
    )
    atomic_write(path, pages)
    atomic_write(path.with_suffix(".json"), (json.dumps(report) + "\n").encode())
    return pages


def frame(blob, slot, w, *, lookup=None):
    """Decode the camera representation to ordinary CGB patterns and maps."""
    upper = upper_counts(blob) if slot >= 128 else (32, 32)
    if upper != (32, 32) and 128 <= slot < 128 + sum(upper):
        if len(blob) < FINE_BANKS * B:
            raise ValueError("Incomplete single-island camera archive")
        sky = int(slot >= 128 + upper[0])
        step = 128 // upper[sky]
        view = sky * 128 + (slot - 128 - sky * upper[0]) * step
        off = (32 if view < 32 else 39) * B + view * 4096
        if step == 2:
            return blob[off : off + DATA_SIZE]
        idx = 4 if view % 32 else (view >> 5) & 3
        shared = (41 + (view >> 7)) * B + idx * 2304
        actors = bytearray(blob[off + 4034 : off + 4037])
        attrs = bytearray(blob[off + 2688 : off + 3584])
        for p in range(0, 888, 4):
            code = 0
            for i in range(p, p + 4):
                code = (code << 1) | (attrs[i] >> 4 & 1)
                attrs[i] &= 239
            if code > 8:
                raise ValueError("Invalid upper sprite base")
            actors.append(14 * code)
        if sky and view % 32 and cropped_sky(blob):
            cut = 2048
            cells = blob[off + cut : off + 2688]
            cells = cells[:1] * 128 + cells + cells[:1] * 128
        else:
            cut = 1792
            cells = blob[off + cut : off + 2688]
        return (
            blob[off : off + cut]
            + blob[shared + cut - 1536 : shared + 2304]
            + cells
            + attrs
            + blob[off + 3584 : off + 4034]
            + blob[42 * B + 15872 : 42 * B + 15936]
            + actors
        )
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
    extra = blob[start + 3583] if not z and slot % 32 else 0
    if extra > 16 or extra % 4:
        raise ValueError("Invalid ground tile count")
    cut = 1536 + 16 * extra
    rows = 896 - extra * 8
    end = start + cut
    # Ignored attribute bit 4 in cell 1 marks bank 1 as the common
    # dictionary for an even ground frame. Older maps leave it cleared.
    if not z and slot % 32 and blob[end + rows + 1] & 16:
        di = 40 * B + 2304 * 4
    pad = bytes(896 - rows)
    prefix = (
        blob[start:end] + blob[di + 16 * extra:di + 2304]
        + blob[end:end + rows] + pad + blob[end + rows:start + 3328] + pad
    )
    if z:
        return prefix + blob[start + 3328 : start + 4067]
    if lookup is None:
        table = anchors(w)[0]
    else:
        table = sorted((i for i, k in enumerate(lookup) if k != 255), key=lookup.__getitem__)
        if len(table) > GROUND_ANCHORS or any(lookup[i] != j for j, i in enumerate(table)):
            raise ValueError("Invalid ground anchor order")
    wide = len(table) > INLINE_ANCHORS
    dense = len(table) > DIRECT_ANCHORS
    if wide:
        prefix = bytearray(prefix)
    xy = bytearray(450)
    sprites = bytearray(225)
    for j, cell in enumerate(table):
        if dense and j >= TRACK_START:
            at = track_offset(slot, j)
            x, y = blob[at : at + 2]
            for k in range(slot & 3):
                step = blob[at + 2 + k]
                x += (step >> 4) - 10
                y += (step & 15) - 8
            xy[2 * cell : 2 * cell + 2] = bytes((x, y))
        else:
            at = start + 3328 + j * 2
            xy[cell * 2 : cell * 2 + 2] = blob[at : at + 2]
        if wide and j >= 3:
            pos = 4736 + rows - (768 if dense else 512) + j * 4
            code = 0
            for bit in range(4):
                code = (code << 1) | (prefix[pos + bit] >> 4 & 1)
                prefix[pos + bit] &= 239
            if code > 8:
                raise ValueError("Invalid ground sprite base")
            sprites[cell] = 14 * code
        else:
            sprites[cell] = blob[start + (3580 if wide else 3498) + j]
    return bytes(prefix) + xy + ink + sprites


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
        return bytes([1, event["period"], *[4 if v == "L" else 8 for v in event["altitudes"]]]).ljust(
            63, b"\0"
        )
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
        raise ValueError("Choose 2..5 compass targets and a deadline of 90..255 frames per target")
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
        "shading",
        "waterfalls",
        "water_motion",
        "landmarks",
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
    medal = ["", "land", "three_turns", "shortest", "calm", "perfect"].index(w.get("medal", ""))
    budget = len(world.route(w)) if medal == 3 else 0
    if budget > 254:
        raise ValueError("Shortest route exceeds the step counter")
    record = record[:1234] + bytes([medal, budget]) + record[1236:]
    assert len(record) == 1280
    table, lookup = anchors(w)
    # Byte 1505 selects inline actors, packed actors, or packed actors
    # with shared four-heading tracks. The first two layouts are unchanged.
    mode = 2 if len(table) > DIRECT_ANCHORS else int(len(table) > INLINE_ANCHORS)
    record += lookup + bytes([mode]) + binary[42 * B + 15872 : 42 * B + 15936]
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


def shared_sheet(w):
    return {key:rows for key,rows in w.get("art",{}).items() if key!="wing"}


def with_wing(worlds):
    # Only flight levels name the optional wing. The graphics still live
    # in the game's shared page alongside the hero and item.
    sheet = shared_sheet(worlds[0])
    for w in worlds:
        wing=w.get("art",{}).get("wing")
        if wing:
            if sheet.setdefault("wing",wing)!=wing:
                raise ValueError("Choose the same wing drawing on every flight level")
    return dict(worlds[0],art=sheet)


def inspect_campaign(boards):
    """Check every input, including the optional second voyage, before rendering."""
    from navigator import audit

    if not 1 <= len(boards) <= 5:
        raise ValueError("Choose one to five islands")
    night = [p.parent / "night" / p.name for p in boards]
    supplied = set((boards[0].parent / "night").glob("*.json"))
    if not supplied:
        night = []
    elif set(night) != supplied:
        raise ValueError("Provide one night file for every day island with the same filename")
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
                raise ValueError("Only the first island supports a movie. Start it at ground level")
            table, _ = anchors(w)
            for shot in shots:
                if shot.get("circle") and shot["lens"]:
                    raise ValueError("Record circles at ground level. End at lens 2 for a dive")
                if 15 * shot["z"] + shot["x"] not in table:
                    raise ValueError("Anchor the camera over a walkable tile")
            if i and any(maps[0].get(k) != w.get(k) for k in ("hero", "item")):
                raise ValueError("Choose the same player and pickup for every island")
            if i and shared_sheet(maps[0]) != shared_sheet(w):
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
                    raise ValueError("A wyrm needs directions and a list of frame deadlines")
                if w.get("patrol") or w.get("cinema", {}).get("flight") is not None:
                    raise ValueError("The Wyrm arena needs a walking approach without a patrol")
            if event and w.get("medal") not in (
                None,
                "",
                "perfect" if "wyrm" in event else "calm",
            ):
                raise ValueError("Use calm for a storm or perfect for the Wyrm")
            if w.get("seconds") and w.get("story", {}).get("intro"):
                raise ValueError("A timer shares the story prompt. Omit the intro for a timed stage")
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
            raise ValueError("Sky Trials require day, night and sky files with matching names")
        for i, src in enumerate(trials):
            detail = sky.describe(sky.read(src, maps[i]), maps[i])
            details.append(dict(voyage="sky", file=src.name, **detail))
    import quest
    quest.inspect(boards[0].parent, maps[: len(boards)], details)
    return night, details


def verify_header(rom):
    if (
        len(rom) not in (128 * B, 256 * B)
        or rom[323] != 192
        or rom[327:330] != bytes([27, 6 if len(rom) == 128 * B else 7, 2])
    ):
        raise ValueError("Expected a 2 or 4 MiB CGB cartridge with 8 KiB of battery RAM")
    if rom[333] != (-sum(rom[308:333]) - 25) & 255:
        raise ValueError("Header checksum mismatch")
    # Even 4 MiB of 0xff fits in a uint32. Verify the whole buffer,
    # independently of the writer's two disjoint checksum ranges.
    total = int(np.frombuffer(rom, np.uint8).sum(dtype=np.uint32))
    if int.from_bytes(rom[334:336], "big") != (total - sum(rom[334:336])) & 65535:
        raise ValueError("Cartridge checksum mismatch")


def build(boards, template, cache):
    night, details = inspect_campaign(boards)
    trials = [d["course"] for d in details if d["voyage"] == "sky"]
    rom = bytearray(256 * B)
    core = json.loads(template.read_text())
    compact = len(boards) <= 2
    if compact:
        core = core["solo" if len(boards) == 1 else "compact"]
    if core["runtime"] != kernel.runtime_sha():
        raise ValueError("Relink the C runtime")
    page = bytearray(kernel.base_page(core, 128, family="pocket"))
    page[page.index(b"TTRUN128") + 9] = len(boards)
    driver = bytearray(kernel.director(core, 128, family="pocket"))
    worlds = [world.load(source) for source in boards]
    art_source=with_wing(worlds)
    paintings = [dict(w, map=w.get("backdrop", w["map"])) for w in worlds]
    pages = prepare(paintings, cache)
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
            page[art : art + kernel.ART_SIZE] = kernel.art_bytes(art_source)
            off = driver.index(cinema.MAGIC)
            driver[off : off + cinema.SIZE] = f
            rom[236 * B : 249 * B] = binary[47 * B :]
            for j in (0, 1):
                offset = B * 249 + j * 8192
                rom[offset : offset + DATA_SIZE] = remap(frame(binary, 192 + 4 * j, w), 0)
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
    if len(boards) == 1:
        upper = fine_lenses(paintings[0], cache)
        at = page.index(FINE_TAG) + 8
        stop_mask = 0
        for entry in worlds[0].get("tides", []) + worlds[0].get("bridges", []):
            stop_mask |= 1 << entry["bearing"]
        page[at : at + 3] = upper[8188:8190] + bytes([stop_mask])
        rom[33 * B : 41 * B] = upper[: 8 * B]
        rom[48 * B : 104 * B] = upper[8 * B : 64 * B]
        for j in range(2):
            at, src = (42 + j) * B, (64 + j) * B
            rom[at : at + 11520] = upper[src : src + 11520]
    for n, block in core["aux"].items():
        rom[int(n) * B : (int(n) + 1) * B] = base64.b64decode(block)
    from soundtrack import install

    install(rom, B, worlds, [world.load(p) for p in night], trials)
    from chart import adapt
    from postcards import install as install_postcards

    if not install_postcards(rom, B, boards):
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
            # Preserve legacy saves, even after a music-only edit.
            w["music"] = "off"
            save.update(json.dumps(w, sort_keys=True, separators=(",", ":")).encode())
            label = w["title"].encode("ascii")
            if any(n in label for n in b"06789"):
                raise ValueError("Use the HUD alphabet for island titles")
            start = at + 90 * mode
            rom[start + 17 * j : start + 17 * (j + 1)] = label.ljust(17, b"\0")
            rom[start + 85 + j] = rom[(255 * B + 2048 if mode else 253 * B) + j * 2048 + 1234]
    if trials:
        routes = [{k: v for k, v in t.items() if k != "music"} for t in trials]
        save.update(json.dumps(routes, sort_keys=True).encode())
    import quest
    spec = quest.read(boards[0].parent)
    if spec is not None:
        book = quest.encode(spec, worlds)
        at = 253 * B + quest.OFFSET
        if any(rom[at:at + len(book)]):
            raise ValueError("Day bank overlaps quest data")
        rom[at:at + len(book)] = book
        save.update(b"QUEST002" + book)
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
        if np.frombuffer(rom, np.uint8)[108 * B : 236 * B].any():
            raise ValueError("Compact bank collision")
        rom = rom[: 108 * B] + rom[236 * B :]
    assert len(rom) == (128 if compact else 256) * B and rom[328] == (6 if compact else 7)
    body = np.frombuffer(rom, np.uint8, offset=336).sum(dtype=np.uint32)
    checksum = sum(rom[:334]) + int(body)
    rom[334:336] = (checksum & 65535).to_bytes(2, "big")
    verify_header(rom)
    return rom
