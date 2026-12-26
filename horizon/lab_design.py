"""Choose an experiment from the authored stages and saved replay, before changing the ROM."""

from copy import deepcopy

import lab_boards
import lab_depths
import lab_flight
import lab_islands
import lab_putt
import lab_race
import play_probes as probes
from cabinet.rules import Board
from depths.layout import parse

FOCUS = ("auto", "layout", "lesson", "harder", "gentler", "recovery")


def profiles(kind, data):
    if kind == "islands":
        probes.check_opening(data["maps"]["1.json"])
        return [lab_islands.profile(data["maps"]["1.json"])]
    if kind == "depths":
        return [lab_depths.profile(night) for night in parse(data)[1]]
    if kind == "flightway":
        return [lab_flight.inspect(c) for c in data["routes"]]
    if kind == "race":
        return [lab_race.inspect(c) for c in data]
    return [lab_boards.inspect(Board(mode, s)) for mode, s in probes.stages(data)]


def summary(kind, row, i):
    route = f"{row['par']} moves"
    if kind == "flightway":
        route = f"{row['par']} rings"
        feature = f"{row['turns']} banks changing height"
        f = row["forecast"]
        pressure = f"{f['score']} late · {f['early']['score']} early · need {row['target']}"
    elif kind == "race":
        route = f"{row['par']} gates"
        feature = f"{row['reversals']} reversals"
        race = row["forecast"]
        pressure = (
            f"{race['score']} late · {race['early']['score']} early · need {row['target']}"
        )
    elif kind == "islands":
        feature = f"{row['first']} steps to first stop"
        pressure = f"{row['bends']} bends before it"
    elif kind == "depths":
        feature = f"{len(row['calls'])} lamp calls"
        pressure = f"{row['turns']} quarter turns"
    else:
        feature = f"{row['skill']} · {len(row['events'])}"
        extra = row["limit"] - row["par"]
        pressure = f"{row['openings']} at par · {extra} spare " + (
            "move" if extra == 1 else "moves"
        )
    return {
        "stage": i,
        "name": row["name"],
        "route": route,
        "feature": feature,
        "pressure": pressure,
    }


def priority(kind, row, prev, focus):
    """Order by specific evidence of a difficulty jump or repeated decision."""
    if kind == "islands":
        return (
            (),
            "The first walk introduces the guide. Later missions stay in the full replay.",
        )
    if kind == "flightway":
        margin = row["forecast"]["score"] - row["target"]
        if focus == "harder":
            return (
                margin > 0,
                bool(prev),
                -abs(margin),
            ), "Try a sharper bank while the late pilot still has room to qualify."
        if focus in ("gentler", "recovery"):
            return (
                -margin,
                row["turns"],
            ), "Look at the route where late steering costs the most rings against the target."
        return (
            bool(prev),
            margin >= 0,
            row["turns"],
        ), "Try a climbing or diving bank before a longer crossing in the same direction."
    if kind == "race":
        if focus == "harder":
            margin = row["forecast"]["score"] - row["target"]
            return (
                bool(prev),
                margin >= 0,
                -abs(margin),
                -row["length"] / row["par"],
            ), "Try a sharper reversal where the late driver is near the target."
        if focus in ("gentler", "recovery"):
            return (
                row["steep"],
                row["length"],
            ), "Test the course with the most crossings of three lanes or more."
        return (
            bool(prev),
            -len(row["motifs"]),
            row["steep"],
        ), "Try a smaller correction before a later reversal in the same direction."
    delta = row["par"] - prev["par"] if prev else 0
    if focus == "harder":
        return (
            bool(prev),
            -delta,
            row.get("limit", 100) - row["par"],
        ), "Try a longer route where the increase over the previous stage is small."
    if focus == "gentler":
        return (delta, row["par"]), "Check the jump in route length from the previous stage."
    if kind == "depths":
        in_view = len(row["opening"])
        # A night with a briar and a moth can teach two different uses
        # of the lamp from one position.
        briar = any(c["type"] == "Briar" for c in row["calls"])
        return (
            briar,
            in_view < 2,
            -row["par"],
        ), "Compare walking to one moth with calling another from a side hall."
    if focus == "recovery":
        return (
            row["par"] - row["limit"],
            row["par"],
        ), "Try recovering on the board with the least room for a mistake."
    if focus == "lesson":
        return (
            not row["events"],
            row["first"] / row["par"],
            -row["par"],
        ), "Try bringing a special move or first reward into view earlier."
    overlap = (
        sum(x == y for x, y in zip(row["actions"], prev["actions"], strict=False))
        if prev
        else 0
    )
    same = bool(prev) and row["par"] == prev["par"]
    return (
        same,
        overlap / max(row["par"], 1),
        bool(prev),
    ), "Look for another opening when two routes have similar moves or lengths."


