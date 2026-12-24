"""Replay bounded input branches through PyBoy. No save states or memory writes."""

import hashlib
import json
import tempfile
from pathlib import Path

from PIL import Image

from .build import dump, staging
from .playtest import Controller, verify_build

BUTTONS = {"a", "b", "start", "select", "left", "right", "up", "down"}


def normalize(actions):
    if not isinstance(actions, list) or len(actions) > 128:
        raise ValueError("Use a list of up to 128 actions")
    result = []
    for action in actions:
        if isinstance(action, str):
            action = {"buttons": action}
        if not isinstance(action, dict) or set(action) - {"buttons", "frames", "release"}:
            raise ValueError("Use a button string or an object with buttons, frames and release")
        buttons = action.get("buttons", "")
        if not isinstance(buttons, str) or len(buttons) > 64:
            raise ValueError("Buttons must be a short string")
        held = set(buttons.lower().split())
        if held - BUTTONS or {"up", "down"} <= held or {"left", "right"} <= held:
            raise ValueError("Use a b start select left right up down without opposing directions")
        frames = action.get("frames", 3)
        release = action.get("release", 48 if "b" in held else 18)
        if (
            type(frames) != int
            or type(release) != int
            or not (1 <= frames <= 1200 and 0 <= release <= 240)
        ):
            raise ValueError("Use integer frames 1–1200 and release 0–240")
        result.append({"buttons": " ".join(sorted(held)), "frames": frames, "release": release})
    if sum(i["frames"] + i["release"] for i in result) > 7200:
        raise ValueError("Use at most 7200 frames per branch")
    return result


def observe(r, world):
    scene, cell, bearing, items = r.m[0xC500:0xC504]
    return {
        "frame": r.frames,
        "scene": ("title", "play", "won", "help", "opening", "timeout")[scene],
        **({"seconds_left": r.m[0xC515]} if "seconds" in world else {}),
        **(
            {
                "lens": r.m[0xC50F] / 4,
                "flying": bool(r.m[0xC510]),
                "shot_tick": r.m[0xC512] + 256 * r.m[0xC513],
            }
            if "cinema" in world
            else {}
        ),
        **(
            {
                "ghost": [r.m[0xC516] % 15, r.m[0xC516] // 15],
                "caught": bool(r.m[0xC517]),
                "refuge": [r.m[0xC518] % 15, r.m[0xC518] // 15],
            }
            if "patrol" in world
            else {}
        ),
        "x": cell % 15,
        "z": cell // 15,
        "angle": (r.m[0xC514] if scene == 4 else bearing) * 360 / world["views"],
        "moving": bool(r.m[0xC50A]),
        "radio_page": r.m[0xC50D],
        "tuning_letter": r.m[0xC50E],
        "turning": bool(r.m[0xC50B]),
        "collected": items.bit_count(),
        "carrying": bool(r.m[0xC50C]),
    }


def replay_to(r, directory, name, digest):
    """Use the verified button recording, including the original boot timing."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Build with verification before using a checkpoint")

    def read(filename):
        p = directory / filename
        if p.is_symlink() or not p.is_file() or p.stat().st_size > 1024 * 1024:
            raise ValueError("Rebuild with verification to record checkpoints")
        return json.loads(p.read_text())

    marks = read("checkpoints.json")
    if marks["sha256"] != digest:
        raise ValueError("Checkpoint belongs to another ROM")
    if name not in marks["points"]:
        raise ValueError("Choose one of " + ", ".join(marks["points"]))
    expected = marks["points"][name]
    target = expected["frame"]
    if type(target) is not int or not 180 <= target <= 30000:
        raise ValueError("Invalid checkpoint frame")
    for event in read("buttons.json"):
        if r.frames == target:
            break
        if not isinstance(event, dict) or set(event) != {"buttons", "frames"}:
            raise ValueError("Invalid input recording")
        n = event["frames"]
        if type(n) is not int or not 0 < n <= 30000:
            raise ValueError("Invalid input duration")
        key = normalize([{"buttons": event["buttons"]}])[0]["buttons"]
        r.act(min(n, target - r.frames), key)
    if r.frames != target or list(r.m[0xC500:0xC504]) != [
        expected[k] for k in ("scene", "cell", "angle", "items")
    ]:
        raise ValueError("Checkpoint replay diverged from the verified run")


def play_inputs(folder, actions, output, *, checkpoint=None, evidence=None):
    actions = normalize(actions)
    path = Path(folder)
    adventure = path / "adventure.json"
    if adventure.is_file():
        from .handoff import adventure_check

        if any(p.is_symlink() for p in (adventure, path / "game.gbc", path / "report.json")):
            raise ValueError("Use the original campaign files")
        binary = (path / "game.gbc").read_bytes()
        report = json.loads((path / "report.json").read_text())
        adventure_check(path, report, binary)
        areas = json.loads(adventure.read_text())["worlds"]

        def state(r):
            index = r.m[0xC51B]
            world = {**areas[index], "views": 32}
            world.setdefault("cinema", {})
            return {
                **observe(r, world),
                "area": index + 1,
                "panel": r.m[0xC520],
                "guard_hp": r.m[0xC521],
                "crate": r.m[0xC522],
                "gate_locked": bool(r.m[0xC523]),
            }
    else:
        world, binary, _ = verify_build(path)

        def state(r):
            return observe(r, world)

    with staging(output) as dest, tempfile.TemporaryDirectory() as scratch:
        rom = Path(scratch) / "run.gbc"
        rom.write_bytes(binary)
        r = Controller(rom)
        try:
            if checkpoint is not None:
                replay_to(
                    r,
                    Path(evidence) if evidence else Path(folder) / "test",
                    checkpoint,
                    hashlib.sha256(binary).hexdigest(),
                )
            else:
                r.act(180)
            recent = [r.snap()]
            states = [state(r)]
            for action in actions:
                r.act(action["frames"], action["buttons"])
                if action["release"]:
                    r.act(action["release"])
                states.append(state(r))
                recent = recent[-5:] + [r.snap()]
            recent[-1].save(dest / "screen.png")
            cols = min(len(recent), 3)
            strip = Image.new(
                "RGB", (160 * cols, 144 * ((len(recent) + cols - 1) // cols)), "#12222a"
            )
            for i, im in enumerate(recent):
                strip.paste(im, (i % cols * 160, i // cols * 144))
            strip.resize((strip.width * 2, strip.height * 2), Image.Resampling.NEAREST).save(
                dest / "recent.png"
            )
            result = dict(
                sha256=hashlib.sha256(binary).hexdigest(), actions=len(actions), **states[-1]
            )
            if checkpoint is not None:
                result["checkpoint"] = checkpoint
            dump(dest / "actions.json", actions)
            dump(dest / "states.json", states)
            dump(dest / "buttons.json", r.log)
            dump(dest / "result.json", result)
        finally:
            r.stop()
    return result
