"""A compact direct transition must accept the same first D-pad press."""

import json
from io import BytesIO

from turntable.adventure import build
from turntable.create import generate
from turntable.playtest import Controller
from turntable.trio import repack


def test_first_step(tmp_path):
    worlds = []
    for seed, theme in enumerate(("frost", "ember", "orbit"), 322):
        world = generate(seed, theme=theme, layout="causeways")
        world.update(
            camera="perspective", item="key", auto_walk=False, cinema={"zoom": True, "flight": 0}
        )
        worlds.append(world)
    quests = [{"fastSky": True}, {"fastSky": False, "direct": True}, {"fastSky": True}]
    full, small = tmp_path / "source", tmp_path / "dense"
    build({"worlds": worlds, "quests": quests}, full)
    repack(full, small)
    steps = json.loads((small / "test/buttons.json").read_text())
    clients = [Controller(d / "game.gbc") for d in (full, small)]
    try:
        # Branch immediately before the transition in this deterministic replay.
        for row in steps:
            duration = min(row["frames"], 1048 - clients[0].frames)
            for c in clients:
                c.act(duration, row["buttons"])
            if clients[0].frames == 1048:
                break
        states = [BytesIO(), BytesIO()]
        for c, state in zip(clients, states, strict=True):
            assert not c.keys
            c.gb.save_state(state)
        cells = set()
        for edge in range(1049, 1060):
            for c, state in zip(clients, states, strict=True):
                state.seek(0)
                c.gb.load_state(state)
                for frame in range(1049, 1072):
                    c.act(1, "right" if frame == edge else "")
                assert c.m[0xC51B] == 1
            assert clients[0].m[0xC500:0xC505] == clients[1].m[0xC500:0xC505], edge
            cells.add(clients[0].m[0xC501])
        assert cells == {175, 176}
    finally:
        for c in clients:
            c.stop()
