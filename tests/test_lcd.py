"""Check the guide reader against the actual cartridge and unreadable hints."""

import json
from pathlib import Path

import pytest

from turntable.build import build
from turntable.lcd import decide, follow
from turntable.world import load


def test_guide_needs_only_rom(tmp_path):
    source = Path(__file__).resolve().parents[1] / "examples/last-orbit.json"
    report = build(load(source), tmp_path / "build", verify=False)
    rom = tmp_path / "alone.gbc"
    rom.write_bytes((tmp_path / "build/game.gbc").read_bytes())
    out = tmp_path / "run"
    result = follow(rom, out, 3)
    assert result["sha256"] == report["rom"]["sha256"]
    assert result["won"] and result["final"][0] == "SIGNAL SENT"
    log = json.loads((out / "guide.json").read_text())
    assert [key for key, lines in log[:4]] == ["start", "b right", "b right", "b right"]
    assert result["inputs"] == len(log)
    assert any("BRIDGE GAP" in lines[-2] for key, lines in log)
    assert any("A LOCK" in lines[-1] for key, lines in log)
    with pytest.raises(FileExistsError):
        follow(rom, out)


def test_unreadable_prompts_fail():
    for pair in (["", ""], ["NEED ?   NOW W", "B TURN   A LOCK"], ["GO LE?T", "B TURN"]):
        with pytest.raises(ValueError):
            decide(["", "", *pair])


def test_text_on_story_does_not_restart():
    assert decide(["SIGNAL 1", "HELLO", "PRESS START", "A TO CONTINUE"]) == "a"


def test_sprite_in_signal_header_fails():
    with pytest.raises(ValueError):
        decide(["SIGNAL 4   B??D N", "YOU MADE THAT DENT", "THIS MORNING", "A   RETURN TO SHIP"])


def test_classic_title_has_only_three_text_rows():
    assert decide(["?" * 20, "GET 3 GEMS", "IN ORDER THEN GATE", "PRESS START"]) == "start"


def test_linked_island_prompts():
    assert decide(["", "", "", "2 OF 3   PRESS START"]) == "start"
    assert decide(["", "", "", "START NEXT ISLAND"]) == "next"
    assert decide(["SIGNAL SENT", "", "", "START TO PLAY AGAIN"]) == "won"
