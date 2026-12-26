"""Verified stages and controlled rule changes for Pocket Worlds and Water Race."""

import wave
from argparse import Namespace
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

# A full gallery contains up to 15 stages. Each route was replayed on the ROM.
GOALS = {
    "golf": "Putt into the cup",
    "vault": "Collect the keys and reach the arch",
    "tactics": "Clear the path and reach the arch",
    "slide": "Slide every crate onto a pad",
    "flight": "Fly the rings in order and reach the arch",
}
QUESTIONS = {
    "golf": "Try a putt uphill. How far did you expect the ball to go?",
    "vault": "When would you want to wait instead of moving?",
    "tactics": "Which square will be safe after the enemy moves?",
    "slide": "Can you tell where a crate will stop on ice?",
    "flight": "Can you tell when you need to change altitude?",
}


def pocket(proof, solved, shots):
    """Match each replayed start, move and clear to the solved board."""
    rows = solved.get("stages")
    if (
        solved.get("sha256") != proof["sha256"]
        or solved.get("checks") != len(shots)
        or not isinstance(rows, list)
        or not 1 <= len(rows) <= 15
        or not isinstance(solved.get("frames"), int)
    ):
        raise ValueError("Pocket Worlds replay and cartridge disagree. Rebuild the project.")
    k = 0
    for row in rows:
        if (
            row.get("mode") not in GOALS
            or not isinstance(row.get("route"), list)
            or not 1 <= len(row["route"]) <= row.get("limit", 0) <= 99
        ):
            raise ValueError("Invalid solved stage or move limit")
        if (
            k + 1 < len(shots)
            and shots[k]["label"] == "title"
            and shots[k + 1]["label"] == "guide"
        ):
            k += 2
        if [s["label"] for s in shots[k : k + 3]] != [row["name"], "action", "clear"]:
            raise ValueError("The board order and its replay disagree")
        start, action, clear = (shot["frame"] for shot in shots[k : k + 3])
        if not 0 <= start < action <= clear <= solved["frames"]:
            raise ValueError("Invalid board replay timing")
        row.update(
            slot=k, start=start, action=action, clear=clear, end=min(clear + 42, solved["frames"])
        )
        k += 3
    if k != len(shots):
        raise ValueError("Unexpected extra board checkpoints")
    root = proof["root"]
    proof.update(
        kind="pocket", sheet=root / "play.png", rows=rows, shots=shots, source=solved.get("source")
    )
    path = root / "audio.wav"
    if path.is_file():
        with wave.open(str(path), "rb") as stream:
            if (
                stream.getparams()[:3] != (1, 2, 24000)
                or stream.getnframes() != solved["frames"] * 400
            ):
                raise ValueError("Gameplay sound and stage timing disagree")
        proof["audio"].extend([path] * len(rows))


def scene_audio(proof, index, path):
    track = proof["audio"][index]
    if proof["kind"] != "pocket":
        path.write_bytes(track.read_bytes())
        return
    row = proof["rows"][index]
    with wave.open(str(track), "rb") as source, wave.open(str(path), "wb") as dest:
        dest.setparams(source.getparams())
        source.setpos(row["start"] * 400)
        dest.writeframes(source.readframes((row["end"] - row["start"]) * 400))