def instructions(kind, data, index, row):
    """Tell a reviewer how to reach the comparison, without naming the hypothesis."""
    name = row["name"]
    if kind == "islands":
        return (
            f"Start at {name}. Watch the approach and play through the first pickup. "
            "Press B to turn, hold A to walk and release it before choosing a reply."
        )
    if kind == "depths":
        return (
            f"At the title, use Left or Right to choose night {index + 1}, {name}. "
            "Press Start. Turn with Left or Right, move with Up or Down and use A for the lamp."
        )
    if kind == "flightway":
        return (
            f"Use Left or Right to choose route {index + 1}, {name}. Start launches the plane. "
            "Steer with Left or Right. Up climbs, Down dives, A boosts and B slows you down."
        )
    if kind == "race":
        return (
            f"At the title, use Left or Right to choose course {index + 1}, {name}. "
            "Press Start. Steer with Left and Right. Hold A to boost or B to brake."
        )
    for game in data:
        if index < len(game["stages"]):
            return (
                f"Choose {game['title']} on the title screen. Press Select and use Left or Right "
                f"to find board {index + 1}, {name}. Press A to play. Hold B and tap Left or Right to turn."
            )
        index -= len(game["stages"])
    raise ValueError("Unknown board number.")


def configure(kind, data, plan, row):
    i = plan["stage"] - 1
    plan["instructions"] = instructions(kind, data, i, row)
    focus = plan["focus"]
    if kind == "islands":
        if focus in ("layout", "harder", "gentler"):
            lab_islands.select(data["maps"]["1.json"], focus, plan["skip"])
        quest = "quest/story.json" in data["maps"]
        plan["method"] = (
            "Watch the approach, turn right with B and hold A to follow the guide. "
            + (
                "Release A at the meeting. Preview both guides and choose the first."
                if quest
                else "Watch the first pickup through the turn."
            )
        )
    elif kind == "depths":
        # Screen eligibility only. The edit is recomputed from the real
        # controller run, and the new route must match every input.
        other = deepcopy(data)
        lab_depths.propose(other, row, plan)
        plan["walk_test"] = True
        plan["play_par"] = all(
            lab_depths.fits_replay(maze, nights[i])
            for maze, nights in (parse(data), parse(other))
        )
        plan["method"] = (
            f"Night {i + 1}. Shine the lamp whenever it has a target. "
            "Otherwise follow the shortest route from the current position."
        )
        if plan["play_par"]:
            plan["method"] += " Retry at par. Compare walking up to a moth with using the lamp."
    elif kind == "flightway":
        if (
            row["forecast"]["frames"] + row["forecast"]["early"]["frames"] + 240
            > lab_flight.MAX_FRAMES
        ):
            raise ValueError("Choose a shorter route for two flights in a minute.")
        lab_flight.propose(deepcopy(data), row["forecast"], plan)
        plan["method"] = (
            f"Route {i + 1}. Boost and wait halfway through each approach before steering. "
            "Fly again with early turns, braking for sharp banks and changes in height."
        )
    elif kind == "race":
        if focus == "recovery":
            probes.edit_race(deepcopy(data), row["forecast"], plan)
        else:
            lab_race.propose(deepcopy(data), row["forecast"], plan)
        plan["method"] = (
            f"Course {i + 1}. Boost on both runs. Steer in the last third of each approach, "
            "then retry with earlier steering. The pilot reads lane positions from the game."
        )
    else:
        mode, level = probes.stages(data)[i]
        try:
            prefix = probes.detour(Board(mode, level))
        except ValueError:
            if focus == "recovery":
                raise
            prefix = []
        board = Board(mode, level)
        plan["prefix"] = prefix
        try:
            best, _ = lab_boards.select(data, plan)
        except ValueError:
            if not prefix or focus == "recovery":
                raise
            # Some layouts have only one feasible first move. Use the
            # same policy on both arms of the test.
            plan["prefix"] = []
            best, _ = lab_boards.select(data, plan)
        if plan["prefix"]:
            plan["play_par"] = lab_boards.fits_replay(board, best[1], plan["prefix"])
        if mode == "golf":
            plan["test_putt"] = lab_putt.test_shot(board, best[1])
        if plan["prefix"]:
            text = f"Try the same alternate move on turn {len(prefix)}. A solver finds the shortest recovery."
        else:
            text = "Follow the shortest route in each layout."
        if plan.get("play_par"):
            text = "Play to par, then retry. " + text
        if plan.get("test_putt"):
            text = "Check a test putt at the same power, then press Select to reset. " + text
        plan["method"] = f"Stage {i + 1}. Turn the board right. " + text


