"""Keep a usable offline build after a failed repair."""

import importlib.util
from pathlib import Path

import pytest


@pytest.mark.parametrize("problem", ["offline", "interrupted", "import", "success"])
def test_repair(tmp_path, monkeypatch, problem):
    loader = importlib.util.spec_from_file_location(
        "kit", Path(__file__).resolve().parents[1] / "make.py"
    )
    kit = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(kit)
    monkeypatch.setattr(kit, "ROOT", tmp_path)
    monkeypatch.setattr(kit.sys, "argv", ["make.py", "repair"])
    monkeypatch.delenv("TURNTABLE_BOOTSTRAP", raising=False)
    home = tmp_path / ".turntable-env"
    home.mkdir()
    (home / "build").write_text("previous")

    def install(folder, compatible):
        folder.mkdir()
        (folder / "build").write_text("attempt")
        if problem == "offline":
            raise RuntimeError("offline")
        if problem == "interrupted":
            raise KeyboardInterrupt
        return int(problem == "import")

    monkeypatch.setattr(kit, "run_local", install)
    with pytest.raises(
        {"offline": RuntimeError, "interrupted": KeyboardInterrupt}.get(problem, SystemExit)
    ):
        kit.launch()
    assert (home / "build").read_text() == ("attempt" if problem == "success" else "previous")
    assert sorted(p.read_text() for p in tmp_path.glob(".turntable-env*/build")) == [
        "attempt",
        "previous",
    ]
