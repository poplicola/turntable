"""Build the linked Sunspire pilot and Crew Deck using the solo campaign data."""

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BANK = 16384
BASE_SHA = "e5492129e8a2e4c3f06ebf49136a29a403ca677dbac222811e86e75b2586a545"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(project, out, gbdk):
    base = (project / "Wind-Atlas.gbc").read_bytes()
    if digest(base) != BASE_SHA:
        raise ValueError("Use Wind Atlas checkpoint 04 from the Horizon preview 2 release")
    out.mkdir(parents=True)
    lcc = str(gbdk / "bin/lcc")
    subprocess.run(
        [sys.executable, str(ROOT.parent / "build.py"), str(ROOT / "course.json"),
         "--preview", str(out / "views"), "--scenery", "steady"],
        check=True,
    )
    pages = bytearray((out / "views/views.bin").read_bytes()[64:])
    if len(pages) != 1080 * 4096:
        raise ValueError("The two-player chart expects 1,080 views")
    # The linked player predates Flight School. Keep the three new solo guide
    # bytes in each crossing record clear for the original linked page format.
    for i in range(0, len(pages), 4096):
        pages[i + 3981:i + 3984] = bytes(3)

    pilot = out / "pilot"
    deck = out / "deck"
    for folder in (pilot, deck):
        shutil.copytree(ROOT / folder.name, folder)
    flags = [
        "-DATLAS", "-DRESCUE", "-DPAIR_GAME_EMBEDDED", "-DPAIR_WIND_RASTER",
        "-Wf--opt-code-size", "-Wf--max-allocs-per-node50000", "-DPAIR_BANK=58",
    ]
    objects = []
    for name in ("air", "pair_link", "atlas-bank", "atlas-records", "skyway"):
        objects.append(name + ".o")
        subprocess.run([lcc, *flags, "-c", "-o", objects[-1], name + ".c"],
                       cwd=pilot, check=True)
    subprocess.run(
        [lcc, "-Wl-m", "-Wl-j", "-Wm-yC", "-Wm-yt0x1B", "-Wm-ya1", "-Wm-ynPAIRTEST",
         "-Wm-yo64", "-Wl-b_CODE_58=0x3a4000", "-o", "linked-code.gbc", *objects],
        cwd=pilot, check=True,
    )
    code = (pilot / "linked-code.gbc").read_bytes()
    used = [i for i in range(len(code) // BANK)
            if code[i * BANK:(i + 1) * BANK] != b"\xff" * BANK]
    if used != [0, 50, 58, 59]:
        raise ValueError(f"Unexpected link map. Used banks {used}")
    # These replace the solo code. Both games use the same art and missions.
    rom = bytearray(base)
    for i in used:
        rom[i * BANK:(i + 1) * BANK] = code[i * BANK:(i + 1) * BANK]
    rom[0x100:0x150] = base[0x100:0x150]
    rom.extend(pages)
    rom.extend(b"\xff" * (512 * BANK - len(rom)))
    rom[0x148] = 8
    rom[0x14D] = (-sum(rom[0x134:0x14D]) - 25) & 255
    rom[0x14E:0x150] = bytes(2)
    rom[0x14E:0x150] = (sum(rom) & 65535).to_bytes(2, "big")
    (out / "Wind-Atlas-Linked.gbc").write_bytes(rom)
    subprocess.run(
        [lcc, "-Wl-m", "-Wl-j", "-Wm-yC", "-Wm-yt0x19", "-Wm-ynCREWDECK",
         "-o", "Crew-Deck.gbc", "companion.c", "chart.c"],
        cwd=deck, check=True,
    )
    shutil.copyfile(deck / "Crew-Deck.gbc", out / "Crew-Deck.gbc")
    for path in sorted(out.glob("*.gbc")):
        print(digest(path.read_bytes()), path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--gbdk", type=Path, required=True)
    args = parser.parse_args()
    build(args.project, args.destination.resolve(), args.gbdk.resolve())
