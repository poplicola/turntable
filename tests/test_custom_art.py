"""Cartridge art, input diagnostics and compatibility with the starter kit."""

import json
from pathlib import Path

import jsonschema
import pytest

from turntable.build import build
from turntable.world import ART_MAGIC, ART_SIZE, WorldError, art_bytes, validate

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "docs/world.schema.json").read_text())
GRID = ["~" * 15] * 7 + ["~~~~~@*=>~~~~~~"] + ["~" * 15] * 7
WORLD = {"title": "SPRITE LAB", "map": GRID, "views": 16}
EGG = ["...oo...", "..o++o..", ".o++++o.", ".o+x++o.", "o++++xxo", "o+x++++o", ".o++++o.", "..oooo.."]


@pytest.mark.parametrize("camera", [False, True])
def test_custom_art_rom(camera, tmp_path):
    art = {"item": EGG, "hero": ["..o++++++++xxo.."] * 16, "goal": "SAVE THE EGG"}
    world = {**WORLD, "art": art}
    if camera:
        world.update(camera="perspective", cinema={"flight": 1})
        art["wing"] = ["oooo++++++++oooo"] * 16
    jsonschema.validate(world, SCHEMA)
    out = tmp_path / "game"
    report = build(world, out, verify=True)
    assert report["gameplay"]["won"] and report["gameplay"]["restarted"]
    rom = (out / "game.gbc").read_bytes()
    offset = rom.index(ART_MAGIC)
    assert offset + ART_SIZE <= 16384
    assert rom[offset : offset + ART_SIZE] == art_bytes(world)
    assert rom[offset + 285 : offset + 349] == "".join(EGG).encode()
    assert rom[offset + 8 : offset + 29] == b"SAVE THE EGG".ljust(21, b"\0")


@pytest.mark.parametrize(
    "art",
    [
        None,
        [],
        {"hat": []},
        {"goal": " "},
        {"goal": "A" * 21},
        {"goal": "EGGS!"},
        {"item": ["........"] * 8},
        {"hero": EGG},
        {"item": EGG[:7]},
        {"item": ["o" * 7 + "?"] * 8},
        {"wing": ["x" * 16] * 16},
    ],
)
def test_bad_art(art):
    with pytest.raises(WorldError, match="art"):
        validate({**WORLD, "art": art})


def test_explain_step_vs_gap():
    heights = ["0" * 15] * 15
    heights[7] = "000000300000000"
    with pytest.raises(WorldError, match=r"\(5,7\) height 0 to \(6,7\) height 3"):
        validate({**WORLD, "heights": heights})
    grid = GRID.copy()
    grid[7] = grid[7].replace("=", "~")
    with pytest.raises(WorldError, match="land or bridge"):
        validate({**WORLD, "map": grid})


def test_opening_sheet_and_route(tmp_path):
    from PIL import Image

    from turntable.build import analyze

    shots = [
        {"x": x, "z": 7, "lens": lens, "frames": 12} for x, lens in ((7, 2), (6, 1), (8, 0), (6, 0))
    ]
    grid = GRID.copy()
    grid[7] = "~~*==@*=>~~~~~~"
    w = validate({**WORLD, "map": grid, "camera": "perspective", "cinema": {"shots": shots}})
    summary = analyze(w)
    assert summary["guide_target"] == [2, 7]
    assert sorted(summary["replay_pickups"]) == [[2, 7], [6, 7]]
    folder = tmp_path / "short"
    build(w, folder, verify=True)
    with Image.open(folder / "test/shots.png") as im:
        assert im.size == (960, 576)
        assert im.crop((0, 288, 320, 576)).getcolors(1) is None


def test_guide_vs_replay():
    from turntable.build import analyze

    grid = GRID.copy()
    grid[7] = "~~*>==@*~~~~~~~"
    w = validate({**WORLD, "map": grid})
    assert analyze(w)["guide_target"] == [2, 7]
    assert analyze(w)["replay_pickups"] == [[7, 7], [2, 7]]
