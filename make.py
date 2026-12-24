"""Build and playtest a game from JSON. No global install."""

import json
import os
import secrets
import shlex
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
    preparing = sys.argv[1:] in (["prepare"], ["setup", "--local"], ["repair"])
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
        raise RuntimeError("Missing game tools. Run python3 make.py repair while connected.")
    env = ROOT / ".turntable-env"
    backup = None
    if sys.argv[1:] == ["repair"] and env.exists() and not env.is_symlink():
        # Never clear a broken environment. Keep it next to the replacement.
        if not env.is_dir():
            raise RuntimeError(f"Expected a folder at {env}. Move the file aside and retry.")
        backup = env.with_name(".turntable-env.backup-" + secrets.token_hex(6))
        env.rename(backup)
        print(f"Preserved previous environment in {backup}", file=sys.stderr)
    finished = False
    try:
        status = run_local(env, compatible)
        finished = status == 0
    finally:
        if backup and not finished:
            # Failed downloads or an interrupted repair must not strand
            # a previously working offline kit. Keep the failed attempt too.
            if env.exists() or env.is_symlink():
                failed = env.with_name(".turntable-env.incomplete-" + secrets.token_hex(6))
                env.rename(failed)
            backup.rename(env)
            print("Repair failed. Restored the previous environment.", file=sys.stderr)
    raise SystemExit(status)


def run_local(env, compatible):
    py = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    ready = env / "ready"
    if env.is_symlink():
        raise RuntimeError(f"Move the symbolic link at {env} aside before running setup.")
    if env.exists() and not (env / "pyvenv.cfg").is_file():
        raise RuntimeError(f"Cannot use {env}. Check the folder and run python3 make.py repair.")
    if ready.is_file() and not py.is_file():
        raise RuntimeError(f"Missing interpreter in {env}. Run python3 make.py repair.")
    if not ready.is_file():
        print("Setting up game tools in this folder. First use may need internet.", file=sys.stderr)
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
                        f"Incomplete environment at {env}. Run python3 make.py repair."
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
    return subprocess.call(
        [str(py), "-I", "-B", str(Path(__file__).resolve()), *sys.argv[1:]],
        env={**os.environ, "TURNTABLE_BOOTSTRAP": "1"},
    )


def destination(title):
    base = Path.cwd() / "Games"
    for n in range(1, 10000):
        folder = base / f"{title} {n:02}"
        if not folder.exists() and not folder.is_symlink():
            break
    else:
        raise RuntimeError("Choose another folder for your builds.")
    return folder


DEMOS = {"castle": "castle.json", "salvage": "star-salvage.json"}


def project(path):
    from turntable.world import _pairs

    if not path.is_file():
        raise ValueError(
            f"Can't find a game file at {path.absolute()}. Check the path or "
            "try python3 make.py demo castle."
        )
    size = path.stat().st_size
    if size > 655360:
        raise ValueError("Adventure JSON must fit in 640 KiB. One island must fit in 128 KiB.")
    try:
        doc = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_pairs)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"Cannot read {path.name} as JSON. {exc}") from exc
    if isinstance(doc, dict) and ("worlds" in doc or "quests" in doc):
        if set(doc) != {"worlds", "quests"}:
            raise ValueError(
                "An Adventure needs just worlds and quests. Give each map a quest "
                "(use {} for a quiet area)."
            )
    elif size > 131072:
        raise ValueError("World JSON must fit in 128 KiB")
    return doc


def show(result, source, preview):
    # Leave stdout as one machine-readable JSON object.
    print(json.dumps(result, indent=2), flush=True)
    folder = Path(result["folder"])
    rom = folder / "game.gbc"
    command = [sys.executable, str(ROOT / "make.py"), "play", str(rom)]
    if os.name == "nt":
        # PowerShell needs the call operator for a quoted executable path.
        play = "& " + " ".join("'" + part.replace("'", "''") + "'" for part in command)
    else:
        play = shlex.join(command)
    for check in result.get("visual_checks", []):
        print(f"Area {check['area']} · {check['suggestion']}", file=sys.stderr)
    hint = "Add --resume to keep your area and gift.\n" if source == "adventure.json" else ""
    print(
        f"\nPlaytest passed. Open {folder / preview}\n"
        f"Game  {rom}\n"
        f"Play  {play}\n{hint}"
        "Use Enter for Start, arrows to move, A and S for the A and B buttons.\n"
        f"To remix, copy {folder / source} and edit the copy.\n"
        "Run make.py with the new JSON file to test it.",
        file=sys.stderr,
    )


