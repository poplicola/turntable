"""Convert indexed terrain into CGB pattern data and banked GBDK source."""

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np

from . import cinema, music, postcards
from .world import ART_SIZE, art_bytes, encoded_heights, packed_directions, story_bytes, targets

HUD = [[16, 24, 48], [255, 248, 220], [255, 191, 64], [96, 216, 232]]

BANK = 16384
DATA_SIZE = 3840 + 896 * 2 + 450 + 64 + 225
NOTICE = (
    Path(__file__).with_name("LICENSE.txt").read_bytes().replace(b"\r\n", b"\n")
    + b"\nTurntable / https://jaymargalus.com/\nBuilt with GBDK 2020 and SDCC.\n"
)


def array(values):
    return ",".join(map(str, np.asarray(values).ravel().tolist()))


def header(world):
    cells = "".join(world["map"])
    heights = encoded_heights(world)
    items = [i for i, c in enumerate(cells) if c == "*"]
    rows = ",\n".join("{" + array(packed_directions(world, t)) + "}" for t in targets(world))
    return f'''#define PRESET_ROUTES 1
#define RULE {("gather", "sequence", "ferry").index(world["rule"])}
#ifndef VIEWS
#define VIEWS {world["views"]}
#endif
#define START_CELL {cells.index("@")}
#define EXIT_CELL {cells.index(">")}
#define ITEM_COUNT {len(items)}
#define HERO {("scout", "mage", "bot", "astronaut").index(world["hero"])}
#define ITEM {("gem", "star", "key").index(world["item"])}
#define AUTO_WALK {int(world["auto_walk"])}
#define TIME_LIMIT {world.get("seconds", 0)}
static const uint8_t routes[ITEM_COUNT+1][57]={{{rows}}};
static const char title[]="{world["title"]}";
static const uint8_t items[ITEM_COUNT]={{{array(items)}}};
const uint8_t score[{music.SIZE}]={{{array(list(music.song_bytes(world)))}}};
const uint8_t custom_art[{ART_SIZE}]={{{array(list(art_bytes(world)))}}};
static const uint8_t mission[385]={{{array(list(story_bytes(world)))}}};
static const uint8_t heights[225]={{{array(heights)}}};
'''


def bank_data(index, patterns, ids, attrs, positions, palettes):
    patterns = np.asarray(patterns, dtype=np.uint8).reshape(-1, 8, 8)
    if len(patterns) > 240 or np.max(patterns) > 3:
        raise ValueError("Invalid pattern data")
    # Interleave the two bitplanes by scanline, MSB first.
    tiles = np.packbits(np.stack((patterns & 1, patterns >> 1), axis=2), axis=3)
    ids = np.asarray(ids, dtype=np.uint8)
    attrs = np.asarray(attrs, dtype=np.uint8)
    if ids.size != 896 or attrs.size != 896 or ids.max() >= len(patterns) or (attrs & 0x98).any():
        raise ValueError("Invalid background map")
    xy = np.asarray(positions)
    if xy.shape != (225, 2) or xy.min() < 0 or xy.max() > 255:
        raise ValueError("Actor anchor out of range")
    pal = np.vstack((palettes, HUD)).astype(np.uint16) >> 3
    rgb555 = pal[:, 0] + (pal[:, 1] << 5) + (pal[:, 2] << 10)
    payload = (
        tiles.tobytes().ljust(3840, b"\0")
        + (ids ^ 128).tobytes()
        + (attrs | (8 * (index & 1))).tobytes()
        + xy.astype(np.uint8).tobytes()
        + rgb555.astype("<u2").tobytes()
    )
    if len(payload) != DATA_SIZE - 225:
        raise ValueError("Bad payload size")
    return payload


