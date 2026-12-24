import json
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from turntable.clips import LAYOUTS, clips
from turntable.handoff import deploy_check, playtest
from turntable.world import validate

TINY = validate(
    {"title": "PATH", "map": ["~" * 15] * 7 + ["~~~~@*=>~~~~~~~"] + ["~" * 15] * 7, "views": 16}
)


def test_preflight_protects_save(tmp_path):
    folder = tmp_path / "trial"
    result = playtest(TINY, folder)
    assert result["won"] and result["restarted"] and result["guide_won"]
    save = folder / "game.gbc.ram"
    save.write_bytes(b"keep")
    ready = deploy_check(folder)
    assert ready["rom_ready"] and ready["confirmation_required"]
    assert not ready["written"] and not ready["hardware_checked"]
    assert ready["local_saves_untouched"] == [save.name] and save.read_bytes() == b"keep"
    assert ready["expectedSha256"] == result["sha256"]
    path = folder / "game.gbc"
    data = bytearray(path.read_bytes())
    data[0x149] = 2
    path.write_bytes(data)
    with pytest.raises(ValueError, match="without battery"):
        deploy_check(folder)
    with pytest.raises(ValueError, match="ROM has changed"):
        clips(folder, tmp_path / "bad")
    assert save.read_bytes() == b"keep"


@pytest.mark.skipif(
    not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="Optional FFmpeg"
)
def test_three_clips(tmp_path):
    folder = tmp_path / "trial"
    playtest(TINY, folder)
    dest = tmp_path / "movies"
    info = clips(folder, dest)
    assert info["repeats_short_capture"] and len(info["movies"]) == 3
    for name, (width, height, _) in LAYOUTS.items():
        path = dest / f"{name}.mp4"
        report = json.loads(
            subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", path])
        )
        streams = {stream["codec_type"]: stream for stream in report["streams"]}
        video = streams["video"]
        assert video["codec_name"] == "h264" and int(video["nb_frames"]) == 900
        assert streams["audio"]["codec_name"] == "aac"
        assert all(abs(float(s["duration"]) - 15) < 0.01 for s in streams.values())
        assert (video["width"], video["height"]) == (width, height)
        with Image.open(path.with_suffix(".png")) as frame:
            assert frame.size == (width, height)
        pcm = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-xerror",
                "-i",
                path,
                "-map",
                "0:v",
                "-f",
                "null",
                "-",
                "-map",
                "0:a",
                "-f",
                "s16le",
                "pipe:1",
            ]
        )
        assert np.max(np.abs(np.frombuffer(pcm, dtype="<i2"))) > 100
