"""Portable launcher, including a fresh checkout with spaces in its path."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run(folder, script, *args, check=True):
    return subprocess.run(
        [sys.executable, "-I", "-B", script, *args],
        cwd=folder,
        capture_output=True,
        text=True,
        check=check,
    )


def test_demo_and_remix(tmp_path):
    source = tmp_path / "Unzipped kit"
    run(tmp_path, ROOT / "tools/ai_kit.py", "dist")
    with ZipFile(next((tmp_path / "dist").glob("*.zip"))) as archive:
        archive.extractall(source)
    script = next(source.glob("*/make.py"))
    for demo in ("castle", "salvage"):
        result = run(tmp_path, script, "demo", demo)
        report = json.loads(result.stdout)
        first = Path(report["folder"])
        assert report["gameplay"]["won"]
        assert report["sha256"] == hashlib.sha256(Path(report["rom"]).read_bytes()).hexdigest()
        for name in ("game.gbc", "test/proof.png", "adventure.json"):
            assert (first / name).is_file() and str(first / name) in result.stderr
        assert " play " in result.stderr
    # Edit the final demo. Reusing its title must leave the original intact.
    project = first / "adventure.json"
    original = project.read_bytes()
    doc = json.loads(original)
    doc["quests"][0]["rain"] = not doc["quests"][0].get("rain", False)
    copy = tmp_path / "My game.JSON"
    copy.write_text(json.dumps(doc), encoding="utf-8-sig")
    remix = json.loads(run(tmp_path, script, copy).stdout)
    assert remix["gameplay"]["won"] and remix["sha256"] != report["sha256"]
    assert Path(remix["folder"]) != first
    assert project.read_bytes() == original
    assert json.loads((Path(remix["folder"]) / "adventure.json").read_text()) == doc

    # Exercise the entire league from the unzipped root, without an installed CLI.
    def league(*args):
        return json.loads(run(script.parent, script, "league", *args).stdout)

    league("new", "trial", first, "--focus", "Which makes the ship easier to spot?")
    pending = league("round", "trial", remix["folder"])
    packet = Path(pending["packet"])
    assert (packet / "A.gif").is_file() and (packet / "B.gif").is_file()
    assert not (packet / "private.json").exists()
    vote = league("vote", "trial", "--a", "3", "--b", "3", "--reason", "Fixture tie")
    assert vote["winner"] == "tie"
    assert league("status", "trial")["incumbent"]["sha256"] == report["sha256"]


@pytest.mark.parametrize(
    "args,content,hint",
    [
        (["demo"], None, "demo castle"),
        (["demo", "cassle"], None, "demo salvage"),
        (["missing.json"], None, "Check the path"),
        (["bad.json"], "{", "line 1"),
        (["bad.json"], '{"worlds":[]}', "worlds and quests"),
        (["bad.json"], '{"worlds":[],"quests":[]}', "matching quest"),
        (["bad.json"], '{"title":"SEA","title":"AIR"}', "Duplicate field"),
        (["bad.json"], '{"worlds":[{"title":"../oops"}],"quests":[{}]}', "Title"),
        (["bad.json"], "{}", "Title"),
    ],
)
def test_quick_errors(tmp_path, args, content, hint):
    if content:
        (tmp_path / args[0]).write_text(content)
    result = run(tmp_path, ROOT / "make.py", *args, check=False)
    assert result.returncode and hint in result.stderr
    assert "Traceback" not in result.stderr
    assert not (tmp_path / "Games").exists()
