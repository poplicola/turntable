"""Evidence from a finished build. Keep the maker's report separate from a blind test."""

import json
import re
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

import trials

ROOT = Path(__file__).resolve().parent

# The key is the checkpoint label, also used as a safe filename in blind packets.
# Only frames present in the recorded run are eligible.
MOMENTS = {
    "play": "Play",
    "title": "Title",
    "intro": "Approach",
    "guide": "Guide",
    "start": "Start",
    "path": "On the way",
    "reward": "Lamp or pickup",
    "ring": "First ring",
    "raft": "Raft approach",
    "bank": "Bank turn",
    "low": "Low pass",
    "glide": "Glider",
    "cable": "Cable car",
    "launch": "Launch",
    "align": "Line up",
    "rings": "Rings",
    "arena": "Arena",
    "locked": "Target lock",
    "signal": "Signal",
    "gate": "Gate",
    "win": "Clear",
    "map": "Route map",
    "harbor": "Ending",
    "bag": "Inventory",
    "meeting": "Meeting",
    "guides": "Guides",
    "route": "Choose a route",
    "crew": "Crew",
    "foe": "Challenge",
    "gift": "Gift",
}


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(
            f"Missing or unreadable {path.name}. Rebuild with playtesting enabled."
        ) from exc


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def resolve(path):
    """Accept a project, a numbered run or the ROM itself. Never guess across loose ROMs."""
    path = Path(path)
    if path.is_file() and path.suffix.lower() == ".gbc":
        return path
    if (path / "builds").is_dir():
        path = path / "builds"
    folders = [
        p for p in path.glob("run-*") if p.is_dir() and re.fullmatch("run-[0-9]+", p.name)
    ]
    if folders:
        path = max(folders, key=lambda p: int(p.name[4:]))
    games = list(path.glob("*.gbc"))
    if len(games) != 1:
        raise ValueError(
            f"Expected one cartridge in {path}. Give the path to a built .gbc file."
        )
    return games[0]


