"""First-person dungeon authoring, rendering and cartridge support."""

from pathlib import Path


def install(subs):
    new = subs.add_parser("depths", help="Make a first-person lantern adventure")
    new.add_argument("folder", type=Path)
    new.add_argument("--seed", default="moon")
    new.add_argument("--title", default="MOTHLIGHT")
    new.add_argument("--count", type=int, choices=range(1, 6), default=3)
    new.add_argument("--maps-only", action="store_true", help="Write the editable JSON only")
    build = subs.add_parser("depths-build", help="Rebuild a vault from depths.json")
    check = subs.add_parser("depths-check", help="Check every reachable state before rendering")
    for parser in (build, check):
        parser.add_argument("folder", type=Path)
    for parser in (new, build):
        parser.add_argument("--no-play", action="store_true", help="Skip the emulator replay")


def run(args):
    from .build import run as create

    return create(args)
