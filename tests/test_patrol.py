"""The ghost must be dangerous on foot without breaking a safe guided route."""

import json
from pathlib import Path

import jsonschema
import pytest

from turntable import cinema
from turntable.build import build
from turntable.create import example
from turntable.lcd import follow, font, hud
from turntable.pad import observe
from turntable.playtest import Controller
from turntable.server import edit
from turntable.world import WorldError, patrol_cells, route, validate

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "docs/world.schema.json").read_text())


@pytest.mark.parametrize(
    "bad",
    [
        None,
        False,
        [],
        1,
        [1, 2],
        [[7, 7], [7, 7]],
        [[1, 1], [3, 2]],
        [[7, True], [7, 3]],
        [[7, 7], [7, 0]],
        [[7, 7], [7, 14]],
        [[7, 7], [7, 7.2]],
        [[7, 7], [7, 9]],
        [[7, 7], [7, 2]],
        [[7, 6], [9, 6]],
    ],
)
def test_invalid_patrol(bad):
    with pytest.raises(WorldError, match="patrol"):
        validate({**example("watch"), "patrol": bad})


def test_patrol_contract():
    w = example("watch")
    assert patrol_cells(w) == (112, 97, 82)
    assert not set(patrol_cells(w)).intersection(step["cell"] for step in route(w))
    plain = edit(w, [], {"patrol": None})
    assert len(route(plain)) < len(route(w))
    assert "patrol" not in plain
    with pytest.raises(WorldError, match="cinema"):
        edit(w, [], {"cinema": None})
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({k: v for k, v in w.items() if k != "cinema"}, SCHEMA)
    line = ["~" * 15] * 7 + ["~~~@==*=>~~~~~~"] + ["~" * 15] * 7
    with pytest.raises(WorldError, match="safe path"):
        validate(
            {
                "title": "WATCH",
                "camera": "perspective",
                "cinema": {},
                "map": line,
                "patrol": [[4, 7], [5, 7]],
            }
        )


def test_patrol_fits_after_longest_film():
    w = example("watch")
    w["cinema"]["shots"] = [{"x": 7, "z": 7, "lens": 2, "frames": 240}] * 8
    for pair, expected in (
        ([[7, 7], [7, 5]], [112, 82, 241]),
        ([[7, 5], [7, 7]], [82, 112, 15]),
        ([[4, 6], [8, 6]], [94, 98, 1]),
        ([[8, 6], [4, 6]], [98, 94, 255]),
    ):
        game = validate({**w, "patrol": pair})
        pages = [bytes(6371)] * len(list(cinema.lenses(game)))
        film = cinema.program(game, pages)
        assert film[-3:] == bytes(expected)
        assert film[cinema.TRACK : -3] == cinema.track(game, pages)
        assert all(film[12 + i] == 1 for i in patrol_cells(game))


def test_contact_checkpoint_and_flight(tmp_path):
    w = example("watch")
    folder = tmp_path / "rom"
    qa = build(w, folder, verify=True)["gameplay"]
    assert qa["won"] and qa["restarted"] and qa["intervals"] == {"2": 126}
    assert follow(folder / "game.gbc", tmp_path / "guide")["won"]
    r = Controller(folder / "game.gbc")
    m = r.m
    try:
        r.act(180)
        r.act(5, "start")
        while m[0xC500] == 4 and r.frames < 500:
            r.act()
        assert m[0xC500] == 1
        r.act(5)
        r.act(50, "right")
        assert observe(r, w)["caught"] and observe(r, w)["ghost"] == [7, 6]
        assert hud(r.gb, font())[-2:] == ["GHOST GOT YOU", "TRY THE LONG WAY"]
        r.act(15)
        assert m[0xC501] == 92 and m[0xC505] == 4  # Up takes the safe detour.
        r.act(60)
        r.act(70, "right")
        assert m[0xC503] == 1 and m[0xC50D] == 1
        assert observe(r, w)["refuge"] == [9, 6]
        frozen = m[0xC516]
        r.act(42)
        assert m[0xC516] == frozen
        r.act(3, "a")
        r.act(5)
        r.act(20, "left")
        r.act(90)
        assert m[0xC501] == 99 and m[0xC503] == 1 and m[0xC50D] == 0
        r.act(20)
        r.act(3, "b a")
        r.act(30)
        assert not m[0xC510]  # Wait for the second key.
        r.act(40, "down")
        assert m[0xC503] == 3 and m[0xC50D] == 2
        r.act(3, "a")
        r.act(5)
        r.act(3, "b a")
        r.act(30)
        assert m[0xC510] == 1
        r.act(40, "up")
        r.act(20, "left")
        r.act(100)
        assert m[0xC501] == 97 and not m[0xC517]
        r.act(3, "a")
        r.act(6)
        assert m[0xC510] == 1
        r.act(10, "left")
        r.act(5)
        r.act(3, "a")
        r.act(28)
        assert m[0xC501] == 96 and not m[0xC510] and not m[0xC517]
    finally:
        r.stop()
