"""Commands for a first build and a recorded human or agent playtest."""

import json
from pathlib import Path

import fieldwork
import jury
import pitch_routes
import trials
import variant
from pitch import ARCS, author


def install(subs):
    pitch = subs.add_parser(
        "pitch",
        help="Make an island, a first-person dungeon, a race or a board game",
        description="Pick a local template by keyword, solve its maps and play the cartridge in PyBoy.",
        epilog='Try python3 start.py pitch "A lighthouse keeper. Ten missions." -o Beacon',
    )

    pitch.add_argument("premise", help="A short idea in quotes. The project saves this text.")
    pitch.add_argument(
        "-o", "--out", type=Path, help="Fresh project folder (defaults to the title)"
    )
    pitch.add_argument(
        "--game",
        choices=pitch_routes.GAMES,
        help="Override the starting game picked by keyword",
    )
    pitch.add_argument(
        "--terrain", choices=("highlands", "rolling", "terraced"), help="Choose island terrain"
    )
    pitch.add_argument("--title", help="Island, dungeon or standalone board game title")
    pitch.add_argument("--arc", choices=ARCS, help="Choose an island story")
    pitch.add_argument(
        "--seed", help="Number for islands or racing, word or number for Pocket Worlds"
    )
    pitch.add_argument(
        "--missions", "--count", type=int, metavar="N", help="Total missions, stages or courses"
    )
    pitch.add_argument(
        "--pace", choices=["gentle", "steady", "tight"], help="Island music and timer pace"
    )
    pitch.add_argument(
        "--maps-only",
        action="store_true",
        help="Stop after writing editable island or dungeon maps",
    )
    lab = subs.add_parser(
        "iterate", help="Play a challenge, edit one decision and compare both ROMs blind"
    )
    from lab_design import FOCUS

    assess = subs.add_parser(
        "assess", help="Compare the stages and recommend a playtest without building"
    )
    assess.add_argument(
        "--json", action="store_true", help="Print the complete test plan as JSON"
    )
    for command in (lab, assess):
        command.add_argument(
            "project", type=Path, help="Verified island, dungeon, race, flight or board project"
        )
        command.add_argument(
            "--stage", type=int, help="Stage from 1. Islands use the first walk."
        )
        command.add_argument(
            "--focus",
            choices=FOCUS,
            default="auto",
            help="Try a layout, teach a move, change difficulty or revisit a mistake",
        )
    lab.add_argument("-o", "--out", type=Path, required=True, help="Fresh playtest folder")
    choose = subs.add_parser(
        "select", help="Rebuild the winner of a completed iterate playtest"
    )
    choose.add_argument(
        "session", type=Path, help="The iterate folder, including its private key"
    )
    choose.add_argument("votes", type=Path, nargs="+", help="Completed ballot files")
    choose.add_argument("-o", "--out", type=Path, required=True, help="Fresh editable project")
    change = subs.add_parser(
        "revise", help="Revise a pitch, Pocket Worlds or race project and prepare a blind test"
    )
    change.add_argument(
        "project", type=Path, help="Verified project folder or the exact race JSON you built"
    )
    change.add_argument(
        "--focus",
        choices=variant.FOCUS,
        required=True,
        help=" / ".join(f"{k} — {v}" for k, v in variant.FOCUS.items()),
    )
    change.add_argument("--note", type=Path, help="Attach a note from this build’s Review.html")
    change.add_argument("-o", "--out", type=Path, required=True)
    review = subs.add_parser("review", help="Inspect mission pacing, cues and screenshots")
    review.add_argument(
        "game", type=Path, help="Project, run, ROM or the exact race JSON you built"
    )
    review.add_argument("-o", "--out", type=Path)
    blind = subs.add_parser("blind", help="Package two games in random order for a reviewer")
    blind.add_argument("left", type=Path)
    blind.add_argument("right", type=Path)
    blind.add_argument("-o", "--out", type=Path, required=True)
    verdict = subs.add_parser(
        "verdict", help="Reveal the original order after collecting votes"
    )
    verdict.add_argument("comparison", type=Path)
    verdict.add_argument("votes", nargs="+", type=Path)


def finish(game, maps):
    try:
        brief = fieldwork.read(maps.parent / "brief.json")
    except ValueError:
        print("Skipping pitch extras because brief.json couldn’t be read.")
        return
    if (
        not isinstance(brief, dict)
        or not {"arc", "missions", "islands", "voyages", "boss"} <= brief.keys()
        or not isinstance(brief["arc"], str)
        or brief["arc"] not in ARCS
    ):
        return
    files = variant.source_maps(maps)
    fieldwork.write(
        game.parent / "draft.json",
        {
            "source": variant.fingerprint(files, brief),
            "game": fieldwork.digest(game),
            "goals": {
                k: fieldwork.task(w, ARCS[brief["arc"]]["noun"].lower())
                for k, w in files.items()
                if k != "quest/story.json"
            },
        },
    )
    print("Review", fieldwork.review(game, game.parent / "design").resolve())
    if fieldwork.has_guide(files, brief):
        print("Play", fieldwork.playbook(game, maps, brief).resolve())


def run(args, compile_game, template):
    if args.cmd in ("iterate", "select", "assess"):
        import playlab

        return playlab.run(args, compile_game, template)
    if args.cmd == "pitch":
        game, folder, b = pitch_routes.plan(args)
        if game != "island":
            pitch_routes.launch(game, folder, b)
            return True
        if b["selection"] == "fallback":
            print(
                "No matching keywords. Using the lighthouse template. Pass --arc to choose another."
            )
        print(
            f"Local template · {b['arc']} · {b['missions']} missions · {b['pace']} pace · seed {b['seed']}",
            flush=True,
        )
        maps = author(folder, b)
        print("Maps", maps.resolve(), flush=True)
        if not args.maps_only:
            compile_game(maps, folder / "builds", template, True)
    elif args.cmd == "revise":
        if args.project.is_file() and args.project.suffix.lower() != ".json":
            raise ValueError("Give a project folder or the exact saved race JSON to revise.")
        proof = fieldwork.evidence(trials.recorded_game(args.project))
        if proof["kind"] in ("depths", "flightway"):
            raise ValueError(
                "For a flight or dungeon, use iterate with --focus layout, lesson, harder or gentler."
            )
        if proof["kind"] in ("pocket", "race"):
            original = proof["rom"]
            game = trials.revise(args, proof)
        else:
            original, maps, _ = variant.revise(args.project, args.out, args.focus, args.note)
            print(variant.FOCUS[args.focus], flush=True)
            game = compile_game(maps, args.out / "builds", template, True)
        page = jury.blind(original, game, args.out / "comparison")
        print("Blind playtest", page.resolve())
        print("Share just the judge folder. Keep key.json private.")
    elif args.cmd == "review":
        game = trials.recorded_game(args.game)
        dest = args.out or game.parent / "design"
        if not args.out and dest.exists():
            dest = next(
                (
                    game.parent / f"design-{n:03}"
                    for n in range(2, 10000)
                    if not (game.parent / f"design-{n:03}").exists()
                ),
                None,
            )
            if dest is None:
                raise ValueError("Choose a fresh review folder")
        page = fieldwork.review(game, dest)
        print("Review", page.resolve())
    elif args.cmd == "blind":
        page = jury.blind(
            trials.recorded_game(args.left), trials.recorded_game(args.right), args.out
        )
        print("Only share the judge folder. Keep key.json outside it.")
        print("Blind playtest", page.resolve())
    elif args.cmd == "verdict":
        print(json.dumps(jury.verdict(args.comparison, args.votes), indent=2))
    else:
        return False
    return True
