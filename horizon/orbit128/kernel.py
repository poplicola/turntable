"""Write a new cartridge using the fixed bank linked from runtime/main.c.

Only the config record, cartridge header and data banks vary per game. The linked
template belongs to this experiment.
"""

import hashlib
from base64 import b64decode


from .cartridge import BANK as BANK, resources
from .world import (
    ART_MAGIC as ART_MAGIC,
    ART_SIZE as ART_SIZE,
    art_bytes as art_bytes,
    cells,
    encoded_heights,
    packed_directions,
    story_bytes,
    targets,
)

MAGIC = b"TTABLE03"
BASE_SIZE = 264 + 6 * 57
SIZE = BASE_SIZE + 385


def runtime_sha():
    h = hashlib.sha256()
    for path in sorted(resources("runtime").glob("*.[ch]")):
        h.update(path.name.encode("ascii") + b"\0")
        h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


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


def configuration(w, goals=None):
    terrain = cells(w)
    if goals is None:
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
    return (
        packed.ljust(BASE_SIZE - 1, b"\xff")
        + bytes([w.get("seconds", 0)])
        + story_bytes(w)
    )
