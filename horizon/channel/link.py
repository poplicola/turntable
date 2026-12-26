"""Rebuild the compact Channel runtime using GBDK, without editing a game."""

import os, argparse, base64, hashlib, json, subprocess, tempfile, zlib
from pathlib import Path
from struct import pack
from .course import HERE, encode, defaults, as_color
from .scenery import currents, layers, streaks
from .tables import header, projections
from .artwork import art, shoreline, PENS


def signature():
    digest = hashlib.sha256()
    for f in [
        "link.py",
        "ride.c",
        "motor.h",
        "../runtime/score.h",
        "scenery.py",
        "artwork.py",
        "course.py",
        "courses.json",
        "tables.py",
        "../runtime/glyphs.h",
        "../LICENSE",
    ]:
        digest.update((HERE / f).read_bytes())
    return digest.hexdigest()


def checksums(rom):
    rom[333] = (-sum(rom[308:333]) - 25) & 255
    rom[334:336] = bytes(2)
    rom[334:336] = (sum(rom) & 65535).to_bytes(2, "big")


def validate(rom):
    if len(rom) != 32768 or rom[323] != 192 or rom[327:330] != bytes(3):
        raise ValueError("Expected a 32 KiB CGB cartridge")
    if rom.count(encode(defaults())[:8]) != 1 or rom[0x7000:0x7600] != currents([], []):
        raise ValueError("Invalid Channel data layout")
    copy = bytearray(rom)
    checksums(copy)
    if copy != rom:
        raise ValueError("Channel checksum mismatch")


def link(gbdk, out):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        for f in (
            HERE / "ride.c",
            HERE / "motor.h",
            HERE.parent / "runtime/glyphs.h",
            HERE.parent / "runtime/score.h",
        ):
            (tmp / f.name).write_bytes(f.read_bytes())
        (tmp / "tables.h").write_text(header())
        subprocess.run(
            [
                str(
                    (gbdk / "bin" / ("lcc.exe" if os.name == "nt" else "lcc")).resolve()
                ),
                "-Wl-m",
                "-Wm-yC",
                "-Wm-ynWAKEBREAK",
                "-o",
                "game.gbc",
                "ride.c",
            ],
            cwd=tmp,
            check=True,
        )
        rom = bytearray((tmp / "game.gbc").read_bytes())
        validate(rom)
        scene, tiles, attrs, ice, moon = layers()
        currents(tiles, attrs)
        sprites, sheet = art()

        def locate(raw):
            if rom.count(raw) != 1:
                raise ValueError("Channel graphics need relinking")
            return rom.index(raw)

        viewer = dict(
            sprites=sprites,
            obj=locate(sheet),
            raw=locate(scene),
            changes=len(ice) // 16,
            tiles=locate(tiles),
            attrs=locate(attrs),
            config=locate(encode(defaults())) + 8,
            **{
                name: locate(bytes(n & 255 for n in values))
                for name, values in projections().items()
            },
        )
        for offset, payload in [
            (0x5000, scene),
            (0x6500, streaks()),
            (0x6800, ice),
            (0x6C00, moon),
        ]:
            if rom[offset : offset + len(payload)] != payload:
                raise ValueError("Course graphics overlap the linked code")
        if (
            rom.count(encode(defaults())) != 1
            or set(rom[0x7600:0x7D00]) != {255}
            or rom[0x7D00:] != shoreline()
        ):
            raise ValueError("Course table or free space changed")
        license = (HERE.parent / "LICENSE").read_bytes()
        rom[0x7600 : 0x7600 + len(license)] = license
        # A tiny directory after the three scores lets bench read the
        # actual ROM's tile maps and sprites without an editor or JSON.
        pens = pack("<32H", *(as_color(col) for row in PENS for col in row))
        directory = pack(
            "<8s4H5B",
            b"TTWAVE01",
            viewer["tiles"],
            viewer["attrs"],
            viewer["obj"],
            locate(pens),
            len(sheet) // 16,
            viewer["changes"],
            sprites["FLAG5"] + 1,
            sprites["ARROW"],
            sprites["CHECK"],
        )
        rom[0x7C80 : 0x7C80 + len(directory)] = directory
        checksums(rom)
        validate(rom)
        result = dict(
            source=signature(),
            viewer=viewer,
            data=base64.b64encode(zlib.compress(rom, 9)).decode(),
        )
        with out.open("x") as f:
            json.dump(result, f)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("gbdk", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    link(a.gbdk, a.output)
