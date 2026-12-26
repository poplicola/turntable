"""Build an editable Pocket Worlds cartridge with the same Python setup as Horizon."""

from pathlib import Path
import argparse
import json
import sys
from hashlib import sha256
from tempfile import TemporaryDirectory
from cabinet.stages import MODES


def board_title(text):
    """Use the same sixteen cells as the browser editor and the game menu."""
    from cabinet.rules import check_name

    title = " ".join(text.upper().split())
    check_name(title)
    return title


def parser():
    p = argparse.ArgumentParser(description="Turntable • Pocket Worlds")
    sub = p.add_subparsers(dest="command", required=True)
    for k, h in [
        ("gallery", "Play all five games on one cartridge"),
        ("new", "Start a game with 1–15 stages"),
        ("build", "Rebuild an edited project"),
        ("check", "Solve every stage without rendering"),
        ("relink", "Developer tool. Recompile the cartridge template."),
    ]:
        a = sub.add_parser(k, help=h)
        if k == "new":
            from cabinet.places import PLACES
            a.add_argument("--place",choices=PLACES,help="Choose scenery, names and a score")
            a.add_argument("mode", choices=MODES)
            a.add_argument(
                "--title", help="Game title on all stages. Use 1–16 letters, numbers or spaces."
            )
            a.add_argument(
                "--count",
                type=int,
                choices=range(1, 16),
                default=3,
                help="Stages on one cartridge (default 3)",
            )
        if k in ("new", "gallery"):
            a.add_argument(
                "--seed", help="Make new, solvable boards from a word or number"
            )
        if k in ("build", "check"):
            a.add_argument("source", type=Path)
        if k == "check":
            continue
        a.add_argument(
            "-o", "--out", type=Path, required=True, help="Choose a fresh destination"
        )
        if k == "relink":
            a.add_argument("--gbdk", type=Path, required=True)
        else:
            a.add_argument(
                "--no-video",
                action="store_true",
                help="Skip the movie. Still play every stage on the cartridge.",
            )
            a.add_argument(
                "--cache",
                type=Path,
                default=Path(__file__).resolve().parent / ".cache" / "cabinet",
            )
    return p


def run(args):
    from cabinet.build import check, build, relink
    from cabinet.remix import series
    from cabinet.replay import verify, movie

    if args.command == "relink":
        relink(args.gbdk, args.out)
        return
    if args.command != "check" and args.out.exists():
        raise ValueError("Choose a new folder. Existing projects are never replaced.")
    if args.command in ("new", "gallery"):
        title = board_title(args.title) if getattr(args, "title", None) is not None else None
        modes = MODES if args.command == "gallery" else [args.mode]
        games = [series(mode, getattr(args, "count", 3), args.seed) for mode in modes]
        if getattr(args, "place", None):
            from cabinet.places import dress
            dress(games[0],args.place,args.seed,title)
        if title is not None:
            games[0]["title"] = title
    else:
        source = args.source / "project.json" if args.source.is_dir() else args.source
        games = json.loads(source.read_text(encoding="utf-8"))
    boards = check(games)
    rows = []
    for b, r, route in boards:
        print(
            f"{b.mode:8} {b.spec['name']:16} {len(route):2} of {b.spec['limit']:2} moves",
            flush=True,
        )
        rows.append(
            dict(mode=b.mode, name=b.spec["name"], limit=b.spec["limit"], route=route)
        )
    if args.command == "check":
        return
    dest = args.out.resolve()
    dest.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        out = Path(tmp) / "cartridge"
        out.mkdir()
        print(f"Packing {len(boards) * 64} views", flush=True)
        rom = build(boards, args.cache)
        label = "Pocket Worlds" if len(games) > 1 else games[0]["title"].title()
        tag = sha256(rom).hexdigest()
        name = "-".join(label.split()) + "-" + tag[:10] + ".gbc"
        (out / name).write_bytes(rom)
        (out / "SHA256.txt").write_text(f"{tag}  {name}\n")
        (out / "project.json").write_text(
            json.dumps(games, indent=2) + "\n", encoding="utf-8"
        )
        print("Playing every stage using the D-pad and buttons", flush=True)
        run = verify(rom, boards, out, compact=True)
        from cabinet.editor import write

        write(out / "Boards.html", rom, games)
        evidence = dict(
            source=sha256((out / "project.json").read_bytes()).hexdigest(),
            sha256=tag,
            stages=rows,
            frames=len(run.frames),
            checks=len(run.markers),
        )
        (out / "solved.json").write_text(json.dumps(evidence, indent=2) + "\n")
        if not args.no_video:
            movie(run, out)
        if dest.exists():
            raise FileExistsError(dest)
        out.rename(dest)
    print(f"Verified {len(boards)} stages in {len(run.frames)} frames.\n{dest / name}")


if __name__ == "__main__":
    args = parser().parse_args()
    import start

    if not start.ready():
        sys.exit(start.run("arcade.py"))
    try:
        run(args)
    except (OSError, ValueError, TypeError, RuntimeError, KeyError, IndexError) as exc:
        sys.exit(f"Arcade: {exc}")
