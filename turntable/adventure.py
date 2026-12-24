"""Build a linked adventure with battery-backed chapter checkpoints."""

import argparse
import base64
import hashlib
import json
import re
import zlib
from itertools import combinations
from pathlib import Path

from . import cinema, journey, kernel, music
from .build import dump, staging
from .cartridge import BANK, NOTICE
from .pack import pack_view
from .sky import pack_sky
from .world import WorldError, art_bytes, cells

FIELDS = ("keeper", "crate", "plate", "lift")
OPTIONS = ("airbattle", "direct", "projectile", "night")
DEFAULT = ["KEEPER", "CHOOSE YOUR GIFT", "GOOD LUCK", "THE WAY IS OPEN", "TALK TO KEEPER"]


def record(w, q):
    if not isinstance(q, dict) or q.keys() - set(FIELDS) - set(OPTIONS) - {
        "dialogue",
        "guard",
        "rain",
        "fastSky",
    }:
        raise WorldError("Use keeper, crate, plate, lift, dialogue, guard or rain in each quest")
    buf = bytearray(128)
    for i, field in enumerate(FIELDS):
        if field not in q:
            continue
        pos = q[field]
        if (
            not isinstance(pos, list)
            or len(pos) != 2
            or not all(type(n) is int and 1 <= n <= 13 for n in pos)
        ):
            raise WorldError(f"{field} needs [x,z] inside the island")
        at = pos[0] + 15 * pos[1]
        if cells(w)[at] not in ".=+" or at in buf:
            raise WorldError(f"{field} needs its own clear path at {pos}")
        buf[i] = at
    if bool(buf[1]) != bool(buf[2]):
        raise WorldError("Give the crate a plate to reach")
    if w.get("seconds") or w.get("frequency") or w["item"] != "key" or w["rule"] != "gather":
        raise WorldError("Adventure uses gather with keys, no timer or radio code")
    guard = q.get("guard", 1 if "patrol" in w else 0)
    if type(guard) is not int or not 0 <= guard <= 5 or bool(guard) != ("patrol" in w):
        raise WorldError("A guard needs a patrol lane and 1 to 5 hits")
    if type(q.get("rain", False)) is not bool:
        raise WorldError("rain must be true or false")
    if type(q.get("fastSky", False)) is not bool:
        raise WorldError("fastSky must be true or false")
    buf[4:7] = bytes([guard, q.get("rain", False), w["cinema"].get("flight") or 0])
    for j, key in enumerate(OPTIONS, 7):
        if type(q.get(key, False)) is not bool:
            raise WorldError(f"{key} must be true or false")
        buf[j] = q.get(key, False)
    if buf[7] and (not guard or w["cinema"].get("flight") != 0):
        raise WorldError("airbattle needs a patrol and flight set to 0")
    if buf[9] and not guard:
        raise WorldError("projectile needs a patrol")
    if buf[8] and w["cinema"].get("shots"):
        raise WorldError("direct skips the title and needs an empty shot list")
    dialogue = q.get("dialogue", DEFAULT)
    if not isinstance(dialogue, list) or len(dialogue) != 5:
        raise WorldError("Use five dialogue lines")
    for i, text in enumerate(dialogue):
        if not isinstance(text, str) or not re.fullmatch("[A-Z1-5 ]{1,20}", text):
            raise WorldError("Dialogue needs up to 20 letters, digits 1 to 5 or spaces")
        off = 12 + 21 * i
        buf[off : off + len(text)] = text.encode("ascii")
    return buf


