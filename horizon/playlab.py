"""Run a measured design experiment. Only independent ballots can choose a winner."""

import json
from argparse import Namespace
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import fieldwork
import jury
import lab_design
import lab_history
import variant
from fieldwork import digest, evidence, inline, read, resolve, template, write
from trials import recorded_game

VERSIONS = ("Current", "Revision")


def project(source):
    proof = evidence(recorded_game(source))
    if proof.get("mission") == "rescue":
        raise ValueError("Edit rescue targets in Hangar, then rebuild with flightway-build. The ring-race iteration model does not model pickups and deliveries.")
    kind = proof["kind"]
    root = source if source.is_dir() else source.parent
    if kind == "islands":
        maps = variant.source_maps(root / "maps")
        # Quest and hand-authored campaigns have no pitch brief. Their
        # full rebuild below must reproduce the verified cartridge too.
        brief = read(root / "brief.json") if (root / "brief.json").is_file() else None
        if brief is not None:
            stamp = read(proof["root"] / "draft.json")
            if (
                stamp.get("source") != variant.fingerprint(maps, brief)
                or stamp.get("game") != proof["sha256"]
            ):
                raise ValueError("The maps changed. Build the pitch again before iterating.")
        if "1.json" not in maps:
            raise ValueError("Use a project folder with maps/1.json for the opening walk.")
        data = {"maps": maps, "brief": brief}
    elif kind == "flightway":
        from firmament.build import cartridge

        data = read(root / "flightway.json")
        if sha256(cartridge(data)).hexdigest() != proof["sha256"]:
            raise ValueError(
                "The editable flight or runtime differs from the cartridge. Rebuild with flightway-build first."
            )
    elif kind == "depths":
        data = read(root / "depths.json")
    elif kind == "pocket":
        file = root / "project.json"
        if not file.is_file() or digest(file) != proof.get("source"):
            raise ValueError(
                "Rebuild the current project.json with arcade.py before iterating."
            )
        data = read(file)
    elif kind == "race":
        from channel.build import cartridge

        file = source if source.is_file() else root / "courses.json"
        data = read(file)
        if sha256(cartridge(data)).hexdigest() != proof["sha256"]:
            raise ValueError(
                "The race changed. Run race-build with the exact course JSON first."
            )
    else:
        raise ValueError(
            "Choose a verified island, dungeon, flight, race or Pocket Worlds project."
        )
    return root, proof, data


def build(kind, data, dest, source, compile_game, runtime):
    """Compile the editable files anew. A ballot must never promote a stale binary."""
    if dest.exists():
        raise FileExistsError(f"Choose a fresh folder. {dest} exists")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if kind == "islands":
        dest.mkdir()
        if data["brief"] is not None:
            write(dest / "brief.json", data["brief"])
        maps = dest / "maps"
        variant.copy_maps(source / "maps", maps, data["maps"])
        variant.reuse_terrain(source, dest, sorted(maps.glob("*.json")))
        compile_game(maps, dest / "builds", runtime, True)
    elif kind == "flightway":
        from firmament.build import run

        dest.mkdir()
        write(dest / "flightway.json", data)
        run(Namespace(cmd="flightway-build", folder=dest, no_play=False))
    elif kind == "depths":
        from depths.build import run

        dest.mkdir()
        write(dest / "depths.json", data)
        run(Namespace(cmd="depths-build", folder=dest, no_play=False))
    elif kind == "race":
        from channel.build import run

        dest.mkdir()
        write(dest / "courses.json", data)
        run(Namespace(cmd="race-build", folder=dest))
    else:
        import arcade

        with TemporaryDirectory(dir=dest.parent) as tmp:
            file = Path(tmp) / "project.json"
            write(file, data)
            arcade.run(
                arcade.parser().parse_args(["build", str(file), "-o", str(dest), "--no-video"])
            )
    game = resolve(dest)
    if not (game.parent / "design").exists():
        fieldwork.review(game, game.parent / "design")
    for filename in ("prompt.json", "Notes.txt"):
        path = source / filename
        if (
            path.is_file()
            and not path.is_symlink()
            and (
                source / "prompt.json" if filename == "prompt.json" else source / "brief.json"
            ).is_file()
        ):
            (dest / filename).write_bytes(path.read_bytes())
    _, fresh, compiled = project(dest)
    if data != compiled:
        raise ValueError("The editable source changed while rebuilding this playtest.")
    return fresh


