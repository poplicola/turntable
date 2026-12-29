"""Link an authored Turntable flight into a Wind Atlas campaign."""

import argparse
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from path import actors, camera

ROOT = Path(__file__).resolve().parent
BANK = 16384


def array(name, data):
    return "static const uint8_t " + name + "[]={" + ",".join(map(str, data)) + "};\n"


def tiles(s):
    data = []
    for y in range(0, len(s), 8):
        for x in range(0, len(s[0]), 8):
            for row in s[y : y + 8]:
                for plane in (0, 1):
                    data.append(
                        sum(((int(k) >> plane) & 1) << (7 - j) for j, k in enumerate(row[x : x + 8]))
                    )
    return data


def sprites():
    # Six 8x8 objects in a pose. Nose, white wing tips, red floats and tail.
    art = [
        "...........11...........",
        "..........1331..........",
        "..........1221..........",
        ".........113311.........",
        "..11111111333311111111..",
        ".1333333321331233333331.",
        "132223333213312333322231",
        "122222222212212222222221",
        "111111111112211111111111",
        "..........1221..........",
        "..........1331..........",
        "........11122111........",
        ".......1322332231.......",
        ".......1111221111.......",
        "..........1221..........",
        "...........11...........",
    ]
    data = []
    for turn in (-2, -1, 0, 1, 2):
        buf = [["0"] * 24 for _ in range(16)]
        for y, line in enumerate(art):
            for x, ch in enumerate(line):
                dy = y + round((x - 11.5) * turn / 5.8)
                dx = x + round((7.5 - y) * turn / 8)
                if ch != "." and 0 <= dy < 16 and 0 <= dx < 24:
                    buf[dy][dx] = ch
        data += tiles(buf)
    data += [0] * (16 * 5)
    for icon in [
        "00011000 00133100 01233210 12333321 12333321 01233210 00133100 00011000",
        "00111100 01222210 12333221 12332221 12222221 12222221 01222210 00111100",
        "00000000 00011000 00133100 01233210 01222210 00122100 00011000 00000000",
        "00000000 00000000 00000000 00033000 00033000 00000000 00000000 00000000",
    ]:
        data += tiles(icon.split())
    data += [0] * 16 + tiles(
        [
            "00000000",
            "00111100",
            "01333310",
            "01300310",
            "01300310",
            "01333310",
            "00111100",
            "00000000",
        ]
    )
    return data


def palette():
    out = bytearray()
    for x in [
        0x000000,
        0x18132D,
        0xF33737,
        0xFFF5D6,
        0,
        0x2A1839,
        0xFFB412,
        0xFFFC96,
        0,
        0x001838,
        0x30FFA2,
        0xF3FFED,
        0,
        0x181634,
        0x181634,
        0xFFFFEF,
        0,
        0x082A35,
        0x082A35,
        0x7BFFB8,
        0,
        0x4691CB,
        0xC5FAFF,
        0xFFFBEA,
    ]:
        out += (((x & 248) << 7) | ((x >> 6) & 992) | (x >> 19)).to_bytes(2, "little")
    return out


def config(spec, colors):
    n = spec["keys"][-1][0]
    features = spec["features"]
    if (
        not features
        or features[0][0] != 0
        or any(
            len(s) > 7 or not s.isalpha() or not s.isupper() or not s.isascii() for _, s in features
        )
        or any(type(i) != int or not 0 <= i < n for i, _ in features)
        or len(features) > 255
        or any(a[0] >= b[0] for a, b in itertools.pairwise(features))
    ):
        raise ValueError("Use one to seven capital letters per sign, in order starting at frame 0")
    if not (
        1 <= len(spec["name"]) <= 18
        and spec["name"].isascii()
        and spec["name"].replace(" ", "").isalnum()
        and spec["name"].isupper()
    ):
        raise ValueError("Name needs 1 to 18 uppercase letters, numbers or spaces")
    return (
        f'#define SKY_NAME "{spec["name"]}"\n#define SKY_GOAL {spec["goal"]}\n#define VIEWS {n}u\n'
        f'#define OBJECTIVE "LIGHT {spec["goal"]} OF {len(spec["gates"])} RINGS"\n'
        f"#define TITLE_VIEW 0u\n#define END_VIEW {(n - 1) & ~1}u\n#define SECTIONS {len(features)}\n"
        + "static const uint16_t sections[]={"
        + ",".join(str(k) for k, s in features)
        + "};\n"
        + "static const char * const headings[]={"
        + ",".join(json.dumps(s) for k, s in features)
        + "};\n"
        + array("lengths", [len(s) for k, s in features])
        + array("background", colors)
        + array("inks", palette())
        + array("objects", sprites())
    )