def evidence(source):
    rom = resolve(source)
    root = rom.parent
    if rom.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Expected a Game Boy Color cartridge of at most 8 MiB")
    buf = rom.read_bytes()
    if (
        len(buf) < 32768
        or len(buf) % 16384
        or buf[323] not in (128, 192)
        or buf[333] != (-sum(buf[308:333]) - 25) & 255
        or int.from_bytes(buf[334:336], "big") != (sum(buf[:334]) + sum(buf[336:])) & 65535
    ):
        raise ValueError(f"{rom.name} has an invalid cartridge header or checksum")
    tag = sha256(buf).hexdigest()
    checksum = root / "SHA256.txt"
    if checksum.is_file() and tag not in checksum.read_text().split():
        raise ValueError(f"{rom.name} differs from this build’s checksum")
    audio = []
    clips = [rom.with_suffix(".mp4"), root / "game.mp4"]
    proof = {
        "root": root,
        "rom": rom,
        "sha256": tag,
        "audio": audio,
        "clip": next((p for p in clips if p.is_file()), None),
        "shots": [],
        "rows": [],
        "recordings": [],
    }
    if (root / "routes.json").is_file() or (root / "replay/verified.json").is_file():
        folder = root / "replay"
        verified = read(folder / "verified.json")
        shots = read(folder / "checkpoints.json")
        rows = read(root / "routes.json")
        if (
            verified.get("sha256") != tag
            or verified.get("checks") != len(shots)
            or verified.get("missions") != len(rows)
            or not rows
            or sum(s["label"] == "win" for s in shots) != len(rows)
            or sum(s["label"] == "title" for s in shots) != len(rows)
        ):
            raise ValueError("Replay and cartridge disagree. Run a fresh verified build.")
        if (root / "draft.json").is_file():
            draft = read(root / "draft.json")
            if draft.get("game") != tag:
                raise ValueError("This draft doesn't match the cartridge")
            for row in rows:
                stage = (
                    row["file"] if row["voyage"] == "day" else f"{row['voyage']}/{row['file']}"
                )
                row["task"] = draft.get("goals", {}).get(stage)
        proof.update(
            kind="islands",
            sheet=folder / "play.png",
            shots=shots,
            rows=rows,
            frames=verified.get("frames"),
        )
    elif buf[0x4020:0x4028] == b"TTFLY001":
        import lab_flight

        lab_flight.evidence(proof, buf, read(root / "results.json"))
    elif buf[0x4030:0x4038] == b"TTDEPTH1":
        from depths.build import validate

        validate(buf)
        verified = read(root / "verified.json")
        shots = read(root / "checkpoints.json")
        nights = verified.get("nights", [])
        if (
            verified.get("sha256") != tag
            or len(nights) != buf[0x4010]
            or verified.get("checks") != len(shots)
            or sum(s["label"] == "win" for s in shots) != len(nights)
            or any(
                row.get("par") != len(row.get("actions", []))
                or row.get("par") != buf[0x4307 + 256 * i]
                for i, row in enumerate(nights)
            )
        ):
            raise ValueError("The dungeon and replay disagree. Run depths-build again.")
        proof.update(kind="depths", rows=nights, shots=shots, sheet=root / "play.png")
    elif (root / "solved.json").is_file():
        trials.pocket(proof, read(root / "solved.json"), read(root / "checkpoints.json"))
    elif (root / "Races.png").is_file():
        rows = read(root / "results.json")
        if len(rows) != 3 or any(r["score"] < 1 or r["frames"] <= 0 for r in rows):
            raise ValueError("Incomplete course results. Rebuild this race.")
        proof.update(kind="race", sheet=root / "Races.png", rows=rows)
    else:
        proof.update(kind="arcade", sheet=root / "play.png")
    if not proof["sheet"].is_file():
        raise ValueError(
            f"Missing gameplay sheet at {proof['sheet']}. Rebuild with playtesting enabled."
        )
    if proof["kind"] == "arcade":
        if (root / "audio.wav").is_file():
            audio.append(root / "audio.wav")
    elif (root / "audio.json").is_file():
        proof["recordings"] = read(root / "audio.json")
        if len(proof["recordings"]) != len(proof["rows"]):
            raise ValueError("Recordings and missions disagree")
        for i, row in enumerate(proof["recordings"], 1):
            # Only take generated WAVs. Never follow a path supplied via an event log.
            track = root / "audio" / f"{i:02d}.wav"
            if not track.is_file():
                raise ValueError(f"Missing {track.name} in audio")
            audio.append(track)
    return proof


def island_checkpoints(proof):
    """Group actual menu captures with the mission just cleared, before the next title."""
    shots = proof["shots"]
    rows = proof["rows"]
    slots = [i for i, s in enumerate(shots) if s["label"] == "title"]
    if not slots or slots[0] != 0 or len(slots) != len(rows):
        raise ValueError("The replay needs one title per island mission")
    for i, start in enumerate(slots):
        stop = slots[i + 1] if i + 1 < len(slots) else len(shots)
        labels = [s["label"] for s in shots[start:stop]]
        if (
            labels.count("win") != 1
            or "start" not in labels
            or labels.index("start") >= labels.index("win")
        ):
            raise ValueError("Missing start or clear in the island replay")
        # Some older runs end at victory. Do not infer a menu from the length
        # of the trip. Only trust a recorded screen after a verified win.
        menus = [k for k in range(start, stop) if shots[k]["label"] in ("map", "harbor")]
        if menus:
            win = shots[start + labels.index("win")]
            menu = shots[menus[0]]
            voyage = rows[i]["voyage"]
            last = i + 1 == len(rows) or rows[i + 1]["voyage"] != voyage
            if (
                menus != [stop - 1]
                or menu["label"] != ("harbor" if last else "map")
                or not isinstance(menu.get("frame"), int)
                or not isinstance(win.get("frame"), int)
                or not isinstance(proof.get("frames"), int)
                or not 0 < win["frame"] < menu["frame"] <= proof["frames"]
                or not all(isinstance(s.get("state"), list) for s in (win, menu))
                or win["state"][:1] != [2]
                or menu["state"][:1] != [0]
                or not isinstance(win.get("chapter"), int)
                or menu.get("chapter") != win["chapter"]
                or menu.get("chapter") != shots[start].get("chapter")
                or bool(menu.get("night")) != (voyage == "night")
                or bool(menu.get("sky")) != (voyage == "sky")
            ):
                raise ValueError(
                    "Menu and victory checkpoints disagree. Rebuild with playtesting enabled."
                )
        yield range(start, stop)