def result(kind, plan, edit, runs):
    checked = lab_design.validate(kind, plan, edit, runs)
    if checked:
        return checked
    a, b = runs
    if kind == "islands":
        if a["trail"] != b["trail"]:
            raise RuntimeError("The opening edit changed the walking route.")
        delta = a["first"] - b["first"]
        if not delta:
            return "The player reached the same pickup at the same time. Compare the views."
        return (
            f"The same walk reached the pickup {abs(delta) / 60:.2f} seconds "
            f"{'earlier' if delta > 0 else 'later'}."
        )
    if kind == "race":
        fixed = b["gates"][edit["gate"] - 1]["hit"]
        delta = b["score"] - a["score"]
        new = sorted(set(b["missed"]) - set(a["missed"]))
        return (
            f"Gate {edit['gate']} {'passed' if fixed else 'still missed'}. "
            f"The score changed by {delta:+d}."
            + (" New misses at " + ", ".join(map(str, new)) + "." if new else " No new misses.")
        )
    if a["par"] != b["par"]:
        raise RuntimeError("Changing a piece changed the shortest solution length.")
    if a["route"][: len(plan["prefix"])] != b["route"][: len(plan["prefix"])]:
        raise RuntimeError("The opening detours differ.")
    if not a["clear"] and b["clear"]:
        return f"The same detour now clears the stage in {b['moves']} moves."
    if b["moves"] < a["moves"]:
        return f"The alternate route took {b['moves']} moves instead of {a['moves']}. The best route stayed at {a['par']}."
    if b["first"] != a["first"]:
        return f"{b['reward']} moved from turn {a['first']} to turn {b['first']}."
    return "The same route still works. Compare the room for another mistake."


def moment(trial):
    """A shortcut to the matched moment belongs only on the maker's page."""
    kind = trial["kind"]
    plan = trial["plan"]
    runs = trial["runs"]
    if kind == "race":
        pair = zip(runs[0]["gates"], runs[1]["gates"], strict=True)
        number = next(a["gate"] for a, b in pair if a["target"] != b["target"])
        return f"Late gate {number}"
    if kind == "flightway":
        return f"Boost ring {trial['edit']['gate']}"
    if kind == "depths":
        return (
            "First briar"
            if all(any(m["name"] == "First briar" for m in r["take"]["marks"]) for r in runs)
            else "Entry"
        )
    if kind == "islands":
        return "Approach" if plan["focus"] == "lesson" else "After turn"
    if plan.get("test_putt"):
        return "Test putt"
    return (
        "Par opening"
        if plan.get("play_par")
        else "Alternate move"
        if plan["prefix"]
        else "First move"
    )


def compare(folder, trial, order=None):
    """Use neutral filenames and the same evidence format on both sides."""
    blind = order is not None
    runs = trial["runs"]
    both_video = all(item["take"]["video"] for item in runs)
    views = []
    for i, source in enumerate(order if blind else (0, 1)):
        label = "AB"[i] if blind else VERSIONS[i]
        src = trial["folder"] / VERSIONS[source] / "Trial"
        take = runs[source]["take"]
        path = label if blind else f"{label}/Trial"
        if blind:
            files = ["Take.wav", "Moments.png"]
            if both_video:
                files.append("Take.mp4")
            files.extend(f"Page-{j}.png" for j in range(take["pages"]))
            for file in files:
                (folder / label / file).write_bytes((src / file).read_bytes())
        views.append(
            {
                **take,
                "video": both_video,
                "label": label,
                "path": path,
                "corrections": runs[source].get("corrections"),
                "advice": runs[source].get("advice"),
                "putt": runs[source].get("putt"),
            }
        )
    info = {"method": trial["plan"]["method"], "views": views}
    if not blind:
        info.update(
            plan=trial["plan"],
            moment=moment(trial),
            history=trial.get("history", []),
            edit=trial["edit"],
            result=trial["result"],
            title=runs[0]["title"],
            metrics=[r["measures"] for r in runs],
            previous=trial.get("previous", []),
        )
    page = folder / ("Compare.html" if blind else "Lab.html")
    page.write_text(template("paired.html").replace("/*DATA*/", inline(info)), encoding="utf-8")
    return page


