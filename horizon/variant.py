"""Make one controlled change to a pitch. Leave the tested original untouched."""

import json
import shutil
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from fieldwork import evidence, notes, read, write
from islands import inspect_campaign
from orbit128 import world
from pitch import ARCS, TRIPS, approach, first_lesson

FOCUS = {
    "teach": "Teach the first move and the way out",
    "opening": "Preview the first pickup or exit before landing",
    "gentler": "Give players more time or shorten the gate code",
    "tighter": "Raise time pressure or lengthen the gate code",
    "peaceful": "Replace the wyrm with a signal puzzle",
    "effects": "Keep sound effects and drop the score",
}


def source_maps(folder):
    """Read the game files used for a build, including the connected story."""
    files = {}
    for mode in ("", "night", "sky"):
        for p in sorted((folder / mode).glob("*.json")):
            if p.is_symlink() or p.parent.is_symlink():
                raise ValueError(f"Copy {p} into the project before editing its maps.")
            files[p.relative_to(folder).as_posix()] = read(p)
    story = folder / "quest/story.json"
    if story.is_file():
        if story.is_symlink() or story.parent.is_symlink():
            raise ValueError("Copy the quest story into the project first.")
        files["quest/story.json"] = read(story)
    return files


def copy_maps(source, dest, files):
    """Leave all unrelated files byte-for-byte intact, even in unknown subfolders."""
    if source.is_symlink() or dest.resolve().is_relative_to(source.resolve()):
        raise ValueError("Choose a separate destination outside the source maps.")
    original = source_maps(source)
    if original.keys() != files.keys():
        raise ValueError("The map set changed during the experiment. Build it again.")
    dest.mkdir()
    for path in sorted(source.rglob("*")):
        name = path.relative_to(source).as_posix()
        new = dest / name
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError(f"Copy {path} into the project before revising it.")
        if path.is_dir():
            new.mkdir()
        elif name in original and original[name] != files[name]:
            write(new, files[name])
        else:
            shutil.copyfile(path, new)


def fingerprint(files, brief):
    raw = json.dumps([files, brief], sort_keys=True, separators=(",", ":"))
    return sha256(raw.encode()).hexdigest()


def validate_note(note, proof):
    scenes = {s["name"] for s in notes(proof)["scenes"]}
    if (
        not isinstance(note, dict)
        or note.get("sha256") != proof["sha256"]
        or not isinstance(note.get("scene"), str)
        or note["scene"] not in scenes
    ):
        raise ValueError("Choose a note from this game’s latest review")
    for field in ("observed", "change"):
        if not isinstance(note.get(field), str) or not note[field].strip():
            raise ValueError("Record what happened and a change to test")
    return {k: note[k] for k in ("sha256", "scene", "observed", "change")}


