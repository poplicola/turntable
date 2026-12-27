"""Flightway, low-altitude racing and rescues for Turntable and Game Boy Color."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def install(subs):
    new = subs.add_parser("flightway", help="Make a ring race or rescue mission")
    new.add_argument("folder", type=Path)
    new.add_argument("--seed", default="142")
    new.add_argument("--title")
    new.add_argument("--mission", choices=("rings", "rescue"), default="rings")
    new.add_argument("--world-seed", type=int, help="Draw new terrain from a seed between 0 and 65535")
    build = subs.add_parser("flightway-build", help="Rebuild flights from flightway.json or rescue.json")
    build.add_argument("folder", type=Path)
    check = subs.add_parser("flightway-check", help="Match a flight project, exported cartridge and optional offline player")
    check.add_argument("project", type=Path)
    check.add_argument("rom", type=Path)
    check.add_argument("--player", type=Path, help="Check a standalone Play.html against this cartridge")
    check.add_argument("--run", type=Path, help="Check a saved Turntable Run 1 against this cartridge and player")
    check.add_argument("--play", action="store_true", help="Also replay every route with native display and timing checks")
    check.add_argument("-o", "--out", type=Path, help="Write a new JSON receipt; never replace an existing file")
    for parser in (new, build):
        parser.add_argument("--no-play", action="store_true", help="Skip the emulator replay")


def run(args):
    if args.cmd == "flightway-check":
        from .exportcheck import run as check
        return check(args)
    from .build import run as make

    return make(args)
