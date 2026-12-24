"""Seeded starters exercise the normal world format and controller routes."""

import asyncio
import hashlib
import json

import pytest

from turntable.__main__ import parser, run
from turntable.build import analyze
from turntable.create import LAYOUTS, generate
from turntable.server import make_server
from turntable.world import WorldError, cells, load


def test_implicit_and_explicit_river_preserve_original_starters():
    worlds = []
    for count in range(1, 6):
        for seed in range(16):
            w = generate(seed, count=count)
            assert generate(seed, count=count, layout="river") == w
            worlds.append(w)
    # Captured from the legacy generator, including titles and default fields.
    digest = hashlib.sha256(json.dumps(worlds, sort_keys=True).encode()).hexdigest()
    assert digest == "4520064123fc01ebba7e97c48ddfac396569a4fde9ab4ebe79d82fbbb22da760"


@pytest.mark.parametrize("layout", ["crater", "causeways"])
@pytest.mark.parametrize("count", range(1, 6))
def test_connected_starters(layout, count):
    coasts = set()
    for seed in range(-3, 17):
        args = {"layout": layout, "count": count, "rule": ("sequence", "ferry", "gather")[seed % 3]}
        w = generate(seed, **args)
        assert w == generate(seed, **args)
        assert "layout" not in w
        assert w["cinema"]["flight"] == 1
        report = analyze(w)
        assert report["reachable"] == report["walkable"]
        assert report["items"] == count and report["shortest_steps"] > 0
        coasts.add(tuple(c == "~" for c in cells(w)))
        if layout == "crater":
            assert w["map"][7][4:11] == "~~~~~~~"
            assert "+" not in cells(w) and report["relief"] == 3
        else:
            assert cells(w).count("+") >= 4
            assert w["map"][7].count("+") == 2
            assert sum(row[7] == "+" for row in w["map"]) == 2
    assert len(coasts) >= 8


@pytest.mark.parametrize("layout", LAYOUTS)
def test_cli_and_mcp_match_generator(tmp_path, layout):
    output = tmp_path / "isle.json"
    run(parser().parse_args(["new", str(output), "--seed", "0", "--layout", layout]))
    assert load(output) == generate(0, layout=layout)
    pytest.importorskip("mcp")
    server = make_server(tmp_path)
    reply = asyncio.run(server.call_tool("create_world", {"layout": layout, "seed": 0}))
    assert json.loads(reply[0].text) == load(output)


def test_layout_requires_seed_and_valid_name():
    with pytest.raises(ValueError, match="requires --seed"):
        run(parser().parse_args(["new", "--layout", "causeways"]))
    with pytest.raises(WorldError, match="layout"):
        generate(0, layout="delta")
