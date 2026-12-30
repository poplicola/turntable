"""Lossless MBC5 panorama records. Bank 0 always holds the engine."""

import hashlib
import json
from itertools import accumulate
from math import ceil

BANK = 16384
SLOTS = 256


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def blocks(data):
    return data.ljust(ceil(len(data) / BANK) * BANK, b"\xff")


def encode(data, *, compact=False):
    if not data or len(data) % BANK:
        raise ValueError("Expected complete 640 by 96 panoramas")
    meta, indices, palettes = bytearray(), bytearray(), bytearray()
    bands = [{} for _ in range(3)]
    for pos in range(0, len(data), BANK):
        view = data[pos : pos + BANK]
        if compact:
            # One nibble per CGB palette, six bytes per column. Pad the
            # 480-byte table to a power of two for cheap address arithmetic.
            attrs = view[-1024:-64]
            if max(attrs) > 7:
                raise ValueError("Palette must be in the range 0..7")
            palettes.extend(a | b << 4 for a, b in zip(attrs[::2], attrs[1::2]))
            palettes.extend(bytes(32))
            meta.extend(view[-64:])
        else:
            meta.extend(view[-1024:])
        for t in range(960):
            band = bands[t % 12 // 4]
            tile = view[t * 16 : t * 16 + 16]
            idx = band.setdefault(tile, len(band))
            if idx > 65535:
                raise ValueError(f"Band {t % 12 // 4 + 1} needs over 65,536 tiles. Split this room.")
            # Store the pointer in the order used by the LR35902 inner loop.
            bank = idx >> 10
            indices.extend(((idx % 16) * 16 + bank % 16, ((idx >> 4) & 63) + ((bank & 48) << 2)))
        indices.extend(bytes(128))
    return [
        blocks(meta) + blocks(palettes),
        blocks(indices),
        *(blocks(b"".join(m)) for m in bands),
    ], [len(m) for m in bands]


def decode(rom, info):
    meta, index, *bases = info["banks"][2:]
    out = bytearray()
    for i in range(info["positions"]):
        table = index * BANK + i * 2048
        for col in range(80):
            for base in bases:
                for _ in range(4):
                    a, b = rom[table : table + 2]
                    table += 2
                    number = base + (a & 15) + (b >> 6) * 16
                    addr = number * BANK + (b % 64) * 256 + (a & 240)
                    out.extend(rom[addr : addr + 16])
        if "palettes" in info:
            ptr = info["palettes"] * BANK + i * 512
            for pair in rom[ptr : ptr + 480]:
                out.extend((pair & 15, pair >> 4))
            ptr = meta * BANK + (info["centers"][i] if "centers" in info else i) * 64
            out.extend(rom[ptr : ptr + 64])
        else:
            ptr = meta * BANK + i * 1024
            out.extend(rom[ptr : ptr + 1024])
    return out


def allocate(sizes):
    """Keep each room within one 256-bank half. Solve both halves exactly."""
    if not sizes or any(not 1 <= s <= SLOTS for s in sizes) or sum(sizes) >= 512:
        raise ValueError(
            f"Rooms need {sizes} banks plus the engine. Limit is 512, at most 256 per room."
        )
    subsets = {0: ()}
    for i, size in enumerate(sizes):
        for used, parts in list(subsets.items()):
            if used + size <= 255:
                subsets.setdefault(used + size, parts + (i,))
    if sum(sizes) - max(subsets) > 256:
        raise ValueError("Cannot fit whole rooms on each side of bank 256. Reduce one room.")
    low = subsets[max(subsets)]
    next_bank = [1, 256]
    starts = []
    for i, size in enumerate(sizes):
        half = int(i not in low)
        starts.append(next_bank[half])
        next_bank[half] += size
    return starts


def arrange(spec, folders):
    records = []
    for item, folder in zip(spec, folders, strict=True):
        raw = (folder / "room.bin").read_bytes()
        slots, counts = encode(raw, compact=True)
        native, shapes = [(folder / key).read_bytes() for key in ["native.bin", "shapes.bin"]]
        if len(native) != 4224 or not 0 < len(shapes) <= 255 * 256 or len(shapes) % 256:
            raise ValueError("Invalid native tiles or clipped actors")
        chase = (folder / "chase.bin").read_bytes()
        if len(chase) * 128 != len(raw):
            raise ValueError("Need one pursuit table per panorama")
        index = bytearray(slots[1])
        for n in range(len(raw) // BANK):
            index[n * 2048 + 1920 : (n + 1) * 2048] = chase[n * 128 : (n + 1) * 128]
        slots[1] = bytes(index)
        info = json.loads((folder / "index.json").read_text())
        if "centers" in info:
            poses = (folder / "poses.bin").read_bytes()
            if len(poses) != info["count"] * 64 or len(info["centers"]) != len(raw) // BANK:
                raise ValueError("Missing camera or movement record")
            for i in range(60, len(poses), 64):
                if int.from_bytes(poses[i : i + 2], "little") >= len(info["centers"]):
                    raise ValueError("Camera index outside the room")
            old_meta = ((len(raw) // BANK + 255) // 256) * BANK
            slots[0] = blocks(poses) + slots[0][old_meta:]
            # The decoder uses the original pose for each shared panorama.
            expected = bytearray(raw)
            for i, j in enumerate(info["centers"]):
                expected[(i + 1) * BANK - 64 : (i + 1) * BANK] = poses[64 * j : 64 * j + 64]
            raw = bytes(expected)
            extra = (folder / "story.bin").read_bytes()
            if len(extra) != 0x1300:
                raise ValueError("Expected 4864 bytes of scenery, palettes and sprites")
            native = native.ljust(0x1100, b"\0") + extra
        chunks = [blocks(native), blocks(shapes), *slots]
        records.append(
            (
                chunks,
                {
                    "name": item["name"],
                    "positions": len(raw) // BANK,
                    "steps": info["count"],
                    **(
                        {"centers": info["centers"], "pose_hash": sha(poses)}
                        if "centers" in info
                        else {}
                    ),
                    "tiles": counts,
                    "source": sha(raw),
                    "heading": info["heading"],
                    "start": info["start"],
                    "targets": info["targets"],
                    "cells": info["cells"],
                    "size": sum(map(len, chunks)) // BANK,
                },
            )
        )
    starts = allocate([info["size"] for _, info in records])
    end = max(s + info["size"] for s, (_, info) in zip(starts, records, strict=True))
    rom = bytearray([255]) * (BANK * (1 << (end - 1).bit_length()))
    manifest = []
    for base, (chunks, info), folder in zip(starts, records, folders, strict=True):
        offsets = list(accumulate((len(blob) // BANK for blob in chunks), initial=base))
        info["banks"] = offsets[:-1]
        info["palettes"] = offsets[2] + (info["steps"] + 255) // 256
        rom[base * BANK : offsets[-1] * BANK] = b"".join(chunks)
        if "pose_hash" in info:
            start = offsets[2] * BANK
            if sha(rom[start : start + 64 * info["steps"]]) != info["pose_hash"]:
                raise ValueError("Movement metadata did not survive packing")
        if sha(decode(rom, info)) != info["source"]:
            raise ValueError("Panorama did not survive the round trip")
        manifest.append(info)
    return rom, manifest
