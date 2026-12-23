"""Write a new cartridge using the fixed bank linked from runtime/main.c.

Only the config record, cartridge header and data banks vary per game. The
same layout is used by the local browser editor. No downloaded executables.
"""

import hashlib
import json
from base64 import b64decode
from pathlib import Path

from .cartridge import BANK, NOTICE, inspect_rom, resources
from .world import cells, directions, encoded_heights, story_bytes, targets

MAGIC = b"TTABLE02"
BASE_SIZE = 1613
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
    return data


def base_page(data, count):
    item = data["views"][str(count)]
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
        packed.extend(directions(w, g))
    return packed.ljust(BASE_SIZE, b"\xff") + story_bytes(w)


def assemble(w, payloads, dest, cores):
    n = w["views"]
    if len(payloads) != n:
        raise ValueError("Missing view data")
    rom = bytearray(2 * n * BANK)
    rom[:BANK] = base_page(cores, n)
    start = rom.index(MAGIC)
    if start + SIZE > BANK:
        raise ValueError("World section exceeds fixed bank")
    rom[start : start + SIZE] = configuration(w)
    for i, payload in enumerate(payloads):
        address = BANK * (i + 1)
        rom[address : address + len(payload)] = payload
    title = w["title"].replace(" ", "")[:11]
    rom[-BANK : -BANK + len(NOTICE)] = NOTICE
    rom[0x134:0x143] = title.encode("ascii").ljust(15, b"\0")
    rom[0x148] = n.bit_length() - 1
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 255
    rom[0x14E:0x150] = b"\0\0"
    rom[0x14E:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    info = inspect_rom(rom, payloads)
    info.update(title=title, gbdk=cores["gbdk"], method="bundled", warnings=[])
    (dest / "game.gbc").write_bytes(rom)
    return info
