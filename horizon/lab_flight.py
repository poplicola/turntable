"""Flightway. Compare a late bank under boost with an earlier, speed-controlled flight."""

from copy import deepcopy
from itertools import pairwise

from lab_capture import MAX_FRAMES, misses, recording
from lab_history import signature

LATE = 136


def evidence(proof, rom, report):
    """Match the replay and its route names to the data in the compiled game."""
    from instruments import flights

    flights_in_rom = flights(rom)["routes"]
    rescue = rom[0x4028:0x4030] == b"RESCUE01"
    entries = report.get("routes", [])
    marks = report.get("marks", [])
    clears = [m for m in marks if m.get("label") == "clear"]
    if (
        report.get("sha256") != proof["sha256"]
        or len(entries) != len(flights_in_rom)
        or len(entries) != len(clears)
        or not marks
        or marks[-1].get("frame") != report.get("frames")
    ):
        raise ValueError(
            "The flight replay differs from this cartridge. Run flightway-build again."
        )
    rows = []
    for index, (entry, plan, mark) in enumerate(
        zip(entries, flights_in_rom, clears, strict=True)
    ):
        state = mark.get("state", [])
        if (
            len(state) < 20
            or state[0] != 3
            or state[7] != index
            or entry.get("name") != plan["name"]
            or (entry.get("pilots") if rescue else entry.get("rings"))
            != len(plan["gates"]) // (2 if rescue else 1)
            or state[5] != len(plan["gates"])
            or (rescue and (len(plan["gates"]) % 2 or "rings" in entry))
            or entry.get("points") != state[16] + 256 * state[17]
            or entry.get("flight_frames") != state[18] + 256 * state[19]
            or not 1 <= entry.get("peak_objects_per_line", 0) <= 10
        ):
            raise ValueError(
                "The recorded targets or scores changed. Run flightway-build again."
            )
        rows.append({**entry, "need": plan["need"], "radius": plan["radius"]})
    proof.update(
        kind="flightway",
        mission="rescue" if rescue else "rings",
        rows=rows,
        shots=marks,
        sheet=proof["root"] / "play.png",
        frames=report["frames"],
    )


def buttons(state, course, late):
    if not late:
        from firmament.replay import steer

        return steer(state, course)
    if state[3] < LATE:
        return "a"
    gate = course["gates"][state[4]]
    dx = gate["x"] - ((state[1] + 128) % 256 - 128)
    dy = gate["height"] - state[2]
    key = "a"
    if abs(dx) > 2:
        key += " right" if dx > 0 else " left"
    if abs(dy) > 1:
        key += " up" if dy > 0 else " down"
    return key


def drift(position, velocity, direction, low, high):
    velocity += max(-3, min(direction - velocity, 3))
    position += velocity
    if position < low or position > high:
        return max(low, min(position, high)), 0
    return position, velocity


def forecast(course, late):
    """Step the eighth-pixel motion from air.c. Validate the model against each gate."""
    speed = course["speed"]
    x = vx = vy = phase = tick = 0
    y = 26 * 8
    crossings = []
    gates = course["gates"]
    state = bytearray(7)
    while len(crossings) < len(gates):
        i = len(crossings)
        state[1] = (x + 4) // 8 & 255
        state[2] = (y + 4) // 8
        state[3] = phase
        state[4] = i
        state[6] = speed
        # The first Start tick launches the flight. Seven more ticks
        # elapse before the first subsequent controller command.
        key = buttons(state, course, late) if tick >= 7 else ""
        dx = -12 if "left" in key else 12 if "right" in key else 0
        dy = 9 if "up" in key else -9 if "down" in key else 0
        x, vx = drift(x, vx, dx, -52 * 8, 52 * 8)
        y, vy = drift(y, vy, dy, 8 * 8, 48 * 8)
        target = 2 if "b" in key else 6 if "a" in key else course["speed"]
        tick += 1
        if tick % 4 == 0:
            speed += int(speed < target) - int(speed > target)
        phase += speed
        if phase >= 256:
            phase -= 256
            px = (x + 4) // 8
            py = (y + 4) // 8
            where = gates[i]
            distance = (where["x"] - px) ** 2 + (where["height"] - py) ** 2
            hit = distance <= course["radius"] ** 2
            center = distance <= 36
            crossings.append(
                {
                    "gate": i + 1,
                    "tick": tick,
                    "x": px,
                    "height": py,
                    "speed": speed,
                    "hit": hit,
                    "center": center,
                }
            )
    return outcome(crossings)


def outcome(crossings):
    missed = [g["gate"] for g in crossings if not g["hit"]]
    return {
        "gates": crossings,
        "score": len(crossings) - len(missed),
        "missed": missed,
        "centers": sum(g["center"] for g in crossings),
        "frames": crossings[-1]["tick"],
    }


