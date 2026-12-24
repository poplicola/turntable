"""A whole sandbar opens at one bearing. Players turn on the banks."""

import json
import shutil
import subprocess
from pathlib import Path

import jsonschema
import pytest

from turntable import cartridge, cinema, kernel, music
from turntable.build import analyze
from turntable.server import edit
from turntable.world import WorldError, directions, encoded_heights, route, validate

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def spit():
    # Start, three tidal tiles, one pickup, one independently rotating bridge, exit.
    return {
        "title": "SHOAL RUN",
        "map": ["~" * 15] * 7 + ["~~@.===.*.+.>~~"] + ["~" * 15] * 7,
        "bridges": [{"x": 10, "z": 7, "bearing": 0}],
        "tides": [{"x": x, "z": 7, "bearing": 1} for x in (4, 5, 6)],
    }


@pytest.mark.parametrize("bearing", range(4))
@pytest.mark.parametrize("rule", ["gather", "sequence", "ferry"])
def test_one_turn_opens_entire_bank(spit, bearing, rule):
    for entry in spit["tides"]:
        entry["bearing"] = bearing
    w = validate({**spit, "rule": rule})
    jsonschema.validate(w, json.loads((ROOT / "docs/world.schema.json").read_text()))
    assert analyze(w)["tidal_tiles"] == 3
    assert analyze(w)["rotating_bridges"] == 1
    assert [p["cell"] for p in route(w)] == list(range(108, 118))
    assert directions(w, 117)[107:117] == [0] * 10
    assert directions(w, 107)[108:118] == [2] * 10
    table = encoded_heights(w)
    assert table[109:112] == [4 + bearing] * 3
    assert table[115] == 4
    assert kernel.configuration(w)[38:263] == bytes(table)
    assert f"heights[225]={{{cartridge.array(table)}}}" in cartridge.header(w)


def test_land_only_on_solid_ground(spit):
    w = validate({**spit, "camera": "perspective", "cinema": {"flight": 0}})
    assert cinema.program(w, [])[12 + 108 : 12 + 113] == bytes([2, 0, 0, 0, 2])
    cleared = edit(w, [], {"tides": []})
    assert cinema.program(cleared, [])[12 + 108 : 12 + 113] == bytes([2] * 5)
    assert edit(cleared, [], {"tides": w["tides"]}) == w


@pytest.mark.parametrize(
    "change",
    [
        {"tides": None},
        {"tides": [None]},
        {"tides": [{"x": 4, "z": 7}]},
        {"tides": [{"x": True, "z": 7, "bearing": 0}]},
        {"tides": [{"x": 4, "z": 7, "bearing": False}]},
        {"tides": [{"x": 4, "z": 7, "bearing": 4}]},
        {"tides": [{"x": 4, "z": 7, "bearing": 0, "other": 0}]},
        {"tides": [{"x": 4, "z": -8, "bearing": 1}]},
        {"tides": [{"x": 3, "z": 7, "bearing": 1}]},
        {"tides": [{"x": 4, "z": 7, "bearing": 1}] * 2},
        {"tides": [{"x": 4, "z": 7, "bearing": 1}] * 17},
        {"tides": [{"x": 4, "z": 7, "bearing": 1}, {"x": 6, "z": 7, "bearing": 0}]},
        {"patrol": [[3, 7], [5, 7]], "camera": "perspective", "cinema": {}},
        {"heights": ["0" * 15] * 7 + ["000010000000000"] + ["0" * 15] * 7},
    ],
)
def test_invalid_tides(spit, change):
    with pytest.raises(WorldError, match="(?i)tide"):
        validate({**spit, **change})


def test_landing_before_gate(spit):
    spit["map"][7] = "~~@.===.*=+.>~~"
    spit["tides"].append({"x": 9, "z": 7, "bearing": 1})
    with pytest.raises(WorldError, match="landing"):
        validate(spit)


def test_keep_lower_road_clear(spit):
    spit.update(camera="perspective", crossings=[{"x": 5, "z": 7, "axis": "z"}])
    spit["map"][6] = spit["map"][8] = "~~~~~=~~~~~~~~~"
    spit["heights"] = ["0" * 15] * 15
    spit["heights"][6] = spit["heights"][8] = "000002000000000"
    for x in (4, 5, 6):
        with pytest.raises(WorldError, match="landing"):
            validate({**spit, "tides": [{"x": x, "z": 7, "bearing": 1}]})


@pytest.mark.skipif(not shutil.which("node"), reason="Node required for browser export parity")
def test_browser_tides_and_flight(spit):
    worlds = [
        validate(spit),
        validate({**spit, "camera": "perspective", "terrain": "rolling", "cinema": {"flight": 0}}),
    ]
    script = """
    require('./turntable/export.js')
    const assert=require('node:assert/strict'),cores=require('./turntable/kernels.json')
    const {worlds,songbook}=JSON.parse(require('fs').readFileSync(0,'utf8'))
    Object.assign(cores,{songbook,notice:''})
    for(const w of worlds){
      for(const obj of [w,{...w,map:[...w.map.join('')],heights:[...w.heights.join('')]}]){
        assert.equal(TTCross.issue(obj),'')
        const first=w.tides[0]
        for(const tides of [null,[null],Array(17).fill(first),[first,first],
          [first,{...first,x:5,bearing:0}],[{...first,x:3}],[{...first,bearing:false}],
          [{...first,z:20}],[{...first,foo:0}]])assert.ok(TTCross.issue({...obj,tides}))
        assert.match(TTCross.issue({...obj,patrol:[[3,7],[5,7]]}),/patrol/)
        assert.match(TTCross.issue({...obj,crossings:[{x:5,z:7,axis:'z'}]}),/landing/)
        assert.match(TTCross.issue({...obj,bridges:[{x:7,z:7,bearing:2}]}),/landing/)
        assert.equal(TTCross.paths(obj,107).get(117),116)
      }
      const pages=TTExport.lenses(w).map(()=>new Uint8Array(6371))
      const {configuration,film}=TTExport.encode(w,cores,pages)
      process.stdout.write(configuration)
      if(film)process.stdout.write(film)
    }
    """
    output = subprocess.check_output(
        ["node", "-e", script],
        cwd=ROOT,
        input=json.dumps({"worlds": worlds, "songbook": music.songbook()}).encode(),
    )
    expected = b"".join(kernel.configuration(w) for w in worlds) + cinema.program(worlds[1], [])
    assert output == expected
