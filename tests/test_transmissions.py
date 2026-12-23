"""Persistence, visible story and controller-only play checks for an on-cartridge quest."""

import json
from pathlib import Path

import jsonschema
import pytest

from turntable.build import build
from turntable.kernel import BASE_SIZE, configuration
from turntable.playtest import Controller
from turntable.world import WorldError, story_bytes, validate

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "docs/world.schema.json").read_text())


def radio_world():
    grid = ["~" * 15 for _ in range(15)]
    grid[7] = "~~~~~@*=>~~~~~~"
    page = ["A" * 20, "ON BAND N"]
    return validate(
        {
            "title": "HOME AGAIN",
            "map": grid,
            "theme": "orbit",
            "hero": "astronaut",
            "views": 16,
            "camera": "perspective",
            "auto_walk": False,
            "story": {
                "intro": ["ALONE", "FIND A STAR"],
                "signals": [page],
                "ending": [["FIRST", "ONE"], ["SECOND", "TWO"], ["THIRD", "THREE"]],
            },
            "frequency": "EWNSN",
            "item": "star",
        }
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"frequency": "NESWX"},
        {"frequency": "NNEESS"},
        {"frequency": 123},
        {"story": False},
        {"story": {"title": "BAD"}},
        {"story": {"intro": "OOPS"}},
        {"story": {"ending": [["HELLO"]]}},
        {"story": {"intro": ["BAD", "!"]}},
        {"story": {"signals": [["X", "Y"], ["Z", "Q"]]}},
        {"story": {"ending": [["A", "B"]] * 4}},
        {"story": {"intro": ["A" * 21, "B"]}},
        {"story": {"intro": ["A  ", "B"]}},
        {"story": {"signals": [["", "N"]]}},
        {"story": {"ending": [["A", "HELLO\n"]]}},
    ],
)
def test_invalid(bad):
    with pytest.raises(WorldError):
        validate({**radio_world(), **bad})


def test_layout():
    world = radio_world()
    jsonschema.validate(world, SCHEMA)
    data = story_bytes(world)
    assert data[:7] == bytes([1]) + b"EWNSN\x00"
    assert len(data) == 385
    assert data[7:28] == b"ALONE".ljust(21, b"\0")
    assert data[49:70] == b"A" * 20 + b"\0"
    assert data[7 + 42 * 6 :].startswith(b"FIRST\0")
    assert configuration(world)[BASE_SIZE:] == data
    assert configuration(world)[8:12] == bytes([16, 0, 3, 1])


def test_actual_controls(tmp_path):
    folder = tmp_path / "quest"
    build(radio_world(), folder, verify=True)
    r = Controller(folder / "game.gbc")
    m = r.m

    def tap(b, n=22):
        r.act(3, b)
        r.act(n)

    try:
        r.act(180)
        tap("start")
        tap("right")
        assert m[0xC50D] == 1
        r.act(55, "right")
        assert m[0xC501] == 111
        tap("a")
        tap("right")
        tap("right")
        assert m[0xC50E] == 1
        tap("a")
        assert m[0xC50E] == 1
        tap("start")
        assert m[0xC500] == 3
        tap("b")
        tap("right")
        assert m[0xC501] == 113
        q = 0
        for j, letter in enumerate("EWNSN"):
            target = "NESW".index(letter)
            while q != target:
                tap("b right", 38)
                q = (q + 1) % 4
                assert m[0xC502] == q * 4
            tap("a")
            if j < 4:
                assert m[0xC50E] == j + 2
        assert m[0xC500] == 2 and m[0xC50D] == 6
        tap("a")
        assert m[0xC50D] == 7
        tap("a", 44)
        assert m[0xC50D] == 8
        tap("start", 100)
        assert m[0xC500] == 0 and not m[0xC50D] and not m[0xC50E]
    finally:
        r.stop()


def test_actionable_story_errors():
    invalid = {"signals": [["FIRST VOICE SAYS EAST", "BAND E"]], "ending": [["TWO", "CHECK!"]]}
    with pytest.raises(WorldError) as issue:
        validate({**radio_world(), "story": invalid})
    assert "signals page 1 line 1 has 21" in str(issue.value)
    assert "ending page 1 line 2" in str(issue.value)


def test_native_mission_matches_packed_record():
    from turntable.cartridge import header

    for world in (
        radio_world(),
        validate(json.loads((ROOT / "examples/last-orbit.json").read_text())),
    ):
        row = next(line for line in header(world).splitlines() if "mission[" in line)
        data = bytes(map(int, row.split("{")[1].split("}")[0].split(",")))
        assert data == story_bytes(world)
        assert len(data) == 385
