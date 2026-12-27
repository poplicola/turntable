"""Turntable Horizon • make, play and compare Game Boy Color games."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

import islands
from maker import expand, make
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
        task = "1 pickup" if m["pickups"] == 1 else f"{m['pickups']} pickups"
        if "shots" in m:
            task = f"{m['shots']} shots"
        if "course" in m or "gust_period" in m:
            task = "1 ring" if m["pickups"] == 1 else f"{m['pickups']} rings"
        if "rides" in m:
            task = "Cable car"
        print(
            f"{mission['voyage']:5}  {mission['title']:16}  {mission['moves']:3}      {mission['quarter_turns']:2}     {task}",
            flush=True,
        )
    if "quest" in details[0]:
        import quest

        story = quest.read(maps)
        for partner, route in zip(story["partners"], story["routes"], strict=True):
            names = [details[n - 1]["title"] for n in route]
            print(partner, " -> ".join(names), flush=True)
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
    if count==1:
        return f"{label}-1-Isle-{checksum[:8]}.gbc"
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
        unit = "mission" if results["missions"] == 1 else "missions"
        print(f"Verified {results['missions']} {unit} in {results['frames']} frames with PyBoy")
        if "alternate" in results:
            second = results["alternate"]
            print(f"Verified {second['partner']} route in {second['frames']} frames")
            print("Alternate", (folder / "replay/alternate/play.png").resolve())
        from logbook import sheet

        print("Listen", (folder / "Listen.html").resolve())
        print("Logbook", sheet(rom, details, results).resolve())
        print("Screens", (folder / "replay/play.png").resolve())
        if (maps.parent / "brief.json").is_file():
            import playtest

            playtest.finish(rom, maps)
    return rom


def main(args=None):
    p = argparse.ArgumentParser(
        prog="start.py",
        description=__doc__,
        epilog='Use python3 start.py prepare to set up offline play. Try python3 start.py pitch "A lunar train" -o Moon. For Pocket Worlds, use python3 arcade.py --help.',
    )
    subs = p.add_subparsers(dest="cmd", required=True)
    create = subs.add_parser("new", help="Create an original campaign and play through the ROM")
    create.add_argument("folder", type=Path)
    create.add_argument("--title", default="FAR HARBOR")
    create.add_argument("--seed", type=int, default=17)
    create.add_argument("--count", type=int, choices=range(2, 6), default=5)
    create.add_argument("--maps-only", action="store_true")
    create.add_argument("--quest", action="store_true", help="Add crew, inventory, choices and checkpoints")
    saga = subs.add_parser("quest", help="Make a connected quest with the Kitefall cast and sprites")
    saga.add_argument("folder", type=Path)
    saga.add_argument("--title", default="KITEFALL")
    saga.add_argument("--seed", type=int, default=707)
    saga.add_argument("--count", type=int, choices=range(2, 6), default=5)
    saga.add_argument("--maps-only", action="store_true")
    grow = subs.add_parser("expand", help="Add islands before the finale in a fresh folder")
    grow.add_argument("maps", type=Path)
    grow.add_argument("folder", type=Path)
    grow.add_argument("--seed", type=int, default=17)
    grow.add_argument("--count", type=int, choices=(3, 4, 5), default=5)
    grow.add_argument("--maps-only", action="store_true")
    build = subs.add_parser("build", help="Compile the bundled example or a folder of maps")
    for task in (create, saga):
        task.add_argument("--terrain",choices=("highlands","rolling","terraced"),help="Choose the shape of ground and slopes")
    for task in [build, create, saga, grow]:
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
    reel.add_argument("--run",help="Use up to 15 seconds of a Run.json, opening, auto or alternate")
    reel.add_argument("--end-frame",type=int,help="Last input frame to include, starting at 1")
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
    coast=subs.add_parser("coast",help="Write Island Studio for the browser")
    coast.add_argument("-o","--out",type=Path,default=Path("Island Studio.html"))
    coast.add_argument("--seed",type=int,default=411,help="Generate new terrain for islands 3 to 5")
    restore=subs.add_parser("coast-build",help="Restore the islands and verify the cartridge")
    restore.add_argument("project",type=Path)
    restore.add_argument("-o","--out",type=Path,required=True)
    offline=subs.add_parser("maker",help="Build a standalone browser game maker")
    offline.add_argument("-o","--out",type=Path,default=Path("Make a Game.html"))
    offline.add_argument("--seed",default="lantern")
    offline.add_argument("--short",action="store_true",help="Pack three stages per setting instead of fifteen")
    cart = subs.add_parser("cart", help="Verify a ROM and prepare an offline handheld test")
    cart.add_argument("rom",type=Path)
    cart.add_argument("--boot",action="store_true",help="Boot a standalone ROM without a button recording")
    cart.add_argument("--against",type=Path,help="Compare to result.json, returning 2 for any changes")
    cart.add_argument("-o","--out",type=Path)
    import playtest
    import studio

    import depths

    depths.install(subs)
    import firmament

    firmament.install(subs)
    older = subs.add_parser("port", help="Bring a copy of older Turntable maps into Horizon")
    older.add_argument("maps",type=Path,nargs="+")
    older.add_argument("-o","--out",type=Path,required=True)
    older.add_argument("--terrain",choices=("highlands","terraced","rolling"))
    older.add_argument("--maps-only",action="store_true")
    desk = subs.add_parser("sculpt", help="Draw and play a new 3D island in a local browser")
    desk.add_argument("-o","--out", type=Path, help="Write a standalone map sketcher instead of starting a session")
    desk.add_argument("--no-browser", action="store_true", help="Print the local link without opening it")
    arch = subs.add_parser("terrain-build",help="Turn a saved map or voyage into a playable game")
    arch.add_argument("project",type=Path)
    arch.add_argument("-o","--out",type=Path,required=True)
    book = subs.add_parser("story",help="Write an offline quest editor")
    book.add_argument("project",type=Path)
    book.add_argument("-o","--out",type=Path,default=Path("Storybook.html"))
    book = subs.add_parser("story-build",help="Rebuild a Storybook project and play both guides")
    book.add_argument("project",type=Path)
    book.add_argument("-o","--out",type=Path,required=True)
    example = subs.add_parser("example",help="Build one Field Kit game. Run example on its own to list names.")
    example.add_argument("name",nargs="?")
    example.add_argument("-o","--out",type=Path)
    remix = subs.add_parser("remix",help="Rebuild an Island Studio save, Field Kit project ZIP or folder with a playable replay")
    remix.add_argument("source",type=Path)
    remix.add_argument("--score",type=Path,help="Apply edits from Save music only to a fresh copy")
    remix.add_argument("-o","--out",type=Path,required=True)
    release = subs.add_parser("release-check", help="Check copied release files and offline HTML links")
    release.add_argument("folder", type=Path)
    release.add_argument("-o", "--out", type=Path, help="Write a fresh receipt outside the release folder")
    audit = subs.add_parser("verify-kit",help="Check all Field Kit links, rebuild projects and match their replays")
    audit.add_argument("folder",type=Path)
    audit.add_argument("--quick",action="store_true",help="Skip fresh builds and replay comparisons")
    kit = subs.add_parser("kit", help="Record nine games and bundle the offline editors")
    kit.add_argument("folder", type=Path)
    kit.add_argument("--short", action="store_true", help="Pack three stages per Maker setting")
    school = subs.add_parser("hangar", help="Build an offline Flightway route editor")
    school.add_argument("-o","--out",type=Path,default=Path("Flight School.html"))
    school.add_argument("--seed",default="142")
    school.add_argument("--project",type=Path)
    school.add_argument("--mission",choices=("rings", "rescue"),default="rings")
    player = subs.add_parser("play", help="Make one offline playable HTML file from a ROM")
    player.add_argument("--run", help="Bundle a Run.json, opening for the fly-in, auto for the tested route or alternate for the other guide")
    player.add_argument("rom", type=Path)
    player.add_argument("-o", "--out", type=Path)
    lantern=subs.add_parser("lantern",help="Make a first-person dungeon editor that runs offline")
    lantern.add_argument("--seed",default="moon",help="A word or number that chooses the floor plan")
    lantern.add_argument("--project",type=Path,help="Open a depths.json file or project folder")
    lantern.add_argument("-o","--out",type=Path,default=Path("Lantern.html"))
    playtest.install(subs)
    studio.add_arguments(subs)
    args = p.parse_args(args)
    try:
        if args.cmd in ("flightway", "flightway-build", "flightway-check"):
            return firmament.run(args)
        if args.cmd == "release-check":
            import releasecheck
            return releasecheck.run(args)
        if args.cmd == "port":
            from importer import write
            return write(args.maps,args.out,args.terrain,args.maps_only)
        if args.cmd == "sculpt":
            import sculpt
            return sculpt.write(args.out) if args.out else sculpt.serve(not args.no_browser)
        if args.cmd == "terrain-build":
            import sculpt
            return sculpt.restore(args.project,args.out)
        if args.cmd == "story":
            import storybook
            return storybook.write(args.project,args.out)
        if args.cmd == "story-build":
            import storybook
            maps=storybook.restore(args.project,args.out)
            rom=compile_game(maps,args.out/"builds",HERE/"island-runtime.json",True)
            from consolekit import standalone
            for route in ("auto","alternate"):
                standalone(rom,rom.parent/("Watch-"+route+".html"),run=route)
            return
        if args.cmd == "example":
            import fieldkit
            if args.name is None and args.out is None:
                for name, _, action, *_ in fieldkit.GAMES:
                    print(name,"•",action)
                return
            if not args.name or not args.out:
                raise ValueError('Choose a game and a fresh folder. Try example "Far Vale" -o Fox')
            return fieldkit.example(args.name,args.out)
        if args.cmd == "remix":
            import remix
            remix.build(args.source,args.out,args.score)
            return
        if args.cmd == "verify-kit":
            import kitcheck
            kitcheck.verify(args.folder,args.quick)
            return
        if args.cmd == "kit":
            import fieldkit
            return fieldkit.make(args.folder, args.short)
        if args.cmd == "hangar":
            import hangar
            import json as data
            src = args.project
            if src and src.is_dir():
                candidates = [src / name for name in ("flightway.json", "rescue.json") if (src / name).is_file()]
                if len(candidates) != 1:
                    raise ValueError("Choose flightway.json or rescue.json explicitly")
                src = candidates[0]
            return hangar.write(args.out, args.seed, data.loads(src.read_text(encoding="utf-8")) if src else None, mission=args.mission)
        if args.cmd == "play":
            from consolekit import standalone
            return standalone(args.rom, args.out, run=args.run)
        if args.cmd=="lantern":
            from lantern import write
            return write(args.out,args.seed,project=args.project)
        if args.cmd in ("depths","depths-build","depths-check"):
            return depths.run(args)
        if playtest.run(args, compile_game, HERE / "island-runtime.json"):
            return
        if args.cmd in ("coast","coast-build"):
            import coastline
            if args.cmd=="coast":
                return coastline.write(args.out,args.seed)
            maps=coastline.restore(args.project,args.out)
            return compile_game(maps,args.out/"builds",HERE/"island-runtime.json",True)
        if args.cmd == "maker":
            from cabinet.maker import write
            return write(args.out, args.seed, args.short)
        if args.cmd == "cart":
            import cartcheck
            return cartcheck.run(args)
        if args.cmd == "sound":
            return studio.run(args)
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

            print("Clip", write(args.rom,args.out,run=args.run,end=args.end_frame).resolve())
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
        if args.cmd in ("new", "quest"):
            name = args.title.upper().strip()
            if not re.fullmatch("[A-Z1-5 ]{1,16}", name):
                raise ValueError("Use 1 to 16 letters, spaces and the digits 1 to 5 in your title")
            if args.folder.exists():
                raise FileExistsError(
                    f'Choose a new folder. To rebuild, use build "{args.folder}/maps"'
                )
            maps = args.folder / "maps"
            make(maps, args.seed, name, args.count, terrain=args.terrain)
            if args.cmd == "quest" or args.quest:
                import quest

                story = quest.dress(maps) if args.cmd == "quest" else quest.attach(maps)
                print("Quest", story.resolve())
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
        if maps.is_file() and maps.suffix.lower()==".json":
            from tempfile import TemporaryDirectory
            from shutil import copyfile
            with TemporaryDirectory() as td:
                folder=Path(td)/"maps"
                folder.mkdir()
                if maps.stat().st_size>131072:
                    raise ValueError("Choose one island file up to 128 KiB")
                copyfile(maps,folder/"1.json")
                if args.cmd=="check":
                    report(folder)
                    return
                rom=compile_game(folder,args.out or maps.parent/"builds",args.runtime,not args.no_play)
                if not args.no_play:
                    from consolekit import standalone
                    standalone(rom,rom.parent/"Watch.html",run="auto")
                return
        if args.cmd == "check":
            report(maps)
        else:
            out = args.out or (maps.parent / "builds")
            compile_game(maps, out, args.runtime, not args.no_play)
    except (ValueError, RuntimeError, OSError, ImportError) as exc:
        p.exit(1, f"Unable to finish. {exc}\n")


if __name__ == "__main__":
    main()
