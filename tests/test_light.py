"""Boot, opening lighting, skip and hand-off to normal play on the actual ROM."""

import json
from pathlib import Path

import pytest

from turntable.build import build
from turntable.cinema import lighting
from turntable.create import example
from turntable.playtest import Controller
from turntable.world import WorldError, validate


@pytest.mark.parametrize("light", ["dawn", "mist"])
def test_exposure_and_skip(tmp_path, light):
    w = example("lighthouse")
    w["views"] = 16
    w["cinema"]["light"] = light
    folder = tmp_path / "movie"
    report = build(w, folder, verify=True)
    camera = report["gameplay"]["camera"]
    assert abs(camera["opening_ticks"] - camera["opening_frames"]) <= 2
    rom = (folder / "game.gbc").read_bytes()
    keys = lighting(w, rom[16384:32768])
    assert len(keys) == 897 and keys[0] == 0x71
    assert rom[16384 + 6371 : 16384 + 6371 + 897] == keys
    for delay in (5, 30, 97):
        r = Controller(folder / "game.gbc")
        try:
            r.act(180)
            assert r.m[0xC51C] == 0
            r.act(3, "start")
            r.act(delay)
            assert r.m[0xC500] == 4
            assert abs(r.m[0xC51C] - min(16, delay // 4)) <= 2
            r.act(6, "b")
            r.act(30)
            assert r.m[0xC500] == 1 and r.m[0xC51C] == 16
        finally:
            r.stop()


def test_bad_lighting():
    w = example("lighthouse")
    for bad in (False, 0, None, "blue", {}, []):
        with pytest.raises(WorldError, match="light"):
            validate({**w, "cinema": {**w["cinema"], "light": bad}})
    with pytest.raises(WorldError, match="light"):
        validate({**w, "cinema": {"light": "mist"}})


def test_ferry_flight_uses_a_cargo_sprite(tmp_path):
    w = json.loads((Path(__file__).resolve().parents[1] / "examples/duck-3.json").read_text())
    folder = tmp_path / "cake"
    build(w, folder, verify=True)
    target = json.loads((folder / "test/checkpoints.json").read_text())["points"]["flight"]["frame"]
    r = Controller(folder / "game.gbc")
    try:
        for action in json.loads((folder / "test/buttons.json").read_text()):
            r.act(min(action["frames"], target - r.frames), action["buttons"])
            if r.frames == target:
                break
        assert r.m[0xC50C] and r.m[0xC510]
        assert r.m[0xFE0A:0xFE0C] == [8, 1]
        assert r.m[0xFE0E] in (10, 38)
        for key in ("b up", "b right", "b left", "b down"):
            r.act(4, key)
            r.act(40)
            assert r.m[0xFE0A:0xFE0C] == [8, 1]
            assert 8 <= r.m[0xFE09] <= 160
            assert 16 <= r.m[0xFE08] <= 136
    finally:
        r.stop()


def test_first_move_matches_select_at_each_heading(tmp_path):
    from turntable.lcd import font, hud

    folder = tmp_path / "first"
    build(example("lighthouse"), folder)
    r = Controller(folder / "game.gbc")
    letters = font()

    def tap(key):
        r.act(4, key)
        r.act(48)

    try:
        r.act(180)
        tap("start")
        tap("a")
        for direction in ["UP", "RIGHT", "DOWN", "LEFT"]:
            assert hud(r.gb, letters)[-1].split() == ["D", "PAD", "WALK", direction]
            tap("select")
            assert hud(r.gb, letters)[-2].endswith("GO " + direction)
            tap("select")
            tap("b right")
    finally:
        r.stop()
