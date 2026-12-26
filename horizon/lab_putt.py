"""Explain a single controller test at the same quarter turn as the recording."""

from cabinet.replay import AIM
from cabinet.rules import neighbor


def on_screen(square):
    # After one clockwise turn a putt toward world north travels right.
    return 6 - square // 7 + 7 * (square % 7)


def line(board, command):
    """Trace just the shot, leaving all unrelated terrain out of the blind packet."""
    direction, power = command
    here = board.a
    cells = [on_screen(here)]
    blocked = None
    reason = "power"
    text = "The ball used all its power."
    left = power
    while left:
        dest = neighbor(here, direction)
        if dest < 0 or board.h[dest] in "#~":
            if dest >= 0:
                blocked = on_screen(dest)
            reason = "wall" if dest >= 0 and board.h[dest] == "#" else "edge"
            text = "A block stopped the shot." if reason == "wall" else "The green ends here."
            break
        rise = board.height(dest) - board.height(here)
        if rise > 1 or left < 1 + rise:
            blocked = on_screen(dest)
            reason = "ledge" if rise > 1 else "weak"
            text = (
                "That ledge is two levels high. Try a different angle."
                if rise > 1
                else "Climbing one level costs two power. Try a stronger putt."
            )
            break
        here = dest
        cells.append(on_screen(here))
        left = max(0, left - 1 - rise)
        if here == board.b and left <= 1:
            reason = "cup"
            text = "The shot dropped into the cup."
            break
    if board.putt(board.a, *command) != here:
        raise RuntimeError("The test line disagrees with the golf solver.")
    return {
        "path": cells,
        "blocked": blocked,
        "reason": reason,
        "text": text,
        "direction": "↑↗→↘↓↙←↖"[(AIM[direction] + 2) % 8],
        "power": power,
    }


def test_shot(*boards):
    """Pick the same input for both games. Prefer a climb that cuts a shot short."""
    best = None
    if min(b.spec["limit"] for b in boards) < 2:
        return None
    for power in range(1, 7):
        for heading in range(8):
            cmd = (heading, power)
            traces = [line(b, cmd) for b in boards]
            kinds = [s["reason"] for s in traces]
            if "cup" in kinds or all(s["blocked"] is None for s in traces):
                continue
            score = (
                "ledge" in kinds,
                any(s["path"] != traces[0]["path"] for s in traces),
                "wall" in kinds,
                "weak" in kinds,
                min(len(s["path"]) for s in traces) > 1,
                max(len(s["path"]) for s in traces),
                -power,
            )
            if best is None or score > best[0]:
                best = score, cmd
    return best[1] if best else None


def aim(pad, cmd):
    d, force = cmd
    heading = (AIM[d] + pad.m[0xC502] // 8) % 8
    steps = (heading - pad.m[0xC511]) % 8
    for _ in range(min(steps, 8 - steps)):
        pad.hit("right" if steps <= 4 else "left", 8)
    delta = force - pad.m[0xC512]
    for _ in range(abs(delta)):
        pad.hit("up" if delta > 0 else "down", 8)
    pad.expect(
        pad.m[0xC511] == heading and pad.m[0xC512] == force, "Missed the test putt settings"
    )


def probe(pad, board, cmd):
    """Try the shot with A. Check the actual landing, then retry the board with Select."""
    trace = line(board, cmd)
    pad.pad(22)
    pad.hit("b right", 56)
    pad.expect(pad.m[0xC502] == 16, "The golf view did not turn")
    aim(pad, cmd)
    pad.pad(20)
    pad.mark("Test putt")
    trace["frame"] = pad.frames - 1
    pad.hit("a", 16)
    if len(trace["path"]) == 1:
        pad.expect(pad.m[0xC513] == 1, "Expected a blocked putt")
    pad.pad(64)
    pad.expect(
        on_screen(pad.m[0xC501]) == trace["path"][-1], "The ball landed on a different tile"
    )
    pad.expect(
        pad.m[0xC504] == int(len(trace["path"]) > 1) and pad.m[0xC500] == 1,
        "Unexpected shot count",
    )
    pad.mark("Landing")
    pad.pad(42)
    pad.hit("select", 42)
    pad.expect(pad.m[0xC501] == board.a and pad.m[0xC504] == 0, "Test shot failed to reset")
    return trace
