"""Projection changes, optional camera features and cartridge compatibility."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from turntable import cinema
from turntable.build import analyze, build
from turntable.cartridge import BANK
from turntable.create import example
from turntable.lcd import follow
from turntable.pad import play_inputs
from turntable.playtest import Controller
from turntable.server import edit
from turntable.world import WorldError, validate

ROOT = Path(__file__).resolve().parents[1]


def shot(lens=2, frames=145):
    return {"x": 4, "z": 10, "lens": lens, "frames": frames}


@pytest.mark.parametrize(
    "bad",
    [
        False,
        None,
        {"zoom": 1},
        {"flight": True},
        {"flight": 4},
        {"flight": -1},
        {"extra": 0},
        {"orbit": True},
        {"orbit": 1},
        {"shots": [], "orbit": True},
        {"orbit": True, "shots": [shot(frames=128)]},
        {"orbit": True, "shots": [shot(lens=1)]},
        {"shots": [shot()] * 9},
        {"shots": [shot(lens=3)]},
        {"shots": [shot(frames=241)]},
        {"shots": [shot(frames=11)]},
        {"shots": [{**shot(), "x": 15}]},
        {"shots": [{**shot(), "z": 1.5}]},
        {"shots": [{**shot(), "x": False}]},
        {"shots": [{**shot(), "speed": 7}]},
        {"shots": [{"x": 0}]},
    ],
)
def test_invalid_cinema(bad):
    with pytest.raises(WorldError):
        validate({**example("lighthouse"), "cinema": bad})


@pytest.mark.parametrize("n", [16, 32, 64])
def test_camera_layout(n):
    w = example("lighthouse")
    w["views"] = n
    standard = edit(w, [], {"cinema": None})
    assert "cinema" not in standard
    assert analyze(standard)["estimated_rom_bytes"] == 2 * n * BANK
    assert analyze(w)["estimated_rom_bytes"] == (256 if n == 64 else 128) * BANK
    assert len(set(cinema.lenses(w))) == n * 3 + 24
    with pytest.raises(WorldError, match="perspective"):
        validate({**w, "camera": "orthographic"})
    # The worst-case script fits and never skips a transition page.
    w["cinema"]["shots"] = [shot(2 if i % 2 == 0 else 0, 240) for i in range(8)]
    w = validate(w)
    payloads = [bytes(6371)] * (3 * n + 24)
    data = cinema.program(w, payloads)
    assert len(data) == cinema.SIZE
    path = cinema.track(w, payloads)
    assert len(path) == (240 * 8 + cinema.RETURN) * 3
    assert data[cinema.TRACK : cinema.TRACK + len(path)] == path
    assert set(path[::3]) == set(range(8 + n))
    assert all(x <= 96 for x in path[1::3] + path[2::3])
    assert path[-3] == 0
    assert all(abs(min(a, 8) - min(b, 8)) <= 1 for a, b in zip(path[::3], path[3::3]))


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for JS parity")
def test_script_parity():
    w = example("lighthouse")
    w["cinema"]["shots"] = [
        shot(2, 129),
        {"x": 2, "z": 0, "lens": 0, "frames": 12},
        shot(1, 13),
        shot(2, 240),
    ]
    script = """
    require('./turntable/export.js')
    const w=JSON.parse(process.argv[1])
    const pages=TTExport.lenses(w).map((_,i)=>Uint8Array.from({length:6371},(v,j)=>(i*11+j)%225))
    process.stdout.write(Buffer.from(TTExport.track(w,pages)))
    """
    pages = [bytes((i * 11 + j) % 225 for j in range(6371)) for i, _ in enumerate(cinema.lenses(w))]
    result = subprocess.check_output(["node", "-e", script, json.dumps(w)], cwd=ROOT)
    assert cinema.track(w, pages) == result


def test_cinematic_game(tmp_path):
    folder = tmp_path / "game"
    w = example("lighthouse")
    w["views"] = 16
    report = build(w, folder, verify=True)
    qa = report["gameplay"]
    assert qa["camera"]["zoom"] and qa["camera"]["landed"]
    assert qa["camera"]["opening_views"] == 33
    assert abs(qa["camera"]["opening_frames"] - qa["camera"]["opening_ticks"]) < 4
    assert qa["won"] and qa["restarted"]
    assert {"flight", "overview"} <= set(qa["checkpoints"])
    assert follow(folder / "game.gbc", tmp_path / "guide", 3)["won"]
    for i, key in enumerate(("a", "b", "start")):
        point = play_inputs(folder, ["start", key, "b up"], tmp_path / f"skip{i}")
        assert point["scene"] == "play" and point["angle"] == 0 and point["lens"] == 1
    point = play_inputs(
        folder, ["b right", "b up", "b left", "a"], tmp_path / "land", checkpoint="flight"
    )
    assert point["angle"] == 0 and not point["flying"] and point["lens"] == 0
    # Holding the title button through the first shot can't skip it.
    r = Controller(folder / "game.gbc")
    try:
        r.act(180)
        r.act(70, "start")
        assert r.m[0xC500] == 4 and r.m[0xC514] != 0
    finally:
        r.stop()


def test_manual_camera_off(tmp_path):
    folder = tmp_path / "locked"
    w = example("lighthouse")
    w.update(views=16, cinema={"zoom": False})
    game = build(w, folder, verify=True)
    assert game["gameplay"]["camera"] == {}
    point = play_inputs(folder, ["start", "b up", "b a"], tmp_path / "testing")
    assert point["scene"] == "play" and not point["flying"] and point["lens"] == 0