def write_source(folder, world, payloads):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "world.h").write_text(header(world), encoding="ascii")
    if "cinema" in world:
        film = cinema.program(world, payloads)
        rows = [",".join(map(str, film[j : j + 32])) for j in range(0, len(film), 32)]
        (folder / "sequence.h").write_text(",\n".join(rows) + "\n", encoding="ascii")
    notice = f"#pragma bank {cinema.banks(world) - 1}\nconst unsigned char notice[]={{\n"
    notice += "".join(
        ",".join(map(str, NOTICE[i : i + 32])) + ",\n" for i in range(0, len(NOTICE), 32)
    )
    (folder / "notice.c").write_text(notice + "};\n", encoding="ascii")
    keys = cinema.lighting(world, payloads[0])
    pages = [(i + 1, data + keys) for i, data in enumerate(payloads)]
    for number, data in pages + list(postcards.banks(world)):
        i = number - 1
        name = f"view{i:02}"
        lines = [f"#pragma bank {i + 1}", f"const unsigned char {name}[]={{"]
        lines.extend(",".join(map(str, data[j : j + 32])) + "," for j in range(0, len(data), 32))
        lines.append("};")
        (folder / (name + ".c")).write_text("\n".join(lines) + "\n", encoding="ascii")


def resources(folder):
    # Wheels bundle runtime/ and examples/ under turntable. A development
    # checkout keeps both folders at the project root for easy editing.
    here = Path(__file__).resolve().parent
    return (here if (here / folder).is_dir() else here.parent) / folder


def inspect_rom(rom, payloads):
    if len(rom) < 0x150 or rom[0x143] != 0xC0 or rom[0x147] != 0x19 or rom[0x149] != 0:
        raise ValueError("Expected a Game Boy Color only MBC5 ROM without battery")
    if len(rom) != 32768 << rom[0x148] or len(rom) > 4194304:
        raise ValueError("Unexpected ROM size")
    if rom[0x14D] != (-sum(rom[0x134:0x14D]) - 25) & 255:
        raise ValueError("Header checksum mismatch")
    if int.from_bytes(rom[0x14E:0x150], "big") != (sum(rom) - sum(rom[0x14E:0x150])) & 65535:
        raise ValueError("Global checksum mismatch")
    for i, data in enumerate(payloads):
        start = (i + 1) * BANK
        if rom[start : start + len(data)] != data:
            raise ValueError(f"Linked terrain bank {i + 1} missing or misaligned")
    return {
        "bytes": len(rom),
        "sha256": hashlib.sha256(rom).hexdigest(),
        "mapper": "MBC5",
        "cgb_only": True,
    }


def compile_rom(world, payloads, dest, gbdk, source=False):
    from tempfile import TemporaryDirectory

    from .toolchain import EXE, version

    with TemporaryDirectory(prefix="turntable-") as tmp:
        root = Path(tmp)
        write_source(root, world, payloads)
        for p in resources("runtime").glob("*.[ch]"):
            shutil.copyfile(p, root / p.name)
        # Game name is validated before use. Do not pass arbitrary strings
        # to lcc's linker option parser or use a shell.
        title = world["title"].replace(" ", "")[:11]
        argv = [
            str(gbdk / "bin" / EXE),
            "-Wm-yC",
            "-Wm-yt0x19",
            "-Wm-yoA",
            "-Wm-yn" + title,
            "-Wl-m",
            "-o",
            "game.gbc",
            "main.c",
        ]
        if "cinema" in world:
            argv[1:1] = ["-DTT_CAMERA", f"-DVIEWS={world['views']}"]
            argv.append("director.c")
        argv.append("notice.c")
        argv += sorted(p.name for p in root.glob("view*.c"))
        result = subprocess.run(
            argv,
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=150,
            check=False,
            env={**os.environ, "GBDK_HOME": str(gbdk) + os.sep},
        )
        log = result.stdout.decode(errors="replace")
        if result.returncode or not (root / "game.gbc").is_file():
            raise RuntimeError(f"GBDK compile failed:\n{log[-2600:]}")
        rom = (root / "game.gbc").read_bytes()
        info = inspect_rom(rom, payloads)
        if NOTICE not in rom:
            raise ValueError("Attribution missing in linked ROM")
        info["gbdk"] = version(gbdk)
        info["title"] = title
        info["warnings"] = [s for s in log.splitlines() if "warning" in s.lower()]
        if source:
            directory = dest / "source"
            directory.mkdir()
            for p in root.glob("*.[ch]"):
                shutil.copyfile(p, directory / p.name)
            (directory / "build.txt").write_text("lcc " + " ".join(argv[1:]) + "\n")
        (dest / "game.gbc").write_bytes(rom)
        return info
