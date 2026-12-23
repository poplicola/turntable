"""Locate GBDK without changing machine settings. Downloads require an explicit CLI call."""

import hashlib
import json
import os
import platform
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

VERSION = "4.6.0"
EXE = "lcc.exe" if os.name == "nt" else "lcc"


def locate(explicit=None):
    if explicit:
        roots = [Path(explicit).expanduser()]
    elif os.getenv("GBDK_HOME"):
        roots = [Path(os.environ["GBDK_HOME"]).expanduser()]
    else:
        roots = [
            Path.cwd() / ".tools" / "gbdk",
            Path.home() / ".turntable" / VERSION / "gbdk",
            Path.home() / "Library/Application Support/modretro-chromatic/toolchain/.local/gbdk",
            Path("/opt/gbdk"),
            Path("/usr/local/gbdk"),
        ]
        if shutil.which(EXE):
            roots.append(Path(shutil.which(EXE)).resolve().parent.parent)
    for root in roots:
        if (root / "bin" / EXE).is_file() and (root / "include/gb/gb.h").is_file():
            return root.resolve()
    if explicit or os.getenv("GBDK_HOME"):
        raise FileNotFoundError(f"No GBDK bin/{EXE} and include/gb/gb.h under {roots[0]}")
    raise FileNotFoundError(
        "Install GBDK with 'turntable setup' or point GBDK_HOME at its gbdk folder. Only C source builds need GBDK when the bundled runtime is present."
    )


def version(root):
    log = root / "ChangeLog"
    if log.is_file():
        return log.read_text(errors="replace").strip().splitlines()[0].strip()
    return "unknown"


def archive_name():
    cpu = platform.machine().lower()
    arm = cpu in ("arm64", "aarch64")
    if cpu not in ("x86_64", "amd64", "arm64", "aarch64"):
        raise RuntimeError("Install GBDK manually and set GBDK_HOME on this CPU")
    options = {
        "Darwin": "macos-arm64" if arm else "macos",
        "Linux": "linux-arm64" if arm else "linux64",
        "Windows": "win64",
    }
    if platform.system() not in options:
        raise RuntimeError("Install GBDK manually and set GBDK_HOME on this OS")
    return "gbdk-" + options[platform.system()] + (".zip" if os.name == "nt" else ".tar.gz")


def install(dest=None):
    """Verify the upstream release before extracting it into a fresh folder."""
    parent = Path(dest or (Path.home() / ".turntable" / VERSION)).expanduser().resolve()
    if (parent / "gbdk").exists():
        return locate(parent / "gbdk")
    name = archive_name()
    expected = json.loads(Path(__file__).with_name("gbdk.json").read_text())[name]
    url = f"https://github.com/gbdk-2020/gbdk-2020/releases/download/{VERSION}/{name}"
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as scratch:
        temp = Path(scratch)
        package = temp / name
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(32 * 1024 * 1024)
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(
                "GBDK archive did not match the pinned release checksum. It was not installed."
            )
        package.write_bytes(data)
        if name.endswith(".zip"):
            with zipfile.ZipFile(package) as archive:
                archive.extractall(temp)
        else:
            with tarfile.open(package) as archive:
                if not hasattr(tarfile, "data_filter"):
                    raise RuntimeError(
                        "Use a maintained Python patch release with tarfile.data_filter"
                    )
                archive.extractall(temp, filter="data")
        locate(temp / "gbdk")
        (temp / "gbdk").rename(parent / "gbdk")
    return locate(parent / "gbdk")


def status(explicit=None):
    """Identify what can run without asking a creator to install an optional SDK."""
    from .kernel import templates

    cores = templates()
    result = {"bundled_runtime": bool(cores)}
    try:
        root = locate(explicit)
        result.update(gbdk=str(root), compiler=version(root))
    except FileNotFoundError as exc:
        result.update(gbdk=None, compiler=None)
        if explicit or not cores:
            result["compiler_error"] = str(exc)
    if cores and not explicit:
        result.update(
            build_method="bundled",
            ready=True,
            guidance="Ready to build, play and test. Only a C source build needs a separate GBDK installation.",
        )
    else:
        result.update(
            build_method="source",
            ready=bool(result["gbdk"]),
            guidance="Using the GBDK compiler."
            if result["gbdk"]
            else "Choose a valid GBDK folder or use turntable setup.",
        )
    return result
