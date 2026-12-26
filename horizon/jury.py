"""Compare two real ROMs. Only give reviewers the judge folder."""

import secrets
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from fieldwork import MOMENTS, digest, evidence, inline, pictures, read, template, write
from trials import scene_audio

QUESTIONS = {
    "objective": "Which game makes the first move clearer?",
    "view": "Which game is easier to read while moving or turning?",
    "discovery": "Which game gives you a better reason to keep going?",
    "sound": "Which soundtrack fits the scene and leaves room for a warning?",
    "replay": "Which one would you play again?",
}
FOLLOWUP = {
    "lesson": "Teach the first decision",
    "layout": "Try a different route",
    "harder": "Ask for more precision or a longer route",
    "gentler": "Make the challenge gentler",
    "recovery": "Give me a second chance after a mistake",
}
PICKS = ("A", "B", "Tie", "Neither")
SKIP = "Not tested"


def pairs(parts, bundles):
    """Compare matching routes. Always compare both endings, even after an expansion."""

    def align(left, right):
        if min(len(left), len(right)) == 1:
            yield left[0], right[0]
            return
        yield from zip(left[:-1], right[:-1], strict=False)
        yield left[-1], right[-1]

    if parts[0]["kind"] == "islands":
        field = "voyage"
        routes = ("day", "night", "sky")
    elif parts[0]["kind"] == "pocket":
        from cabinet.stages import MODES

        field = "mode"
        routes = MODES
    else:
        return list(align(range(len(bundles[0])), range(len(bundles[1]))))
    matched = []
    for route in routes:
        left, right = (
            [i for i, row in enumerate(part["rows"]) if row[field] == route] for part in parts
        )
        if left and right:
            matched.extend(align(left, right))
    if matched:
        return matched
    # Two standalone prototypes can use different board rules.
    return list(align(range(len(bundles[0])), range(len(bundles[1]))))


def players(folder):
    """Use the kit's own offline emulator when installed, with the public ROMs only."""
    if not (Path(__file__).parent / "consolekit" / "__init__.py").is_file():
        return False
    from consolekit import standalone

    for label in "AB":
        item = folder / label
        output = item / "Play.html"
        with redirect_stdout(StringIO()):
            standalone(item / "Game.gbc", output)
        # The two game titles usually match. Keep their letters visible
        # on the launch page and the browser tabs even when both are open.
        text = output.read_text(encoding="utf-8")
        text = text.replace("<title>", f"<title>Game {label} · ", 1)
        text = text.replace("<main><small>", f"<main><small>Game {label} · ", 1)
        output.write_text(text, encoding="utf-8")
    return True


