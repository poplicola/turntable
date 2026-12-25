"""Turntable Islands • create, check and play through a Game Boy Color campaign."""

import argparse
import json
import re
from pathlib import Path
from hashlib import sha256
import islands
from maker import make, expand
from verify import verify

HERE = Path(__file__).resolve().parent


def report(maps):
    if not maps.is_dir():
        raise ValueError(f"No maps folder at {maps}")
    files = sorted(maps.glob("*.json"))
    _, details = islands.inspect_campaign(files)
    print("Trip   Island            Moves    Turns   Challenge", flush=True)
    for mission in details:
        m = mission
        task = f"{m['pickups']} pickups"
        if "shots" in m:
            task = f"{m['shots']} shots"
        if "course" in m or "gust_period" in m:
            task = f"{m['pickups']} rings"
        if "rides" in m:
            task = "Cable car"
        print(
            f"{mission['voyage']:5}  {mission['title']:16}  {mission['moves']:3}      {mission['quarter_turns']:2}     {task}",
            flush=True,
        )
    return files, details


def next_build(out):
    for n in range(1, 100000):
        folder = out / f"run-{n:03}"
        try:
            folder.mkdir(parents=True)
            return folder
        except FileExistsError:
            continue
    raise ValueError("Choose a fresh destination")


def cartridge_filename(title, count, checksum):
    # Many emulators choose a battery-save file from the ROM basename.
    label = "-".join(title.title().split())
    return f"{label}-{count}-Isles-{checksum[:8]}.gbc"


def compile_game(maps, out, template, play):
    files, details = report(maps)
    data = islands.build(files, template, out / ".cache")
    folder = next_build(out)
    checksum = sha256(data).hexdigest()
    rom = folder / cartridge_filename(details[0]["title"], len(files), checksum)
    with rom.open("xb") as f:
        f.write(data)
    (folder / "routes.json").write_text(json.dumps(details, indent=2) + "\n")
    (folder / "SHA256.txt").write_text(f"{checksum}  {rom.name}\n")
    print("ROM", rom.resolve(), flush=True)
    from inspector import write

    print("Inspector", write(rom).resolve())
    if play:
        results = verify(rom, maps, folder / "replay")
        print(f"Verified {results['missions']} missions in {results['frames']} frames with PyBoy")
        from logbook import sheet

        print("Listen", (folder / "Listen.html").resolve())
        print("Logbook", sheet(rom, details, results).resolve())
        print("Screens", (folder / "replay/play.png").resolve())
    return rom


def main(args=None):
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest="cmd", required=True)
    create = subs.add_parser("new", help="Create an original campaign and play through the ROM")
    create.add_argument("folder", type=Path)
    create.add_argument("--title", default="FAR HARBOR")
    create.add_argument("--seed", type=int, default=17)
    create.add_argument("--count", type=int, choices=range(2, 6), default=5)
    create.add_argument("--maps-only", action="store_true")
    grow = subs.add_parser("expand", help="Add islands before the finale in a fresh folder")
    grow.add_argument("maps", type=Path)
    grow.add_argument("folder", type=Path)
    grow.add_argument("--seed", type=int, default=17)
    grow.add_argument("--count", type=int, choices=(3, 4, 5), default=5)
    grow.add_argument("--maps-only", action="store_true")
    build = subs.add_parser("build", help="Compile the bundled example or a folder of maps")
    for task in [build, create, grow]:
        task.add_argument(
            "--no-play", action="store_true", help="Build without emulator verification"
        )
        task.add_argument("--runtime", type=Path, default=HERE / "island-runtime.json")
        task.add_argument("-o", "--out", type=Path)
    scan = subs.add_parser("check", help="Solve the routes without drawing the terrain")
    for task in (build, scan):
        task.add_argument("maps", nargs="?", type=Path, default=HERE / "islands")
    mix = subs.add_parser("mix", help="Compare ROM audio, music alone and effects alone")
    mix.add_argument("rom", type=Path)
    mix.add_argument("-o", "--out", type=Path)
    reel = subs.add_parser("reel", help="Capture 15 seconds of gameplay from a ROM")
    reel.add_argument("rom", type=Path)
    reel.add_argument("-o", "--out", type=Path)
    editor = subs.add_parser("editor", help="Save an offline Wakebreak cartridge editor")
    editor.add_argument("file", type=Path, nargs="?", default=Path("Water Race.html"))
    inspect = subs.add_parser("inspect", help="Explore an Islands cartridge offline")
    inspect.add_argument("rom", type=Path)
    inspect.add_argument("-o", "--out", type=Path)
    race = subs.add_parser("race", help="Make a new three-course speedboat game")
    race.add_argument("--seed", type=int)
    rebuild = subs.add_parser("race-build", help="Rebuild and test your courses.json")
    for task in (race, rebuild):
        task.add_argument("folder", type=Path)
    bench = subs.add_parser("bench", help="Check camera turns against the cartridge in PyBoy")
    bench.add_argument("rom", type=Path)
    bench.add_argument("--island", type=int, help="Check one island, starting at 1")
    bench.add_argument("-o", "--out", type=Path)
    args = p.parse_args(args)
    try:
        if args.cmd == "bench":
            from cadence import measure

            folder = next_build(args.out or args.rom.parent / "benchmarks")
            measure(args.rom, folder, args.island)
            print("Camera report", folder.resolve())
            return
        if args.cmd == "mix":
            from mixcheck import compare

            folder = next_build(args.out or args.rom.parent / "mixes")
            print("Listen", compare(args.rom, folder).resolve())
            return
        if args.cmd == "reel":
            from reel import write

            print("Clip", write(args.rom, args.out).resolve())
            return
        if args.cmd == "editor":
            from channel.editor import write

            print("Editor", write(args.file).resolve())
            return
        if args.cmd == "inspect":
            from inspector import write

            print("Inspector", write(args.rom, args.out).resolve())
            return
        if args.cmd in ("race", "race-build"):
            from channel.build import run

            return run(args)
        if args.cmd == "new":
            name = args.title.upper().strip()
            if not re.fullmatch("[A-Z1-5 ]{1,16}", name):
                raise ValueError("Use 1 to 16 letters, spaces and the digits 1 to 5 in your title")
            if args.folder.exists():
                raise FileExistsError(
                    f'Choose a new folder. To rebuild, use build "{args.folder}/maps"'
                )
            maps = args.folder / "maps"
            make(maps, args.seed, name, args.count)
            print(f"Maps in {maps.resolve()} • seed {args.seed}")
            if args.maps_only:
                report(maps)
                return
        elif args.cmd == "expand":
            maps = expand(args.maps, args.folder, args.seed, args.count)
            print(f"Longer campaign in {maps.resolve()} • seed {args.seed}")
            if args.maps_only:
                report(maps)
                return
        else:
            maps = args.maps
        if args.cmd == "check":
            report(maps)
        else:
            out = args.out or (maps.parent / "builds")
            compile_game(maps, out, args.runtime, not args.no_play)
    except (ValueError, RuntimeError, OSError, ImportError) as exc:
        p.exit(1, f"Unable to finish. {exc}\n")


if __name__ == "__main__":
    main()
