"""A single batteryless cartridge must retain the current island on timeout."""

import json

import pytest

from turntable.create import example
from turntable.journey import journey, prepare
from turntable.playtest import Controller
from turntable.world import WorldError, load

TINY = {
    "title": "LAST TRAIN",
    "map": ["~" * 15] * 7 + ["~~~~@*=>~~~~~~~"] + ["~" * 15] * 7,
    "views": 16,
}


@pytest.mark.parametrize("count", [0, 1, 5])
def test_cardinality(count):
    with pytest.raises(WorldError, match="two to four"):
        prepare([TINY] * count)


def test_opening_budget():
    shot = {"x": 7, "z": 5, "lens": 2, "frames": 33, "circle": "left"}
    intro = {**TINY, "camera": "perspective", "cinema": {"shots": [shot]}}
    assert prepare([intro, TINY])[0]["cinema"]["shots"][0]["frames"] == 129
    assert shot["frames"] == 33
    intro["cinema"]["shots"] = [{**shot, "frames": 224}] * 4
    assert len(prepare([TINY, intro])) == 2
    intro["cinema"]["shots"][2] = {**shot, "frames": 225}
    with pytest.raises(WorldError, match="Island 2 opening exceeds 896"):
        prepare([TINY, intro])


def test_timeout_keeps_chapter(tmp_path):
    folder = tmp_path / "pair"
    chapters = [TINY, {**TINY, "seconds": 1, "title": "LAST STOP", "music": "off", "theme": "orbit"}]
    result = journey(chapters, folder)
    assert result["views"] == 64
    assert all(c["lcd_checked"] and c["won"] for c in result["chapters"])
    assert (folder / "game.gbc").stat().st_size == 4 * 1024 * 1024
    assert load(folder / "island-1/world.json")["camera"] == "perspective"
    r = Controller(folder / "game.gbc")
    try:
        for action in json.loads((folder / "island-1/test/buttons.json").read_text()):
            r.act(action["frames"], action["buttons"])
        r.act(180)
        assert r.m[0xC500] == 0 and r.m[0xC51B] == 1
        r.act(5, "start")
        r.act(92)
        assert r.m[0xC500] == 5 and r.m[0xC51B] == 1
        r.act(5, "start")
        r.act(55)
        assert r.m[0xC500] == 0 and r.m[0xC51B] == 1
    finally:
        r.stop()
    with pytest.raises((ValueError, FileExistsError)):
        journey(chapters, folder)


def test_four_distinct_islands(tmp_path):
    folder = tmp_path / "four"
    worlds = [example("watch"), example("moonfall"), example("last-orbit"), TINY]
    report = journey(worlds, folder)
    assert [c["title"] for c in report["chapters"]] == [w["title"] for w in worlds]
    assert all(c["lcd_checked"] for c in report["chapters"])
    assert all(c["transition_frames_checked"] >= 80 for c in report["chapters"])
    assert report["views"] == 32
    assert all((folder / "test" / f"spawn-{n}.png").is_file() for n in range(1, 5))
