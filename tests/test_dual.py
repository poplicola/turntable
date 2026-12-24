"""Exercise both VRAM dictionaries during sustained airborne turns."""

import json
from pathlib import Path

import pytest

from turntable.adventure import build
from turntable.cartridge import BANK
from turntable.playtest import Controller
from turntable.trio import reflow


def test_three_fast_areas(tmp_path):
    doc = json.loads((Path(__file__).parents[1] / "turntable/star-salvage.json").read_text())
    for quest in doc["quests"]:
        quest["fastSky"] = True
    folder = tmp_path / "full"
    report = build(doc, folder, verify=True)
    assert report["sky_turns"]["accelerated"] == [1, 2, 3]
    image = (folder / "game.gbc").read_bytes()
    packed, stats = reflow(image)
    assert len(packed) == 128 * BANK and b"TTDENSE2" in packed
    assert stats["banks"] <= 122 and stats["shared_patterns"] > 0
    dest = tmp_path / "compact.gbc"
    dest.write_bytes(packed)
    full, small = Controller(folder / "game.gbc"), Controller(dest)
    try:
        # Branch from the verifier's first in-flight attack.
        remaining = json.loads((folder / "test/checkpoints.json").read_text())["points"][
            "1-air-strike"
        ]["frame"]
        for row in json.loads((folder / "test/buttons.json").read_text()):
            for player in (full, small):
                player.act(min(row["frames"], remaining), row["buttons"])
            remaining -= row["frames"]
            if remaining <= 0:
                break
        for player in (full, small):
            player.act(4, "b up")
            player.act(32)
            assert player.m[0xC50F:0xC511] == [8, 1]
        for direction in ("right", "left"):
            changes = []
            previous = small.m[0xC502]
            for frame in range(104):
                for player in (full, small):
                    player.act(1, f"b {direction}" if frame < 77 else "")
                assert full.gb.screen.ndarray.tobytes() == small.gb.screen.ndarray.tobytes()
                current = small.m[0xC502]
                assert current == full.m[0xC502]
                if current != previous:
                    changes.append(frame)
                    previous = current
            assert len(changes) >= 64
            assert changes[-1] - changes[0] == len(changes) - 1
    finally:
        full.stop()
        small.stop()

    damaged = bytearray(image)
    damaged[17 * BANK + 15360] = 0
    with pytest.raises(ValueError, match="Incomplete fast sky area"):
        reflow(damaged)
