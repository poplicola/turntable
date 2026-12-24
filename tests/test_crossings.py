"""Walking on a deck and through its underpass must stay independent."""

import json
import shutil
import subprocess
from pathlib import Path

import jsonschema
import pytest

from turntable import cinema, kernel, music
from turntable.build import analyze
from turntable.create import example
from turntable.world import (
    WorldError,
    directions,
    encoded_heights,
    packed_directions,
    route,
    validate,
)


def put(rows, x, z, value):
    rows[z] = rows[z][:x] + value + rows[z][x + 1 :]


@pytest.fixture
def loop():
    # The only route takes the upper road east, descends and returns beneath it.
    grid, heights = ["~" * 15] * 15, ["0" * 15] * 15
    for x in range(4, 11):
        put(grid, x, 7, "=")
        if x != 7:
            put(heights, x, 7, "2")
    for z in range(4, 11):
        put(grid, 7, z, "=")
    for z in range(4, 7):
        put(grid, 10, z, "=")
        put(heights, 10, z, str(z - 4))
    for x in (8, 9):
        put(grid, x, 4, "=")
    put(grid, 4, 7, "@")
    put(grid, 10, 7, "*")
    put(grid, 7, 10, ">")
    return {
        "title": "DOUBLE BACK",
        "camera": "perspective",
        "map": grid,
        "heights": heights,
        "crossings": [{"x": 7, "z": 7, "axis": "x"}],
    }


@pytest.mark.parametrize("rule", ["gather", "sequence", "ferry"])
@pytest.mark.parametrize("transpose", [False, True])
def test_loop(loop, rule, transpose):
    if transpose:
        for key in ("map", "heights"):
            loop[key] = ["".join(col) for col in zip(*loop[key])]
        loop["crossings"][0]["axis"] = "z"
    w = validate({**loop, "rule": rule})
    schema = Path(__file__).resolve().parents[1] / "docs/world.schema.json"
    jsonschema.validate(w, json.loads(schema.read_text()))
    plan = route(w)
    assert [i for i, step in enumerate(plan) if step["cell"] == 112] == [2, 14]
    assert all(0 <= step["cell"] < 225 for step in plan)
    assert len(plan) == 18
    result = analyze(w)
    assert result["reachable"] == result["walkable"] == 19
    assert encoded_heights(w)[112] == 8 + transpose
    goal = plan[-1]["cell"]
    hints = directions(w, goal)
    assert len(hints) == 226
    assert (hints[112], hints[225]) == ((0, 1) if transpose else (1, 0))
    packed = packed_directions(w, goal)
    assert len(packed) == 57
    assert packed[28] & 3 == hints[112]
    assert packed[56] == 3 | (hints[225] << 2)


@pytest.fixture
def trio():
    grid = ["~" * 15] + ["~" + "." * 13 + "~"] * 13 + ["~" * 15]
    heights = ["0" * 15] + ["0" + "1" * 13 + "0"] * 13 + ["0" * 15]
    put(grid, 1, 1, "@")
    put(grid, 1, 2, "*")
    put(grid, 1, 3, ">")
    entries = []
    for x, z, axis in [(10, 10, "z"), (4, 4, "x"), (9, 4, "x")]:
        entries.append({"x": x, "z": z, "axis": axis})
        put(grid, x, z, "=")
        put(heights, x, z, "0")
        for sign in (-1, 1):
            put(heights, x + sign * (axis == "x"), z + sign * (axis == "z"), "2")
    w = validate(
        {
            "title": "TRIO",
            "camera": "perspective",
            "map": grid,
            "heights": heights,
            "crossings": entries,
        }
    )
    return w


def test_three_decks_in_input_order(trio):
    w = trio
    tags = encoded_heights(w)
    assert [tags[i] for i in (160, 64, 69)] == [9, 10, 12]
    assert directions(w, 46)[225:] == [3, 2, 2]
    assert packed_directions(w, 46)[-1] == 0b10_10_11_11


def test_no_turn_between_levels(loop):
    put(loop["map"], 9, 4, "~")
    with pytest.raises(WorldError, match="Unreachable"):
        validate(loop)


def test_flight_mask(loop):
    w = validate({**loop, "cinema": {"flight": 0}})
    mask = cinema.program(w, [])[12 : cinema.TRACK]
    assert mask[112] == 0
    assert mask[111] == mask[97] == 2


@pytest.mark.parametrize("bad", [None, False, {}, [None], [{"x": 7, "z": 7, "axis": "y"}]])
def test_invalid_entries(loop, bad):
    with pytest.raises(WorldError, match="crossing"):
        validate({**loop, "crossings": bad})


