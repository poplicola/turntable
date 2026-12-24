"""One local, randomized pair. Only the judge subfolder is for distribution."""

import hashlib
import json
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

from .build import build, dump, staging, world_hash
from .world import load


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def campaign(source, folder, packet, label, budget):
    """Verify every exit and retain only interactive scenes for the blind jury."""
    from .adventure import build as assemble
    from .handoff import adventure_check
    from .movie import recording
    from .playtest import Controller
    from .questtest import sheet

    if source.is_dir():
        folder.mkdir()
        (folder / "test").mkdir()
        for name in (
            "game.gbc",
            "report.json",
            "adventure.json",
            "test/buttons.json",
            "test/result.json",
        ):
            shutil.copyfile(source / name, folder / name)
        report = read(folder / "report.json")
    else:
        report = assemble(read(source), folder, verify=True)
    rom = folder / "game.gbc"
    adventure_check(folder, report, rom.read_bytes())
    result = read(folder / "test/result.json")
    tape, total = recording(folder / "test/buttons.json", report["sha256"])
    if total > budget or total != result["frames"] or len(result["chapters"]) != report["areas"]:
        raise ValueError("Campaign tape exceeds budget or differs from its report")
    targets = {ch["frame"]: i for i, ch in enumerate(result["chapters"])}
    if len(targets) != report["areas"]:
        raise ValueError("Missing victory frame")
    frames = []
    snapshots = {}
    samples = {}
    stride = max(6, (total + 599) // 600)
    stops = iter(sorted(set(targets) | set(range(180, total, stride))))
    stop = next(stops)
    wins = []
    player = Controller(rom)
    try:
        for action in tape:
            target = player.frames + action["frames"]
            while stop <= target:
                player.act(stop - player.frames, action["buttons"])
                m = player.m
                chapter = m[0xC51B]
                if stop in targets:
                    if m[0xC500] != 2 or chapter != targets[stop]:
                        raise ValueError("Replay missed an area exit")
                    wins.append(chapter)
                if m[0xC500] == 1:
                    picture = player.snap()
                    frames.append(picture)
                    key = "pickup-1" if m[0xC503] else "spawn"
                    snapshots.setdefault(key, picture)
                    event = (
                        "choice"
                        if m[0xC520]
                        else "flight"
                        if m[0xC510]
                        else "turn"
                        if m[0xC50B]
                        else "keys"
                        if m[0xC503]
                        else "walk"
                    )
                    samples.setdefault((chapter, event), picture)
                stop = next(stops, total + 1)
            if target > player.frames:
                player.act(target - player.frames, action["buttons"])
    finally:
        player.stop()
    if wins != list(range(report["areas"])) or not frames:
        raise ValueError("Campaign replay did not reach every exit")
    frames[0].save(
        packet / f"{label}.gif",
        save_all=True,
        append_images=frames[1:],
        duration=round(stride * 1000 / 60),
        loop=0,
        optimize=False,
    )
    for name in ("spawn", "pickup-1"):
        snapshots.get(name, frames[-1]).save(packet / f"{label}-{name}.png")
    sheet([(f"{i + 1} {event}", img) for (i, event), img in samples.items()]).save(
        packet / f"{label}-play.png"
    )
    return {
        "source": str(source),
        "sha256": report["sha256"],
        "areas": len(wins),
        "frames": total,
        "replayed": True,
    }


def candidate(source, folder, packet, label, budget):
    from .playtest import Controller

    if (source.is_dir() and (source / "adventure.json").is_file()) or (
        source.is_file() and source.stat().st_size <= 655360 and "quests" in read(source)
    ):
        return campaign(source, folder, packet, label, budget)
    if source.is_dir():
        folder.mkdir()
        (folder / "test").mkdir()
        for name in (
            "world.json",
            "game.gbc",
            "report.json",
            "test/checkpoints.json",
            "test/buttons.json",
        ):
            shutil.copyfile(source / name, folder / name)
        report = read(folder / "report.json")
    else:
        report = build(load(source), folder, verify=True)
    rom = folder / "game.gbc"
    if world_hash(read(folder / "world.json")) != report["world_sha256"]:
        raise ValueError("World changed after verification")
    log = folder / "test"
    test = report.get("gameplay", {})
    checkpoints = read(log / "checkpoints.json")
    sha = digest(rom)
    if not (
        test.get("won")
        and test.get("restarted")
        and test.get("sha256") == sha == checkpoints["sha256"] == report["rom"]["sha256"]
    ):
        raise ValueError("Expected a verified build with matching ROM and checkpoints")
    tape = read(log / "buttons.json")
    if not all(type(a["frames"]) is int and a["frames"] > 0 for a in tape):
        raise ValueError("Invalid controller tape")
    total = sum(a["frames"] for a in tape)
    if total != test["frames"] or total > budget:
        raise ValueError("Controller tape length disagrees with report or exceeds frame budget")

    points = checkpoints["points"]
    start, end = (points[name]["frame"] for name in ("spawn", "won"))
    if not (0 < start < end < total and points["spawn"]["scene"] == 1):
        raise ValueError("Invalid checkpoint order")
    # Seek by emulated frame. Never include the title or reset in judge media.
    snapshots = {}
    stride = max(6, (end - start + 599) // 600)
    frames = []
    events = {}
    for name, point in points.items():
        events.setdefault(point["frame"], []).append(name)
    stops = iter(sorted(set(events) | set(range(start, end, stride))))
    stop = next(stops)
    r = Controller(rom)
    try:
        for action in tape:
            target = r.frames + action["frames"]
            while stop <= target:
                r.act(stop - r.frames, action["buttons"])
                for name in events.get(stop, ()):
                    point = points[name]
                    if any(
                        r.m[addr] != point[field]
                        for addr, field in enumerate(("scene", "cell", "angle", "items"), 0xC500)
                    ):
                        raise ValueError(f"Replay diverged at {name}")
                    snapshots[name] = r.snap()
                if start <= stop < end and (stop - start) % stride == 0:
                    frames.append(r.snap())
                stop = next(stops, total + 1)
            if r.frames < target:
                r.act(target - r.frames, action["buttons"])
        if r.m[0xC500] or r.m[0xC51B] or points["won"]["scene"] != 2:
            raise ValueError("Replay failed to win and restart")
    finally:
        r.stop()
    frames[0].save(
        packet / f"{label}.gif",
        save_all=True,
        append_images=frames[1:],
        duration=round(stride * 1000 / 60),
        loop=0,
        optimize=False,
    )
    for name in ("spawn", "pickup-1"):
        snapshots[name].save(packet / f"{label}-{name}.png")
    return {
        "source": str(source),
        "world_sha256": report["world_sha256"],
        "sha256": sha,
        "frames": total,
        "title": report["title"],
        "turn_frames": test["turn_frames"],
        "peak_patterns": report["peak_patterns"],
        "replayed": True,
    }


def worker(folder, sources, budget):
    packet = folder / "judge"
    packet.mkdir()
    order = [0, 1] if secrets.randbelow(2) else [1, 0]
    entries = {}
    for label, index in zip("AB", order):
        entries[label] = {
            "input": index + 1,
            **candidate(Path(sources[index]), folder / label, packet, label, budget),
        }
    pair = Image.new("RGB", (996, 950), "#102330")
    draw = ImageDraw.Draw(pair)
    for i, label in enumerate("AB"):
        x = 12 + 492 * i
        draw.text((x, 8), label, font_size=28, fill="#ffe599")
        for y, name in ((48, "spawn"), (502, "pickup-1")):
            with Image.open(packet / f"{label}-{name}.png") as image:
                pair.paste(image.resize((480, 432), Image.Resampling.NEAREST), (x, y))
    pair.save(packet / "pair.png")
    dump(folder / "private.json", entries)


def blind(first, second, output, focus, seconds=300, frames=36000, *, inline=False):
    if not focus.strip() or len(focus) > 500:
        raise ValueError("Give a neutral question of up to 500 characters")
    if not 1 <= seconds <= 3600 or not 1 <= frames <= 216000:
        raise ValueError("Use 1–3600 seconds per pair and 1–216000 frames per tape")
    start = time.monotonic()
    output = Path(output).expanduser().absolute()
    with staging(output) as dest:
        # Run in a separate interpreter to enforce a deadline even inside the emulator.
        code = (
            "import sys; sys.path.insert(0,sys.argv[1]); "
            "from turntable.blind import worker,Path; "
            "worker(Path(sys.argv[2]),sys.argv[3:5],int(sys.argv[5]))"
        )
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-c",
            code,
            str(Path(__file__).resolve().parents[1]),
            str(dest),
            str(Path(first).resolve()),
            str(Path(second).resolve()),
            str(frames),
        ]
        try:
            result = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=seconds)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"Round exceeded {seconds} seconds. No pair published.") from exc
        if result.returncode:
            raise ValueError((result.stderr.strip() or "Round failed").splitlines()[-1])
        if inline:
            entries = read(dest / "private.json")
            for label, entry in entries.items():
                entry["source"] = str(output / label / "world.json")
            dump(dest / "private.json", entries)
        packet = dest / "judge"
        brief = {
            "focus": focus.strip(),
            "rows": ["start", "first pickup"],
            "instructions": "Watch A.gif and B.gif. Score each 1 (poor) to 5 (excellent). "
            "Cite a visible difference or explain a tie.",
        }
        dump(packet / "brief.json", brief)
        dump(
            dest / "round.json",
            {
                "seconds_limit": seconds,
                "frames_limit_each": frames,
                "elapsed_seconds": round(time.monotonic() - start, 3),
                "files": {p.name: digest(p) for p in packet.iterdir()},
            },
        )
    return {"packet": str(output / "judge"), **brief}


def vote(folder, a, b, reason, judge):
    if judge not in ("human", "ai") or not reason.strip() or len(reason) > 2000:
        raise ValueError("Use human or ai and supply a reason up to 2000 characters")
    if not all(type(score) is int and 1 <= score <= 5 for score in (a, b)):
        raise ValueError("Score both A and B from 1 to 5")
    folder = Path(folder).expanduser().absolute()
    info = read(folder / "round.json")
    packet = folder / "judge"
    if (
        packet.is_symlink()
        or any(p.is_symlink() for p in packet.iterdir())
        or ({p.name: digest(p) for p in packet.iterdir()} != info["files"])
    ):
        raise ValueError("Judge packet changed. Run a new round.")
    mapping = read(folder / "private.json")
    for label in "AB":
        if digest(folder / label / "game.gbc") != mapping[label]["sha256"]:
            raise ValueError("Cartridge changed. Run a new round.")
    winner = "tie" if a == b else "A" if a > b else "B"
    result = {
        "judge": judge,
        "scores": {"A": a, "B": b},
        "reason": reason.strip(),
        "winner": winner,
        "candidates": mapping,
        "round": info,
        "focus": read(packet / "brief.json")["focus"],
    }
    with (folder / "vote.json").open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    return result