def adjust(files, brief, focus):
    files = {k: w for k, w in files.items() if k != "quest/story.json"}
    before = {name: json.dumps(w, sort_keys=True) for name, w in files.items()}
    start = files["1.json"]
    if focus == "teach":
        # The first day's island has a fixed north-facing start and no bridges.
        # Keep subsequent hints user-authored.
        board = world.validate(start)
        if board["bridges"] or not board["auto_walk"] or board["rule"] != "sequence":
            raise ValueError(
                "Use teach on a first map with guided movement, ordered pickups and no bridges"
            )
        story = start["story"]
        noun = ARCS[brief["arc"]]["noun"]
        standard = first_lesson(board, noun)
        story["intro"] = first_lesson(board, noun, story.get("intro") == standard)
        # Older pitch drafts added a second stop here. The arrow already points
        # at the gate, so a player can keep walking after the last pickup.
        prompts = story.get("signals", [])
        if len(prompts) == 2 and prompts[-1] == ["GATE OPEN", "FOLLOW THE ARROW"]:
            prompts.pop()
    elif focus == "opening":
        goals = world.targets(start)
        camera = start["cinema"]
        shots = approach(start, goals[0])
        if camera.get("shots") == shots:
            shots = approach(start, goals[-1])
        camera["shots"] = shots
        camera.update(dive=True, orbit=False)
    elif focus in ("gentler", "tighter"):
        delta = 30 if focus == "gentler" else -14
        for w in files.values():
            enc = w.get("encounter", {})
            if "wyrm" in enc:
                boss = enc["wyrm"]
                boss["frames"] = [min(255, max(110, t + delta)) for t in boss["frames"]]
            if "storm" in enc:
                storm = enc["storm"]
                storm["period"] = min(255, max(96, storm["period"] + delta))
            if "wind" in w:
                w["wind"] = min(255, max(96, w["wind"] + delta))
            if "seconds" in w:
                w["seconds"] = min(255, max(70, w["seconds"] + (30 if delta > 0 else -15)))
        # A peaceful mystery has no clock. Try one more or one fewer radio input.
        if not any("seconds" in w or "wind" in w or w.get("encounter") for w in files.values()):
            for w in files.values():
                code = w.get("frequency", "")
                if delta > 0 and len(code) > 1:
                    w["frequency"] = code[:-1]
                elif delta < 0 and 0 < len(code) < 5:
                    w["frequency"] = code + code[0]
    elif focus == "peaceful":
        brief["boss"] = False
        for name, w in files.items():
            if "wyrm" in w.get("encounter", {}):
                del w["encounter"]
                w["medal"] = "shortest"
                w["frequency"] = "NEWS" if name.startswith("night/") else "ABA"
                w["story"]["intro"] = ["GET THE LAST FIVE", "SIGNAL AT THE GATE"]
                w["story"]["signals"] = [["FOLLOW THE SIGNAL", "AT THE GATE"]]
    elif focus == "effects":
        if brief["sound"] != "score":
            raise ValueError("Try effects on a game with a score")
        brief["sound"] = "effects"
        for w in files.values():
            if w.get("music") != "off":
                w["music"] = "effects"
    else:
        raise ValueError("Choose a change to test")
    changes = [
        name for name, w in files.items() if before[name] != json.dumps(w, sort_keys=True)
    ]
    if not changes:
        raise ValueError("That change won’t affect this game. Try a different focus.")
    return changes


def reuse_terrain(source, dest, paths):
    """Carry only matching, hash-checked renderer output into the new project."""
    import bank
    from islands import fine_key

    old = source / "builds" / ".cache"
    fresh = dest / "builds" / ".cache"
    if not old.is_dir():
        return
    keys = []
    for i, path in enumerate(paths):
        w = world.load(path)
        painting = dict(w, map=w.get("backdrop", w["map"]))
        keys.append(bank.key(painting, not i))
        if len(paths) == 1:
            keys.append(fine_key(painting))
    for key in keys:
        page = bank.cached(old, key)
        if not page:
            continue
        sidecar = page.with_suffix(".json")
        if page.is_symlink() or sidecar.is_symlink():
            continue
        fresh.mkdir(parents=True, exist_ok=True)
        for piece in (page, sidecar):
            if not (fresh / piece.name).exists():
                shutil.copyfile(piece, fresh / piece.name)


def revise(project, dest, focus, note_file=None):
    project = Path(project)
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(f"Choose a new folder. {dest} exists")
    proof = evidence(project)
    snap = proof["root"] / "draft.json"
    if proof["kind"] != "islands" or not snap.is_file():
        raise ValueError("Use a verified pitch project. Rebuild the maps folder if needed.")
    stamp = read(snap)
    brief = read(project / "brief.json")
    files = source_maps(project / "maps")
    if stamp.get("source") != fingerprint(files, brief) or stamp.get("game") != proof["sha256"]:
        raise ValueError(
            "This draft changed since the last test. Build the maps again before revising."
        )
    if (
        brief.get("arc") not in ARCS
        or brief.get("missions") not in TRIPS
        or "1.json" not in files
    ):
        raise ValueError("Use a pitch project with its numbered maps and brief")
    report = {"original": proof["sha256"], "focus": focus, "test": FOCUS[focus]}
    if note_file is not None:
        report["note"] = validate_note(read(note_file), proof)
    report["changes"] = adjust(files, brief, focus)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as scratch:
        maps = Path(scratch) / "maps"
        copy_maps(project / "maps", maps, files)
        _, rows = inspect_campaign(sorted(maps.glob("*.json")))
        if len(rows) != brief["missions"]:
            raise ValueError("The brief and mission count disagree")
        dest.mkdir()
        maps.rename(dest / "maps")
        write(dest / "brief.json", brief)
        write(dest / "revision.json", report)
        reuse_terrain(project, dest, sorted((dest / "maps").glob("*.json")))
    return proof["rom"], dest / "maps", brief
