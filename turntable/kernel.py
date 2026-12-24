"""Write a new cartridge using the fixed bank linked from runtime/main.c.

Only the config record, cartridge header and data banks vary per game. The
same layout is used by the local browser editor. No downloaded executables.
"""

import hashlib
import json
from base64 import b64decode
from pathlib import Path

from . import cinema, music, postcards
from .cartridge import BANK, NOTICE, inspect_rom, resources
from .world import (
    ART_MAGIC,
    ART_SIZE,
    art_bytes,
    cells,
    encoded_heights,
    packed_directions,
    story_bytes,
    targets,
)

MAGIC = b"TTABLE03"
BASE_SIZE = 264 + 6 * 57
SIZE = BASE_SIZE + 385
TEMPLATES = Path(__file__).with_name("kernels.json")


def runtime_sha():
    h = hashlib.sha256()
    for path in sorted(resources("runtime").glob("*.[ch]")):
        h.update(path.name.encode("ascii") + b"\0")
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def templates():
    if not TEMPLATES.exists():
        return None
    data = json.loads(TEMPLATES.read_text(encoding="ascii"))
    if data["runtime"] != runtime_sha():
        return None
    for count in (16, 32, 64):
        page = base_page(data, count)
        if len(page) != BANK or page.count(MAGIC) != 1 or page[page.index(MAGIC) + 8] != count:
            raise ValueError("Invalid linked runtime data")
        if "cinema" in data:
            page = base_page(data, count, True)
            if len(page) != BANK or page.count(MAGIC) != 1 or page[page.index(MAGIC) + 8] != count:
                raise ValueError("Invalid camera runtime")
            driver = director(data, count)
            if (
                len(driver) != BANK
                or driver.count(cinema.MAGIC) != 1
                or driver.index(cinema.MAGIC) + cinema.SIZE > BANK
            ):
                raise ValueError("Invalid director bank")
    return data


def director(data, count, *, family="cinema"):
    item = data[family][str(count)]
    raw = b64decode(item["director"], validate=True)
    if hashlib.sha256(raw).hexdigest() != item["director_sha256"]:
        raise ValueError("Director checksum mismatch")
    return raw


def base_page(data, count, camera=False, *, family=None):
    item = data[family or ("cinema" if camera else "views")][str(count)]
    raw = b64decode(item["base64"], validate=True)
    if hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError("Linked runtime checksum mismatch")
    return raw


def configuration(w):
    terrain = cells(w)
    goals = targets(w)
    fields = [
        w["views"],
        ("gather", "sequence", "ferry").index(w["rule"]),
        ("scout", "mage", "bot", "astronaut").index(w["hero"]),
        ("gem", "star", "key").index(w["item"]),
        int(w["auto_walk"]),
        terrain.index("@"),
        terrain.index(">"),
        len(goals) - 1,
    ]
    packed = bytearray(MAGIC + bytes(fields))
    packed.extend(w["title"].encode("ascii").ljust(17, b"\0"))
    packed.extend(bytes(goals[:-1]).ljust(5, b"\xff"))
    packed.extend(encoded_heights(w))
    for g in goals:
        packed.extend(packed_directions(w, g))
    return packed.ljust(BASE_SIZE - 1, b"\xff") + bytes([w.get("seconds", 0)]) + story_bytes(w)


def assemble(w, payloads, dest, cores):
    n = w["views"]
    if len(payloads) != sum(1 for _ in cinema.lenses(w)):
        raise ValueError("Missing view data")
    rom = bytearray(cinema.banks(w) * BANK)
    if "cinema" in w:
        driver = bytearray(director(cores, n))
        off = driver.index(cinema.MAGIC)
        driver[off : off + cinema.SIZE] = cinema.program(w, payloads)
        rom[-2 * BANK : -BANK] = driver
    rom[:BANK] = base_page(cores, n, "cinema" in w)
    bank = rom[:BANK]
    if bank.count(music.MAGIC) != 1:
        raise ValueError("Invalid music section in fixed bank")
    song_at = bank.index(music.MAGIC)
    if song_at + music.SIZE > BANK:
        raise ValueError("Music section exceeds fixed bank")
    rom[song_at : song_at + music.SIZE] = music.song_bytes(w)
    art_at = rom.index(ART_MAGIC)
    if art_at + ART_SIZE > BANK or rom[:BANK].count(ART_MAGIC) != 1:
        raise ValueError("Invalid sprite section in fixed bank")
    rom[art_at : art_at + ART_SIZE] = art_bytes(w)
    start = rom.index(MAGIC)
    if start + SIZE > BANK:
        raise ValueError("World section exceeds fixed bank")
    rom[start : start + SIZE] = configuration(w)
    for number, card in postcards.banks(w):
        rom[number * BANK : number * BANK + len(card)] = card
    keys = cinema.lighting(w, payloads[0])
    for i, payload in enumerate(payloads):
        address = BANK * (i + 1)
        block = payload + keys
        rom[address : address + len(block)] = block
    title = w["title"].replace(" ", "")[:11]
    rom[-BANK : -BANK + len(NOTICE)] = NOTICE
    rom[0x134:0x143] = title.encode("ascii").ljust(15, b"\0")
    rom[0x148] = cinema.banks(w).bit_length() - 2
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 255
    rom[0x14E:0x150] = b"\0\0"
    rom[0x14E:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    info = inspect_rom(rom, payloads)
    info.update(title=title, gbdk=cores["gbdk"], method="bundled", warnings=[])
    (dest / "game.gbc").write_bytes(rom)
    return info
