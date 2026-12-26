"""Drive two policies. Score lane edits using the steering windows the ROM gave us."""

from itertools import pairwise, product

from lab_capture import misses, recording
from lab_history import signature

LATE = 170
EARLY = 64


def profile(c):
    gates = c["gates"]
    jumps = [b - a for a, b in pairwise(gates)]
    zigzags = [(i + 2, a, b) for i, (a, b) in enumerate(pairwise(jumps)) if a * b < 0]
    motifs = [
        (i, j)
        for i, a, b in zigzags
        for j, x, y in zigzags
        if j - i >= 3
        and a * x > 0
        and abs(a) <= abs(x)
        and abs(b) < abs(y)
        and i <= (len(gates) + 1) // 2
        and j > (len(gates) + 1) // 2
    ]
    return {
        "name": c["name"],
        "par": len(gates),
        "length": sum(map(abs, jumps)),
        "reversals": len(zigzags),
        "steep": sum(abs(x) >= 3 for x in jumps),
        "widest": max(map(abs, jumps)),
        "motifs": motifs,
    }


def windows(course, delay):
    """Predict full-throttle steering time from ride.c. The actual drive checks this."""
    speed = 16
    pace = phase = ticks = 0
    result = []
    for index in range(1, len(course["gates"]) + 1):
        before = None
        total = 0
        while phase < 256:
            total += int(phase >= delay)
            # The first tick starts the race. Seven ticks elapse before
            # the first A press in this controller pattern.
            target = course["speed"] if ticks < 7 else 34
            speed += int(target > speed) - int(target < speed)
            pace += speed
            phase += pace // 8
            pace %= 8
            ticks += 1
            if phase >= 224 and before is None:
                before = total
        phase -= 256
        result.append({"gate": index, "before": before, "total": total})
    return result


def forecast(course):
    def test(delay):
        rows = windows(course, delay)
        gates = course["gates"]
        x = 0
        for lane, row in zip(gates, rows, strict=True):
            target = (lane - 2) * 16
            crossing = x + max(-row["before"], min(target - x, row["before"]))
            row.update(lane=crossing, target=target, hit=abs(crossing - target) <= 15)
            x += max(-row["total"], min(target - x, row["total"]))
        missed = [r["gate"] for r in rows if not r["hit"]]
        return {"gates": rows, "score": len(gates) - len(missed), "missed": missed}

    return {**test(LATE), "early": test(EARLY)}


def inspect(course):
    predicted = forecast(course)
    return {**profile(course), "forecast": predicted, "target": course["need"]}


def drive(pad, index, course, delay, name):
    m = pad.m
    gates = course["gates"]

    def lane():
        return (m[0xC501] + 128) % 256 - 128

    pad.expect(m[0xC500] == 0 and m[0xC507] == index, "Wrong course")
    pad.pad(18)
    pad.mark(name + " start")
    pad.hit("start", 8)
    pad.expect(m[0xC500] == 1, "Race did not start")
    passes = []
    measured = [0] * len(gates)
    while m[0xC500] == 1:
        gate, phase = m[0xC504], m[0xC503]
        pad.expect(gate < len(gates) and gates[gate] == m[0xC50D], "Unexpected gate")
        dx = (gates[gate] - 2) * 16 - lane()
        key = "a"
        if phase >= delay:
            measured[gate] += 1
            if dx:
                key += " right" if dx > 0 else " left"
        score = m[0xC505]
        pad.pad(1, key)
        if m[0xC505] + m[0xC509] > len(passes):
            passes.append(
                {
                    "gate": gate + 1,
                    "frame": pad.frames - 1,
                    "lane": lane(),
                    "target": (gates[gate] - 2) * 16,
                    "hit": m[0xC505] > score,
                    "before": measured[gate],
                }
            )
            mark = f"{name} gate {gate + 1}"
            if gate in (1, len(gates) - 2):
                pad.mark(mark)
            else:
                pad.marks.append({"name": mark, "frame": pad.frames - 1})
    pad.expect(len(passes) == len(gates) and m[0xC500] in (3, 4), "Incomplete challenge run")
    for row, count, expected in zip(passes, measured, windows(course, delay), strict=True):
        row["total"] = count
        pad.expect(
            row["before"] == expected["before"] and count == expected["total"],
            f"Gate {row['gate']} timing changed. Check the controller test",
        )
    score = m[0xC505]
    missed = [p["gate"] for p in passes if not p["hit"]]
    pad.pad(38)
    pad.mark(name + " finish")
    pad.pad(22)
    pad.expect(
        crossings(gates, passes) == missed, "The steering model disagrees with the cartridge"
    )
    return {"gates": passes, "score": score, "missed": missed, "clear": m[0xC500] == 3}