def pictures(proof):
    with Image.open(proof["sheet"]) as image:
        if image.width * image.height > 16000000:
            raise ValueError("Choose a gameplay sheet under 16 megapixels")
        pic = image.convert("RGB")
    if proof["kind"] == "islands":
        if pic.width != 800 or 5 * (pic.height // 144) < len(proof["shots"]):
            raise ValueError("The screenshot grid does not match the replay")
        groups = []
        for slots in island_checkpoints(proof):
            frames = {}
            for k in slots:
                x = k % 5 * 160
                y = k // 5 * 144
                frames.setdefault(
                    proof["shots"][k]["label"], pic.crop((x, y, x + 160, y + 144))
                )
            groups.append(frames)
        return groups
    if proof["kind"] in ("flightway", "depths"):
        if pic.size != (640, 144 * len(proof["rows"])):
            raise ValueError("The screenshot sheet and stage count disagree.")
        captions = (
            ("raft" if proof.get("mission") == "rescue" else "ring", "bank", "low", "win")
            if proof["kind"] == "flightway"
            else ("start", "path", "reward", "win")
        )
        return [
            {
                label: pic.crop((j * 160, i * 144, (j + 1) * 160, (i + 1) * 144))
                for j, label in enumerate(captions)
            }
            for i in range(len(proof["rows"]))
        ]
    if proof["kind"] == "pocket":
        return trials.pocket_stills(proof, pic)
    if proof["kind"] == "race":
        if pic.size != (480, 432):
            raise ValueError("Expected a three-course race sheet")
        return [
            {
                name: pic.crop((i * 160, j * 144, i * 160 + 160, j * 144 + 144))
                for i, name in enumerate(("start", "path", "gate"))
            }
            for j in range(3)
        ]
    return [{"play": pic}]


def task(w, noun):
    if "seconds" in w:
        return f"Reach the gate in {w['seconds']} seconds"
    if w.get("rule") == "ferry":
        return f"Deliver {noun} one at a time"
    if w.get("tides"):
        return "Turn to reveal the sandbar"
    if w.get("rule") == "gather" and not w.get("tram") and not w.get("encounter"):
        return f"Find {noun} in any order"
    return None


def obstacle(row):
    if row.get("task"):
        return row["task"]
    if "shots" in row:
        return "Turn and fire"
    if "course" in row:
        return "Flight trial"
    if "gust_period" in row:
        return "Storm rings"
    if "rides" in row:
        return "Cable car"
    if "signal" in row:
        return "Send a signal"
    if row["quarter_turns"]:
        return "Bridge turns"
    return (
        "Reach the gate · optional landing medal"
        if row.get("medal") == "land"
        else "Find the gate"
    )


def notes(proof):
    """Check pacing, repeated tasks and cue timing. Don't label a solver run 'fun'."""
    if proof["kind"] == "pocket":
        return trials.pocket_notes(proof)
    tasks = []
    flags = []
    previous = {}
    for i, row in enumerate(proof["rows"]):
        audio = proof["recordings"][i] if proof["recordings"] else None
        if proof["kind"] == "islands":
            name = row["voyage"].title() + " · " + row["title"]
            goal = obstacle(row)
            actions = []
            if "pickups" in row:
                actions.append(
                    f"{row['pickups']} " + ("rings" if "height_changes" in row else "pickups")
                )
            if "rides" in row:
                actions.append(f"{row['rides']} rides")
            if "signal" in row:
                actions.append(f"{len(row['signal'])} inputs at the gate")
            if "shots" in row:
                actions.append(f"{row['shots']} shots")
            if "height_changes" in row:
                actions.append(f"{row['height_changes']} height changes")
            actions.extend([f"{row['moves']} moves", f"{row['quarter_turns']} quarter turns"])
            last = previous.get(row["voyage"])
            if last and goal == last["goal"]:
                flags.append(
                    {
                        "scene": i,
                        "note": "Same main challenge as the previous mission. What does this one ask you to do differently?",
                    }
                )
            if last and row["moves"] > max(last["moves"] * 2, 24):
                flags.append(
                    {
                        "scene": i,
                        "note": "The route more than doubles in length. Try one run without the guide.",
                    }
                )
            previous[row["voyage"]] = {"goal": goal, "moves": row["moves"]}
        elif proof["kind"] == "flightway":
            name = row["name"]
            rescue = proof.get("mission") == "rescue"
            goal = (f"Pick up and deliver all {row['pilots']} pilots" if rescue
                    else f"Fly through {row['need']} of {row['rings']} rings")
            actions = [
                f"{row['pilots']} pilots saved" if rescue else f"{row['rings']} cleared",
                f"{row['points']} points",
                f"Altitude {row['lowest']} to {row['highest']}",
                f"{row['flight_frames'] / 60:.2f} s in flight",
            ]
            if i and row["radius"] < proof["rows"][i - 1]["radius"]:
                flags.append(
                    {
                        "scene": i,
                        "note": ("The rescue targets need a closer approach here. Can you line up low with B for pickup, then climb and hold A for delivery?" if rescue else "The rings are narrower here. Can you see when to brake before you have to change height?"),
                    }
                )
        elif proof["kind"] == "depths":
            name = row["name"]
            goal = "Call the moths and reach the arch"
            actions = [
                f"{row['moths']} to find",
                f"Par {row['par']}",
                f"{row['actions'].count('a')} lamp calls",
            ]
        else:
            name = row["name"]
            goal = "Steer between gates"
            actions = [f"{row['score']} gates"]
        duration = None
        first = None
        pairs = []
        reward_frame = None
        if audio:
            duration = audio["seconds"]
            start = next((c["frame"] for c in audio["cues"] if c["name"] == "start"), 0)
            rewards = [
                c["frame"]
                for c in audio["cues"]
                if c["name"] in ("pickup", "gate", "target reached")
            ]
            if rewards:
                reward_frame = min(rewards)
                first = round((reward_frame - start) / 60, 2)
                if i == 0 and first > 4:
                    flags.append(
                        {
                            "scene": i,
                            "note": "The driver waits over four seconds for the first reward. Is the target clear before then?",
                        }
                    )
            pairs = [dict(**c) for c in audio["cues"] if "gap_frames" in c]
        tasks.append(
            {
                "name": name,
                "goal": goal,
                "actions": actions,
                "seconds": duration,
                "first_reward": first,
                "reward_frame": reward_frame,
                "close_pairs": pairs,
            }
        )
    report = {"sha256": proof["sha256"], "scenes": tasks, "checks": flags}
    if proof["kind"] == "flightway":
        report["note_examples"] = (
            ["They reached the raft but missed the pickup.", "Make the pickup cue easier to spot."]
            if proof.get("mission") == "rescue"
            else ["They passed below the first ring.", "Make the target altitude easier to judge."]
        )
    return report


def template(name):
    return (
        (ROOT / name)
        .read_text(encoding="utf-8")
        .replace("/*STYLE*/", (ROOT / "playtest.css").read_text(encoding="utf-8"))
    )


def inline(data):
    return json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")


def review(source, dest):
    proof = evidence(source)
    if proof["kind"] == "arcade":
        raise ValueError("For an arcade prototype, use blind to compare two playable builds")
    report = notes(proof)
    pictures_by_mission = pictures(proof)
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(f"Choose a new output folder. {dest} exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "review"
        stage.mkdir()
        for i, frames in enumerate(pictures_by_mission):
            available = [label for label in frames if label in MOMENTS]
            stills = []
            for j, label in enumerate(available):
                filename = f"{i + 1:02d}-{j}.png"
                frames[label].save(stage / filename)
                stills.append({"label": label, "caption": MOMENTS[label], "file": filename})
            report["scenes"][i]["stills"] = stills
            if proof["audio"]:
                audio = f"{i + 1:02d}.wav"
                trials.scene_audio(proof, i, stage / audio)
                report["scenes"][i]["file"] = audio
        write(stage / "review.json", report)
        html = template("review.html").replace("/*DATA*/", inline(report))
        (stage / "Review.html").write_text(html, encoding="utf-8")
        dest.mkdir()
        for f in stage.iterdir():
            f.rename(dest / f.name)
    return dest / "Review.html"


def has_guide(files, brief):
    return any("/" not in name and "map" in w for name, w in files.items())


def first_task(data):
    count = "".join(data["map"]).count("*")
    if "storm" in data.get("encounter", {}):
        return f"Fly through {count} rings in order and land at the gate."
    label = data.get("art", {}).get("goal", "")
    noun = label[9:].lower() if label.startswith("FIND THE ") else "pickups"
    if count == 1:
        return "Pick up the marked item and head to the gate."
    if data.get("rule") == "ferry":
        return f"Bring {count} {noun} to the gate, one at a time."
    order = "in order" if data.get("rule") == "sequence" else "in any order"
    return f"Collect {count} {noun} {order}, then head to the gate."


def tips(files):
    maps = [w for w in files.values() if "map" in w]
    if any(w.get("rule") == "ferry" for w in maps):
        yield "When a job asks you to deliver items, carry just one to the gate at a time."
    if any(w.get("tides") for w in maps):
        yield "Turn until the water recedes, then cross the sandbar before you turn again."
    if any(w.get("tram") for w in maps):
        yield "At the cable car station, press A to ride across."
    if any(w.get("frequency") for w in maps):
        yield "When the radio lights up, repeat the buttons. For a compass signal, turn to each direction and tap A."
    if any("storm" in w.get("encounter", {}) for w in maps):
        yield "In a storm, hold B and tap A to launch. B with Up or Down changes height. Hold A against the wind, then release and tap A at the gate."
    if any("wyrm" in w.get("encounter", {}) for w in maps):
        yield "Facing the wyrm? Hold B and tap Left or Right. Tap A to fire when the target turns gold."
    if any(w.get("seconds") for w in maps):
        yield "Watch the clock on timed missions. Try a dry run to learn the way to the gate. Press Start to retry after time runs out."


def playbook(game, maps, brief):
    """A local guide for a pitch. Only story edits present in this build can set its code."""
    from pitch import ARCS
    from variant import source_maps

    files = source_maps(maps)
    day = [w for n, w in files.items() if "/" not in n]
    data = day[0]
    starts = []
    for w in day:
        pages = w.get("story", {}).get("ending")
        if pages:
            starts.append(pages[0][0].strip()[:1])
    code = "".join(starts)
    payload = {
        "name": data["title"],
        "button": game.name,
        "missions": len(files) - int("quest/story.json" in files),
        "count": len(day),
        "intro": data.get("story", {}).get("intro"),
        "epilogue": ARCS[brief["arc"]]["secret"],
        "code": code if len(code) == len(day) else "",
        "night": any(n.startswith("night/") for n in files),
        "sky": any(n.startswith("sky/") for n in files),
        "goal": first_task(data),
        "autoWalk": bool(data.get("auto_walk")),
        "launch": data.get("cinema", {}).get("flight"),
        "tips": list(tips(files)),
    }
    frames = pictures(evidence(game))
    frames[0]["start"].save(game.parent / "First step.png")
    html = template("playbook.html").replace("/*DATA*/", inline(payload))
    out = game.parent / "Play.html"
    out.write_text(html, encoding="utf-8")
    return out