def link(base, tmp, gbdk):
    engine = base / "engine"
    air = (engine / "firmament/air.c").read_text()
    mark = "cpu_fast();DISPLAY_OFF;LCDC_REG=0;"
    if air.count(mark) != 1:
        raise ValueError("Unknown Wind Atlas startup")
    (tmp / "air.c").write_text(
        air.replace("void main(void){", "void skyway(void) BANKED;\nvoid main(void){").replace(
            mark, mark + "\n    CURRENT_BANK=1;skyway();"
        )
    )
    for name in ("atlas-bank.c", "atlas-records.c"):
        shutil.copy(engine / "firmament" / name, tmp / name)
    shutil.copy(ROOT / "skyway.c", tmp / "skyway.c")
    lcc = str(gbdk / "bin/lcc")
    flags = ["-DATLAS", "-DRESCUE", "-I" + str(engine / "runtime")]
    cache = base / ".skyway-objects"
    cache.mkdir(exist_ok=True)
    objs = []
    for name in ["air", "atlas-bank", "atlas-records", "skyway"]:
        files = [tmp / (name + ".c"), *sorted((engine / "runtime").glob("*.h"))]
        if name == "skyway":
            files.append(tmp / "route.h")
        key = hashlib.sha256(
            b"".join(f.read_bytes() for f in files) + str(gbdk).encode()
        ).hexdigest()[:20]
        target = cache / (name + "-" + key + ".o")
        if not target.exists():
            subprocess.run([lcc, *flags, "-c", "-o", name + ".o", name + ".c"], cwd=tmp, check=True)
            shutil.copy(tmp / (name + ".o"), target)
        objs.append(str(target))
    subprocess.run(
        [
            lcc,
            "-Wl-m",
            "-Wm-yo64",
            "-Wm-yC",
            "-Wm-yt0x1B",
            "-Wm-ya1",
            "-Wm-ynWINDATLAS",
            "-o",
            "code.gbc",
            *objs,
        ],
        cwd=tmp,
        check=True,
    )
    shutil.copy(tmp / "code.map", base / ".skyway-objects/last.map")
    code = (tmp / "code.gbc").read_bytes()
    if len(code) != 64 * BANK:
        raise ValueError("Incorrect program length")
    used = {i for i in range(64) if code[i * BANK : (i + 1) * BANK] != b"\xff" * BANK}
    if used != {0, 50, 59}:
        raise ValueError(f"Code spilled into banks {used}")
    return code


