"""Command line for the Turntable authoring kit."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__, toolchain
from .build import analyze, build
from .create import EXAMPLES, LAYOUTS, example, generate
from .world import load, validate


def parser():
    p = argparse.ArgumentParser(
        prog="turntable", description="Make a rotating island game for Game Boy Color."
    )
    p.add_argument("--version", action="version", version="Turntable " + __version__)
    commands = p.add_subparsers(dest="command", required=True)

    def add(name, help):
        return commands.add_parser(name, help=help, description=help)

    cards = add("postcards", "Add one 160 x 112 PNG per ending page to an island.")
    cards.add_argument("world", type=Path)
    cards.add_argument("images", nargs="+", type=Path)
    cards.add_argument("-o", "--output", type=Path, required=True)

    adventure = add("adventure", "Link 2 to 5 areas with quests and battery saves.")
    adventure.add_argument("manifest", type=Path)
    adventure.add_argument(
        "--gift",
        choices=("reach", "heart"),
        default="reach",
        help="Keeper choice in a verified playthrough. Same cartridge either way.",
    )
    adventure.add_argument("-o", "--output", type=Path, required=True)
    adventure.add_argument(
        "--verify", action="store_true", help="Play the campaign and record its controller inputs."
    )

    compact = add(
        "compact", "Try a three-area Adventure in 2 MiB. Replay every exit and preserve the original."
    )
    compact.add_argument("folder", type=Path)
    compact.add_argument("-o", "--output", type=Path, required=True)
    chain = add("journey", "Connect two to four islands and replay the full adventure.")
    chain.add_argument(
        "--race",
        type=int,
        nargs="+",
        metavar="SECONDS",
        help="Optional second mode. List one time limit per untimed island, in play order.",
    )
    chain.add_argument(
        "--prize", type=Path, help="Alternate final picture for a complete race (160 x 112 PNG)."
    )
    chain.add_argument("islands", type=Path, nargs="+")
    chain.add_argument("-o", "--output", type=Path, required=True)

    new = add("new", "Write an editable starter world. Existing files are never replaced.")
    new.add_argument("file", type=Path, nargs="?", default=Path("world.json"))
    choice = new.add_mutually_exclusive_group()
    choice.add_argument("--example", choices=EXAMPLES, default="moonfall")
    choice.add_argument(
        "--seed", type=int, help="Generate an island from an integer instead of using an example."
    )
    for field, options in (
        ("title", None),
        ("rule", ("gather", "sequence", "ferry")),
        ("hero", ("scout", "mage", "bot", "astronaut")),
        ("item", ("gem", "star", "key")),
        ("theme", ("meadow", "ember", "frost", "orbit")),
    ):
        new.add_argument("--" + field, choices=options)
    new.add_argument("--camera", choices=("perspective", "orthographic"))
    new.add_argument(
        "--terrain",
        choices=("terraced", "rolling"),
        help="Rolling hills use perspective with meadow, frost or ember.",
    )
    new.add_argument("--light", choices=("dawn", "mist"), help="Open at sunrise or in clearing mist.")
    new.add_argument("--views", type=int, choices=(16, 32, 64))
    new.add_argument("--layout", choices=LAYOUTS, help="Seeded island shape (default river).")
    new.add_argument("--count", type=int, help="Number of items on a seeded island, 1–5.")
    new.add_argument(
        "--zoom", action=argparse.BooleanOptionalAction, help="Enable or disable manual camera zoom."
    )
    new.add_argument(
        "--fly-after", type=int, metavar="N", help="Unlock flight after N pickups (0 for immediate)."
    )
    new.add_argument(
        "--orbit",
        action=argparse.BooleanOptionalAction,
        help="Orbit during the opening sky shot. A default shot is added if needed.",
    )
    new.add_argument(
        "--shot",
        type=int,
        nargs=4,
        action="append",
        metavar=("X", "Z", "LENS", "FRAMES"),
        help="Opening shot. Repeat up to eight times. Lenses 0–2, 12–240 ticks.",
    )
    new.add_argument("--seconds", type=int, help="Time to reach the exit, 1–255 seconds.")
    new.add_argument("--no-auto-walk", action="store_true")
    for name, help in (
        ("check", "Check the map and solve the quest without building."),
        ("preview", "Write an offline map editor and terrain preview. No GBDK needed."),
        ("build", "Compile a Game Boy Color ROM, offline inspector and reports."),
    ):
        c = add(name, help)
        c.add_argument("world", type=Path)
        if name != "check":
            c.add_argument(
                "-o",
                "--output",
                type=Path,
                default=Path("preview" if name == "preview" else "game-out"),
            )
        if name == "build":
            c.add_argument("--gbdk", type=Path, help="GBDK root folder containing bin/lcc.")
            c.add_argument(
                "--source",
                action="store_true",
                help="Compile from C with GBDK and include all generated source.",
            )
            c.add_argument(
                "--verify",
                action="store_true",
                help="Play to completion in PyBoy and check both turns.",
            )
    add("doctor", "Report installed versions and compiler availability.").add_argument(
        "--gbdk", type=Path
    )
    add("setup", "Download and verify a pinned GBDK release.").add_argument(
        "--dest", type=Path, help="Parent folder for gbdk/ (default ~/.turntable/4.6.0)."
    )
    test = add("test", "Play a build folder or a browser-exported ROM with controller inputs.")
    test.add_argument("folder", type=Path, metavar="BUILD_OR_ROM")
    test.add_argument(
        "--world", type=Path, help="For a browser ROM, the matching JSON map (default same name)."
    )
    test.add_argument(
        "-o", "--output", type=Path, help="New folder for evidence (default BUILD/test or NAME-test)."
    )
    duel = add("blind", "Rebuild two worlds or replay two verified builds for a blind judge.")
    duel.add_argument("first", type=Path)
    duel.add_argument("second", type=Path)
    duel.add_argument("-o", "--output", type=Path, required=True)
    duel.add_argument("--focus", required=True, help="One neutral judging question")
    duel.add_argument("--seconds", type=int, default=300, help="Wall time for both candidates")
    duel.add_argument("--frames", type=int, default=36000, help="Controller frame cap per replay")
    ballot = add("vote", "Record one blind vote, then reveal the candidate identities.")
    ballot.add_argument("folder", type=Path)
    ballot.add_argument("--scores", nargs=2, type=int, required=True, metavar=("A", "B"))
    ballot.add_argument("--judge", choices=("human", "ai"), required=True)
    ballot.add_argument("--reason", required=True)

    compare = add("compare", "Create a side-by-side comparison of previews or builds.")
    compare.add_argument("before", type=Path)
    compare.add_argument("after", type=Path)
    compare.add_argument("-o", "--output", type=Path, default=Path("comparison"))
    trial = add("playtest", "Build an island, play to victory twice and save a replay.")
    trial.add_argument("world", type=Path)
    trial.add_argument("-o", "--output", type=Path, required=True)
    ready = add(
        "deploy-check", "Check the ROM and prepare a read-only handoff. Never writes a cartridge."
    )
    ready.add_argument("folder", type=Path)
    clips = add("clips", "Export 15-second MP4s with the full LCD and game audio.")
    clips.add_argument("folder", type=Path)
    clips.add_argument(
        "--cut",
        nargs=2,
        type=int,
        action="append",
        metavar=("FIRST", "LAST"),
        help="Keep an inclusive range. Repeat in order up to 896 frames total.",
    )
    clips.add_argument("--buttons", type=Path, help="Replay a pad or Adventure buttons.json.")
    clips.add_argument("-o", "--output", type=Path, required=True)
    clips.add_argument("--layout", choices=("all", "horizontal", "square", "portrait"), default="all")
    film = add("movie", "Record a 15-second MP4 with cartridge audio from a verified build.")
    film.add_argument("folder", type=Path)
    film.add_argument("-o", "--output", type=Path, required=True)
    film.add_argument(
        "--buttons", type=Path, help="Use a pad session’s buttons.json, starting at frame 121."
    )
    timing = film.add_mutually_exclusive_group()
    timing.add_argument(
        "--cut",
        nargs=2,
        type=int,
        action="append",
        metavar=("FIRST", "LAST"),
        help="Keep an inclusive frame range. Repeat in order for up to 896 frames total.",
    )
    timing.add_argument("--full", action="store_true", help="Record the complete run after boot.")
    play = add("play", "Play a ROM at normal speed with a keyboard.")
    play.allow_abbrev = False
    play.add_argument("rom", type=Path)
    play.add_argument(
        "--resume", action="store_true", help="Keep local chapter checkpoints for this Adventure."
    )
    guide = add("guide", "Play a Turntable ROM using only visible directions and button presses.")
    guide.add_argument("rom", type=Path)
    guide.add_argument(
        "--turns",
        type=int,
        choices=range(4),
        default=0,
        help="Right turns before following directions",
    )
    guide.add_argument("-o", "--output", type=Path, default=Path("lcd-test"))
    pad = add("pad", "Play a list of button actions from the title and save the resulting screens.")
    pad.add_argument("folder", type=Path)
    pad.add_argument("actions", help='JSON list, e.g. [ "start", "b right", "up" ]')
    pad.add_argument(
        "--checkpoint", help="Replay to a named checkpoint from the verified build first."
    )
    pad.add_argument("-o", "--output", type=Path, default=Path("playthrough"))
    serve = add("serve", "Run the optional local MCP server over stdio.")
    serve.add_argument(
        "--workspace", type=Path, required=True, help="Where the server can write new projects."
    )
    serve.add_argument("--gbdk", type=Path)
    return p


def run(args):
    cmd = args.command
    if cmd == "postcards":
        from .postcards import read_png

        world = load(args.world)
        world["postcards"] = [read_png(path) for path in args.images]
        result = validate(world)
        with args.output.open("x", encoding="utf-8") as target:
            json.dump(result, target, indent=2)
            target.write("\n")
        return {"file": str(args.output), "pages": len(args.images)}
    if cmd == "compact":
        from .trio import repack

        return repack(args.folder, args.output)
    if cmd == "adventure":
        from .adventure import build as assemble

        if args.manifest.stat().st_size > 655360:
            raise ValueError("Adventure JSON must fit in 640 KiB")
        return assemble(
            json.loads(args.manifest.read_text(encoding="utf-8-sig")),
            args.output,
            verify=args.verify,
            gift=args.gift,
        )
    if cmd == "journey":
        from .journey import journey
        from .postcards import read_png

        return journey(
            [load(src) for src in args.islands],
            args.output,
            record=True,
            race=args.race,
            prize=read_png(args.prize) if args.prize else None,
        )
    if cmd == "new":
        if args.count is not None and args.seed is None:
            raise ValueError("--count requires --seed")
        if args.layout is not None and args.seed is None:
            raise ValueError("--layout requires --seed")
        w = (
            example(args.example)
            if args.seed is None
            else generate(
                args.seed,
                count=3 if args.count is None else args.count,
                layout=args.layout or "river",
            )
        )
        for k in ("title", "theme", "rule", "hero", "item", "views", "camera", "terrain", "seconds"):
            if getattr(args, k) is not None:
                w[k] = getattr(args, k)
        if args.camera == "orthographic" and args.layout in ("crater", "causeways"):
            w.pop("cinema", None)
        if args.terrain == "rolling" and args.camera is None:
            w["camera"] = "perspective"
        if args.no_auto_walk:
            w["auto_walk"] = False
        if (
            args.shot
            or args.light
            or args.fly_after is not None
            or args.zoom is not None
            or args.orbit is not None
        ):
            if args.camera is None:
                w["camera"] = "perspective"
            scene = w.setdefault("cinema", {})
            if args.shot:
                scene["shots"] = [
                    dict(zip(("x", "z", "lens", "frames"), shot, strict=True)) for shot in args.shot
                ]
            if args.orbit is not None:
                scene["orbit"] = args.orbit
                if args.orbit and not scene.get("shots"):
                    scene["shots"] = [{"x": 7, "z": 7, "lens": 2, "frames": 145}]
            if args.light:
                scene["light"] = args.light
                if not scene.get("shots"):
                    scene["shots"] = [{"x": 7, "z": 7, "lens": 2, "frames": 80}]
            if args.zoom is not None:
                scene["zoom"] = args.zoom
            if args.fly_after is not None:
                scene["flight"] = args.fly_after
        doc = validate(w)
        args.file.parent.mkdir(parents=True, exist_ok=True)
        with args.file.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(doc, indent=2) + "\n")
        return {"file": str(args.file), **analyze(doc)}
    if cmd == "setup":
        root = toolchain.install(args.dest)
        return {
            "gbdk": str(root),
            "version": toolchain.version(root),
            "use_with": "--gbdk " + str(root),
        }
    if cmd == "doctor":
        from importlib.metadata import PackageNotFoundError, version

        result = {
            **toolchain.status(args.gbdk),
            "turntable": __version__,
            "python": sys.version.split()[0],
        }
        for name in ("numpy", "pillow", "pyboy", "mcp"):
            try:
                result[name] = version(name)
            except PackageNotFoundError:
                result[name] = "not installed"
        return result
    if cmd == "check":
        return analyze(load(args.world))
    if cmd in ("preview", "build"):
        report = build(
            load(args.world),
            args.output,
            preview=cmd == "preview",
            verify=getattr(args, "verify", False),
            source=getattr(args, "source", False),
            gbdk=getattr(args, "gbdk", None),
        )
        return {
            "folder": str(args.output.resolve()),
            **{k: v for k, v in report.items() if k != "frames"},
        }
    if cmd == "playtest":
        from .handoff import playtest

        return playtest(load(args.world), args.output)
    if cmd == "deploy-check":
        from .handoff import deploy_check

        return deploy_check(args.folder)
    if cmd == "clips":
        from .clips import clips

        return clips(args.folder, args.output, args.layout, buttons=args.buttons, cuts=args.cut)
    if cmd == "movie":
        from .movie import movie

        return movie(args.folder, args.output, full=args.full, buttons=args.buttons, cuts=args.cut)
    if cmd == "guide":
        from .lcd import follow

        return {"folder": str(args.output.resolve()), **follow(args.rom, args.output, args.turns)}
    if cmd == "test":
        from .playtest import test_build, test_download

        if args.folder.is_file():
            output = args.output or args.folder.with_name(args.folder.stem + "-test")
            result = test_download(args.folder, args.world, output)
        else:
            if args.world:
                raise ValueError("Pass --world with a downloaded .gbc file")
            output = args.output or args.folder / "test"
            result = test_build(args.folder, output)
        return {"folder": str(output.resolve()), **result}
    if cmd == "blind":
        from .blind import blind

        return blind(args.first, args.second, args.output, args.focus, args.seconds, args.frames)
    if cmd == "vote":
        from .blind import vote

        return vote(args.folder, *args.scores, args.reason, args.judge)
    if cmd == "compare":
        from .compare import compare

        return compare(args.before, args.after, args.output)
    if cmd == "pad":
        from .pad import play_inputs

        return {
            "folder": str(args.output.resolve()),
            **play_inputs(
                args.folder, json.loads(args.actions), args.output, checkpoint=args.checkpoint
            ),
        }
    if cmd == "serve":
        from .server import serve

        serve(args.workspace, args.gbdk)
    if cmd == "play":
        from contextlib import nullcontext
        from io import BytesIO

        from pyboy import PyBoy

        from .checkpoints import session

        if not args.rom.is_file():
            raise FileNotFoundError(args.rom)
        rom = args.rom.read_bytes()
        with session(rom) if args.resume else nullcontext() as save:
            ram = save.ram() if save else bytes(8192)
            if save:
                print(f"Local checkpoints on. Starting in area {save.record[1] + 1}.")
            elif b"TTQUEST2" in rom:
                print("Temporary play. Add --resume to keep Adventure checkpoints.")
            print("Arrows to move, A and S for A and B, Return for Start, Backspace for Select.")
            game = PyBoy(BytesIO(rom), window="SDL2", scale=4, ram_file=BytesIO(ram))
            try:
                game.set_emulation_speed(1)
                while game.tick():
                    if save:
                        save.update(game)
            finally:
                game.stop(False)


def main():
    args = parser().parse_args()
    try:
        result = run(args)
    except (ValueError, OSError, RuntimeError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f"turntable: {exc}", file=sys.stderr)
        return 1
    if result is not None:
        print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
