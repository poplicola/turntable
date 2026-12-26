"""Build and replay a repeatable set of games using the same CLI as a creator."""

import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
ISLANDS = ("beacon", "post", "rail", "forge", "case", "garden", "frost")
BOARDS = ("vault", "golf", "flight", "tactics", "slide")
GAMES = (*ISLANDS, *BOARDS, "gallery", "race", "quest", "depths", "flightway")
LENGTHS = (15, 2, 10, 3, 12, 4, 9, 5, 8, 6)


def arguments(game, index, seed):
    args = ["pitch", "A playable adventure", "--seed", str(seed)]
    if game in ISLANDS:
        count = LENGTHS[index % len(LENGTHS)]
        pace = ("steady", "gentle", "tight")[index % 3]
        args += ["--game", "island", "--arc", game, "--pace", pace]
    else:
        args += ["--game", game]
        if game == "quest":
            islands=(5,2,3,4)[index%4]
            return [*args,"--count",str(islands),"--terrain",("highlands","rolling","terraced")[index%3]],3*islands
        if game in ("depths","flightway"):
            n=1+index%(5 if game=="depths" else 6)
            return [*args,"--count",str(n)],n
        if game == "race":
            return args, 3
        if game == "gallery":
            return args, 15
        count = 15 - (index * 7 % 15)
    return [*args, "--count", str(count)], count


def run(args):
    command = [sys.executable, str(ROOT / "start.py"), *map(str, args)]
    result = subprocess.run(command, capture_output=True, timeout=300)
    if result.returncode:
        details = (result.stdout + result.stderr).decode("utf-8", "replace")[-2400:]
        raise RuntimeError(details)


def exercise(folder, game, index, seed, turns):
    args, count = arguments(game, index, seed)
    start = monotonic()
    run([*args, "-o", folder])
    reports = list(folder.rglob("design/review.json"))
    if len(reports) != 1:
        raise ValueError(f"Expected one verified review, found {len(reports)}")
    review = json.loads(reports[0].read_text(encoding="utf-8"))
    build = reports[0].parent.parent
    (rom,) = build.glob("*.gbc")
    digest = hashlib.sha256(rom.read_bytes()).hexdigest()
    if digest != review["sha256"] or len(review["scenes"]) != count:
        raise ValueError("Review doesn't match the requested stages and cartridge")
    if not (build / "design/Review.html").is_file():
        raise ValueError("No playable review")
    if game in ("quest","depths","flightway"):
        run(["cart",rom])
        run(["play",rom,"--run","auto","-o",build/"Watch.html"])
        if game=="quest":
            run(["play",rom,"--run","alternate","-o",build/"Another path.html"])
    if turns:
        run(["bench", rom])
    return dict(
        game=game,
        seed=seed,
        stages=count,
        sha256=digest,
        seconds=round(monotonic() - start, 2),
        args=args,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--game",
        choices=GAMES,
        action="append",
        help="Repeat to select more games. Default is all.",
    )
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--seed", type=int, default=2027)
    p.add_argument(
        "--turns",
        action="store_true",
        help="Also compare on-screen turns with packed views.",
    )
    p.add_argument(
        "--keep",
        type=Path,
        help="Keep all projects in a new folder instead of temporary storage.",
    )
    opts = p.parse_args()
    if opts.rounds < 1 or opts.seed < 0:
        p.error("Use a positive round count and a nonnegative seed")
    if opts.keep:
        opts.keep.mkdir(parents=True)
    for r in range(opts.rounds):
        for game in dict.fromkeys(opts.game or GAMES):
            i = GAMES.index(game)
            seed = (opts.seed + i * 7919 + 104729 * r) % (2**31)
            args, _ = arguments(game, r, seed)
            print("Trying", game, shlex.join(args), file=sys.stderr, flush=True)
            try:
                with TemporaryDirectory() as temp:
                    target = (opts.keep or Path(temp)) / f"{game}-{r:03}"
                    row = exercise(target, game, r, seed, opts.turns)
                    print(json.dumps(row), flush=True)
            except (
                RuntimeError,
                KeyError,
                ValueError,
                OSError,
                subprocess.TimeoutExpired,
            ) as error:
                print(
                    "Reproduce in Horizon with",
                    shlex.join(["python3", "start.py", *args, "-o", "Repro"]),
                    file=sys.stderr,
                )
                sys.exit(str(error))


if __name__ == "__main__":
    main()
