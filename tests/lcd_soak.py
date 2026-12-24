"""Play real-time sessions from LCD text alone. Write failure frames and timing."""

import argparse
import json
import re
import sys
import time
from io import BytesIO
from pathlib import Path

import numpy as np
from pyboy import PyBoy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.lcd import decide, font, hud


def run(rom, out, turns):
    reader = font()
    player = PyBoy(BytesIO(rom.read_bytes()), window="null", ram_file=BytesIO(), sound_emulated=True)
    player.set_emulation_speed(1)
    out.mkdir()
    state = {
        "file": rom.parent.name,
        "turns": turns,
        "frames": 0,
        "peak": 0,
        "islands": 0,
        "won": False,
    }
    log = []
    started = time.monotonic()

    def advance(count):
        for _ in range(count):
            player.tick(1, True, True)
            state["frames"] += 1
            if state["frames"] < 180:
                continue
            state["peak"] = max(state["peak"], int(np.max(np.abs(player.sound.ndarray))))
            frame = player.screen.ndarray
            if np.ptp(frame[:, :, 0]) == np.ptp(frame[:, :, 2]) == 0:
                raise RuntimeError("Blank LCD during play")

    def press(key, delay):
        for k in key.split():
            player.button_press(k)
        advance(3)
        for k in key.split():
            player.button_release(k)
        advance(delay)

    try:
        advance(180)
        title = True
        pending = 0
        timed = False
        for _ in range(3000):
            lines = hud(player, reader)
            choice = decide(lines)
            if title:
                assert choice == "start" and state["islands"] < 4, lines
                timed = any(re.fullmatch(r"[0-9]+S +PRESS START", row) for row in lines[-2:])
                pending = turns
                state["islands"] += 1
                player.screen.image.save(out / f"title-{state['islands']}.png")
                title = False
            elif choice == "start":
                raise RuntimeError("Unexpected restart")
            if choice in ("next", "won"):
                advance(45)
                assert decide(hud(player, reader)) == choice
                player.screen.image.save(out / f"end-{state['islands']}.png")
                if choice == "won":
                    assert state["peak"] > 0
                    state["won"] = True
                    break
                log.append([state["frames"], "start", lines])
                press("start", 150)
                title = True
                continue
            if lines[2:] == ["ISLAND APPROACH", "A OR START TO SKIP"]:
                advance(4)
                continue
            if pending and choice not in ("start", "a"):
                choice = "b right"
                pending -= 1
            log.append([state["frames"], choice, lines])
            delay = 52 if choice.startswith("b ") or choice in ("start", "a") else 20
            if timed and choice not in ("start", "a") and not choice.startswith("b "):
                delay = 12
            press(choice, delay)
        if not state["won"]:
            raise RuntimeError("No ending")
    except (ValueError, RuntimeError, AssertionError) as err:
        state["error"] = repr(err)
        player.screen.image.save(out / "failure.png")
    finally:
        state["duration"] = round(time.monotonic() - started, 3)
        state["fps"] = round(state["frames"] / state["duration"], 2)
        player.stop(save=False)
        (out / "inputs.json").write_text(json.dumps(log, indent=2))
    return state


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path)
    ap.add_argument("games", type=Path, nargs="+")
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    errors = 0
    with (args.output / "runs.jsonl").open("x") as sink:
        for n in (0, 1, 2, 3):
            for i, path in enumerate(args.games):
                result = run(path, args.output / f"{n}-{i}", n)
                errors += int(not result["won"])
                print(json.dumps(result), file=sink, flush=True)
                print(result, flush=True)
    sys.exit(bool(errors))