def probe(rom, out, data, plan):
    index = plan["stage"] - 1
    course = data[index]
    count = len(course["gates"])
    with recording(rom, out) as (pad, run):
        pad.pad(205)
        for _ in range(index):
            pad.hit("right", 28)
        pad.roll()
        late = drive(pad, index, course, LATE, "Late")
        pad.hit("b", 28)
        early = drive(pad, index, course, EARLY, "Early")
        stats = profile(course)
        run.update(
            late,
            title=course["name"],
            early=early,
            corrections=misses(late, early),
            outline=stats,
            measures={
                "Late turns": f"{late['score']} of {count}",
                "Early turns": f"{early['score']} of {count}",
                "Target": course["need"],
                "Late misses": ", ".join(map(str, late["missed"])) or "None",
                "Early misses": ", ".join(map(str, early["missed"])) or "None",
                "Reversals": stats["reversals"],
                "Widest crossing": stats["widest"],
                "Lane changes in total": stats["length"],
            },
        )
    return run


def crossings(gates, windows):
    """Each tick in the measured window can move the boat one unit toward the lane."""
    x = 0
    missed = []
    for lane, window in zip(gates, windows, strict=True):
        target = (lane - 2) * 16
        if abs(x - target) > window["before"] + 15:
            missed.append(window["gate"])
        x += max(-window["total"], min(target - x, window["total"]))
    return missed


def variants(gates):
    # Keep the finish and the initial heading, and give adjacent gates
    # different lanes. A three-gate movement is enough to teach a turn.
    n = len(gates)
    for width in range(1, min(3, n - 2) + 1):
        for pos in range(1, n - width):
            for replacement in product(range(5), repeat=width):
                if replacement[0] == gates[pos] or replacement[-1] == gates[pos + width - 1]:
                    continue
                new = gates[:pos] + list(replacement) + gates[pos + width :]
                if any(a == b for a, b in pairwise(new[pos - 1 : pos + width + 1])):
                    continue
                if len(set(new)) < min(3, len(set(gates))):
                    continue
                yield new


def propose(data, run, plan):
    c = data[plan["stage"] - 1]
    old = c["gates"]
    stats = profile(c)
    focus = plan["focus"]
    best = None
    tried = 0
    for variant in variants(old):
        if plan.get("skip") and signature(variant) in plan["skip"]:
            continue
        tried += 1
        late = crossings(variant, run["gates"])
        early = crossings(variant, run["early"]["gates"])
        if len(early) > len(run["early"]["missed"]) or len(old) - len(early) < c["need"]:
            continue
        after = profile(dict(c, gates=variant))
        delta = len(late) - len(run["missed"])
        changed = sum(a != b for a, b in zip(old, variant, strict=True))
        amount = after["length"] - stats["length"]
        new_motifs = [m for m in after["motifs"] if m not in stats["motifs"]]
        if focus == "harder":
            if not 1 <= delta <= 2 or amount <= 0:
                continue
        elif focus == "gentler":
            if not -2 <= delta <= -1 or amount > 0:
                continue
        elif abs(delta) > 1 or after["widest"] < stats["widest"] or changed < 2:
            continue
        if not after["reversals"] and stats["reversals"]:
            continue
        # Show an easy correction before its more demanding counterpart.
        demo = next(
            ((a, b) for a, b in new_motifs if a not in late and a + 1 not in late), None
        )
        if focus == "lesson" and not demo:
            continue
        grade = (
            bool(demo),
            bool(new_motifs),
            len(early) == 0,
            changed >= 2,
            -abs(delta - {"harder": 1, "gentler": -1}.get(focus, 0)),
            not late or min(late) > 2,
            after["reversals"] >= stats["reversals"],
            -abs(amount),
            -len(early),
            -changed,
        )
        if best is None or grade > best[0]:
            best = (grade, variant, late, early, demo or next(iter(new_motifs), None))
    if best is None:
        raise ValueError(
            "No fair turn met this difficulty. Try another --stage or --focus layout."
        )
    _, new, late, early, motif = best
    c["gates"] = new
    shifted = [i + 1 for i, (a, b) in enumerate(zip(old, new, strict=True)) if a != b]
    moves = ", ".join(str(x) for x in shifted)
    if motif:
        a, b = motif
        direction = "right" if new[a] > new[a - 1] else "left"
        instruction = (
            f"After gate {a}, steer {direction} by {abs(new[a] - new[a - 1])} lane. "
            f"After gate {b}, repeat that turn across {abs(new[b] - new[b - 1])} lanes."
        )
        if abs(new[a] - new[a - 1]) > 1:
            instruction = instruction.replace(" lane.", " lanes.")
    else:
        instruction = "Compare the correction after each change of direction."
    return {
        "question": "When do you start steering into the next turn?",
        "observation": f"Late steering caught {run['score']} of {len(old)} gates. Starting earlier caught {run['early']['score']}.",
        "change": f"Shift gates {moves}. {instruction}",
        "tradeoff": "Check whether reacting earlier helps without taking away the reason to retry.",
        "field": f"courses.json · course {plan['stage']} · gate lanes from 1",
        "before": [v + 1 for v in old],
        "after": [v + 1 for v in new],
        "positions_tested": tried,
        "motif": motif,
        "predicted_late_misses": late,
        "predicted_early_misses": early,
        "check": "Test both steering windows against every gate.",
    }
