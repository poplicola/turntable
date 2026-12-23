"""Follow the guide using only LCD pixels and button presses. No map or memory access."""

import hashlib
import json
import re
from io import BytesIO
from string import ascii_uppercase

import numpy as np
from pyboy import PyBoy

from .cartridge import resources


def font():
    glyphs = (resources("runtime") / "glyphs.h").read_text()
    patterns = re.findall(r"\{([\d,]+)\}", glyphs)
    return {
        bytes(int(n) << 2 for n in row.split(",")): ch
        for ch, row in zip(" " + ascii_uppercase + "1234567890", patterns)
    }


def hud(p, alphabet):
    data = p.screen.ndarray[112:144, :, :3].max(axis=2)
    cells = np.packbits(data.reshape(4, 8, 20, 8)[:, :7] > 120, axis=3).reshape(4, 7, 20)
    return ["".join(alphabet.get(cell.tobytes(), "?") for cell in row.T).strip() for row in cells]


def decide(lines):
    _, _, progress, prompt = lines
    if prompt == "A OR START TO SKIP" and progress == "ISLAND APPROACH":
        return "a"
    # The two-row guide leaves scenery above it. Check every text cell
    # when the four-row window opens, including the body of a message.
    if (
        prompt
        in (
            "START TO PLAY AGAIN",
            "B TURN   A LOCK",
            "START TO RETURN",
        )
        or prompt.startswith("A ")
    ) and any("?" in row for row in lines):
        raise ValueError(lines)
    if prompt == "START TO PLAY AGAIN":
        return "won"
    if re.fullmatch(r"(?:[0-9]+S +)?PRESS START", prompt or progress):
        return "start"
    if prompt.startswith("A "):
        return "a"
    if prompt == "B TURN   A LOCK":
        match = re.fullmatch("NEED ([NESW])   NOW ([NESW])", progress)
        if not match:
            raise ValueError(lines)
        goal, heading = match.groups()
        angle = ("NESW".index(goal) - "NESW".index(heading)) % 4
        return ["a", "b right", "b right", "b left"][angle]
    if "SELECT GUIDE" in progress or progress.endswith(" SELECT"):
        return "select"
    if (
        "BRIDGE GAP" in progress
        or progress.endswith(" BRIDGE")
        or prompt.startswith(("B LEFT FOR", "B RIGHT"))
    ):
        if "B LEFT" in prompt:
            return "b left"
        if "B RIGHT" in prompt:
            return "b right"
    arrow = re.search("GO (LEFT|RIGHT|UP|DOWN)$", progress)
    if arrow:
        return arrow[1].lower()
    raise ValueError(lines)


def tap(p, key, timed=False):
    for k in key.split():
        p.button_press(k)
    p.tick(3)
    for k in key.split():
        p.button_release(k)
    if timed and not key.startswith("b "):
        p.tick(12 if key in ("left", "right", "up", "down") else 5)
    else:
        p.tick(52 if key.startswith("b ") or key in ("start", "a") else 20)


def follow(rom, out, turns=0):
    """Read a Turntable ROM as a player following Select would. Log even a failed attempt."""
    if type(turns) is not int or turns not in range(4):
        raise ValueError("Starting turns must be 0, 1, 2 or 3")
    if not 32768 <= rom.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError("Expected a Turntable cartridge")
    binary = rom.read_bytes()
    if binary[0x143] != 0xC0 or binary[0x147] != 0x19:
        raise ValueError("Expected a Turntable GBC cartridge")
    out.mkdir(parents=True, exist_ok=False)
    alphabet = font()
    p = PyBoy(BytesIO(binary), window="null", ram_file=BytesIO())
    p.set_emulation_speed(0)
    log = []
    try:
        p.tick(180)
        timed = bool(re.match(r"[0-9]+S +PRESS START", hud(p, alphabet)[-1]))
        remaining = turns
        while len(log) < 1600:
            lines = hud(p, alphabet)
            try:
                key = decide(lines)
            except ValueError as exc:
                log.append(["stuck", lines])
                if lines[-1] == "START TO RETRY":
                    raise ValueError(
                        f"The guide ran out of time. Increase seconds. See {out}"
                    ) from exc
                raise ValueError(f"Cannot follow LCD text {lines}. See {out}") from exc
            if key == "won":
                p.screen.image.save(out / "end.png")
                return {
                    "sha256": hashlib.sha256(binary).hexdigest(),
                    "won": True,
                    "turns": turns,
                    "inputs": len(log),
                    "final": lines,
                }
            if key == "start" and log:
                raise ValueError(f"Unexpected return to title. See {out}")
            if remaining and log and key != "a":
                key = "b right"
                remaining -= 1
            if key in ("up", "down", "left", "right", "select") or "BRIDGE GAP" in lines[2]:
                lines = lines[2:]
            log.append([key, lines])
            if (
                len(log) >= 12
                and log[-4:] == log[-8:-4] == log[-12:-8]
                and all(row[0] in ("select", "b left", "b right") for row in log[-4:])
            ):
                raise ValueError(f"Guide repeated without a step. See {out}")
            # Ending pages have an input delay. Only accelerate active play.
            fast = timed and lines[0] not in ("TRANSMISSION", "SIGNAL SENT")
            tap(p, key, fast)
        raise ValueError(f"Guide exceeded 1600 inputs. See {out}")
    except Exception:
        p.screen.image.save(out / "stuck.png")
        raise
    finally:
        p.stop(save=False)
        (out / "guide.json").write_text(json.dumps(log, indent=2) + "\n")
