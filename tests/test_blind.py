import json
import subprocess

import pytest
from PIL import Image

from turntable.blind import blind, vote
from turntable.build import dump
from turntable.create import generate


def test_blind_rebuild_and_replay(tmp_path):
    sources = [tmp_path / name for name in ("red.json", "blue.json")]
    for seed, source in enumerate(sources, 24):
        dump(source, {**generate(seed), "views": 16, "title": source.stem.upper()})
    folder = tmp_path / "one"
    info = blind(*sources, folder, "Which pickup reads better?")
    assert "candidates" not in info
    packet = folder / "judge"
    assert "RED" not in (packet / "brief.json").read_text()
    assert "BLUE" not in (packet / "brief.json").read_text()
    for label in "AB":
        with Image.open(packet / f"{label}.gif") as gif:
            assert gif.n_frames > 10 and gif.size == (160, 144)
        with (
            Image.open(packet / f"{label}-spawn.png") as capture,
            Image.open(folder / label / "test/spawn.png") as expected,
        ):
            assert capture.tobytes() == expected.tobytes()
    with pytest.raises(ValueError):
        vote(folder, 0, 4, "Bad score", "human")
    result = vote(folder, 2, 4, "More contrast at the pickup", "human")
    assert result["winner"] == "B"
    assert {e["title"] for e in result["candidates"].values()} == {"RED", "BLUE"}
    with pytest.raises(FileExistsError):
        vote(folder, 4, 2, "Second vote", "ai")
    pair = [folder / "A", folder / "B"]
    second = tmp_path / "two"
    with pytest.raises(ValueError, match="frame budget"):
        blind(*pair, second, "Try again", frames=5)
    assert not second.exists()
    blind(*pair, second, "Try again")
    (second / "judge/brief.json").write_text("{}")
    with pytest.raises(ValueError, match="changed"):
        vote(second, 4, 3, "Changed", "ai")
    (pair[0] / "world.json").write_text(json.dumps({}))
    with pytest.raises(ValueError, match="changed"):
        blind(*pair, tmp_path / "three", "Again")


def test_round_limits(tmp_path, monkeypatch):
    def timeout(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", timeout)
    out = tmp_path / "round"
    with pytest.raises(ValueError, match="exceeded"):
        blind("one", "two", out, "Readability", seconds=2)
    assert not out.exists()