def fly(pad, index, course, late):
    m = pad.m
    name = "Boost" if late else "Brake"
    pad.expect(m[0xC500] == 0 and m[0xC507] == index, "Wrong flight")
    pad.pad(20)
    pad.mark(name + " start")
    pad.hit("start", 8)
    pad.expect(m[0xC500] == 1 and m[0xC50D] == course["need"], "Did not launch")
    checked = []
    points = []
    gates = course["gates"]
    expected = forecast(course, late)
    # The video sample can land anywhere inside check_gate(). The phase
    # wraps when the plane crosses the ring. Capture position at that instant,
    # then check the award once the CPU has committed the whole transaction.
    pending = None
    while m[0xC500] == 1:
        state = bytearray(m[0xC500:0xC520])
        i = len(checked) + int(pending is not None)
        if i < len(gates):
            pad.expect(
                state[4] == i or pending and state[4] == i - 1, "Unexpected ring number"
            )
            if state[3] >= 6:
                pad.expect(
                    state[10] == (gates[i]["x"] & 255)
                    and state[11] == gates[i]["height"],
                    "Unmatched ring",
                )
            # The pad steers toward the newly visible gate even if the old
            # index was sampled. This is a private copy of the registers.
            state[4] = i
            pad.pad(1, buttons(state, course, late))
        else:
            pad.pad(1)
            pad.expect(m[0xC500] in (3, 4), "Expected a finish after the last ring")
        if i < len(gates) and m[0xC503] < state[3]:
            pad.expect(pending is None, "Overlapping crossings")
            x = (m[0xC501] + 128) % 256 - 128
            y = m[0xC502]
            distance = (gates[i]["x"] - x) ** 2 + (gates[i]["height"] - y) ** 2
            pending = {
                "gate": i + 1,
                "tick": m[0xC512] + 256 * m[0xC513],
                "x": x,
                "height": y,
                "speed": m[0xC506],
                "center": distance <= 36,
            }
            label = f"{name} ring {i + 1}"
            if i in (1, len(gates) // 2):
                pad.mark(label)
            else:
                pad.marks.append({"name": label, "frame": pad.frames - 1})
        if pending is not None and m[0xC504] == pending["gate"]:
            prior = sum(c["hit"] for c in checked)
            pending["hit"] = m[0xC505] > prior
            pad.expect(
                m[0xC505] == prior + int(pending["hit"]), "Unexpected ring total"
            )
            score = m[0xC510] + m[0xC511] * 256
            pad.expect(
                (score > (points[-1] if points else 0)) == pending["hit"],
                "Ring award disagrees with the crossing",
            )
            points.append(score)
            pad.expect(
                pending == expected["gates"][len(checked)],
                f"Flight model diverged at ring {pending['gate']}",
            )
            checked.append(pending)
            pending = None
    pad.expect(len(checked) == len(gates) and m[0xC500] in (3, 4), "Incomplete flight")
    run = outcome(checked)
    run.update(points=points[-1], awards=points)
    pad.expect(
        (m[0xC500] == 3) == (run["score"] >= course["need"]), "Unexpected finish"
    )
    if not late:
        pad.expect(run["score"] == len(gates), "Earlier steering missed a ring")
    pad.pad(50)
    pad.mark(name + " finish")
    pad.pad(18)
    return run


def probe(rom, out, data, plan):
    index = plan["stage"] - 1
    course = data["routes"][index]
    with recording(rom, out) as (pad, run):
        pad.pad(205)
        for _ in range(index):
            pad.hit("right", 28)
        pad.roll()
        late = fly(pad, index, course, True)
        pad.hit("b", 32)
        early = fly(pad, index, course, False)
        run.update(
            late,
            title=course["name"],
            early=early,
            corrections=misses(late, early, course["gates"]),
            measures={
                "Rings": len(course["gates"]),
                "Target": course["need"],
                "Rings at full speed": late["score"],
                "Rings with early turns": early["score"],
                "Full-speed misses": ", ".join(map(str, late["missed"])) or "None",
                "Centered at full speed": late["centers"],
                "Centered with early turns": early["centers"],
                "Full-speed points": late["points"],
                "Early turn points": early["points"],
                "Time with early turns": f"{early['frames'] / 60:.2f} s",
            },
        )
    return run


def segments(gates):
    # A signed pair distinguishes climbing into a bank from diving out of it.
    return [(b["x"] - a["x"], b["height"] - a["height"]) for a, b in pairwise(gates)]


def demand(motion):
    dx, dy = motion
    return max(abs(dx) * 2 // 3, abs(dy))


def turns(gates):
    return sum(abs(x) >= 12 and abs(y) >= 8 for x, y in segments(gates))


def inspect(route):
    forecasted = forecast(route, True)
    forecasted["early"] = forecast(route, False)
    return {
        "name": route["name"],
        "par": len(route["gates"]),
        "forecast": forecasted,
        "turns": turns(route["gates"]),
        "target": route["need"],
    }


def lesson(gates, late, change):
    """Teach a climbing or descending bank, then repeat it at a longer crossing."""
    moves = segments(gates)
    for i, (dx, dy) in enumerate(moves):
        if abs(dx) < 12 or abs(dy) < 6 or not late["gates"][i + 1]["center"]:
            continue
        for j in range(i + 2, len(moves)):
            x, y = moves[j]
            if change not in (i, i + 1, j, j + 1):
                continue
            if (
                dx * x > 0
                and dy * y > 0
                and abs(x) >= 12
                and abs(y) >= 8
                and demand(moves[j]) >= demand(moves[i]) + 4
            ):
                return i + 2, j + 2
    return None


def placements(route):
    # Keep the opening and finish intact. Never change music, bends or ring size.
    gates = route["gates"]
    for k in range(1, len(gates) - 1):
        for dx, dy in (
            (-20, 0),
            (-12, 0),
            (12, 0),
            (20, 0),
            (0, -12),
            (0, -7),
            (0, 7),
            (0, 12),
            (12, 8),
            (-12, 8),
            (12, -8),
            (-12, -8),
        ):
            x, y = gates[k]["x"] + dx, gates[k]["height"] + dy
            if not (-44 <= x <= 44 and 10 <= y <= 46):
                continue
            new = deepcopy(gates)
            new[k].update(x=x, height=y)
            if min(map(demand, segments(new[k - 1 : k + 2]))) < 5:
                continue
            yield k, new


def propose(data, run, plan):
    course = data["routes"][plan["stage"] - 1]
    gates = course["gates"]
    focus = plan["focus"]
    previous = segments(gates)
    choices = []
    tested = 0
    for k, new in placements(course):
        if plan.get("skip") and signature(new) in plan["skip"]:
            continue
        tested += 1
        trial = dict(course, gates=new)
        late = forecast(trial, True)
        lost = run["score"] - late["score"]
        combo = lesson(new, late, k)
        if focus == "harder":
            if not 1 <= lost <= 2:
                continue
        elif focus in ("gentler", "recovery"):
            if lost >= 0 or not set(late["missed"]) < set(run["missed"]):
                continue
        elif abs(lost) > 1 or (focus == "lesson" and not combo):
            continue
        if late["score"] < min(course["need"] - 1, run["score"]):
            continue
        after = segments(new)
        changed = any(
            previous[i][0] * after[i][0] <= 0 or previous[i][1] * after[i][1] <= 0
            for i in (k - 1, k)
        )
        if not changed and late["centers"] == run["centers"] and not lost:
            continue
        # Reward a visible decision before optimizing points. Replacing a
        # high bank with a low one should change the response, not the quota.
        turns_added = turns(new) - turns(gates)
        rank = (
            bool(combo),
            changed,
            turns_added > 0,
            (k + 1) not in late["missed"],
            -abs(lost - {"harder": 1, "gentler": -1, "recovery": -1}.get(focus, 0)),
            abs(late["centers"] - run["centers"]),
            turns_added,
        )
        choices.append((rank, k, new, late, combo))
    for _, k, new, late, combo in sorted(choices, key=lambda t: t[0], reverse=True):
        early = forecast(dict(course, gates=new), False)
        if early["missed"] or late["frames"] + early["frames"] + 240 > MAX_FRAMES:
            continue
        break
    else:
        raise ValueError(
            "No change met that flight goal while the careful pilot cleared every ring. Try another route or --focus layout."
        )
    course["gates"] = new
    ring = k + 1
    change = (
        f"Move ring {ring} from ({gates[k]['x']}, {gates[k]['height']}) to "
        f"({new[k]['x']}, {new[k]['height']}). Keep the radius and target."
    )
    if combo:
        a, b = combo
        dx, dy = segments(new)[a - 2]
        change += f" {'Climb' if dy > 0 else 'Dive'} to the {'right' if dx > 0 else 'left'} at ring {a}. Repeat the bank over a longer crossing at ring {b}."
    return {
        "question": "When do you start changing height in a turn?",
        "observation": f"The late pilot cleared {run['score']} of {len(gates)} rings. With earlier steering the pilot cleared {run['early']['score']}.",
        "change": change,
        "tradeoff": "Check whether the next ring stays visible as you bank. Brake before the turn and compare your score with a full-speed pass.",
        "field": f"flightway.json · route {plan['stage']} · ring {ring} · (horizontal position, altitude)",
        "before": gates[k],
        "after": new[k],
        "positions_tested": tested,
        "gate": ring,
        "motif": combo,
        "predicted_late": late,
        "predicted_early": early,
        "check": "Verify the crossing, altitude, speed and points at every ring on both runs.",
    }


def validate(edit, run):
    for expected, actual in (
        (edit["predicted_late"], run),
        (edit["predicted_early"], run["early"]),
    ):
        if expected["gates"] != actual["gates"]:
            raise RuntimeError("The recorded crossings differed from the flight plan.")
    return (
        f"The late pilot cleared {run['score']} rings and centered {run['centers']}. "
        f"Starting turns earlier cleared all {run['early']['score']}. The target stayed at {run['measures']['Target']}."
    )
