"""Format, packaging and cartridge regressions. Run python -m pytest."""

import json
from pathlib import Path

import jsonschema
import pytest

from turntable import kernel, toolchain
from turntable.build import analyze, build, dump
from turntable.cartridge import BANK, DATA_SIZE, NOTICE, inspect_rom
from turntable.create import EXAMPLES, example, generate
from turntable.pad import normalize, play_inputs
from turntable.playtest import verify_build
from turntable.server import edit
from turntable.world import WorldError, cells, load, route, validate

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "docs/world.schema.json").read_text())


@pytest.mark.parametrize("name", EXAMPLES)
def test_examples(name):
    w = example(name)
    jsonschema.validate(w, SCHEMA)
    result = analyze(w)
    assert result["reachable"] == result["walkable"]
    assert result["shortest_steps"] > 0
    assert route(w)[-1]["cell"] == cells(w).index(">")


@pytest.mark.parametrize("rule", ["gather", "sequence", "ferry"])
def test_order(rule):
    # The first star is to the left of the second, start on the right.
    w = validate(
        {"title": "ORDER", "map": ["~" * 15, "~>*.*@~~~~~~~~~"] + ["~" * 15] * 13, "rule": rule}
    )
    expected = {"gather": 4, "sequence": 8, "ferry": 6}
    assert len(route(w)) == expected[rule]


@pytest.mark.parametrize("seed", range(25))
def test_starters(seed):
    count = 1 + seed % 5
    w = generate(seed, count=count)
    assert generate(seed, count=count) == w
    assert cells(w).count("*") == count
    assert route(w)
    assert analyze(w)["walkable"] == analyze(w)["reachable"]


@pytest.mark.parametrize(
    "key,val",
    [
        ("title", ""),
        ("title", "NO!"),
        ("title", "NOT TRIMMED "),
        ("title", "a" * 17),
        ("views", True),
        ("views", 16.0),
        ("views", 128),
        ("auto_walk", "false"),
        ("colors", {"roof": "green"}),
        ("colors", {"unknown": "#ffffff"}),
        ("map", []),
        ("map", ["~" * 15] * 15),
        ("heights", ["1" * 15] * 15),
        ("script", "none"),
        ("rule", "escape"),
    ],
)
def test_reject(key, val):
    with pytest.raises(WorldError):
        validate({**example("willow"), key: val})


def test_strict_reader(tmp_path):
    path = tmp_path / "bad.json"
    for raw in ['{"title":"ONE","title":"TWO"}', " " * 65537, "[" * 3000, "null", "true"]:
        path.write_text(raw)
        with pytest.raises(WorldError):
            load(path)


def test_editor_contract():
    before = example("willow")
    changed = edit(before, [{"x": 4, "z": 1, "tile": "T"}], {"item": "star"})
    assert before == example("willow")
    assert changed["item"] == "star"
    with pytest.raises(WorldError):
        edit(changed, [{"x": 1, "z": 0, "tile": "."}], {})
    with pytest.raises(WorldError):
        edit(changed, [{"x": True, "z": 1, "tile": "."}], {})
    with pytest.raises(WorldError, match="Unreachable"):
        validate(
            {
                "title": "CHASM",
                "map": ["~" * 15, "~@.*>~~~~~~~~~~"] + ["~" * 15] * 13,
                "heights": ["0" * 15, "000220000000000"] + ["0" * 15] * 13,
            }
        )


def test_offline(monkeypatch):
    monkeypatch.setenv("GBDK_HOME", "no-such-compiler")
    assert toolchain.status()["ready"]
    assert toolchain.status()["build_method"] == "bundled"
    assert not toolchain.status("no-such-compiler")["ready"]
    assert (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n") in NOTICE


@pytest.mark.parametrize("views", [16, 32, 64])
def test_cartridge(tmp_path, views):
    w = example("north")
    w.update(views=views, colors={"water": "#085490"})
    folder = tmp_path / "space here"
    report = build(w, folder, verify=True)
    qa = report["gameplay"]
    assert qa["won"] and qa["restarted"] and qa["checked_views"] == views * 2
    assert qa["intervals"] == {"2": 2 * views - 2}
    assert report["peak_patterns"] <= 240
    assert report["rom"]["method"] == "bundled"
    world, binary, banks = verify_build(folder)
    assert world == w and NOTICE in binary
    assert kernel.configuration(w) in binary
    assert len(binary) == 2 * views * BANK
    assert all(len(p) == DATA_SIZE for p in banks)
    with pytest.raises(ValueError, match="checksum"):
        inspect_rom(binary[:-1] + bytes([binary[-1] ^ 1]), banks)
    with pytest.raises(FileExistsError):
        build(w, folder)
    assert (folder / "game.gbc").read_bytes() == binary
    result = play_inputs(folder, ["start", "b left", "b right", "start"], tmp_path / "input")
    assert result["scene"] == "help" and result["angle"] == 0
    dump(folder / "world.json", {**world, "title": "CHANGED"})
    with pytest.raises(RuntimeError, match="world.json"):
        verify_build(folder)


@pytest.mark.parametrize(
    "actions",
    [
        ["left right"],
        ["bad"],
        [{"frames": True}],
        [{"frames": -2}],
        ["up"] * 129,
        [{"frames": 1200}] * 7,
    ],
)
def test_reject_inputs(actions):
    with pytest.raises(ValueError):
        normalize(actions)


@pytest.mark.parametrize("horizontal", [False, True])
def test_bridge_post_highlights(horizontal):
    """Bridge posts and their highlights must share the same rotation."""
    from math import cos, pi, sin
    from unittest.mock import Mock

    from turntable.render import _Scene

    for i in range(64):
        draw = Mock()
        angle = i * pi / 32
        scene = _Scene(draw, 128, 112, cos(angle), sin(angle))
        scene.bridge([not horizontal, horizontal, not horizontal, horizontal])
        posts = [
            call.args[0][1]
            for call in draw.line.call_args_list[-6:]
            if abs(call.args[0][0][1] - call.args[0][1][1]) == 3
            and call.args[0][0][0] == call.args[0][1][0]
        ]
        caps = [call.args[0] for call in draw.point.call_args_list]
        assert len(caps) == 4 and caps == posts


def test_sidecar(tmp_path):
    from turntable.playtest import test_download as replay

    out = tmp_path / "bin"
    w = example("willow")
    build(w, out)
    rom = out / "game.gbc"
    evidence = tmp_path / "proof"
    with pytest.raises(ValueError, match="Source JSON"):
        replay(rom, None, evidence)
    dump(out / "game.json", {**w, "title": "ANOTHER"})
    with pytest.raises(ValueError, match="don't match"):
        replay(rom, None, evidence)
    assert not evidence.exists()
    dump(out / "game.json", w)
    assert replay(rom, None, evidence)["won"]


def test_projection():
    from turntable.render import render

    w = example("moonfall")
    assert w["camera"] == "perspective"
    _, xy = render(w, 0)

    def span(z):
        return int(xy[15 * z + 8, 0]) - int(xy[15 * z + 7, 0])

    assert span(2) < span(7) < span(12)
    del w["camera"]
    assert validate(w)["camera"] == "orthographic"
    _, xy = render(w, 0)
    assert span(2) == span(7) == span(12)
    with pytest.raises(WorldError):
        validate({**w, "camera": "bad"})