@pytest.mark.parametrize(
    "options",
    [{"camera": "orthographic"}, {"terrain": "rolling"}, {"patrol": [[7, 6], [7, 8]], "cinema": {}}],
)
def test_incompatible(loop, options):
    with pytest.raises(WorldError, match="(?i)crossing"):
        validate({**loop, **options})


@pytest.mark.parametrize("x", [7, 8])
def test_overlapping(loop, x):
    put(loop["heights"], x, 7, "0")
    loop["crossings"].append({"x": x, "z": 7, "axis": "x"})
    with pytest.raises(WorldError, match="landing between crossings"):
        validate(loop)


@pytest.mark.parametrize(
    "key,x,z,value",
    [
        ("map", 7, 7, "+"),
        ("heights", 7, 7, "1"),
        ("map", 7, 6, "~"),
        ("heights", 6, 7, "1"),
        ("heights", 7, 8, "2"),
    ],
)
def test_invalid_approach(loop, key, x, z, value):
    put(loop[key], x, z, value)
    with pytest.raises(WorldError, match="Crossing"):
        validate(loop)


def test_three_is_the_limit(loop):
    with pytest.raises(WorldError, match="up to three"):
        validate({**loop, "crossings": loop["crossings"] * 4})


def test_isolated_lower_road(loop):
    put(loop["map"], 9, 4, "~")
    put(loop["map"], 7, 10, "=")
    put(loop["map"], 10, 4, ">")
    w = validate({**loop, "cinema": {"flight": 0}})
    hints = directions(w, 70)
    assert hints[112] == 255
    assert hints[225] == 0
    mask = cinema.program(w, [])[12 : cinema.TRACK]
    assert mask[111] == 2
    assert mask[97] == 0
    assert analyze(w)["reachable"] == 10


def test_bad_slope_beyond_upper_deck(loop):
    put(loop["heights"], 10, 6, "0")
    with pytest.raises(WorldError, match=r"Steep step on a land route from \(10,7\)"):
        validate(loop)


@pytest.mark.skipif(not shutil.which("node"), reason="Node required for browser export parity")
def test_browser_paths_and_export(loop, trio):
    worlds = [
        validate({**loop, "cinema": {"flight": 0}}),
        validate({**trio, "cinema": {"flight": 1}, "patrol": [[2, 2], [6, 2]]}),
        example("watch"),
        example("moonfall"),
    ]
    script = """
    require('./turntable/export.js')
    const assert=require('node:assert/strict'),cores=require('./turntable/kernels.json')
    const {worlds,songbook}=JSON.parse(require('fs').readFileSync(0,'utf8'))
    Object.assign(cores,{songbook,notice:''})
    const w=worlds[0],flat={...w,map:[...w.map.join('')],heights:[...w.heights.join('')]}
    for(const obj of [w,flat]){
      assert.equal(TTCross.issue(obj),'')
      assert.equal(TTCross.high(obj,112),225)
      assert.equal(TTCross.high(obj,111),-1)
      assert.equal(TTCross.cell(obj,225),112)
      assert.equal(TTCross.move(obj,111,1),225)
      assert.equal(TTCross.move(obj,97,15),112)
      assert.equal(TTCross.move(obj,225,15),-1)
      assert.equal(TTCross.move(obj,112,1),-1)
      assert.equal(TTCross.paths(obj,109).get(225),111)
      assert.equal(TTCross.paths(obj,157,true).get(225),113)
      assert.equal(TTCross.paths(obj,157,true).get(112),127)
      assert.equal(TTCross.paths(obj,157,true,[97]).has(225),false)
      for(const change of [{crossings:null},{crossings:[null]},{terrain:'rolling'},
        {camera:'orthographic'},{patrol:[[7,6],[7,8]]},{crossings:[...w.crossings,...w.crossings]},
        {crossings:[{x:7,z:7,axis:'z'}]}]){
        assert.ok(TTCross.issue({...obj,...change}))
      }
    }
    for(const world of worlds){
      const pages=TTExport.lenses(world).map(()=>new Uint8Array(6371))
      const {configuration,film}=TTExport.encode(world,cores,pages)
      process.stdout.write(configuration)
      if(film)process.stdout.write(film)
    }
    """
    output = subprocess.check_output(
        ["node", "-e", script],
        cwd=Path(__file__).resolve().parents[1],
        input=json.dumps({"worlds": worlds, "songbook": music.songbook()}).encode(),
    )
    expected = bytearray()
    for w in worlds:
        expected.extend(kernel.configuration(w))
        if "cinema" in w:
            expected.extend(cinema.program(w, [bytes(6371) for _ in cinema.lenses(w)]))
    assert output == expected
