"""Run the workshop with the packages in this directory's requirements file."""

import importlib.util
from pathlib import Path
import os
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def ready():
    return all(
        importlib.util.find_spec(k) is not None for k in ("pyboy", "numpy", "PIL")
    )


def run():
    args = sys.argv[1:] or ["build"]
    cli = [str(ROOT / "workshop.py"), *args]
    if ready():
        return subprocess.call([sys.executable, *cli])
    requirements = ROOT / "requirements.txt"
    if shutil.which("uv"):
        return subprocess.call(
            [
                "uv",
                "run",
                "--no-project",
                "--python",
                "3.12",
                "--with-requirements",
                str(requirements),
                *["python", *cli],
            ]
        )
    env = ROOT / ".workshop"
    exe = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not exe.is_file():
        preferred = shutil.which("python3.12") or sys.executable
        subprocess.run([preferred, "-m", "venv", str(env)], check=True)
    marker = env / "installed.txt"
    if not marker.exists() or marker.read_bytes() != requirements.read_bytes():
        subprocess.run(
            [
                str(exe),
                "-m",
                "pip",
                "install",
                "--only-binary=:all:",
                "-r",
                str(requirements),
            ],
            check=True,
        )
        marker.write_bytes(requirements.read_bytes())
    return subprocess.call([str(exe), *cli])


if __name__ == "__main__":
    try:
        sys.exit(run())
    except (OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Setup failed. Try Python 3.12 and check your connection. {exc}")