def iterate(source, dest, stage, compile_game, runtime, focus="auto"):
    root, proof, data = project(source)
    kind = proof["kind"]
    if kind == "islands" and dest.resolve().is_relative_to((root / "maps").resolve()):
        raise ValueError("Choose a playtest folder outside the original maps.")
    decision = lab_history.prior(root, proof)
    history = decision.get("history", [])
    plan = lab_design.assess(
        kind, data, focus, stage, history, decision.get("verdict", {}).get("next_focus")
    )
    print(f"Stage {plan['stage']} · {plan['focus']} · {plan['reason']}", flush=True)
    trial = {
        "schema": 2,
        "folder": dest,
        "kind": kind,
        "plan": plan,
        "runs": [],
        "history": history,
        "previous": decision.get("verdict", {}).get("next", []),
    }
    dest.mkdir(parents=True)
    games = []
    for i, name in enumerate(VERSIONS):
        if i:
            data = deepcopy(data)
            edit = lab_design.change(kind, data, trial["runs"][0], plan)
            trial["edit"] = edit
            print(edit["observation"])
            print(edit["change"], flush=True)
        output = dest / name
        print(f"{name} · building and playing every stage", flush=True)
        with redirect_stdout(StringIO()):
            built = build(
                kind, data, output, dest / VERSIONS[0] if i else root, compile_game, runtime
            )
        if not i and proof["sha256"] != built["sha256"]:
            raise ValueError(
                "The source didn't reproduce the original cartridge. Rebuild with this kit first."
            )
        games.append(built["rom"])
        print(f"{name} · {plan['method']}", flush=True)
        run = lab_design.driver(kind)(games[-1], output / "Trial", data, plan)
        if run["sha256"] != built["sha256"]:
            raise ValueError("The cartridge changed during recording.")
        if kind == "islands":
            run["map_files"] = map_files(output)
        run["layout"] = lab_history.layout(kind, data, plan["stage"] - 1)
        trial["runs"].append(run)
    trial["result"] = result(kind, plan, trial["edit"], trial["runs"])
    judge = jury.blind(*games, dest / "comparison", trial)
    page = compare(dest, trial)
    trial.pop("folder")
    trial["key_sha256"] = digest(dest / "comparison/key.json")
    write(dest / "session.json", trial)
    print(trial["result"])
    print("Maker's report", page.resolve())
    print("Blind playtest", judge.resolve())
    print("Share only comparison/judge. No winner until a reviewer returns a ballot.")
    return trial


def map_files(project):
    """Include extensions that the current compiler may not understand."""
    root = project / "maps"
    return {
        p.relative_to(root).as_posix(): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and not p.is_symlink()
    }


def check_replay(rebuilt, fresh, data, trial, index):
    expected = trial["runs"][index]
    if "map_files" in expected and map_files(rebuilt) != expected["map_files"]:
        raise ValueError("The map files changed after playtesting. Nothing selected.")
    replay = lab_design.driver(trial["kind"])(
        fresh["rom"], rebuilt / "Trial", data, trial["plan"]
    )
    for name in ("inputs", "display", "audio"):
        if expected["replay"][name] != replay["replay"][name]:
            raise ValueError(f"Replay mismatch in {name}. Nothing selected.")
    if any(replay["measures"].get(k) != v for k, v in expected["measures"].items()):
        raise ValueError("The replay results changed. Nothing selected.")
    return replay["replay"]