def sightlines(w, quest, views, area):
    """Look for tall scenery immediately in front of a small interactive prop."""
    warnings = []
    grid = cells(w)
    for name in FIELDS:
        if name not in quest:
            continue
        x, z = quest[name]
        at = x + 15 * z
        risk = []
        for i in (0, 8, 16, 24):
            view = views[i]
            px, py = view[5632 + 2 * at : 5634 + 2 * at]
            for other, symbol in enumerate(grid):
                if symbol not in "HT^":
                    continue
                ox, oy = view[5632 + 2 * other : 5634 + 2 * other]
                if abs(ox - px) <= 8 and 0 <= oy - py <= (24 if symbol == "T" else 16):
                    risk.append(i * 360 // 32)
                    break
        if risk:
            warnings.append(
                {
                    "area": area,
                    "prop": name,
                    "tile": [x, z],
                    "bearings": risk,
                    "suggestion": f"Check the {name} at {x},{z} near tall scenery. Move it one square if the silhouette is difficult to spot.",
                }
            )
    # Mark crowded pairs once. A narrow plate is 8 px wide and the
    # crate and lift are 16 px wide. Include edge contact at rest.
    widths = {"keeper": 8, "plate": 8, "crate": 16, "lift": 16}
    for first, second in combinations([f for f in FIELDS if f in quest], 2):
        a, b = quest[first], quest[second]
        start = 5632 + 2 * (a[0] + 15 * a[1])
        end = 5632 + 2 * (b[0] + 15 * b[1])
        bearings = []
        for angle in (0, 8, 16, 24):
            view = views[angle]
            dx = abs(view[start] - view[end])
            dy = abs(view[start + 1] - view[end + 1])
            if 2 * dx < widths[first] + widths[second] and dy <= 12:
                bearings.append(angle * 360 // 32)
        if bearings:
            warnings.append(
                {
                    "area": area,
                    "prop": first,
                    "tile": a,
                    "near": second,
                    "bearings": bearings,
                    "suggestion": f"Check the {first} and {second} at {bearings[0]} degrees in Preview. Leave more room if they look like one object.",
                }
            )
    return warnings


def build(doc, output, *, verify=False, gift="reach"):
    if gift not in ("reach", "heart"):
        raise WorldError("Choose reach or heart")
    if (
        not isinstance(doc, dict)
        or set(doc) != {"worlds", "quests"}
        or not all(isinstance(v, list) for v in doc.values())
        or len(doc["worlds"]) != len(doc["quests"])
        or not 2 <= len(doc["worlds"]) <= 5
    ):
        raise WorldError("Use 2 to 5 worlds with one matching quest each")
    stages = [journey.prepare([w, w, w])[0] for w in doc["worlds"]]
    small = len(stages) == 2
    banks = 128 if small else 256
    map_base = 61 if small else 151
    meta_base = 101 if small else 251
    records = b"".join(record(w, q) for w, q in zip(stages, doc["quests"]))
    fingerprint = hashlib.sha256(json.dumps(doc, sort_keys=True).encode()).digest()
    core = zlib.decompress(
        base64.b64decode(
            Path(__file__).with_name("compact.b64" if small else "adventure.b64").read_bytes()
        )
    )
    if len(core) != BANK * 3 or core.count(b"TTQUEST2") != 1 or core.count(journey.MAGIC) != 1:
        raise ValueError("Regenerate the adventure template")
    rom = bytearray(BANK * banks)
    for i, bank in enumerate((0, banks - 3, banks - 2)):
        rom[BANK * bank : BANK * (bank + 1)] = core[i * BANK : (i + 1) * BANK]
    rom[rom.index(journey.MAGIC) + 9] = len(stages)
    offset = rom.index(b"TTQUEST2")
    rom[offset + 8 : offset + 13] = bytes([len(stages)]) + fingerprint[:4]
    rom[offset + 16 : offset + 16 + len(records)] = records
    rom[(banks - 1) * BANK : (banks - 1) * BANK + len(NOTICE)] = NOTICE
    page = 0
    warnings = []
    rapid, fallback = [], []
    for j, w in enumerate(stages):
        if w.get("postcards"):
            raise WorldError("Adventure endings use live scenes")
        views = [pack_view(w, i, lens)[0] for i, lens in cinema.lenses(w)]
        warnings.extend(sightlines(w, doc["quests"][j], views, j + 1))
        lights = w
        if doc["quests"][j].get("rain") and not w["cinema"].get("light"):
            lights = {**w, "cinema": {**w["cinema"], "light": "mist"}}
        if doc["quests"][j].get("night"):
            lights = {**w, "cinema": {**w["cinema"], "light": "dawn"}}
        keys = cinema.lighting(lights, views[0])
        for v in views:
            if len(v) != 6371:
                raise ValueError("Unexpected view size")
            start = (1 + page // 4) * BANK + 3840 * (page % 4)
            rom[start : start + 3840] = v[:3840]
            base = (map_base + page // 6) * BANK
            start = base + (page % 6) * 2544
            rom[start : start + 2531] = v[3840:]
            if page % 6 == 0:
                rom[base + 15264 : base + 15264 + len(keys)] = keys
            page += 1
        if doc["quests"][j].get("fastSky"):
            (rapid if pack_sky(rom, j, views, map_base) else fallback).append(j + 1)
        film = cinema.program(w, views)
        for pos, value in [
            (0, kernel.configuration(w)),
            (1024, art_bytes(w)),
            (1792, music.song_bytes(w)),
            (2048, film[:3069] + film[-3:]),
        ]:
            off = (meta_base + j // 3) * BANK + (j % 3) * 5120 + pos
            rom[off : off + len(value)] = value
    rom[0x134:0x143] = stages[0]["title"].replace(" ", "")[:11].encode().ljust(15, b"\0")
    rom[0x149] = 2
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 255
    rom[0x14E:0x150] = b"\0\0"
    rom[0x14E:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    report = {
        "sha256": hashlib.sha256(rom).hexdigest(),
        "bytes": len(rom),
        "areas": len(stages),
        "visual_checks": warnings,
        "sky_turns": {"accelerated": rapid, "fallback": fallback},
        "views": page,
        "save": "8 KiB MBC5 RAM + battery",
        "save_id": fingerprint[:4].hex(),
    }
    with staging(Path(output)) as folder:
        (folder / "game.gbc").write_bytes(rom)
        dump(folder / "adventure.json", doc)
        if verify:
            from .questtest import verify as check

            report["gameplay"] = check(folder, doc, gift=gift)
        dump(folder / "report.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("world", type=Path)
    parser.add_argument("-o", "--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(json.loads(args.world.read_text()), args.output)))


if __name__ == "__main__":
    main()
