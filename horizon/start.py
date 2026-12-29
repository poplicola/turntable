"""Run Horizon with compatible tools. Keep new installs inside the kit."""

import importlib.util
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
NEEDS = {"numpy": "numpy", "Pillow": "PIL", "pyboy": "pyboy"}


def ready():
    if sys.version_info < (3, 11):
        return False
    from importlib.metadata import PackageNotFoundError, version

    try:
        if not all(importlib.util.find_spec(k) for k in NEEDS.values()):
            return False
        return (
            version("numpy").split(".")[0] == "2"
            and 11 <= int(version("Pillow").split(".")[0]) < 14
            and (2, 9, 1) <= tuple(int(x) for x in version("pyboy").split(".")) < (3,)
        )
    except (PackageNotFoundError, ValueError, ImportError):
        return False


def local():
    env = ROOT / ".workshop"
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    requirements = ROOT / "requirements.txt"
    marker = env / "installed.txt"
    if env.is_symlink() or (env.exists() and not (env / "pyvenv.cfg").is_file()):
        raise RuntimeError(f"Move {env} aside before setting up Horizon.")
    if (
        exe.is_file()
        and marker.is_file()
        and marker.read_bytes() == requirements.read_bytes()
    ):
        return exe
    uv = shutil.which("uv")
    print(
        "Setting up .workshop in this folder. First use may need internet.", flush=True
    )
    if not exe.is_file():
        if env.exists():
            raise RuntimeError(
                f"Missing Python in {env}. Move it aside and run start.py prepare."
            )
        if uv:
            subprocess.run([uv, "venv", "--python", "3.12", str(env)], check=True)
        else:
            preferred = shutil.which("python3.12") or sys.executable
            subprocess.run([preferred, "-m", "venv", str(env)], check=True)
    installer = (
        [uv, "pip", "install", "--python", str(exe)]
        if uv
        else [str(exe), "-m", "pip", "install"]
    )
    subprocess.run(
        [*installer, "--only-binary=:all:", "-r", str(requirements)], check=True
    )
    marker.write_bytes(requirements.read_bytes())
    return exe


def run(script="workshop.py"):
    args = sys.argv[1:] or ["build"]
    if script == "workshop.py" and args[0] == "skyway":
        script, args = "skyway/build.py", args[1:]
    # File verification is stdlib-only and must work before game-tool setup.
    if script == "workshop.py" and args[0] == "release-check":
        return subprocess.call([sys.executable, "-S", "-X", "utf8", str(ROOT / "releasecheck.py"), *args[1:]])
    prepare = script == "workshop.py" and args == ["prepare"]
    # A prepared copy can run without uv, a package cache or a connection.
    cli = [str(ROOT / "preflight.py")] if prepare else [str(ROOT / script), *args]
    try:
        if os.environ.get("HORIZON_BOOTSTRAP") == "1":
            raise RuntimeError(
                "Missing game tools. Move .workshop aside and run start.py prepare."
            )
        exe = local() if prepare or not ready() else sys.executable
        return subprocess.call(
            [str(exe), "-X", "utf8", *cli],
            env={**os.environ, "HORIZON_BOOTSTRAP": "1", "PYTHONUTF8": "1"},
        )
    except RuntimeError as exc:
        sys.exit(str(exc))
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Setup failed. Try Python 3.12 and check your connection. {exc}")


if __name__ == "__main__":
    sys.exit(run())
