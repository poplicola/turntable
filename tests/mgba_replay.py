"""Replay the normal verifier's controller log against a second emulator.

Usage: python tests/mgba_replay.py /path/to/mgba-probe build-dir [build-dir ...]
See tests/MGBA.md. No Python dependencies beyond the standard library.
"""

import itertools
import json
import subprocess
import sys
import tempfile
from collections import Counter
from hashlib import sha256
from pathlib import Path


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def replay(probe, folder):
    world = json.loads((folder / "world.json").read_text())
    commands = json.loads((folder / "test/buttons.json").read_text())
    expected = json.loads((folder / "test/results.json").read_text())
    rom = (folder / "game.gbc").read_bytes()
    digest = sha256(rom).hexdigest()
    require(digest == expected["sha256"], "ROM differs from the recorded game")
    keys = ["a", "b", "select", "start", "right", "left", "up", "down"]
    inputs = bytearray()
    for command in commands:
        mask = sum(1 << keys.index(k) for k in command["buttons"].split())
        count = command["frames"]
        require(0 < count <= 100000 and len(inputs) + count <= 500000, "Bad duration")
        inputs.extend(bytes([mask]) * count)
    require(len(inputs) == expected["frames"], "Incomplete button log")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "test.gbc"
        path.write_bytes(rom)
        trace = subprocess.run(
            [probe.resolve(), path],
            input=inputs,
            stdout=subprocess.PIPE,
            cwd=directory,
            check=True,
            timeout=90,
        ).stdout
    require(len(trace) == 14 * len(inputs), "Incomplete emulator output")
    frames = [trace[i : i + 14] for i in range(0, len(trace), 14)]
    # The first 180 frames include the boot ROM and title setup.
    start = commands[0]["frames"] - 1
    grid = "".join(world["map"])
    require(frames[start][1:4] == bytes([0, grid.index("@"), 0]), "No title")
    require(all(row[0] & 128 for row in frames[start:]), "Double speed disabled")
    stages = []
    turns = []
    count = world["views"]
    quick = "seconds" in world and expected.get("skipped_camera_checks")
    full_laps = 0 if quick else 2 * count
    expected_turns = []
    for c in commands:
        if c["buttons"] in ("b right", "b left"):
            direction = 1 if c["buttons"] == "b right" else -1
            expected_turns.extend(
                [direction] * (count // 4 if len(expected_turns) >= full_laps else count)
            )
    locks = {a["z"] * 15 + a["x"]: a["bearing"] for a in world.get("bridges", [])}
    previous = 0
    count = world["views"]
    win = None
    for t, row in enumerate(frames[start:], start):
        stage, cell, angle, _items = row[1:5]
        if not stages or stages[-1] != stage:
            stages.append(stage)
        if stage == 2 and win is None:
            win = row
        if stage == 0:
            previous = 0
        if stage == 1 and cell in locks:
            require(angle == locks[cell] * (count // 4), "Player on closed bridge")
        if angle != previous:
            require(len(turns) < len(expected_turns), "Unrequested turn")
            direction = expected_turns[len(turns)]
            require(angle == (previous + direction) % count, f"Wrong turn on frame {t}")
            require(cell == frames[t - 1][2], "A turn moved the player")
            turns.append(t)
            previous = angle
    opening = [4] if world.get("cinema", {}).get("shots") else []
    intro_frames = sum(r[1] == 4 for r in frames)
    help_check = [] if quick else [3, 1]
    require(stages == [0, *opening, 1, *help_check, 2, 0], f"Unexpected scenes {stages}")
    require(len(turns) == len(expected_turns) >= full_laps, "Incomplete camera turn")
    laps = [] if quick else [turns[:count], turns[count : 2 * count]]
    gaps = Counter(b - a for lap in laps for a, b in itertools.pairwise(lap))
    require(
        win[2] == grid.index(">") and win[4] == (1 << grid.count("*")) - 1 and win[13] == 0,
        "Win condition disagrees with world",
    )
    require(frames[-1][1:5] == bytes([0, grid.index("@"), 0, 0]), "Restart failed")
    return {
        "sha256": digest,
        "emulator": "mGBA",
        "frames": len(inputs),
        "checked_views": len(turns),
        "intervals": dict(gaps),
        "opening_frames": intro_frames,
        "won": True,
        "restarted": True,
        "double_speed": True,
    }


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    for path in sys.argv[2:]:
        print(json.dumps(replay(Path(sys.argv[1]), Path(path))), flush=True)
