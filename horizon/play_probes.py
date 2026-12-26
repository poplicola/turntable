"""Probe one decision with controller inputs, propose one edit and replay the policy."""

from copy import deepcopy

import lab_putt
from cabinet.lens import directory, select
from cabinet.replay import DIRECTIONS
from cabinet.rules import Board
from lab_capture import recording
from lab_depths import probe as depth_probe
from lab_history import signature
from lab_race import probe as race_probe
from orbit128 import world


def seconds(frames):
    return f"{frames / 60:.2f} s"


def check_opening(opening):
    if (
        not opening.get("auto_walk")
        or opening.get("rule") != "sequence"
        or not opening.get("cinema", {}).get("shots")
        or opening.get("bridges")
        or opening.get("tides")
        or opening.get("encounter")
    ):
        raise ValueError(
            "Use a pitch with a guided first walk, a camera approach and ordered pickups."
        )


def island_probe(rom, out, data, plan):
    opening = data["maps"]["1.json"]
    check_opening(opening)
    with recording(rom, out) as (pad, run):
        m = pad.m
        pad.pad(205)
        pad.expect(m[0xC500] == 0, "Expected the first title")
        pad.roll()
        pad.pad(30)
        pad.mark("Title")
        pad.hit("start", 16)
        pad.expect(m[0xC500] == 4, "Expected a camera approach")
        pad.pad(12)
        pad.mark("Approach")
        while m[0xC500] == 4:
            pad.pad(1)
        pad.expect(
            m[0xC500] == 1 and m[0xC501] == world.cells(opening).index("@"), "Bad landing"
        )
        landed = pad.frames
        pad.pad(24)
        pad.mark("On foot")
        # Turn before following the opening instruction. The same guide
        # button must still get to the intended target at this bearing.
        pad.hit("b right", 92)
        pad.expect(m[0xC502] == 32, "The quarter turn did not settle")
        pad.mark("After turn")
        origin = pad.frames
        trail = [m[0xC501]]
        crew = "quest/story.json" in data["maps"]
        pad.expect(bool(m[0xC544]) == crew, "Quest and game disagree")
        while not m[0xC503] and pad.frames - origin < 900:
            if crew and m[0xC542] == 1:
                break
            pad.pad(1, "a")
            if m[0xC501] != trail[-1]:
                trail.append(m[0xC501])
        arrive = pad.frames
        if crew:
            # Releasing A is part of this lesson. Preview the second guide,
            # back out, ask for the first, then confirm the crew choice.
            pad.expect(m[0xC542] == 1, "Missing first meeting")
            pad.pad(28)
            pad.mark("Meeting")
            for key, card, name in (
                ("a", 2, "Guides"),
                ("b", 3, "Second guide"),
                ("b", 2, None),
                ("a", 3, "First guide"),
                ("a", 4, "Crew"),
                ("a", 0, None),
            ):
                pad.hit(key, 36)
                pad.expect(m[0xC542] == card, "Guide choice failed")
                if card == 3:
                    pad.expect(m[0xC545] == (1 if key == "a" else 2), "Wrong guide preview")
                if name:
                    pad.mark(name)
        pad.expect(
            m[0xC503] == 1 and trail[-1] == world.targets(opening)[0], "Missed the pickup"
        )
        reward = pad.frames
        pad.pad(36)
        pad.mark("First pickup")
        pad.pad(36)
        run.update(
            title=opening["title"],
            first=reward - 30,
            approach=landed - 30,
            trail=trail,
            walk=arrive - origin,
            crew=crew,
            measures={
                "Start to control": seconds(landed - 30),
                **(
                    {"Start to meeting": seconds(arrive - 30), "Guides previewed": 2}
                    if crew
                    else {}
                ),
                "Start to pickup": seconds(reward - 30),
                "Steps to pickup": len(trail) - 1,
            },
        )
    return run