def pocket_stills(proof, pic):
    if pic.width != 800 or (pic.height // 144) * 5 < len(proof["shots"]):
        raise ValueError("Board screenshots and replay disagree")

    def crop(n):
        x = 160 * (n % 5)
        y = 144 * (n // 5)
        return pic.crop((x, y, x + 160, y + 144))

    groups = []
    for row in proof["rows"]:
        slot = row["slot"]
        frame = {}
        if slot >= 2 and [s["label"] for s in proof["shots"][slot - 2 : slot]] == [
            "title",
            "guide",
        ]:
            frame.update(title=crop(slot - 2), guide=crop(slot - 1))
        frame["start"] = crop(slot)
        if row["action"] < row["clear"]:
            frame["path"] = crop(slot + 1)
        frame["win"] = crop(slot + 2)
        groups.append(frame)
    return groups


def pocket_notes(proof):
    tasks = []
    flags = []
    for i, r in enumerate(proof["rows"]):
        n = len(r["route"])
        mode = r["mode"]
        unit = "shots" if mode == "golf" else "turns"
        slack = r["limit"] - n
        tasks.append(
            {
                "name": f"{i + 1} · {r['name']}",
                "goal": GOALS[mode],
                "actions": [f"{n} of {r['limit']} {unit}", f"{slack} to spare"],
                "seconds": round((r["clear"] - r["start"]) / 60, 2),
                "close_pairs": [],
                "first_reward": None,
                "reward_frame": None,
                "moments": [["Clear", r["clear"] - r["start"]]],
            }
        )
        flags.append({"scene": i, "note": QUESTIONS[mode]})
        if slack == 0:
            flags.append(
                {
                    "scene": i,
                    "note": "Every move counts. Can a player recover from one wrong turn?",
                }
            )
        if i and proof["rows"][i - 1]["mode"] == mode and n <= len(proof["rows"][i - 1]["route"]):
            flags.append(
                {
                    "scene": i,
                    "note": "This solution takes no more moves than the last one. What makes the next step interesting?",
                }
            )
    return {"sha256": proof["sha256"], "scenes": tasks, "checks": flags}


def adjust(proof, source, focus):
    if focus not in ("gentler", "tighter", "effects"):
        raise ValueError("Try gentler, tighter or effects on a race or Pocket Worlds board")
    easier = focus == "gentler"
    changed = []
    if proof["kind"] == "pocket":
        stages = [(g, s) for g in source for s in g["stages"]]
        for (game, s), r in zip(stages, proof["rows"], strict=True):
            if focus == "effects":
                if s.get("music", game.get("music")) in ("effects", "off"):
                    continue
                s["music"] = "effects"
            else:
                par = len(r["route"])
                extra = max(1, (par + 3) // 4)
                value = min(99, s["limit"] + extra) if easier else max(par, s["limit"] - extra)
                if s["limit"] == value:
                    continue
                s["limit"] = value
            changed.append(s["name"])
    else:
        for c in source:
            if focus == "effects":
                if c.get("music") in ("effects", "off"):
                    continue
                c["music"] = "effects"
            else:
                # Score pressure can change without altering steering or gate positions.
                value = max(1, c["need"] - 1) if easier else min(len(c["gates"]), c["need"] + 1)
                if value == c["need"]:
                    continue
                c["need"] = value
            changed.append(c["name"])
    if not changed:
        raise ValueError("That change won’t affect this game. Try a different focus.")
    return changed


def recorded_game(source):
    """An explicit race file may share its folder with several other projects."""
    from shlex import quote

    from fieldwork import digest, read, resolve

    if source.is_dir() or source.suffix.lower() != ".json":
        return resolve(source)
    from channel.build import cartridge

    data = read(source)
    if (
        not isinstance(data, list)
        or not data
        or not all(isinstance(item, dict) and "gates" in item for item in data)
    ):
        raise ValueError(
            "Give the exact race JSON or a verified project folder. For board JSON, run arcade.py build first."
        )
    # Match the file the maker chose against the cartridge, never against
    # another JSON in Downloads. A newer run may belong to a different race.
    expected = sha256(cartridge(data)).hexdigest()
    root = source.parent / "builds"
    candidates = [
        path
        for path in root.glob(f"run-*/Wakebreak-{expected[:8]}.gbc")
        if path.parent.name[4:].isdecimal() and path.is_file()
    ]
    for candidate in sorted(candidates, key=lambda p: int(p.parent.name[4:]), reverse=True):
        if digest(candidate) == expected:
            return candidate
    raise ValueError(
        f"No matching race build for {source.name}. Run python3 start.py race-build {quote(str(source))} first."
    )


def revise(args, proof):
    from fieldwork import digest, read, resolve, review, write
    from variant import validate_note

    dest = Path(args.out)
    if dest.exists():
        raise FileExistsError(f"Choose a fresh folder. {dest} exists")
    if proof["kind"] == "pocket":
        source = proof["root"] / "project.json"
        if not source.is_file() or digest(source) != proof.get("source"):
            raise ValueError("Build the current project.json with arcade.py first")
        data = read(source)
        title = "move limits"
    else:
        from channel.build import cartridge

        source = args.project if args.project.is_file() else args.project / "courses.json"
        if not source.is_file():
            raise ValueError(
                "Pass the exact file you built, including the download number. "
                'For example, python3 start.py revise "race downloads/courses (1).json" --focus tighter -o Practice'
            )
        data = read(source)
        if sha256(cartridge(data)).hexdigest() != proof["sha256"]:
            raise ValueError(
                "The course file and latest race differ. Give revise the exact JSON path you built "
                "or rebuild the current file with race-build first."
            )
        title = "gate requirements"
    report = {
        "original": proof["sha256"],
        "focus": args.focus,
        "test": "Keep effects only" if args.focus == "effects" else f"Change {title}",
    }
    if args.note:
        report["note"] = validate_note(read(args.note), proof)
    report["changes"] = adjust(proof, data, args.focus)
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("Checking edits and playing the new cartridge", flush=True)
    with TemporaryDirectory(dir=dest.parent) as temp:
        project = Path(temp) / "game"
        output = StringIO()
        if proof["kind"] == "pocket":
            import arcade

            source = Path(temp) / "project.json"
            write(source, data)
            flags = ["build", str(source), "-o", str(project)]
            if proof["clip"] is None:
                flags.append("--no-video")
            with redirect_stdout(output):
                arcade.run(arcade.parser().parse_args(flags))
        else:
            from channel.build import run

            project.mkdir()
            write(project / "courses.json", data)
            with redirect_stdout(output):
                run(Namespace(cmd="race-build", folder=project))
        rom = resolve(project)
        if digest(rom) == proof["sha256"]:
            raise ValueError("The cartridge did not change")
        write(project / "revision.json", report)
        review(rom, rom.parent / "design")
        dest.mkdir()
        for path in project.iterdir():
            path.rename(dest / path.name)
    for line in output.getvalue().splitlines():
        if line.startswith("Verified ") or "gates verified" in line:
            print(line)
    rom = resolve(dest)
    print("Revision", rom.resolve())
    print("Review", (rom.parent / "design/Review.html").resolve())
    return rom
