"""Build a game from JSON, play it twice and save a replay. No global install."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KIT = ROOT if (ROOT / "turntable").is_dir() else ROOT / "kit"
REQUIREMENTS = ("numpy>=2,<3", "Pillow>=11,<14", "pyboy>=2.9.1,<3")


def launch():
    # Use an existing compatible interpreter when the engine dependencies are available.
    compatible = sys.version_info[:2] >= (3, 11)
    preparing = sys.argv[1:] == ["prepare"]
    if compatible and (not preparing or os.environ.get("TURNTABLE_BOOTSTRAP") == "1"):
        from importlib.metadata import PackageNotFoundError, version

        try:
            if (
                version("numpy").split(".")[0] == "2"
                and 11 <= int(version("Pillow").split(".")[0]) < 14
                and (2, 9, 1) <= tuple(int(x) for x in version("pyboy").split(".")) < (3,)
            ):
                return
        except (PackageNotFoundError, ValueError):
            pass
    if os.environ.get("TURNTABLE_BOOTSTRAP") == "1":
        raise RuntimeError("Missing game tools. Check access to Python packages and retry.")
    env = ROOT / ".turntable-env"
    py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    ready = env / "ready"
    if env.is_symlink() or (env.exists() and not (env / "pyvenv.cfg").is_file()):
        raise RuntimeError(f"Cannot use {env}. Try a fresh copy of the kit.")
    if not ready.is_file() or not py.is_file():
        uv = shutil.which("uv")
        settings = dict(os.environ)
        if uv:
            # Avoid shared cache locks in an agent's workspace sandbox.
            settings["UV_PYTHON_INSTALL_DIR"] = str(ROOT / ".turntable-python")
            base = [uv, "--no-config", "--no-cache"]
            create = [*base, "venv", "--no-project", "--python", "3.12", str(env)]
            install = [*base, "pip", "install", "--python", str(py)]
        elif compatible:
            create = [sys.executable, "-m", "venv", str(env)]
            install = [
                str(py),
                "-m",
                "pip",
                "install",
                "--no-cache-dir",
                "--disable-pip-version-check",
            ]
        else:
            raise RuntimeError("Run with Python 3.11 or newer, or install uv and retry.")
        try:
            if not py.is_file():
                if env.exists():
                    raise RuntimeError(
                        f"Incomplete environment at {env}. Use a fresh copy of the kit."
                    )
                subprocess.run(create, check=True, env=settings, stdout=sys.stderr)
            subprocess.run(
                [*install, "--only-binary=:all:", *REQUIREMENTS],
                check=True,
                env=settings,
                stdout=sys.stderr,
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError(
                "Setup needs internet access once. In this folder run python3 make.py prepare "
                "in a connected terminal, then retry. On Windows use x64 Python 3.12."
            ) from exc
        ready.touch()
    raise SystemExit(
        subprocess.call(
            [str(py), "-I", "-B", str(Path(__file__).resolve()), *sys.argv[1:]],
            env={**os.environ, "TURNTABLE_BOOTSTRAP": "1"},
        )
    )


def replay(folder):
    """Sample the verified controller recording at ten images per second."""
    from turntable.playtest import Controller

    tape = json.loads((folder / "test/buttons.json").read_text())
    r = Controller(folder / "game.gbc")
    frames = []
    try:
        for action in tape:
            remaining = action["frames"]
            while remaining:
                n = min(6 - r.frames % 6, remaining)
                r.act(n, action["buttons"])
                remaining -= n
                if r.frames >= 120 and r.frames % 6 == 0:
                    frames.append(r.snap())
        if r.m[0xC500] != 0:
            raise RuntimeError("Replay did not return to the title")
    finally:
        r.stop()
    frames[0].save(
        folder / "playthrough.gif",
        save_all=True,
        append_images=frames[1:],
        duration=100,
        loop=0,
        optimize=False,
    )


def a_only(rom):
    """An accessibility shortcut can accidentally solve an entire adventure."""
    from turntable.playtest import Controller

    r = Controller(rom)
    try:
        r.act(180)
        for _ in range(140):
            r.act(25, "a")
            r.act(5)
            if r.m[0xC500] == 2:
                return True
        return False
    finally:
        r.stop()


def make(source):
    from turntable.build import build, dump, pickup_plan
    from turntable.create import example
    from turntable.lcd import follow
    from turntable.world import load

    w = load(source) if source else example("lighthouse")
    base = Path.cwd() / "Games"
    for n in range(1, 10000):
        folder = base / f"{w['title']} {n:02}"
        if not folder.exists() and not folder.is_symlink():
            break
    else:
        raise RuntimeError("Choose another folder for your builds.")
    report = build(w, folder, verify=True)
    print(f"Built {folder}", file=sys.stderr)
    test = report["gameplay"]
    guide = follow(folder / "game.gbc", folder / "test" / "guide", turns=0 if "seconds" in w else 1)
    if not (test["won"] and test["restarted"] and guide["won"] and guide["sha256"] == test["sha256"]):
        raise RuntimeError("The guide and controller tests did not both pass.")
    replay(folder)
    result = {
        "title": w["title"],
        "folder": str(folder),
        **pickup_plan(w, json.loads((folder / "route.json").read_text())),
        "files": [
            f
            for f in (
                "game.gbc",
                "world.json",
                "inspector.html",
                "playthrough.gif",
                "test/proof.png",
                "test/camera.png",
                "test/shots.png",
                "test/story.png",
            )
            if (folder / f).is_file()
        ],
        "won": True,
        "restarted": True,
        "guide_won": True,
        "checkpoints": test["checkpoints"],
        "sha256": test["sha256"],
    }
    if w["auto_walk"] and a_only(folder / "game.gbc"):
        result["warning"] = (
            "A alone reached the ending. To require steering, set auto_walk to false. "
            "Select will still show the guide."
        )
    dump(folder / "result.json", result)
    print(json.dumps(result, indent=2))


def main():
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("""Turntable | Make a Game Boy Color game

python3 make.py                         Playtest Beacon Isle
python3 make.py prepare                 Set up this folder for offline use
python3 make.py new island.json --seed 24 --orbit --fly-after 1
python3 make.py island.json             Build, test and record your game
python3 make.py play PATH_TO_ROM        Play it in a window

Each build gets its own Games folder. Read SKILL.md for the full workflow.""")
        return 0
    launch()
    if sys.argv[1:] == ["prepare"]:
        import numpy
        from PIL import Image
        from pyboy import PyBoy

        print(
            f"Ready for offline builds. {PyBoy.__name__}, NumPy {numpy.__version__}, Pillow {Image.__version__}"
        )
        return 0
    sys.path.insert(0, str(KIT))
    if len(sys.argv) == 1 or (len(sys.argv) == 2 and sys.argv[1].lower().endswith(".json")):
        make(Path(sys.argv[1]) if len(sys.argv) == 2 else None)
        return 0
    from turntable.__main__ import main as cli

    return cli()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Turntable: {exc}", file=sys.stderr)
        sys.exit(1)
