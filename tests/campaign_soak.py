"""Endurance test. Replay real ROM inputs at normal speed, including SRAM cold starts."""

import argparse
import json
import random
import sys
import time
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
from pyboy import PyBoy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from turntable.movie import recording


def visit(folder, run, dest, live):
    image = (folder / "game.gbc").read_bytes()
    result = json.loads((folder / "test/result.json").read_text())
    tape, frames = recording(folder / "test/buttons.json", sha256(image).hexdigest())
    assert frames == result["frames"]
    checkpoints = {c["frame"]: i for i, c in enumerate(result["chapters"])}
    rng = random.Random(run)

    def boot(blob):
        gb = PyBoy(BytesIO(image), window="null", ram_file=BytesIO(blob), sound_emulated=True)
        gb.set_emulation_speed(1 if live else 0)
        return gb

    gb = boot(bytes(8192))
    now = 0
    keys = set()
    expected = 0
    peak = 0
    played = 0
    titles = 0
    start = time.monotonic()
    stream = BytesIO()
    try:
        for cmd in tape:
            new = set(cmd["buttons"].split())
            for k in keys - new:
                gb.button_release(k)
            for k in new - keys:
                gb.button_press(k)
            keys = new
            delay = 0
            if not keys and (now == 0 or gb.memory[0xC500] == 2):
                delay = rng.randrange(0, 90)
            for _ in range(cmd["frames"] + delay):
                gb.tick(1, True, True)
                played += 1
                if played < 185:
                    continue
                if gb.memory[0xC500] == 0:
                    titles += 1
                assert gb.memory[0xC500] in (0, 1, 2, 3, 4)
                assert gb.memory[0xFF4D] & 128
                assert gb.memory[0xC51B] < len(checkpoints)
                screen = gb.screen.ndarray
                if not np.ptp(screen[:, :, 1]) and not np.ptp(screen[:, :, 0]):
                    raise RuntimeError(f"Blank scanout at {played}")
                peak = max(peak, int(np.max(abs(gb.sound.ndarray))))
            now += cmd["frames"]
            # Controller combines adjacent silent holds. Check the last frame of each hold.
            for lim, index in checkpoints.items():
                if now - cmd["frames"] < lim <= now:
                    assert (
                        index == expected and gb.memory[0xC500] == 2 and gb.memory[0xC51B] == index
                    ), (played, index, gb.memory[0xC500], gb.memory[0xC51B])
                    expected += 1
        assert expected == len(checkpoints) and titles and peak
    except (AssertionError, RuntimeError):
        gb.screen.image.save(dest / f"failure-{run}.png")
        raise
    finally:
        gb.stop(ram_file=stream)
    save = stream.getvalue()
    assert len(save) == 8192
    gb = boot(save)
    try:
        gb.tick(190, True)
        assert gb.memory[0xC51B] == expected - 1 and gb.memory[0xC500] == 0
        for key in ("select", "b", "select", "start a"):
            for k in key.split():
                gb.button_press(k)
            gb.tick(5, True)
            for k in key.split():
                gb.button_release(k)
            gb.tick(48, True)
            if key == "b":
                assert gb.memory[0xC51B] == expected - 1
        assert gb.memory[0xC51B] == 0
    finally:
        stream = BytesIO()
        gb.stop(ram_file=stream)
    assert all(stream.getvalue()[i] == 0 for i in (0, 16))
    elapsed = time.monotonic() - start
    return {
        "game": str(folder),
        "sha256": result["sha256"],
        "run": run,
        "areas": expected,
        "frames": played + 402,
        "peak": peak,
        "seconds": round(elapsed, 2),
        "fps": round((played + 402) / elapsed, 2),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("games", nargs="+", type=Path)
    p.add_argument("--runs", type=int, default=1)
    p.add_argument("--fast", action="store_true")
    a = p.parse_args()
    a.output.mkdir()
    with (a.output / "log.jsonl").open("x") as log:
        for i in range(a.runs):
            for game in a.games:
                result = visit(game, i, a.output, not a.fast)
                print(json.dumps(result), file=log, flush=True)
                print(game.name, i, result["frames"], result["fps"], flush=True)


if __name__ == "__main__":
    main()
