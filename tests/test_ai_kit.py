import hashlib
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

from PIL import Image


def test_ai_kit_standalone(tmp_path):
    script = Path(__file__).resolve().parents[1] / "tools/ai_kit.py"
    out = tmp_path / "release"
    subprocess.run([sys.executable, "-I", "-B", script, out], check=True)
    archive = next(out.glob("*.zip"))
    with ZipFile(archive) as z:
        z.extractall(tmp_path)
    kit = tmp_path / archive.stem
    assert {p.name for p in kit.iterdir()} == {
        "kit",
        "SKILL.md",
        "Start Here.txt",
        "make.py",
        "Turntable.html",
    }
    assert b"advPreview" in (kit / "Turntable.html").read_bytes()
    cmd = [sys.executable, "-I", "-B", kit / "make.py"]
    subprocess.run(
        [*cmd, "new", "world.json", "--seed", "24", "--title", "TIDE KEEP"], cwd=tmp_path, check=True
    )
    source = (tmp_path / "world.json").read_bytes()
    for i in (1, 2):
        subprocess.run([*cmd, "world.json"], cwd=tmp_path, check=True)
        game = tmp_path / "Games" / f"TIDE KEEP {i:02}"
        result = json.loads((game / "result.json").read_text())
        assert result["won"] and result["guide_won"] and result["restarted"]
        assert "A alone" in result["warning"]
        assert result["sha256"] == hashlib.sha256((game / "game.gbc").read_bytes()).hexdigest()
        assert all((game / name).is_file() for name in result["files"])
        with Image.open(game / "playthrough.gif") as gif:
            assert gif.n_frames > 10
    assert (tmp_path / "world.json").read_bytes() == source
    # Start without the source repo or GBDK, with a preexisting user build.
    first = tmp_path / "Games" / "DUCK POST 01"
    first.mkdir()
    (first / "game.gbc").write_bytes(b"keep me")
    subprocess.run([*cmd, "journey"], cwd=tmp_path, check=True)
    assert (first / "game.gbc").read_bytes() == b"keep me"
    trip = first.with_name("DUCK POST 02")
    report = json.loads((trip / "report.json").read_text())
    assert report["guide"]["won"] and report["guide"]["chapters"] == 3
    assert len(report["chapters"]) == 3
    assert all(c["won"] and c["lcd_checked"] for c in report["chapters"])
    with Image.open(trip / "playthrough.gif") as replay:
        assert replay.n_frames > 50
