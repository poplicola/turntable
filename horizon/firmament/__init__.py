"""Flightway, a low-altitude time trial for Turntable and Game Boy Color."""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def install(subs):
    new = subs.add_parser("flightway", help="Make a flight through the floating towers")
    new.add_argument("folder", type=Path)
    new.add_argument("--seed", default="142")
    new.add_argument("--title", default="FLIGHTWAY")
    new.add_argument("--world-seed", type=int, help="Draw new terrain from a seed between 0 and 65535")
    build = subs.add_parser("flightway-build", help="Rebuild flights from flightway.json")
    build.add_argument("folder", type=Path)
    for parser in (new, build):
        parser.add_argument("--no-play", action="store_true", help="Skip the emulator replay")


def run(args):
    from .build import run as make

    return make(args)