def compile_path(specfile, out):
    """Make cartridge-ready views without requiring a copy of Wind Atlas."""
    from inspect_pages import view
    from PIL import Image, ImageDraw

    spec = json.loads(specfile.read_text())
    cam = camera(spec)
    metadata = actors(spec, cam)
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        cam.astype("<f8").tofile(tmp / "camera")
        subprocess.run(
            [
                os.environ.get("CXX", "c++"),
                "-std=c++17",
                "-O3",
                str(ROOT / "coast.cpp"),
                "-o",
                str(tmp / "coast"),
            ],
            check=True,
        )
        subprocess.run(
            [
                str(tmp / "coast"),
                str(tmp / "camera"),
                str(tmp / "packed"),
                str(spec["focal"]),
                str(spec["seed"]),
                "1",
            ],
            check=True,
        )
        raw = (tmp / "packed").read_bytes()
    pages = np.frombuffer(raw[64:], dtype="u1").reshape(len(cam) - 1, 4096).copy()
    pages[:, 3968:] = metadata
    header = config(spec, raw[:64])
    out.mkdir(parents=True, exist_ok=False)
    (out / "route.h").write_text(header)
    (out / "views.bin").write_bytes(raw[:64] + pages.tobytes())
    shutil.copy(specfile, out / "path.json")
    # Decode the patterns and palette indices as stored on the cartridge.
    ids = sorted(set([k[0] for k in spec["keys"][:-1]] + [len(pages) - 1]))
    rows = (len(ids) + 3) // 4
    sheet = Image.new("RGB", (4 * 168, rows * 166), "#17162a")
    pen = ImageDraw.Draw(sheet)
    for j, i in enumerate(ids):
        x = j % 4 * 168 + 4
        y = j // 4 * 166 + 4
        sheet.paste(Image.fromarray(view(pages[i].tobytes(), raw[:64])), (x, y))
        name = next(s for frame, s in reversed(spec["features"]) if frame <= i)
        pen.text((x, y + 145), f"{i:04}  {name}", fill="#ffd888")
    sheet.save(out / "preview.png")
    print(len(pages), "views", out / "preview.png")
    return pages


def build(specfile, base, out, gbdk):
    original = (base / "Wind-Atlas.gbc").read_bytes()
    if (
        len(original) != 128 * BANK
        or original[327] != 27
        or original[50 * BANK : 51 * BANK] != b"\xff" * BANK
        or hashlib.sha256(original).hexdigest()
        != json.loads((base / "source.json").read_text())["rom_sha256"]
    ):
        raise ValueError("Provide an intact 2 MiB offline Wind Atlas checkpoint with free bank 50")
    pages = compile_path(specfile, out)
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        shutil.copy(out / "route.h", tmp / "route.h")
        code = link(base, tmp, gbdk)
        for f in ("code.map", "air.c"):
            shutil.copy(tmp / f, out / f)
    rom = bytearray(original)
    for i in [0, 50, 59]:
        rom[i * BANK : (i + 1) * BANK] = code[i * BANK : (i + 1) * BANK]
    rom.extend(pages.tobytes())
    size = 4 * 1024**2 if len(rom) <= 4 * 1024**2 else 8 * 1024**2
    rom.extend(b"\xff" * (size - len(rom)))
    rom[0x148] = 7 if size == 4 * 1024**2 else 8
    rom[0x14D] = (-sum(rom[308:333]) - 25) & 255
    rom[334:336] = b"\0\0"
    rom[334:336] = (sum(rom) & 65535).to_bytes(2, "big")
    (out / "Wind Atlas.gbc").write_bytes(rom)
    print(len(pages), "views", len(rom), "bytes", hashlib.sha256(rom).hexdigest(), out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rail", type=Path)
    parser.add_argument("project", type=Path, nargs="?")
    parser.add_argument("destination", type=Path, nargs="?")
    parser.add_argument("--gbdk", type=Path)
    parser.add_argument(
        "--preview",
        type=Path,
        help="Write camera pages and a contact sheet. No campaign or SDK needed.",
    )
    args = parser.parse_args()
    if args.preview:
        if args.project or args.destination or args.gbdk:
            parser.error("Use --preview alone with the path file")
        compile_path(args.rail, args.preview.resolve())
    elif args.project and args.destination and args.gbdk:
        build(args.rail, args.project.resolve(), args.destination.resolve(), args.gbdk.resolve())
    else:
        parser.error("Specify --preview OUTPUT or PROJECT DESTINATION --gbdk SDK")
