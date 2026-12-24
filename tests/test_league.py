from pathlib import Path

import pytest

from turntable import league
from turntable.build import build
from turntable.create import generate


@pytest.fixture(scope="module")
def builds(tmp_path_factory):
    root = tmp_path_factory.mktemp("builds")
    folders = [root / str(seed) for seed in (24, 25, 26)]
    for folder in folders:
        build({**generate(int(folder.name)), "views": 16}, folder, verify=True)
    return folders


def test_panel_and_history(tmp_path, builds):
    seed, challenger, other = builds
    root = tmp_path / "league"
    league.new(root, seed, "Which pickup reads better?", judges=3, rounds=2)
    with pytest.raises(FileExistsError):
        league.new(root, seed, "Overwrite")
    with pytest.raises(ValueError, match="fresh"):
        league.play_round(root, seed)
    pending = league.play_round(root, challenger)
    packet = Path(pending["packet"])
    assert (packet / "A.gif").is_file() and (packet / "B.gif").is_file()
    assert "private.json" not in {p.name for p in packet.iterdir()}
    with pytest.raises(ValueError, match="pending"):
        league.play_round(root, other)
    with pytest.raises(ValueError, match="Score"):
        league.vote(root, 6, 1, "Invalid")
    first = league.vote(root, 3, 5, "B has stronger contrast", "human", "first")
    with pytest.raises(ValueError, match="already voted"):
        league.vote(root, 5, 1, "Twice", voter="FIRST")
    second = league.vote(root, 5, 3, "A has cleaner edges", voter="second")
    for response in (pending, first, second, league.status(root)["history"][0]):
        assert not {"candidates", "winner", "ballots", "counts"} & response.keys()
    result = league.vote(root, 1, 2, "B is brighter", voter="third")
    assert result["winner"] == "B" and result["counts"]["B"] == 2
    assert result["ballots"][0]["judge"] == "human"
    assert all(c["replayed"] for c in result["candidates"].values())
    sha = result["candidates"]["B"]["sha256"]
    assert league.status(root)["incumbent"]["sha256"] == sha
    with pytest.raises(ValueError, match="No pending"):
        league.vote(root, 4, 3, "Too late")
    for previous in (seed, challenger):
        with pytest.raises(ValueError, match="fresh"):
            league.play_round(root, previous)
    league.play_round(root, other)
    league.vote(root, 1, 5, "B", voter="first")
    league.vote(root, 5, 1, "A", voter="second")
    tie = league.vote(root, 3, 3, "Equal contrast", voter="third")
    assert tie["winner"] == "tie" and not tie["promoted"]
    state = league.status(root)
    assert state["incumbent"]["sha256"] == sha
    assert state["history"] == [result, tie]
    with pytest.raises(ValueError, match="Round limit"):
        league.play_round(root, seed)


def test_charges_and_deadline(tmp_path, builds, monkeypatch):
    seed, challenger, _ = builds
    total = sum(league.read(p / "report.json")["gameplay"]["frames"] for p in builds[:2])
    root = tmp_path / "league"
    league.new(root, seed, "Contrast", frames=total - 1)
    with pytest.raises(ValueError, match="frame budget"):
        league.play_round(root, challenger)
    assert not league.status(root)["history"]

    def timeout(*args):
        assert 0 < args[4] <= 90
        raise ValueError("Replay timeout")

    monkeypatch.setattr(league, "blind", timeout)
    root = tmp_path / "timeout"
    config = league.new(root, seed, "Contrast", frames=total, seconds=90)
    with pytest.raises(ValueError, match="Replay timeout"):
        league.play_round(root, challenger)
    status = league.status(root)
    assert status["frames_left"] == 0 and status["rounds_left"] == 2
    assert status["history"][0]["failure"] == "Replay timeout"
    assert status["incumbent"] == config["incumbent"]
    monkeypatch.setattr(league.time, "time", lambda: config["deadline"])
    with pytest.raises(ValueError, match="deadline"):
        league.play_round(root, challenger)


def test_single_vote_integrity(tmp_path, builds, monkeypatch):
    seed, challenger, _ = builds
    root = tmp_path / "league"
    config = league.new(root, seed, "Which is clearer?")
    packet = Path(league.play_round(root, challenger)["packet"])
    with monkeypatch.context() as clock:
        clock.setattr(league.time, "time", lambda: config["deadline"])
        with pytest.raises(ValueError, match="deadline"):
            league.vote(root, 2, 4, "B")
    brief = packet / "brief.json"
    original = brief.read_bytes()
    brief.write_text("{}")
    with pytest.raises(ValueError, match="packet changed"):
        league.vote(root, 2, 4, "B")
    brief.write_bytes(original)
    assert league.vote(root, 3, 4, "Stronger contrast")["winner"] == "B"
    mapping = packet.parent / "private.json"
    mapping.write_bytes(mapping.read_bytes() + b" ")
    with pytest.raises(ValueError, match="records changed"):
        league.status(root)