def assess(kind, data, focus="auto", stage=None, history=(), request=None):
    if focus not in FOCUS:
        raise ValueError("Unknown playtest focus.")
    requested = None
    if focus == "auto" and request in FOCUS[1:] and history:
        focus = request
        requested = history[-1]["stage"]
    if focus == "auto":
        focus = "lesson" if kind in ("depths", "islands") else "layout"
    if kind in ("depths", "islands") and focus == "recovery":
        raise ValueError(
            "Use --focus lesson for a guided walk or a dungeon. Recovery covers boards, races and flights."
        )
    rows = profiles(kind, data)
    if stage is not None and not 1 <= stage <= len(rows):
        if kind == "islands":
            raise ValueError("The island test covers the first walk. Use --stage 1.")
        raise ValueError(f"Choose a stage from 1 to {len(rows)}.")
    choices = []
    comparisons = []
    tested = {(e["stage"], e["focus"]) for e in history}
    for index, row in enumerate(rows, 1):
        comparisons.append(summary(kind, row, index))
        prev = (
            rows[index - 2]
            if index > 1 and rows[index - 2].get("mode") == row.get("mode")
            else None
        )
        rank, why = priority(kind, row, prev, focus)
        if stage is None or index == stage:
            choices.append(
                (index == requested, (index, focus) not in tested, rank, -index, why)
            )
    rejected = []
    for requested_stage, fresh, _, neg, why in sorted(choices, reverse=True):
        plan = {
            "stage": -neg,
            "focus": focus,
            "reason": why,
            "stages": comparisons,
            "skipped": rejected,
        }
        plan["skip"] = [e["skip"] for e in history if e["stage"] == -neg and e.get("skip")]
        if stage is not None:
            plan["reason"] = "You chose this stage. " + comparisons[-neg - 1]["feature"] + "."
        elif requested_stage:
            plan["reason"] = "The last ballot requested this test on the same stage. " + why
        elif history and fresh:
            plan["reason"] += " This stage hasn't had that test yet."
        try:
            configure(kind, data, plan, rows[-neg - 1])
        except ValueError as e:
            rejected.append({"stage": -neg, "reason": str(e)})
            continue
        return plan
    raise ValueError(f"No eligible stage for {focus}. " + rejected[0]["reason"])


def driver(kind):
    return lab_flight.probe if kind == "flightway" else probes.PROBES[kind]


def change(kind, data, run, plan):
    if kind == "flightway":
        return lab_flight.propose(data, run, plan)
    if kind == "depths":
        return lab_depths.propose(data, run, plan)
    if kind == "islands":
        if plan["focus"] == "lesson":
            return probes.edit_island(data, run, plan)
        return lab_islands.propose(data, run, plan)
    if kind == "race" and plan["focus"] == "recovery":
        return probes.edit_race(data, run, plan)
    return (lab_boards if kind == "pocket" else lab_race).propose(data, run, plan)


def validate(kind, plan, edit, runs):
    a, b = runs
    if kind == "flightway":
        return lab_flight.validate(edit, b)
    if "predicted_par" in edit and edit["predicted_par"] != b["par"]:
        raise RuntimeError("The new shortest route differs from the solver's prediction.")
    if kind == "depths":
        if b["actions"] != edit["planned_route"]:
            raise RuntimeError("The lamp test took a different route.")
        pace = (
            f"Both lamp routes took {b['moves']} moves."
            if a["moves"] == b["moves"]
            else f"The lamp route changed from {a['moves']} to {b['moves']} moves."
        )
        return pace + f" The solver found a way out from all {b['states']} reachable states."
    if kind == "islands" and "predicted_trail" in edit:
        if edit["predicted_trail"] != b["trail"]:
            raise RuntimeError("The new guided walk differs from the predicted path.")
        return (
            f"The new walk took {len(b['trail']) - 1} steps. "
            f"Both versions reached the first {'meeting' if b['crew'] else 'pickup'} after the turn."
        )
    if kind == "race" and "predicted_late_misses" in edit:
        if (
            b["missed"] != edit["predicted_late_misses"]
            or b["early"]["missed"] != edit["predicted_early_misses"]
        ):
            raise RuntimeError("The race diverged from its measured steering windows.")
        return (
            f"The new turns scored {b['score']} gates with late steering "
            f"and {b['early']['score']} with early steering. The target stayed at {b['measures']['Target']}."
        )
    if kind == "pocket" and "predicted_openings" in edit:
        if b["openings"] != edit["predicted_openings"] or not b["clear"]:
            raise RuntimeError("The revised board failed its second route check.")
        par = (
            f"Par stayed at {a['par']}."
            if a["par"] == b["par"]
            else f"Par went from {a['par']} to {b['par']}."
        )
        choices = (
            f"The solver found {b['openings']} opening positions that still allow par."
            if b["openings"] != 1
            else "One opening position still allows par."
        )
        if a["openings"] != b["openings"]:
            choices = f"The number of opening positions that allow par changed from {a['openings']} to {b['openings']}."
        moves = "The retry" if plan.get("play_par") else "The recorded route"
        return f"{par} {choices} {moves} took {b['moves']} moves."
    return None
