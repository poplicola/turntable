"""Append-only local tournaments. Give each isolated judge ONLY the packet contents."""

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

from .blind import blind, digest, read
from .blind import vote as blind_vote
from .build import dump, staging
from .movie import recording


def _snapshot(source, dest):
    """Freeze the exact tapes charged before launching either emulator."""
    source = Path(source).expanduser()
    if not source.is_dir():
        raise ValueError("Give a verified build directory")
    adventure = (source / "adventure.json").is_file()
    extra = (
        ("adventure.json", "test/result.json")
        if adventure
        else ("world.json", "test/checkpoints.json")
    )
    (dest / "test").mkdir(parents=True)
    for name in ("game.gbc", "report.json", "test/buttons.json", *extra):
        shutil.copyfile(source / name, dest / name)
    sha = digest(dest / "game.gbc")
    report = read(dest / "report.json")
    if sha != (report["sha256"] if adventure else report["rom"]["sha256"]):
        raise ValueError("Cartridge changed")
    _, frames = recording(dest / "test/buttons.json", sha)
    if frames > 216000:
        raise ValueError("Tape exceeds 216000 frames")
    return {"sha256": sha, "frames": frames}


def new(folder, seed, focus, rounds=3, seconds=900, frames=216000, judges=1):
    root = Path(folder).expanduser().absolute()
    limits = {"rounds": rounds, "seconds": seconds, "frames": frames, "judges": judges}
    for name, maximum in {"rounds": 100, "seconds": 86400, "frames": 43200000, "judges": 21}.items():
        if type(limits[name]) is not int or not 1 <= limits[name] <= maximum:
            raise ValueError(f"Use 1–{maximum} for {name}")
    if not focus.strip() or len(focus) > 500:
        raise ValueError("Give a neutral question of up to 500 characters")
    with staging(root) as dest:
        config = dict(**limits, focus=focus.strip(), deadline=time.time() + seconds)
        config["seed"] = _snapshot(seed, dest / "seed")
        dump(dest / "league.json", config)
    return status(root)


def _check_pair(pair):
    if (pair / "judge").is_symlink() or read(pair / "seal.json") != {
        name: digest(pair / name) for name in ("private.json", "round.json")
    }:
        raise ValueError("Pair records changed")


def _decision(pair, ballots, incumbent):
    _check_pair(pair)
    counts = {label: sum(b["winner"] == label for b in ballots) for label in ("A", "B", "tie")}
    winner = next((k for k in "AB" if counts[k] * 2 > len(ballots)), "tie")
    entries = read(pair / "private.json")
    previous = next(k for k in "AB" if entries[k]["input"] == 1)
    if entries[previous]["sha256"] != incumbent["sha256"]:
        raise ValueError("Incumbent changed")
    retained = previous if winner == "tie" else winner
    return {
        "winner": winner,
        "counts": counts,
        "promoted": retained != previous,
        "candidates": entries,
        "ballots": ballots,
        "evidence": str(pair / "judge"),
    }, {"path": str(pair / retained), "sha256": entries[retained]["sha256"]}


def status(folder):
    """Derive the maker's ledger from immutable attempts and completed ballots."""
    root = Path(folder).expanduser().absolute()
    cfg = read(root / "league.json")
    incumbent = {"path": str(root / "seed"), "sha256": cfg["seed"]["sha256"]}
    history = []
    charged = 0
    pending = None
    for number in range(1, cfg["rounds"] + 1):
        attempt = root / f"round-{number:03}"
        if not attempt.exists():
            break
        reservation = read(attempt / "charge.json")
        charged += reservation["frames"]
        pair = attempt / "pair"
        row = dict(number=number, **reservation)
        history.append(row)
        if (attempt / "failure.json").exists():
            row["failure"] = read(attempt / "failure.json")
            continue
        if not pair.exists():
            pending = {"number": number, "state": "replaying"}
            break
        ballots = [read(p / "ballot.json") for p in sorted(attempt.glob("vote-*"))]
        if len(ballots) < cfg["judges"]:
            pending = {
                "number": number,
                "state": "judging",
                "packet": str(pair / "judge"),
                "votes": len(ballots),
                "required": cfg["judges"],
            }
            break
        result, incumbent = _decision(pair, ballots, incumbent)
        row.update(result)
    return {
        "focus": cfg["focus"],
        "deadline": cfg["deadline"],
        "seconds_left": max(0, cfg["deadline"] - time.time()),
        "frames_left": cfg["frames"] - charged,
        "rounds_left": cfg["rounds"] - len(history),
        "incumbent": incumbent,
        "pending": pending,
        "history": history,
    }


