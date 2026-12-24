"""Read the actual encoded game clip, including both media streams."""

import itertools
import json
import shutil
import subprocess

import pytest

from turntable.build import build
from turntable.create import example
from turntable.movie import HIGHLIGHT, edit_ranges, movie, plan, recording


def test_short_chapter_can_lend_frames(tmp_path):
    order = []
    offset = 0
    for i, length in enumerate([550, 1200, 1400, 510], 1):
        folder = tmp_path / f"island-{i}" / "test"
        folder.mkdir(parents=True)
        marks = {"spawn": {"frame": 210}, "won": {"frame": length - 84}, "pickup-1": {"frame": 330}}
        (folder / "checkpoints.json").write_text(json.dumps({"points": marks}))
        offset += length
        order.append({"end_frame": offset})
    segments = plan(tmp_path, {"chapters": order}, offset, False)
    assert sum(b - a + 1 for a, b in segments) == HIGHLIGHT
    assert all(0 < a <= b <= offset for a, b in segments)
    assert all(a[1] < b[0] for a, b in itertools.pairwise(segments))
    assert plan(tmp_path, {}, offset, True) == [(121, offset)]


def test_journey_shows_one_bridge_and_keeps_other_flights(tmp_path):
    order = []
    for i in range(3):
        folder = tmp_path / f"island-{i + 1}" / "test"
        folder.mkdir(parents=True)
        marks = {"spawn": 480, "won": 1240, "flight": 920, "bridge-1": 850}
        points = {k: {"frame": v} for k, v in marks.items()}
        (folder / "checkpoints.json").write_text(json.dumps({"points": points}))
        order.append({"end_frame": (i + 1) * 1324})
    spans = plan(tmp_path, {"chapters": order}, 3972, False)
    assert len(spans) == 5
    assert spans[0][0] == 121
    assert spans[1][0] <= 920 < spans[1][1]
    assert spans[2][0] < 1324 + 850 < spans[2][1]
    assert spans[4][0] < 2648 + 920 < spans[4][1]
    assert sum(b - a + 1 for a, b in spans) == HIGHLIGHT
    assert all(a[1] < b[0] for a, b in itertools.pairwise(spans))


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="Optional FFmpeg"
)
def test_movie_writes_new_capture(tmp_path):
    folder = tmp_path / "test recording"
    report = build(example("lighthouse"), folder, verify=True)
    out = tmp_path / "beacon isle.mp4"
    result = movie(folder, out)
    assert result["rom_sha256"] == report["rom"]["sha256"]
    assert result["frames"] == HIGHLIGHT and result["audio_peak"] > 0
    data = json.loads(
        subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", out])
    )
    streams = {s["codec_type"]: s for s in data["streams"]}
    assert streams["video"]["codec_name"] == "h264"
    assert streams["audio"]["codec_name"] == "aac"
    assert (streams["video"]["width"], streams["video"]["height"]) == (960, 864)
    for s in streams.values():
        assert 14.95 < float(s["duration"]) <= 15.05
    from turntable.pad import play_inputs

    session = tmp_path / "steer"
    play_inputs(folder, ["start", "a", "b right"], session)
    custom = movie(
        folder, tmp_path / "turn.mp4", buttons=session / "buttons.json", cuts=[(140, 180), (190, 220)]
    )
    assert custom["frames"] == 72 and custom["audio_peak"] > 0
    with pytest.raises(FileExistsError):
        movie(folder, out)
    with (folder / "game.gbc").open("ab") as f:
        f.write(b"changed")
    with pytest.raises(ValueError, match="ROM has changed"):
        movie(folder, tmp_path / "should not exist.mp4")


@pytest.mark.parametrize(
    "cuts", [[(120, 181)], [(135, 130)], [(122, 180), (180, 300)], [(121, 1017)], [(899, 1101)]]
)
def test_unsafe_cuts(cuts):
    with pytest.raises(ValueError):
        edit_ranges(cuts, 1100)


@pytest.mark.parametrize(
    "bad",
    [
        None,
        {},
        [],
        ["a"],
        [{"buttons": "left right", "frames": 180}],
        [{"buttons": "aa", "frames": 180}],
        [{"buttons": "", "frames": True}],
        [{"buttons": "", "frames": -1}],
        [{"buttons": "a", "frames": 500001}],
    ],
)
def test_invalid_recording(tmp_path, bad):
    file = tmp_path / "input.json"
    file.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        recording(file, "expected")


def test_cannot_use_another_games_pad_session(tmp_path):
    file = tmp_path / "buttons.json"
    file.write_text(json.dumps([{"buttons": "", "frames": 180}]))
    (tmp_path / "result.json").write_text(json.dumps({"sha256": "unrelated"}))
    with pytest.raises(ValueError, match="different ROM"):
        recording(file, "expected")