def choose(session, votes, dest, compile_game, runtime):
    """Rebuild the strict majority pick in a fresh project. Never break a tie."""
    trial = read(session / "session.json")
    case = session / "comparison"
    if trial["key_sha256"] != digest(case / "key.json"):
        raise ValueError("The blind key changed. Use the original playtest folder.")
    verdict = jury.verdict(case, votes)
    for label, entry in verdict["entries"].items():
        original = trial["runs"][entry["input"] - 1]["sha256"]
        if original != entry["sha256"] or original != digest(
            case / "judge" / label / "Game.gbc"
        ):
            raise ValueError("The blind packet doesn't match the tested cartridges.")
    if verdict["winner_input"] is None:
        print(json.dumps(verdict, ensure_ascii=False, indent=2))
        print("No majority for either game. No project was selected.")
        return None
    i = verdict["winner_input"] - 1
    src = session / VERSIONS[i]
    root, proof, data = project(src)
    expected = trial["runs"][i]["sha256"]
    if proof["sha256"] != expected or proof["kind"] != trial["kind"]:
        raise ValueError("The winning project changed. Use the original experiment.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        rebuilt = Path(tmp) / "selected"
        with redirect_stdout(StringIO()):
            fresh = build(proof["kind"], data, rebuilt, root, compile_game, runtime)
        if fresh["sha256"] != expected:
            raise ValueError(
                "The rebuild differs from the winning cartridge. Nothing selected."
            )
        decision = {"sha256": expected, "verdict": verdict}
        if trial.get("schema") == 2:
            if digest(src / "Trial/inputs.json") != trial["runs"][i]["replay"]["inputs"]:
                raise ValueError("The original controller inputs changed. Nothing selected.")
            decision["replay"] = check_replay(rebuilt, fresh, data, trial, i)
            decision["history"] = [*trial["history"], lab_history.entry(trial, i, verdict)]
        write(rebuilt / "selection.json", decision)
        dest.mkdir()
        for f in rebuilt.iterdir():
            f.rename(dest / f.name)
    selected = resolve(dest)
    if digest(selected) != expected:
        raise RuntimeError("The selected cartridge differs from the verified rebuild.")
    votes = verdict["votes"]
    print(
        f"Selected {verdict['decision']} · {votes} {'ballot' if votes == 1 else 'ballots'} · {expected}"
    )
    print("Verified cartridge", selected.resolve())
    if "replay" in decision:
        print("The controller inputs, display frames, audio and measurements matched.")
    if verdict.get("next_focus"):
        print("Requested next test", verdict["next_focus"])
    print("Next playtest", *verdict["next"], sep="\n")
    return selected


def run(args, compile_game, runtime):
    if args.cmd == "assess":
        root, proof, data = project(args.project)
        decision = lab_history.prior(root, proof)
        plan = lab_design.assess(
            proof["kind"],
            data,
            args.focus,
            args.stage,
            decision.get("history", []),
            decision.get("verdict", {}).get("next_focus"),
        )
        if args.json:
            print(json.dumps(plan, ensure_ascii=False, indent=2))
        else:
            for row in plan["stages"]:
                mark = "→" if row["stage"] == plan["stage"] else " "
                print(
                    f"{mark} {row['stage']:2}  {row['name']:<18}  {row['route']:<10}  "
                    f"{row['feature']:<24}  {row['pressure']}"
                )
            print(f"Stage {plan['stage']} · {plan['focus']} · {plan['reason']}")
            print(plan["method"])
            for row in plan["skipped"]:
                print(f"Skipped stage {row['stage']} · {row['reason']}")
        return True
    if args.out.exists():
        raise FileExistsError(f"Choose a fresh folder. {args.out} exists")
    if args.cmd == "iterate":
        iterate(args.project, args.out, args.stage, compile_game, runtime, args.focus)
    else:
        choose(args.session, args.votes, args.out, compile_game, runtime)
    return True