def make(doc):
    from turntable.world import validate

    if isinstance(doc, dict) and "worlds" in doc:
        from turntable.adventure import build

        worlds = doc["worlds"]
        if not isinstance(worlds, list) or not worlds:
            raise ValueError("Use 2 to 5 worlds with one matching quest each")
        # Validate before using the title as a folder name.
        folder = destination(validate(worlds[0])["title"])
        result = build(doc, folder, verify=True)
        show(
            {
                "folder": str(folder),
                "rom": str(folder / "game.gbc"),
                "proof": str(folder / "test/proof.png"),
                **result,
            },
            "adventure.json",
            "test/proof.png",
        )
    else:
        from turntable.handoff import playtest

        w = validate(doc)
        show(playtest(w, destination(w["title"])), "world.json", "playthrough.gif")


def main():
    if sys.argv[1:] in (["--help"], ["-h"]):
        print("""Turntable | Make a Game Boy Color game

python3 make.py                         Playtest Beacon Isle
python3 make.py setup --local           Set up offline builds (same as prepare)
python3 make.py repair                  Preserve the old environment and reinstall
python3 make.py doctor                  Check tools and versions
python3 make.py league --help           Compare builds over several blind rounds
python3 make.py blind a.json b.json -o R1 --focus "Which path reads better?"
python3 make.py vote R1 --scores 4 3 --judge human --reason "A has a clear turn"
python3 make.py new island.json --seed 24 --orbit --fly-after 1
python3 make.py island.json             Build, test and record your game
python3 make.py diorama                 Try the overpass and tide puzzles
python3 make.py demo castle             Playtest Clockwork Castle (or just castle)
python3 make.py compact build -o small   Test a three-area game in 2 MiB
python3 make.py demo salvage            Playtest Star Salvage (or just salvage)
python3 make.py adventure.json          Playtest your edited campaign
python3 make.py adventure story.json -o quest --verify   Play through a campaign
python3 make.py journey                 Playtest all three Duck Post islands
python3 make.py journey a.json b.json -o trip  Link islands into one adventure
python3 make.py playtest island.json -o trial   Build and follow the visible guide
python3 make.py deploy-check trial       Check the ROM without touching a device
python3 make.py clips trial -o films     Export three 15-second videos (FFmpeg)
python3 make.py movie trip -o demo.mp4   Capture highlights with sound (FFmpeg)
python3 make.py play PATH_TO_ROM        Add --resume to keep Adventure checkpoints

Quick builds create numbered folders under Games. Read SKILL.md for the full workflow.""")
        return 0
    args = sys.argv[1:]
    if args[:1] == ["demo"]:
        if len(args) != 2 or args[1] not in DEMOS:
            help_only = args[1:] in (["--help"], ["-h"])
            print(
                "Choose a demo. Run python3 make.py demo castle or python3 make.py demo salvage.",
                file=sys.stdout if help_only else sys.stderr,
            )
            return 0 if help_only else 2
        args = args[1:]
    if not (KIT / "turntable" / "__init__.py").is_file():
        raise RuntimeError("Unzip the full Turntable folder. Keep make.py next to the kit folder.")
    sys.path.insert(0, str(KIT))
    quick = len(args) == 1 and (args[0] in DEMOS or args[0].lower().endswith(".json"))
    if quick:
        path = KIT / "turntable" / DEMOS[args[0]] if args[0] in DEMOS else Path(args[0])
        doc = project(path)
    launch()
    if sys.argv[1:] in (["prepare"], ["setup", "--local"], ["repair"]):
        import numpy
        from PIL import Image
        from pyboy import PyBoy

        from turntable.kernel import templates

        if not templates():
            raise RuntimeError("Bundled runtime missing or outdated. Get a fresh copy of the kit.")
        print(
            f"Ready for offline builds. {PyBoy.__name__}, NumPy {numpy.__version__}, Pillow {Image.__version__}"
        )
        return 0
    if args[:1] == ["league"]:
        from turntable.league import main as league

        original = sys.argv
        try:
            sys.argv = ["make.py league", *args[1:]]
            return league()
        finally:
            sys.argv = original
    if not args:
        from turntable.create import example

        make(example("lighthouse"))
        return 0
    if quick:
        make(doc)
        return 0
    if sys.argv[1:] == ["diorama"]:
        from turntable.create import example
        from turntable.journey import journey

        folder = destination("Diorama")
        report = journey([example("overpass"), example("harbor")], folder, race=[18, 20], record=True)
        print(json.dumps({"folder": str(folder), **report}, indent=2))
        return 0
    if sys.argv[1:] == ["journey"]:
        from turntable.journey import journey
        from turntable.world import load

        stages = [load(KIT / "examples" / f"duck-{n}.json") for n in range(1, 4)]
        folder = destination(stages[0]["title"])
        report = journey(stages, folder, record=True)
        print(json.dumps({"folder": str(folder), **report}, indent=2))
        return 0
    from turntable.__main__ import main as cli

    return cli()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"Turntable: {exc}", file=sys.stderr)
        sys.exit(1)
