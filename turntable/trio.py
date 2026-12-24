"""Pack a standard three-area adventure into a 2 MiB ROM if its tile sets fit."""

import base64
import hashlib
import json
import struct
import zlib
from pathlib import Path

from .build import dump, staging
from .cartridge import BANK, NOTICE
from .handoff import adventure_check
from .questtest import verify


def trim(page):
    if 64 < page < 96:
        return 4
    if page >= 108:
        return (page - 104) // 4
    return 0


def compact_tiles(tilemap, attrs, patterns, index):
    top = trim(index)
    bottom = 28 - 2 * top
    left = 3 * top // 2
    table = {}
    out = bytearray()
    for y in range(top, bottom):
        for x in range(32):
            if left <= x < 32 - left:
                number = tilemap[32 * y + x] ^ 128
                if number >= 240:
                    raise ValueError("Tile limit exceeded")
                out.append(table.setdefault(number, len(table)) ^ 128)
            else:
                out.append(128)
    tiles = b"".join(patterns[i * 16 : i * 16 + 16] for i in table)
    return tiles.ljust(33 * 16, b"\0"), bytes(out) + attrs[top * 32 : bottom * 32]


def share(pages, intact=()):
    """Pack two DMA windows as [left-only | common | right-only].

    Keep the transfer lengths and all map attributes. Only the tile numbers
    change. Greedily pair the largest intersections first, then by page.
    """
    sets = [dict.fromkeys(data[i : i + 16] for i in range(0, len(data), 16)) for data, _ in pages]
    weights = []
    for i, a in enumerate(sets):
        if i in intact or len(a) * 16 != len(pages[i][0]):
            continue  # Short, padded tile lists need their own DMA window.
        for j in range(i + 1, len(sets)):
            b = sets[j]
            if j not in intact and len(b) * 16 == len(pages[j][0]):
                weights.append((len(a.keys() & b.keys()), i, j))
    used = set()
    for score, i, j in sorted(weights, reverse=True):
        if not score:
            break
        if i in used or j in used:
            continue
        a, b = sets[i], sets[j]
        left = [tile for tile in a if tile not in b]
        common = [tile for tile in a if tile in b]
        right = [tile for tile in b if tile not in a]
        used.update((i, j))
        for page, order in ((i, left + common), (j, common + right)):
            tiles, field = pages[page]
            indices = {tile: n ^ 128 for n, tile in enumerate(order)}
            translation = bytearray(256)
            for n in range(len(tiles) // 16):
                translation[n ^ 128] = indices[tiles[n * 16 : n * 16 + 16]]
            length = (len(field) - 739) // 2
            pages[page] = tiles, field[:length].translate(translation) + field[length:]
        yield [(i, 0, len(a)), (j, len(left), len(b))], b"".join(left + common + right)
    for p, (tiles, _) in enumerate(pages):
        if p not in used:
            yield [(p, 0, len(tiles) // 16)], tiles


def plan(entries):
    """Fill a bank with a longest payload, then solve remaining space in 16-byte units."""
    groups = {}
    for item in entries:
        groups.setdefault((len(item[1]) + 15) // 16, []).append(item)
    index = 0
    while groups:
        largest = max(groups)
        yield index, groups[largest].pop()
        if not groups[largest]:
            del groups[largest]
        room = 1024 - largest
        occupied = 1
        mask = (1 << (room + 1)) - 1
        log = []
        for size in sorted(groups, reverse=True):
            for _ in range(min(len(groups[size]), room // size)):
                log.append((size, occupied))
                occupied |= (occupied << size) & mask
                if occupied >> room:
                    break
            if occupied >> room:
                break
        pos = occupied.bit_length() - 1
        for size, old in reversed(log):
            if old >> pos & 1:
                continue
            yield index, groups[size].pop()
            pos -= size
            if not groups[size]:
                del groups[size]
        index += 1


def trim_sky(entries, pages, fast):
    """Keep identical hot slots and move each parity's pinned tiles next to them.

    The runtime primes all 240 slots. Its unused tail can overlap later
    data in the same bank. Bearing zero still needs its full opening map.
    """
    replacements = {}
    for first in (64, 65, 184, 185, 304, 305):
        if first not in fast:
            continue
        group = range(first, first + 32, 2)
        keep = set(range(max(fast[p] for p in group)))
        for p in group:
            field = pages[p][1]
            for y in range(16):
                start = 32 * (y + (4 if p % 120 == 64 else 0)) + 6
                keep.update(i ^ 128 for i in field[start : start + 20])
        order = sorted(keep) + sorted(set(range(240)) - keep)
        translation = bytearray(256)
        for n, old in enumerate(order):
            translation[old ^ 128] = n ^ 128
        for p in group:
            tiles, field = pages[p]
            opening = p % 120 == 64
            ids = bytearray(field[: 896 if opening else 512])
            if not opening:
                for y in range(16):
                    ids[32 * y : 32 * y + 6] = ids[32 * y + 26 : 32 * y + 32] = bytes([128]) * 6
            field = bytes(ids.translate(translation)) + field[len(ids) :]
            use = order if opening else order[: len(keep)]
            replacements[p] = b"".join(tiles[i * 16 : i * 16 + 16] for i in use), field
    trial = []
    for records, data in entries:
        p, _, count = records[0]
        if p in replacements:
            data = replacements[p][0 if count else 1]
        trial.append((records, data))

    # Short windows go first. Don't let a single DMA cross a bank boundary.
    def rank(item):
        bank, (records, data) = item
        p, _, count = records[0]
        return bank, len(data) if count and p in fast else 4096

    layout = sorted(plan(trial), key=rank)
    previous = -1
    for bank, (records, data) in layout:
        if bank != previous:
            offset = 0
            previous = bank
        p, _, count = records[0]
        if count and p in fast and offset + 3840 > BANK:
            return None
        offset += (len(data) + 15) & ~15
    return layout


def tails(layout, fast):
    """Use only the free tails after three lighting tables and the license.

    Keep the directory and every 240-pattern DMA window within one bank.
    """
    n = layout[-1][0] + 1
    if not fast or n not in (123, 124) or len(NOTICE) > 1280:
        return {}
    sizes = [0] * n
    extent = [0] * n
    for slot, (records, data) in layout:
        p, _, count = records[0]
        end = sizes[slot] + (3840 if count and p in fast else len(data))
        extent[slot] = max(extent[slot], end)
        sizes[slot] += (len(data) + 15) & ~15
    a, b = sorted(range(n), key=lambda i: extent[i])[:2]
    if n == 123:
        if extent[a] + 1280 > BANK:
            return {}
        spare = {a: (127, 1280)}
    else:
        if extent[a] + 3072 > BANK or extent[b] + 1280 > BANK:
            return {}
        spare = {a: (123, 3072), b: (127, 1280)}
    normal = iter(range(1, 123))
    return {i: spare[i] if i in spare else (next(normal), 0) for i in range(n)}


def reflow(standard):
    if len(standard) != 256 * BANK or standard[standard.index(b"TTQUEST2") + 8] != 3:
        raise ValueError("Choose a verified three-area Adventure")
    # A hot prefix is safe only after an intact page has primed each VRAM
    # bank. Never renumber a fast sky page, even if its tiles could overlap.
    fast = {}
    for p in range(360):
        if 64 <= p % 120 < 96:
            count = standard[(1 + p // 4) * BANK + 15360 + p % 4]
            if count > 120:
                raise ValueError("Invalid fast sky tile count")
            if count:
                fast[p] = count
    for area in range(3):
        if sum(p // 120 == area for p in fast) not in (0, 32):
            raise ValueError("Incomplete fast sky area")
    magic = b"TTDENSE2" if fast else b"TTDENSE1"
    core = zlib.decompress(
        base64.b64decode(Path(__file__).with_name("dual.b64" if fast else "trio.b64").read_bytes())
    )
    if len(core) != 3 * BANK or core.count(magic) != 1:
        raise ValueError("Invalid compression template")
    result = bytearray(128 * BANK)
    for n, bank in enumerate([0, 125, 126]):
        result[bank * BANK : (bank + 1) * BANK] = core[n * BANK : (n + 1) * BANK]
    for key, size in ((b"TTQUEST2", 656), (b"TTROUTE1", 10)):
        src = standard.index(key)
        dest = result.index(key)
        result[dest : dest + size] = standard[src : src + size]
    result[127 * BANK : 127 * BANK + len(NOTICE)] = NOTICE
    result[0x134:0x143] = standard[0x134:0x143]
    result[0x149] = 2
    result[BANK * 124 : BANK * 125] = standard[BANK * 251 : BANK * 252]
    pages = []
    for area in range(3):
        base = (151 + 20 * area) * BANK + 15264
        offset = 123 * BANK + area * 1024
        result[offset : offset + 897] = standard[base : base + 897]
    for p in range(360):
        src = (1 + p // 4) * BANK + (p % 4) * 3840
        maps = (151 + p // 6) * BANK + (p % 6) * 2544
        terrain = standard[maps : maps + 2531]
        tiles = standard[src : src + 3840]
        if p in fast:
            # The zero bearing also supplies the full-width opening.
            field = terrain[:1792] if p % 120 == 64 else terrain[128:640] + terrain[1024:1536]
        else:
            tiles, field = compact_tiles(terrain[:896], terrain[896:1792], tiles, p % 120)
        pages.append((tiles, field + terrain[1792:]))
    remapped = pages.copy()
    entries = list(share(remapped, fast))
    patterns = sum(len(data) // 16 for _, data in entries)
    entries.extend(([(p, 0, 0)], field) for p, (_, field) in enumerate(remapped))
    layout = list(plan(entries))
    total = sum(len(t) // 16 for t, _ in pages)
    # Larger paired chunks can leave awkward bank gaps. Preserve any layout
    # the original exporter could fit by retrying the independent transfers.
    if layout[-1][0] >= 122:
        separate = []
        for p, (tiles, field) in enumerate(pages):
            separate.append(([(p, 0, len(tiles) // 16)], tiles))
            separate.append(([(p, 0, 0)], field))
        fallback = list(plan(separate))
        if fallback[-1][0] < layout[-1][0]:
            layout = fallback
            patterns = total
    trimmed = 0
    if fast and layout[-1][0] >= 122:
        smaller = trim_sky(entries, pages, fast)
        if smaller and smaller[-1][0] < layout[-1][0]:
            layout = smaller
            before = sum(len(data) // 16 for records, data in entries if records[0][2])
            patterns = sum(len(data) // 16 for _, (records, data) in layout if records[0][2])
            trimmed = before - patterns
    relocation = tails(layout, fast)
    directory = result.index(magic) + 8
    free = []
    used = 0
    for slot, (records, data) in layout:
        span = (len(data) + 15) & ~15
        if slot == len(free):
            free.append(BANK)
        offset = BANK - free[slot]
        free[slot] -= span
        used += span
        if slot >= 122 and not relocation:
            continue
        bank, base = relocation.get(slot, (slot + 1, 0))
        offset += base
        address = bank * BANK + offset
        result[address : address + len(data)] = data
        for p, start, count in records:
            addr = 0x4000 + offset + 16 * start
            if fast:
                # Store both aligned addresses in three bytes. The tile bank's
                # high bit tells the runtime to prime all 240 patterns.
                record = directory + 6 * p
                if count:
                    result[record] = bank | (128 if p in fast else 0)
                    result[record + 1] |= addr & 255
                    result[record + 2] = addr >> 8
                    result[record + 3] = fast.get(p, count)
                else:
                    result[record + 1] |= (addr >> 4) & 15
                    result[record + 4] = bank
                    result[record + 5] = addr >> 8
            else:
                record = directory + 7 * p + (0 if count else 4)
                struct.pack_into("<BH", result, record, slot + 1, addr)
                if count:
                    result[record + 3] = count
    if len(free) > 122 and not relocation:
        if fast:
            raise ValueError(
                f"Need {len(free)} terrain banks ({used} bytes). "
                "Keep the 4 MiB original or enable Fast sky turns in fewer areas."
            )
        raise ValueError(
            f"Need {len(free)} terrain banks ({used} bytes). Only 122 fit. Keep the 4 MiB original."
        )
    result[0x14D] = (-sum(result[0x134:0x14D]) - 25) & 255
    result[0x14E:0x150] = bytes(2)
    result[0x14E:0x150] = (sum(result) & 65535).to_bytes(2, "big")
    return bytes(result), {
        "banks": len(free),
        "terrain_bytes": used,
        "patterns": patterns,
        "shared_patterns": total - patterns - trimmed,
        **({"trimmed_patterns": trimmed} if trimmed else {}),
        **({"tail_banks": len(free) - 122} if relocation else {}),
    }


def repack(source, out):
    source = Path(source)
    old = (source / "game.gbc").read_bytes()
    report = json.loads((source / "report.json").read_text())
    adventure_check(source, report, old)
    doc = json.loads((source / "adventure.json").read_text())
    rom, measure = reflow(old)
    with staging(out) as folder:
        (folder / "game.gbc").write_bytes(rom)
        dump(folder / "adventure.json", doc)
        report.update(bytes=len(rom), sha256=hashlib.sha256(rom).hexdigest(), packing=measure)
        report["gameplay"] = verify(folder, doc, gift=report.get("gameplay", {}).get("gift", "reach"))
        dump(folder / "report.json", report)
        adventure_check(folder, report, rom)
    return {
        **measure,
        "sha256": report["sha256"],
        "bytes": len(rom),
        "verified": True,
        "output": str(out),
    }


if __name__ == "__main__":
    import sys

    print(repack(*sys.argv[1:]))