def blind(left, right, dest, trial=None):
    parts = [evidence(left), evidence(right)]
    if parts[0]["sha256"] == parts[1]["sha256"]:
        raise ValueError("These are the same game. Make a change and rebuild before judging.")
    if parts[0]["kind"] != parts[1]["kind"]:
        raise ValueError(
            "Compare two games of the same kind. Choose islands, dungeons, flights, races or boards."
        )
    dest = Path(dest)
    if dest.exists():
        raise FileExistsError(f"Choose a new folder. {dest} exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    pair_id = secrets.token_hex(10)
    order = [0, 1]
    secrets.SystemRandom().shuffle(order)
    key = {"id": pair_id, "entries": {}, "files": {}}
    with TemporaryDirectory(dir=dest.parent) as tmp:
        base = Path(tmp)
        judge = base / "judge"
        judge.mkdir()
        has_video = all(p["clip"] for p in parts)
        has_audio = all(p["audio"] for p in parts)
        bundles = [pictures(p) for p in parts]
        # Compare equivalent milestones. Neither extra evidence nor labels
        # from one source should tell the reviewer which was built last.
        samples = pairs(parts, bundles)
        cards = []
        for left_slot, right_slot in samples:
            common = set(bundles[0][left_slot]) & set(bundles[1][right_slot])
            roles = [role for role in MOMENTS if role in common]
            if not roles:
                raise ValueError("No matching screenshots to compare")
            card = {"roles": roles}
            if parts[0]["kind"] == "islands":
                card["trip"] = parts[0]["rows"][left_slot]["voyage"].title()
            cards.append(card)
        for label, source in zip("AB", order, strict=True):
            part = parts[source]
            key["entries"][label] = {
                "input": source + 1,
                "name": part["rom"].name,
                "sha256": part["sha256"],
            }
            item = judge / label
            item.mkdir()
            (item / "Game.gbc").write_bytes(part["rom"].read_bytes())
            if has_video:
                (item / "Play.mp4").write_bytes(part["clip"].read_bytes())
            for j, slots in enumerate(samples):
                i = slots[source]
                for role in cards[j]["roles"]:
                    img = bundles[source][i][role]
                    img.info.clear()
                    img.save(item / f"{j}-{role}.png")
                if has_audio:
                    scene_audio(part, i, item / f"{j}.wav")
        followup = {}
        if trial:
            from playlab import compare

            followup = dict(FOLLOWUP)
            if trial["kind"] in ("depths", "islands"):
                followup.pop("recovery")
            key["followup"] = list(followup)

            compare(judge, trial, order)
        public = {
            "players": players(judge),
            "trial": bool(trial),
            "stage": trial["plan"]["stage"] if trial else None,
            "instructions": trial["plan"].get("instructions") if trial else None,
            "followup": followup,
            "id": pair_id,
            "cards": cards,
            "captions": {k: MOMENTS[k] for card in cards for k in card["roles"]},
            "audio": has_audio,
            "video": has_video,
            "questions": QUESTIONS,
        }
        html = template("judge.html").replace("/*DATA*/", inline(public))
        (judge / "Judge.html").write_text(html, encoding="utf-8")
        write(
            judge / "Ballot.json",
            {
                "id": pair_id,
                "choices": {k: "" for k in QUESTIONS},
                "pick": "",
                "evidence": {"A": "", "B": ""},
                "next": "",
                **({"next_focus": ""} if trial else {}),
            },
        )
        (judge / "Read me.txt").write_text(
            "Open Judge.html. Play both ROMs before looking at the other evidence.\n"
            "Only build order and source names are hidden. The games can show their own titles.\n"
            + (
                "Open A/Play.html and B/Play.html for the offline players.\n"
                if public["players"]
                else ""
            )
            + (public["instructions"] + "\n" if public["instructions"] else "")
            + ("Compare.html lines up the two recordings.\n" if trial else "")
            + "If you cannot use the page, make a copy of Ballot.json.\n"
            "Use A, B, Tie, Neither or Not tested for each comparison.\n"
            + "\n".join(k + " — " + v for k, v in QUESTIONS.items())
            + "\nPick A, B, Tie or Neither overall. Give one specific observation from each game and one change to test.\n"
            + (
                "For next_focus, optionally choose " + ", ".join(followup) + ".\n"
                if trial
                else ""
            )
            + "Return the completed JSON to the maker.\n",
            encoding="utf-8",
        )
        key["files"] = {
            f.relative_to(judge).as_posix(): digest(f)
            for f in sorted(judge.rglob("*"))
            if f.is_file()
        }
        write(base / "key.json", key)
        dest.mkdir()
        (base / "key.json").rename(dest / "key.json")
        judge.rename(dest / "judge")
    return dest / "judge" / "Judge.html"


def verdict(case, ballots):
    case = Path(case)
    key = read(case / "key.json")
    for name, expected in key["files"].items():
        target = (case / "judge" / name).resolve()
        if (
            not target.is_relative_to((case / "judge").resolve())
            or not target.is_file()
            or digest(target) != expected
        ):
            raise ValueError("Judging files changed. Use the original packet.")
    votes = []
    requests = Counter()
    for file in ballots:
        v = read(file)
        if not isinstance(v, dict) or v.get("id") != key["id"]:
            raise ValueError("This vote belongs to a different comparison")
        if (
            not isinstance(v.get("choices"), dict)
            or v.get("pick") not in PICKS
            or set(v["choices"]) != set(QUESTIONS)
        ):
            raise ValueError("Complete each category and choose A, B, Tie or Neither overall")
        if any(value not in (*PICKS, SKIP) for value in v["choices"].values()):
            raise ValueError("Each category needs A, B, Tie, Neither or Not tested")
        if all(value == SKIP for value in v["choices"].values()):
            raise ValueError("Test at least one aspect of the games before voting")
        if not isinstance(v.get("evidence"), dict) or any(
            not isinstance(t, str) or not t.strip()
            for t in [v["evidence"].get("A"), v["evidence"].get("B"), v.get("next")]
        ):
            raise ValueError("Include one observation from each game and a next change")
        focus = v.get("next_focus", "")
        if not isinstance(focus, str) or (focus and focus not in key.get("followup", [])):
            raise ValueError("Choose a listed next test or leave next_focus empty.")
        if focus:
            requests[focus] += 1
        v = {
            "id": v["id"],
            "choices": v["choices"],
            "pick": v["pick"],
            "evidence": {k: v["evidence"][k].strip() for k in "AB"},
            "next": v["next"].strip(),
        }
        if v in votes:
            raise ValueError("This vote has already been counted")
        votes.append(v)
    if not votes:
        raise ValueError("Include at least one completed ballot")
    counts = Counter(v["pick"] for v in votes)
    winner = next((k for k in PICKS if counts[k] > len(votes) / 2), "Split")
    return {
        "comparison": key["id"],
        "requested": dict(requests),
        "next_focus": next((k for k, n in requests.items() if 2 * n > len(votes)), None),
        "votes": len(votes),
        "tally": {k: counts[k] for k in PICKS},
        "categories": {k: dict(Counter(v["choices"][k] for v in votes)) for k in QUESTIONS},
        "decision": winner,
        "winner_input": key["entries"][winner]["input"] if winner in ("A", "B") else None,
        "entries": key["entries"],
        "observations": [v["evidence"] for v in votes],
        "next": [v["next"] for v in votes],
    }
