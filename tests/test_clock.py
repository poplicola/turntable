"""Timed cartridges. Test the LCD, physical button path and read-only probes."""

import json
from pathlib import Path

import jsonschema
import pytest

from turntable.build import build
from turntable.kernel import BASE_SIZE, configuration
from turntable.lcd import follow, font, hud
from turntable.pad import play_inputs
from turntable.playtest import Controller
from turntable.server import edit
from turntable.world import WorldError, validate

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "docs/world.schema.json").read_text())
TINY = {
    "title": "LAST TRAIN",
    "map": ["~" * 15] * 7 + ["~~~~@*=>~~~~~~~"] + ["~" * 15] * 7,
    "views": 16,
}


@pytest.mark.parametrize("seconds", [False, True, -1, 0, 256, 1.5, None, "2"])
def test_invalid_clock(seconds):
    w = {**TINY, "seconds": seconds}
    with pytest.raises(WorldError, match="seconds"):
        validate(w)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(w, SCHEMA)


def test_add_and_remove_clock():
    base = validate(TINY)
    w = edit(base, [], {"seconds": 255})
    assert configuration(w)[BASE_SIZE - 1] == 255
    assert edit(w, [], {"seconds": None}) == base
    assert configuration(base)[BASE_SIZE - 1] == 0


def test_short_clock_won_and_expired(tmp_path):
    out = tmp_path / "short"
    qa = build({**TINY, "seconds": 1}, out, verify=True)["gameplay"]
    assert qa["skipped_camera_checks"] and qa["won"] and qa["seconds_left"] == 1
    assert follow(out / "game.gbc", tmp_path / "guide")["won"]
    timeout = play_inputs(out, [{"frames": 65}], tmp_path / "expired", checkpoint="spawn")
    assert timeout["scene"] == "timeout" and timeout["seconds_left"] == 0
    grid = TINY["map"].copy()
    grid[7] = "~~@*========>~~"
    with pytest.raises(RuntimeError, match="Increase seconds"):
        build({**TINY, "map": grid, "seconds": 1}, tmp_path / "too-short", verify=True)


def test_visible_clock_and_retry(tmp_path):
    out = tmp_path / "play"
    report = build({**TINY, "seconds": 10}, out, verify=True)
    assert report["gameplay"]["intervals"] == {"2": 30}
    r = Controller(out / "game.gbc")
    alphabet = font()
    try:
        r.act(180)
        assert hud(r.gb, alphabet)[-1] == "10S  PRESS START"
        r.act(3, "start")
        r.act(5)
        assert hud(r.gb, alphabet)[-2].startswith("10S ")
        r.act(3, "start")
        r.act(120)
        assert r.m[0xC500] == 3 and r.m[0xC515] == 10
        r.act(3, "start")
        r.act(52)
        assert hud(r.gb, alphabet)[-2].startswith("9S ")
        r.act(244, "b right")
        assert hud(r.gb, alphabet)[-2].startswith("5S  TURNING")
        assert bytes((248, 96, 64)) in r.snap().crop((0, 128, 24, 136)).tobytes()
        r.act(300, "b right")
        assert r.m[0xC500] == 5
        assert hud(r.gb, alphabet)[-1] == "START TO RETRY"
        r.act(20, "right")
        assert r.m[0xC500] == 5
        r.act(3, "start")
        r.act(75)
        assert r.m[0xC500] == 0 and r.m[0xC515] == 10
        assert hud(r.gb, alphabet)[-1] == "10S  PRESS START"
        r.act(3, "start")
        r.act(38, "right")
        assert r.m[0xC500] == 2
        assert hud(r.gb, alphabet)[-2] == "10S LEFT"
    finally:
        r.stop()


def test_story_opening_flight_and_receiver(tmp_path):
    out = tmp_path / "camera"
    w = {
        **TINY,
        "seconds": 2,
        "camera": "perspective",
        "cinema": {"flight": 0, "shots": [{"x": 7, "z": 7, "lens": 2, "frames": 155}]},
        "story": {"signals": [["THE CLOCK", "IS PAUSED"]]},
        "frequency": "N",
    }
    build(w, out, verify=True)
    r = Controller(out / "game.gbc")
    try:
        r.act(180)
        r.act(3, "start")
        r.act(130)
        assert r.m[0xC500] == 4 and r.m[0xC515] == 2
        r.act(3, "a")
        r.act(12)
        r.act(15, "right")
        r.act(150)
        assert r.m[0xC50D] == 1 and r.m[0xC515] == 2
        r.act(3, "a")
        r.act(28, "right")
        r.act(150)
        assert r.m[0xC50E] == 1 and r.m[0xC515] > 0
        r.act(3, "a")
        assert r.m[0xC500] == 2
        r.act(36)
        r.act(3, "start")
        r.act(75)
        r.act(3, "start")
        r.act(15)
        r.act(3, "a")
        r.act(15)
        r.act(3, "b a")
        r.act(125)
        assert r.m[0xC510] and r.m[0xC500] == 5
        assert hud(r.gb, font())[-1] == "START TO RETRY"
    finally:
        r.stop()