def edit_island(data, run, plan):
    level = data["maps"]["1.json"]
    cam = level["cinema"]
    target = run["trail"][-1]
    old = deepcopy(cam["shots"])
    # The first view shares the cover's ground plane. Use the recorded
    # approach for the cut length and the observed walk for the wide shot.
    steps = len(run["trail"]) - 1
    hold = min(58, 18 + steps * 3)
    travel = min(56, max(28, run["approach"] // 6))
    mid = run["trail"][steps // 2]

    def view(position, lens, frames):
        return {"x": position % 15, "z": position // 15, "lens": lens, "frames": frames}

    close = view(target, 0, hold)
    choices = [
        (
            [close, view(mid, 2, travel)],
            "Give the pickup a short close-up. Pull back over the middle of the walk before landing.",
        ),
        (
            [close, view(target, 2, travel)],
            "Stay above the first pickup as the view widens. Look for the path back to the landing.",
        ),
        (
            [view(mid, 0, hold), view(target, 2, travel)],
            "Start halfway along the walk. Pull back above the first pickup before landing.",
        ),
        (
            [view(target, 2, travel + hold)],
            "Use one wide shot over the pickup. Watch how the approach lines up with the first turn.",
        ),
    ]
    for shots, change in choices:
        candidate = dict(level, cinema=dict(cam, shots=shots, orbit=False))
        if old != shots and signature(candidate) not in plan.get("skip", []):
            break
    else:
        raise ValueError("Those camera cuts have already been tested. Try --focus layout.")
    cam.update(shots=shots, orbit=False)
    world.validate(level)
    return {
        "question": "Can you keep the first pickup in sight as the camera lands?",
        "observation": (
            f"The unskipped approach took {seconds(run['approach'])}. "
            f"Following the guide after a quarter turn took {seconds(run['walk'])} "
            f"to cover {steps} steps."
        ),
        "change": change,
        "tradeoff": "A shorter look can cost the player a landmark. Watch the pickup through the turn.",
        "field": "maps/1.json · cinema",
        "before": old,
        "after": shots,
        "check": "The first pickup and the path after the turn should stay the same.",
    }


def edit_race(data, run, plan):
    c = data[plan["stage"] - 1]
    gates = c["gates"]
    # A miss lies outside the actual ±15 pass window. Bring a single flag
    # pair closer to the boat's recorded crossing, keeping a slalom.
    choices = []
    for row in run["gates"]:
        if row["hit"]:
            continue
        k = row["gate"] - 1
        for x in range(5):
            diff = abs((x - 2) * 16 - row["lane"])
            if diff > 15 or gates[k] == x:
                continue
            if plan.get("skip") and signature(gates[:k] + [x] + gates[k + 1 :]) in plan["skip"]:
                continue
            repeats = sum(x == gates[j] for j in (k - 1, k + 1) if 0 <= j < len(gates))
            choices.append((repeats, abs(x - gates[k]), diff, k, x))
    if not choices:
        raise ValueError(
            "The delayed driver made every gate. Choose a different --stage to test a difficult crossing."
        )
    _, _, _, k, x = min(choices)
    old = gates[k]
    gates[k] = x
    gap = abs(run["gates"][k]["lane"] - run["gates"][k]["target"])
    return {
        "question": "Can you read the next turn in time to recover at full throttle?",
        "observation": (
            f"The delayed driver passed {run['score']} of {len(gates)} gates. "
            f"At gate {k + 1} the boat missed the window by {gap - 15} steering units."
        ),
        "change": f"Move gate {k + 1} from lane {old + 1} to {x + 1}. Keep the bends, speed and target.",
        "tradeoff": "An easier crossing can leave the boat on the wrong side for the next gate.",
        "field": f"courses.json · course {plan['stage']} · gate {k + 1} (lanes 1–5)",
        "before": old + 1,
        "after": x + 1,
        "gate": k + 1,
        "check": "Check the edited crossing and every gate downstream.",
    }


def stages(data):
    return [(game["mode"], level) for game in data for level in game["stages"]]


def other_moves(mode, cmd):
    if mode != "golf":
        return [
            i
            for i in range({"vault": 5, "tactics": 6, "flight": 5, "slide": 4}[mode])
            if i != cmd
        ]
    order = (0, 4, 1, 5, 2, 6, 3, 7)
    heading, force = cmd
    at = order.index(heading)
    return [(heading, p) for p in (force + 1, force - 1) if 1 <= p <= 6] + [
        (order[(at + i) % 8], force) for i in (1, -1, 2, -2, 3, -3, 4)
    ]


def recovery(board, prefix):
    """Replan from the mistaken position, even if the counter will run out."""
    from copy import copy

    state = board.init
    for command in prefix:
        state = board.step(state, command)
        if state is None or board.won(state):
            return None
    continuation = copy(board)
    continuation.init = state
    continuation.spec = dict(board.spec, limit=min(99, board.spec["limit"] + 6) - len(prefix))
    try:
        return prefix + continuation.solve()
    except ValueError:
        return None


def detour(board):
    route = board.solve()
    state = board.init
    for i, cmd in enumerate(route):
        correct = board.step(state, cmd)
        for alternative in other_moves(board.mode, cmd):
            if board.step(state, alternative) in (None, correct):
                continue
            prefix = route[:i] + [alternative]
            follow = recovery(board, prefix)
            if follow and len(follow) > len(route):
                return prefix
        state = correct
    raise ValueError("No recoverable detour on this route. Choose another --stage.")


def reward(board, state):
    if board.mode == "golf":
        return board.won(state)
    if board.mode == "slide":
        return any(p in board.pads for p in state[3])
    if board.mode == "tactics":
        return any(life < 2 for pos, life in state[3])
    return bool(state[2])


def first_contact(board, route):
    state = board.init
    for n, cmd in enumerate(route, 1):
        state = board.step(state, cmd)
        if reward(board, state):
            return n
    raise ValueError("Missing an interaction on the solution")


def board_action(pad, mode, cmd):
    angle = pad.m[0xC502] // 16
    if mode == "golf":
        lab_putt.aim(pad, cmd)
        pad.hit("a", 80)
    else:
        key = DIRECTIONS[(cmd + angle) % 4] if cmd < 4 else "a" if cmd == 4 else "b a"
        pad.hit(key, 23 if mode == "slide" else 18)


def replay_board(pad, b, path, prefix, touch, shortest=False):
    """Check every move on the cartridge, both before and after a detour."""
    m, mode, s = pad.m, b.mode, b.spec
    pad.expect(
        m[0xC501] == b.a and m[0xC505] == s["limit"] and not m[0xC504], "Unexpected board"
    )
    pad.pad(30)
    pad.mark("At par" if shortest else "Board")
    pad.hit("b right", 56)
    pad.expect(m[0xC502] == 16, "Missed quarter turn")
    if not shortest:
        pad.mark("After turn")
    state = b.init
    first = None
    positions = []
    for i, cmd in enumerate(path[: s["limit"]], 1):
        board_action(pad, mode, cmd)
        state = b.step(state, cmd)
        positions.append(m[0xC501])
        pad.expect(m[0xC501] == state[0] and m[0xC504] == i, f"Move {i} diverged")
        if mode == "tactics":
            pad.expect(
                m[0xC509] == state[4]
                and all(
                    m[0xC50B + j] == p and m[0xC50E + j] == hp
                    for j, (p, hp) in enumerate(state[3])
                ),
                "Battle state diverged",
            )
        if mode == "slide":
            pad.expect(
                all(m[0xC50B + j] == p for j, p in enumerate(state[3])), "Crate diverged"
            )
        if i == 1 and not prefix:
            pad.mark("Par opening" if shortest else "First move")
        if i == len(prefix):
            pad.mark("Alternate move")
        if first is None and reward(b, state):
            pad.expect(
                m[0xC500] == 2 if mode == "golf" else mode == "tactics" or m[0xC508] > 0,
                "Missing reward",
            )
            first = i
            if not shortest:
                pad.mark(touch)
    clear = len(path) <= s["limit"]
    pad.expect(m[0xC500] == (2 if clear else 4), "Unexpected board result")
    moves = m[0xC504]
    pad.pad(30)
    pad.mark("Perfect" if shortest else "Result")
    pad.pad(48)
    if not clear:
        pad.hit("start", 36)
        pad.expect(m[0xC500] == 1 and m[0xC501] == b.a and not m[0xC504], "Restart failed")
        pad.mark("Retry")
        pad.pad(24)
    return moves, first, clear, positions


def pick_again(pad, index):
    # A win advances to the next stage or returns to the title. The stage
    # picker remembers completed boards, so read the cursor on this cartridge.
    m = pad.m
    pad.hit("start", 36)
    if m[0xC500] == 1:
        pad.hit("start", 36)
        pad.hit("b", 36)
    pad.expect(m[0xC500] == 0, "Expected the game menu")
    pad.hit("select", 36)
    for _ in range(15):
        if m[0xC503] == index:
            break
        pad.hit("right" if m[0xC503] < index else "left", 36)
    pad.hit("start", 36)
    pad.expect(m[0xC500] == 1 and m[0xC503] == index, "Stage picker missed the retry")


def board_probe(rom, out, data, plan):
    import lab_boards

    index = plan["stage"] - 1
    mode, s = stages(data)[index]
    b = Board(mode, s)
    par = b.solve()
    stats = lab_boards.profile(b, par)
    openings = lab_boards.choices(b, len(par))
    prefix = plan["prefix"]
    route = recovery(b, prefix)
    if not route:
        raise ValueError("The revised route doesn't support the same detour.")
    touch = {
        "golf": "Cup",
        "flight": "First ring",
        "tactics": "First hit",
        "slide": "First pad",
        "vault": "First key",
    }[mode]
    with recording(rom, out) as (pad, run):
        select(pad, directory(rom.read_bytes())[index])
        pad.roll()
        if plan.get("test_putt"):
            run["putt"] = lab_putt.probe(pad, b, plan["test_putt"])
        if plan.get("play_par"):
            best, _, done, _ = replay_board(pad, b, par, [], touch, shortest=True)
            pad.expect(done and best == len(par), "The perfect run missed par")
            pick_again(pad, index)
        moves, first, clear, positions = replay_board(pad, b, route, prefix, touch)
        run.update(
            title=s["name"],
            mode=mode,
            route=route,
            moves=moves,
            clear=clear,
            par=len(par),
            first=first,
            reward=touch,
            openings=openings,
            outline=stats,
            positions=positions,
            measures={
                "Par openings (solver)": openings,
                stats["skill"] + " at par": len(stats["events"]),
                **(
                    {
                        "Crate pushes at par": stats["pushes"],
                        "Changes of push direction": len(stats["corners"]),
                        "Switches between crates": stats["switches"],
                    }
                    if mode == "slide"
                    else {}
                ),
                "Shortest route": len(par),
                "Limit": s["limit"],
                "Moves after retry" if plan.get("play_par") else "Moves played": moves,
                touch: f"Move {first}" if first is not None else "Unreached",
                "Result": "Clear" if clear else "Lost, restarted",
            },
        )
    return run


def placements(board):
    """Move just one interaction. Keep terrain, starting cell and all other pieces."""
    mode, s = board.mode, board.spec
    field = {
        "vault": "keys",
        "slide": "pads",
        "flight": "rings",
        "golf": "exit",
        "tactics": "enemies",
    }[mode]
    pieces = [s[field]] if mode == "golf" else s[field]
    if mode == "flight":
        pieces = pieces[:1]
    for dist in (1, 2):
        for i, (x, y, *rest) in enumerate(pieces):
            for dx in range(-dist, dist + 1):
                for dy in range(-dist, dist + 1):
                    if abs(dx) + abs(dy) != dist or not (0 <= x + dx < 7 and 0 <= y + dy < 7):
                        continue
                    idea = deepcopy(s)
                    pos = [x + dx, y + dy, *rest]
                    if mode == "golf" or (mode == "slide" and i == 0):
                        idea["exit"] = pos
                    if mode != "golf":
                        idea[field][i] = pos
                    yield field, i, [x, y], pos[:2], idea


def edit_board(data, run, plan):
    index = plan["stage"] - 1
    mode, s = stages(data)[index]
    b = Board(mode, s)
    limit, par, cost = s["limit"], run["par"], len(run["route"])
    touch = run["first"] or cost + 1
    tries = 0
    best = None
    for field, num, old, pos, spec in placements(b):
        if plan.get("skip") and signature(spec) in plan["skip"]:
            continue
        try:
            other = Board(mode, spec)
            tries += 1
            clean = other.solve()
        except ValueError:
            continue
        if len(clean) != par:
            continue
        after = recovery(other, plan["prefix"])
        if not after or len(after) > min(limit, cost):
            continue
        first = first_contact(other, after)
        if first > touch or (first == touch and len(after) == cost):
            continue
        score = (first, len(after), abs(pos[0] - old[0]) + abs(pos[1] - old[1]))
        if not best or score < best[0]:
            best = (score, field, num, old, pos, spec)
    if best:
        _, key, num, old, new, spec = best
        s.update(spec)
        label = {
            "exit": "the cup",
            "pads": f"pad {num + 1}",
            "rings": "the first ring",
            "keys": f"key {num + 1}",
            "enemies": f"opponent {num + 1}",
        }[key]
        change = f"Move {label} from {old} to {new} on the seven by seven board. Keep the {par}-move solution length."
        field = label + " · [column, row] from zero"
        tradeoff = (
            "A shorter recovery can remove an interesting choice. Try a different first move."
        )
    else:
        old = limit
        new = min(99, cost + ((limit - cost) // 2 if run["clear"] else 0))
        if new == old and old < 99:
            new = old + 1
        if new == old:
            raise ValueError(
                "This board already fits the detour exactly. Choose a different --stage."
            )
        s["limit"] = new
        if plan.get("skip") and signature(s) in plan["skip"]:
            raise ValueError("That detour has already been tested. Choose --focus layout.")
        field = "Move limit"
        change = f"Fit the limit to this detour. Try {new} moves in place of {old} without moving any pieces."
        tradeoff = (
            "A tight finish can make exploring feel costly."
            if new < old
            else "Extra room can take the pressure off a good final move."
        )
    outcome = (
        f"cleared in {run['moves']} moves"
        if run["clear"]
        else f"ran out of moves at {limit} and restarted"
    )
    return {
        "question": "Is it worth trying to recover after a wrong move?",
        "observation": (
            f"The shortest route takes {par} moves. After the detour on move {len(plan['prefix'])}, "
            f"the test player {outcome}. The solver needs {cost} moves including the detour."
        ),
        "change": change,
        "tradeoff": tradeoff,
        "field": f"project.json · stage {index + 1} · {field}",
        "before": old,
        "after": new,
        "positions_tested": tries,
        "check": "Keep the shortest route length. Check whether the same opening still allows a clear.",
    }


PROBES = {
    "islands": island_probe,
    "race": race_probe,
    "pocket": board_probe,
    "depths": depth_probe,
}
EDITS = {"islands": edit_island, "race": edit_race, "pocket": edit_board}


def challenge(kind, data, stage):
    if kind == "islands":
        if stage not in (None, 1):
            raise ValueError("The island test covers the opening walk only. Use --stage 1.")
        return {
            "stage": 1,
            "method": "Watch the full approach. Turn right once with B, then hold A to the first pickup.",
        }
    n = len(data) if kind == "race" else len(stages(data))
    if stage is None:
        stage = 2 if kind == "race" else 1
    if not 1 <= stage <= n:
        raise ValueError(f"Choose a stage from 1 to {n}.")
    if kind == "race":
        return {
            "stage": stage,
            "delay": 170,
            "method": f"Course {stage}. Boost, then steer toward each gate only in the last third of its approach. The pilot reads lane positions from the game.",
        }
    mode, s = stages(data)[stage - 1]
    prefix = detour(Board(mode, s))
    return {
        "stage": stage,
        "prefix": prefix,
        "method": f"Stage {stage}. Turn the board right. Make the same detour on move {len(prefix)}, then let a solver find the shortest recovery.",
    }