def play_round(folder, challenger):
    root = Path(folder).expanduser().absolute()
    state = status(root)
    if state["pending"]:
        raise ValueError("Finish the pending round first")
    if not state["rounds_left"]:
        raise ValueError("Round limit reached")
    if state["seconds_left"] < 1:
        raise ValueError("League deadline reached")
    number = len(state["history"]) + 1
    attempt = root / f"round-{number:03}"
    seen = {state["incumbent"]["sha256"]}
    for row in state["history"]:
        seen.update(entry["sha256"] for entry in row.get("candidates", {}).values())
    with staging(attempt) as dest:
        before = _snapshot(state["incumbent"]["path"], dest / "incumbent")
        after = _snapshot(challenger, dest / "challenger")
        if before["sha256"] != state["incumbent"]["sha256"]:
            raise ValueError("Incumbent changed")
        if after["sha256"] in seen:
            raise ValueError("Use a fresh challenger ROM")
        frames = before["frames"] + after["frames"]
        if frames > state["frames_left"]:
            raise ValueError("Insufficient total frame budget")
        dump(dest / "charge.json", {"frames": frames})
    # Reserve the round and both tapes before any replay, even if verification fails.
    try:
        seconds = min(3600, int(state["deadline"] - time.time()))
        if seconds < 1:
            raise ValueError("League deadline reached")
        with staging(attempt / "pair") as dest:
            blind(
                attempt / "incumbent",
                attempt / "challenger",
                dest / "data",
                state["focus"],
                seconds,
                max(before["frames"], after["frames"]),
            )
            for item in (dest / "data").iterdir():
                item.rename(dest / item.name)
            (dest / "data").rmdir()
            dump(
                dest / "seal.json",
                {name: digest(dest / name) for name in ("private.json", "round.json")},
            )
            if time.time() >= state["deadline"]:
                raise ValueError("League deadline reached")
    except Exception as exc:
        dump(attempt / "failure.json", str(exc))
        raise
    return status(root)["pending"]


def vote(folder, a, b, reason, judge="ai", voter="judge"):
    root = Path(folder).expanduser().absolute()
    state = status(root)
    pending = state["pending"]
    if not pending or pending["state"] != "judging":
        raise ValueError("No pending ballot")
    if not state["seconds_left"]:
        raise ValueError("League deadline reached")
    attempt = root / f"round-{pending['number']:03}"
    voter = voter.strip()
    if not voter or len(voter) > 80:
        raise ValueError("Give a voter ID of up to 80 characters")
    for p in attempt.glob("vote-*"):
        if read(p / "ballot.json")["voter"].casefold() == voter.casefold():
            raise ValueError("Voter has already voted")
    pair = attempt / "pair"
    _check_pair(pair)
    with staging(attempt / f"vote-{pending['votes'] + 1:02}") as dest:
        # blind.vote writes one private verdict per folder. Use a disposable copy
        # so every voter gets the same integrity checks without revealing the key.
        with tempfile.TemporaryDirectory(dir=dest) as tmp:
            scratch = Path(tmp)
            shutil.copytree(pair / "judge", scratch / "judge", symlinks=True)
            for name in ("private.json", "round.json", "A/game.gbc", "B/game.gbc"):
                (scratch / name).parent.mkdir(exist_ok=True)
                shutil.copyfile(pair / name, scratch / name)
            ballot = blind_vote(scratch, a, b, reason, judge)
        dump(
            dest / "ballot.json",
            dict(voter=voter, **{k: ballot[k] for k in ("judge", "scores", "reason", "winner")}),
        )
        if time.time() >= state["deadline"]:
            raise ValueError("League deadline reached")
    updated = status(root)
    return updated["pending"] or updated["history"][-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True)
    for name, action in (("new", new), ("round", play_round), ("vote", vote), ("status", status)):
        sub = commands.add_parser(name)
        sub.set_defaults(action=action)
        sub.add_argument("folder")
        if name == "new":
            sub.add_argument("seed", help="Verified build directory")
            sub.add_argument("--focus", required=True)
            sub.add_argument("--rounds", type=int, default=3)
            sub.add_argument("--seconds", type=int, default=900, help="Total including judging")
            sub.add_argument(
                "--frames", type=int, default=216000, help="Total for both tapes across all rounds"
            )
            sub.add_argument("--judges", type=int, default=1)
        elif name == "round":
            sub.add_argument("challenger", help="Fresh verified build directory")
        elif name == "vote":
            sub.add_argument("--a", required=True, type=int)
            sub.add_argument("--b", required=True, type=int)
            sub.add_argument("--reason", required=True)
            sub.add_argument("--judge", choices=("ai", "human"), default="ai")
            sub.add_argument("--voter", default="judge")
    args = vars(parser.parse_args())
    action = args.pop("action")
    try:
        print(json.dumps(action(**args), indent=2))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
