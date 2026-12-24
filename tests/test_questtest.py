"""Play and independently replay a compact Adventure cartridge."""

import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from turntable import adventure, questtest
from turntable.playtest import Controller
from turntable.world import validate

ROOM = {
    "title": "BRASS WORKS",
    "map": ["~" * 15] * 4
    + [
        "~~~.........~~~",
        "~~~.........~~~",
        "~~~...*.....~~~",
        "~~~.@......>~~~",
        "~~~.........~~~",
        "~~~.........~~~",
    ]
    + ["~" * 15] * 5,
    "camera": "perspective",
    "cinema": {},
    "item": "key",
}
HALL = {
    "title": "THE BRIDGE",
    "map": ["~" * 15] * 7 + ["~~@...+.*.>~~~~"] + ["~" * 15] * 7,
    "bridges": [{"x": 6, "z": 7, "bearing": 3}],
    "story": {
        "signals": [["ONE KEY", "GO TO THE GATE"]],
        "ending": [["HOME", "SAFE"], ["THE END", "GOOD NIGHT"]],
    },
    "item": "key",
}


def test_compact_replay(tmp_path):
    doc = {
        "worlds": [{**ROOM, "patrol": [[3, 4], [11, 4]]}, HALL],
        "quests": [
            {"keeper": [4, 8], "crate": [5, 7], "plate": [7, 8], "guard": 5, "rain": True},
            {"lift": [5, 7]},
        ],
    }
    folder = tmp_path / "cart"
    report = adventure.build(doc, folder)
    rom = folder / "game.gbc"
    result = questtest.verify(folder, doc)
    test = folder / "test"
    assert result == json.loads((test / "result.json").read_text())
    assert result["sha256"] == report["sha256"] == hashlib.sha256(rom.read_bytes()).hexdigest()
    assert result["won"] and result["chapters"][0]["hits"] == 5
    with Image.open(test / "proof.png") as proof:
        assert proof.width >= 640
        proof.verify()
    player = Controller(rom)
    try:
        for action in json.loads((test / "buttons.json").read_text()):
            player.act(action["frames"], action["buttons"])
        assert player.frames == result["frames"]
        assert player.m[0xC51B] == 1 and player.m[0xC500] == 2 and player.m[0xC50D] == 7
    finally:
        player.stop()
    with pytest.raises(RuntimeError, match="differ"):
        questtest.verify(folder, {**doc, "quests": [{}, {}]})


def test_unreachable_crate():
    with pytest.raises(RuntimeError, match="no safe walking route"):
        questtest.plan(validate(ROOM), {"crate": [3, 4], "plate": [6, 4]})


def test_air_and_ground(tmp_path):
    guard = {**ROOM, "patrol": [[3, 4], [11, 4]]}
    doc = {
        "worlds": [
            {**guard, "cinema": {"flight": 0, "shots": [{"x": 7, "z": 6, "lens": 1, "frames": 65}]}},
            guard,
            HALL,
        ],
        "quests": [
            {"guard": 5, "airbattle": True, "projectile": True},
            {"guard": 5, "projectile": True, "direct": True, "night": True},
            {"direct": True},
        ],
    }
    report = adventure.build(doc, tmp_path / "three", verify=True)
    chapters = report["gameplay"]["chapters"]
    assert [c["hits"] for c in chapters] == [5, 5, 0]
    assert [c["direct"] for c in chapters] == [False, True, True]
    assert chapters[0]["airbattle"]
    assert chapters[1]["dodges"] > 0


def test_preflight_plays_without_changing_the_folder(tmp_path):
    from turntable.handoff import deploy_check

    folder = tmp_path / "local"
    adventure.build({"worlds": [ROOM, HALL], "quests": [{}, {}]}, folder)
    (folder / "game.gbc.ram").write_bytes(b"player data")
    before = {f.name: f.read_bytes() for f in folder.iterdir()}
    ready = deploy_check(folder)
    evidence = ready["emulator_progress"]
    assert evidence["won"] and evidence["resumed_area"] == 2
    assert evidence["both_records_checked"] and evidence["invalid_save_rejected"]
    assert not ready["hardware_checked"] and not ready["written"]
    assert before == {f.name: f.read_bytes() for f in folder.iterdir()}


def test_plate_beside_lift(tmp_path):
    source = Path(__file__).resolve().parents[1] / "turntable/castle.json"
    doc = json.loads(source.read_text())
    for name in ("worlds", "quests"):
        doc[name] = doc[name][:2]
    doc["quests"][1]["plate"] = [7, 8]
    checks = adventure.build(doc, tmp_path / "near")["visual_checks"]
    assert any(c["prop"] == "plate" and c["near"] == "lift" and 0 in c["bearings"] for c in checks)
    doc["quests"][1]["lift"] = [7, 5]
    checks = adventure.build(doc, tmp_path / "far")["visual_checks"]
    assert not any(c.get("near") == "lift" for c in checks)
