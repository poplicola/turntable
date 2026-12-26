"""Inline the kit's offline synthesizer and a small playback controller."""

import json
import re
from pathlib import Path

from channel.editor import audio_kit
from soundtrack import compile_track

from .stages import MODES, THEMES


def board_sound(games=()):
    here = Path(__file__).resolve().parent
    root = here.parent
    source = (root / "channel/score.js").read_text(encoding="utf-8")
    driver = (root / "runtime/score.h").read_text(encoding="utf-8")
    calls = re.search(r"\bcalls\[\]\[4\]\s*=\s*\{(.*?)\};", driver, re.DOTALL)
    if not calls:
        raise ValueError("Missing sound effect table in score.h")
    notes = [int(n) for n in re.findall(r"\d+", calls[1])]
    if len(notes) != 17 * 4:
        raise ValueError("Update the board editor for the new sound effects")
    # Auto changes key and phrasing by stage within each game. Keep these
    # variations in Python, alongside the cartridge and Sound.html builds.
    data = dict(audio_kit(), calls=notes, auto={})
    for game in games:
        mode = game["mode"]
        theme = THEMES[MODES.index(mode)]
        presets = data["auto"].setdefault(mode, [])
        for i in range(len(presets), 15):
            presets.append(
                {
                    "fallback": theme,
                    "variant": i,
                    "preset": list(compile_track("auto", theme, i)),
                }
            )
    return (
        (here / "board_sound.js")
        .read_text(encoding="utf-8")
        .replace("/*DATA*/", json.dumps(data, separators=(",", ":")))
        .replace("/*PLAYER*/", source)
    )
