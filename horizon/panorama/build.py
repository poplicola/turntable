"""Build a cartridge from ordered room descriptions and GBDK-2020."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from pack import BANK, arrange, sha

ROOT = Path(__file__).resolve().parent


def reader(index, first, count):
    # BC is the tile index stream in WRAM. DE is the contiguous staging buffer.
    # Every four tiles change dictionary. One loop consumes 24 bytes per column.
    start = 0xC200 + first * 2
    dest = 0xCC00 + first * 16
    label = f"0000{index + 1}$"
    out = [
        f"static void expand_{index}(void) __naked {{",
        "__asm",
        "push bc",
        f"ld bc,#{start}",
        f"ld de,#{dest}",
        label + ":",
    ]
    for base in range(3):
        for _ in range(4):
            out.extend(
                [
                    "ld a,(bc)",
                    "inc bc",
                    "ld l,a",
                    "and #0x0f",
                    "ld h,a",
                    "ld a,(bc)",
                    "and #0xc0",
                    "rrca",
                    "rrca",
                    "or h",
                    "ld h,a",
                    f"ld a,(_bases+{base})",
                    "add a,h",
                    "ld (#0x2000),a",
                    "ld a,(bc)",
                    "inc bc",
                    "and #0x3f",
                    "or #0x40",
                    "ld h,a",
                    "ld a,l",
                    "and #0xf0",
                    "ld l,a",
                ]
            )
            for byte in range(16):
                out.extend(["ld a,(hl+)", "ld (de),a", "inc e" if byte < 15 else "inc de"])
    out.extend(
        [
            "ld a,c",
            f"cp #{(start + count * 2) & 255}",
            f"jp nz,{label}",
            "pop bc",
            "ret",
            "__endasm;",
            "}",
        ]
    )
    return "\n".join(out) + "\n"


def room_table(rooms):
    lines = [
        "#define ROOMS " + str(len(rooms)),
        "typedef struct {const char *name; uint16_t entry,yaw,native,actors,meta,indices,palettes; uint8_t base[3],pin[8],trail,count,den; const uint8_t *dots;} Level;",
        "static const Level levels[] = {",
    ]
    for i, r in enumerate(rooms):
        dots = [str(v) for x, y in r["cells"] for v in (4 + 6 * x, 104 + 6 * y)]
        lines.insert(2, "static const uint8_t dots" + str(i) + "[]={" + ",".join(dots) + "};")
        pins = [v for x, y in r["targets"] for v in (4 + x * 6, 104 + y * 6)]
        pointers = [r["start"], r["heading"], *r["banks"][:4], r["palettes"]]
        bands = [n % 256 for n in r["banks"][4:]]
        values = [json.dumps(r["name"]), *map(str, pointers)]
        for group in (bands, pins):
            values.append("{" + ",".join(map(str, group)) + "}")
        values.extend([str(r["trail"]), str(r["trail"].bit_count())])
        values.extend([str(r["cells"].index(r["targets"][3])), "dots" + str(i)])
        lines.append("{" + ",".join(values) + "},")
    return "\n".join(lines + ["};", ""])


def compile_game(out, folders, spec, gbdk):
    validate(spec)
    rom, rooms = arrange(spec, folders)
    for room, item in zip(rooms, spec, strict=True):
        room["trail"] = sum(1 << (i - 1) for i in item.get("trail", [1]))
    if "centers" in rooms[0] and len(rom) != 4 * 1024 * 1024:
        raise ValueError("Afterglow must fit the 4 MiB cartridge")
    extended = "centers" in rooms[0]
    header = (folders[0] / "tables.h").read_text() + room_table(rooms)
    if "centers" in rooms[0]:
        if len(rooms) != 6 or not all("centers" in r for r in rooms):
            raise ValueError("Afterglow uses six rooms with shared cameras")
        header += "#define AFTERGLOW 1\n"
        from nocturne import render, score_bank

        music_bank = score_bank(rooms)
        header += f"#define MUSIC_BANK {music_bank}\n"
        (out / "music_data.h").write_text(render())
        for filename in ("afterglow.h", "second.c", "second.h", "nocturne.c"):
            (out / filename).write_bytes((ROOT / filename).read_bytes())
    (out / "tables.h").write_text(header)
    (out / "expand.h").write_text(reader(0, 0, 72) + reader(1, 72, 96) + reader(2, 168, 84))
    (out / "room.h").write_bytes((ROOT / "room.h").read_bytes())
    (out / "room.c").write_bytes((ROOT / "room.c").read_bytes())
    subprocess.run(
        [
            str(gbdk.resolve() / "bin/lcc"),
            "-Wl-m",
            "-Wl-j",
            "-Wm-yC",
            *(
                ["-Wl-b_CODE_1=0x16400", "-Wl-b_CODE_2=0x24800", "-Wm-yo4", "-Wm-yt0x1b", "-Wm-ya1"]
                if extended
                else ["-Wm-yt0x19"]
            ),
            "-Wm-ynMOTHLIGHT",
            "-o",
            "code.gbc",
            "room.c",
            *(["second.c", "nocturne.c"] if extended else []),
        ],
        cwd=out,
        check=True,
    )
    code = (out / "code.gbc").read_bytes()
    # The first 0x2400 bytes in each graphics bank are already occupied.
    # The extra code, boards and rewards occupy five different tails.
    if extended:
        from afterglow_art import scene

        for i, blob in enumerate([code[0x6400 : 2 * BANK], scene(6), scene(7), scene(8), scene(9)]):
            address = rooms[i]["banks"][0] * BANK + 0x2400
            if len(blob) > 0x1C00 or rom[address : address + len(blob)] != b"\xff" * len(blob):
                raise ValueError("Occupied graphics bank tail")
            rom[address : address + len(blob)] = blob
        # The score and driver are linked together in a temporary bank. At
        # runtime the fixed reader maps this tail without using banked calls.
        music = code[2 * BANK + 0x800 : 3 * BANK]
        start = music_bank * BANK + 0x800
        if (
            len(code) != 4 * BANK
            or code[2 * BANK : 2 * BANK + 0x800] != b"\xff" * 0x800
            or code[3 * BANK :] != b"\xff" * BANK
            or rom[start : start + len(music)] != b"\xff" * len(music)
        ):
            raise ValueError("Music exceeds its reserved index bank tail")
        rom[start : start + len(music)] = music
    elif len(code) != 2 * BANK:
        raise ValueError("Unexpected cartridge size")
    if len(set(code[BANK : 0x6400 if extended else 2 * BANK])) != 1:
        raise ValueError("Reader no longer fits bank 0")
    rom[:BANK] = code[:BANK]
    for r, f in zip(rooms, folders, strict=True):
        for i, name in enumerate(("native.bin", "shapes.bin")):
            a = r["banks"][i] * BANK
            blob = (f / name).read_bytes()
            if blob != rom[a : a + len(blob)]:
                raise ValueError(name)
    rom[328] = (len(rom) // 32768).bit_length() - 1
    rom[333] = (-sum(rom[308:333]) - 25) & 255
    rom[334:336] = bytes(2)
    rom[334:336] = (sum(rom) & 65535).to_bytes(2, "big")
    used = 1 + sum(r["size"] for r in rooms)
    report = {"rooms": rooms, "banks": used, "capacity": len(rom) // BANK, "sha256": sha(rom)}
    if extended:
        report["music"] = {"bank": music_bank, "offset": 0x800, "bytes": len(music.rstrip(b"\xff"))}
    (out / "manifest.json").write_text(json.dumps(report, indent=2) + "\n")
    (out / "Mothlight.gbc").write_bytes(rom)
    print(f"{len(rooms)} rooms, {used}/{len(rom) // BANK} banks, {sha(rom)}")


def validate(spec):
    if not isinstance(spec, list) or not 1 <= len(spec) <= 9:
        raise ValueError("Provide an ordered list of 1 to 9 rooms")
    for item in spec:
        if not isinstance(item, dict) or set(item) - {"trail"} != {"name", "light", "rows"}:
            raise ValueError("Each room needs a name, light and rows")
        trail = item.get("trail", [1])
        if (
            not isinstance(trail, list)
            or not trail
            or any(type(i) is not int or i not in (1, 2, 3) for i in trail)
            or len(set(trail)) != len(trail)
        ):
            raise ValueError("Use a nonempty trail of distinct moth numbers from 1 to 3")
        if not re.fullmatch("[A-Z0-9 ]{1,14}", item["name"]) or not item["name"].strip():
            raise ValueError("Use 1 to 14 capital letters, digits or spaces")
        if item["light"] not in ("dusk", "dawn", "tide"):
            raise ValueError("Use dusk, tide or dawn")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("course", type=Path)
    ap.add_argument("destination", type=Path)
    ap.add_argument(
        "--gbdk", type=Path, default=os.environ.get("GBDK"), required=not os.environ.get("GBDK")
    )
    args = ap.parse_args()
    spec = json.loads(args.course.read_text())
    validate(spec)
    out = args.destination.resolve()
    out.mkdir(parents=True)
    folders = []
    for i, item in enumerate(spec):
        folder = out / f"room-{i + 1}"
        print("Drawing", item["name"], flush=True)
        subprocess.run(
            [sys.executable, "-B", str(ROOT / "draw.py"), str(args.course), str(i), str(folder)],
            check=True,
        )
        folders.append(folder)
    compile_game(out, folders, spec, args.gbdk)
