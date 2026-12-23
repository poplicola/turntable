"""Package Turntable Setup for Apple silicon. The build host needs Python 3.12, uv and Xcode."""

import argparse
import hashlib
import json
import platform
import plistlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

from configure import PYTHON, fingerprint

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
APP = "Turntable Setup"
PIN = "3.12.13"
MIN_OS = "14.0"


def run(*cmd):
    subprocess.run(cmd, check=True)


def fetch_notices(resources):
    """Bundle PyBoy source and terms with the interpreter."""
    shutil.copy2(HERE / "gpl-3.0.txt", resources / "notices")
    url = "https://files.pythonhosted.org/packages/f5/2d/9a1bba3911b3f771783f9f474fdd2e90029cbc92499d5a93c59edb79ded4/pyboy-2.9.1.tar.gz"
    checksum = "77680c99daee13974308b26a2d43b80d44027fa782dfa9274676d0276a4dc81b"
    dest = resources / "notices" / url.rsplit("/", 1)[1]
    run(
        "/usr/bin/curl",
        "-q",
        "--fail",
        "--silent",
        "--show-error",
        "--location",
        "--proto",
        "=https",
        "--max-time",
        "90",
        "--retry",
        "2",
        "-o",
        dest,
        url,
    )
    if hashlib.sha256(dest.read_bytes()).hexdigest() != checksum:
        raise RuntimeError(f"Unexpected checksum for {url}.")


def check_libraries(runtime):
    """Reject embedded binaries linked against a builder's private files."""
    files = [file / "SDL2" if file.is_dir() else file for file in native_components(runtime)]
    result = subprocess.run(
        ["/usr/bin/otool", "-l", *files], text=True, capture_output=True, check=True
    )
    # LC_ID_DYLIB is the library's own identifier. Check only its imports.
    command = None
    for raw in result.stdout.splitlines():
        line = raw.strip()
        if line.startswith("cmd "):
            command = line[4:]
        if command in {
            "LC_LOAD_DYLIB",
            "LC_LOAD_WEAK_DYLIB",
            "LC_REEXPORT_DYLIB",
        } and line.startswith("name "):
            dependency = line[5:].split(" (offset ")[0]
            if not dependency.startswith(("@", "/usr/lib/", "/System/Library/")):
                raise RuntimeError(f"Non-portable runtime dependency: {dependency}")


def sign(target, identity):
    # Sign inside out. Do not disable library validation or use --deep for signing.
    run(
        "/usr/bin/codesign",
        "--force",
        "--sign",
        identity or "-",
        "--options",
        "runtime",
        "--timestamp" if identity else "--timestamp=none",
        target,
    )
    run("/usr/bin/codesign", "--verify", "--strict", "--all-architectures", target)


def native_components(runtime):
    # SDL2's Python wheel uses a versioned framework directory without symlinks.
    # Its optional image, mixer and font frameworks are unnecessary for PyBoy.
    framework = runtime / "lib/python3.12/site-packages/sdl2dll/dll/SDL2.framework/Versions/A"
    return [
        *sorted(runtime.rglob("*.dylib")),
        *sorted(runtime.rglob("*.so")),
        framework,
        runtime / PYTHON,
    ]


def stage_python(temporary, runtime, wheel, identity):
    python = temporary / "managed"
    run(
        "uv",
        "python",
        "install",
        PIN,
        "--install-dir",
        python,
        "--no-bin",
        "--no-config",
        "--system-certs",
        "--no-progress",
    )
    source = python / f"cpython-{PIN}-macos-aarch64-none"
    if not (source / PYTHON).is_file():
        raise RuntimeError("Use an Apple silicon Mac to package this version.")
    (runtime / "bin").mkdir(parents=True)
    shutil.copy2(source / PYTHON, runtime / PYTHON)
    # This standalone interpreter is statically linked. The spare embedding
    # library has a machine-specific install name and isn't used by the app.
    shutil.copytree(
        source / "lib",
        runtime / "lib",
        ignore=shutil.ignore_patterns(
            "site-packages", "pkgconfig", "__pycache__", "*.pyc", "libpython3.12.dylib"
        ),
    )
    deps = temporary / "deps"
    run(
        "uv",
        "pip",
        "install",
        "--no-config",
        "--no-progress",
        "--system-certs",
        "--python",
        runtime / PYTHON,
        "--target",
        deps,
        "--only-binary",
        ":all:",
        "--link-mode",
        "copy",
        "--constraint",
        HERE / "requirements-mac.txt",
        f"{wheel}[mcp]",
    )

    # Launch with -m so scripts with build-machine shebangs are unnecessary.
    # Keep the libraries' distribution metadata, licenses and original source files.
    def ignored(directory, names):
        return [
            n
            for n in names
            if n in ("__pycache__", "direct_url.json", "uv_cache.json")
            or n.endswith(".pyc")
            or (
                Path(directory) == deps / "sdl2dll/dll"
                and n.startswith("SDL2_")
                and n.endswith(".framework")
            )
            or (n == "bin" and Path(directory) == deps)
        ]

    site = runtime / "lib/python3.12/site-packages"
    shutil.copytree(deps, site, ignore=ignored)
    for record in site.glob("*.dist-info/RECORD"):
        lines = [
            s
            for s in record.read_text().splitlines()
            if not s.startswith(("bin/", "sdl2dll/dll/SDL2_"))
            and "/direct_url.json," not in s
            and "/uv_cache.json," not in s
        ]
        record.write_text("\n".join(lines) + "\n")
    if not (site / "pyboy-2.9.1.dist-info/licenses/LICENSE.md").is_file():
        raise RuntimeError("Update the PyBoy source, checksum and notices for this build.")
    check_libraries(runtime)
    # An ad-hoc Python with Hardened Runtime rejects its own extensions because
    # it has no Team ID. Keep the bundled signatures for local preview builds.
    if identity:
        for file in native_components(runtime):
            sign(file, identity)
    # Confirm imports work without a virtual environment, site customizations or a compiler.
    home = temporary / "empty-home"
    home.mkdir()
    env = {"HOME": str(home), "CODEX_HOME": str(home / ".codex"), "PATH": "/usr/bin:/bin"}
    subprocess.run(
        [
            runtime / PYTHON,
            "-I",
            "-B",
            "-c",
            (
                "from pathlib import Path; import pyboy,sdl2,sys; "
                "assert Path(sdl2.get_dll_file()).resolve().is_relative_to(Path(sys.prefix).resolve())"
            ),
        ],
        env=env,
        cwd=home,
        check=True,
    )
    result = subprocess.run(
        [runtime / PYTHON, "-I", "-B", "-m", "turntable", "doctor"],
        cwd=home,
        capture_output=True,
        text=True,
        check=True,
        env=env,
    )
    info = json.loads(result.stdout)
    if not (info["bundled_runtime"] and info["mcp"] and info["pyboy"]):
        raise RuntimeError(f"Offline runtime failed doctor: {info}")
    return info["turntable"]


def build(wheel, output, identity):
    if identity is not None and not identity.startswith("Developer ID Application: "):
        raise SystemExit(
            "Pass the full Developer ID Application identity, or omit --identity for a local preview."
        )
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise SystemExit("Build this app on an Apple silicon Mac.")
    if not wheel.is_file() or not wheel.name.startswith("turntable_gbc-") or wheel.suffix != ".whl":
        raise SystemExit("Point the first argument at a Turntable wheel.")
    if output.exists() or output.is_symlink():
        raise SystemExit(f"Please choose a new output directory. {output} already exists.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        scratch = Path(tmp)
        result = scratch / "release"
        app = result / f"{APP}.app"
        bundle = app / "Contents"
        resources = bundle / "Resources"
        executable = bundle / "MacOS" / "Setup"
        executable.parent.mkdir(parents=True)
        version = stage_python(scratch, resources / "runtime", wheel, identity)
        icons = scratch / "Turntable.iconset"
        icons.mkdir()
        run("xcrun", "swift", HERE / "Icon.swift", icons)
        run("/usr/bin/iconutil", "-c", "icns", icons, "-o", resources / "Turntable.icns")
        shutil.copy2(HERE / "configure.py", resources)
        shutil.copytree(
            ROOT / "skills/turntable",
            resources / "skill",
            ignore=shutil.ignore_patterns(".DS_Store", "__pycache__"),
        )
        for name in ("LICENSE", "NOTICE.md"):
            shutil.copy2(ROOT / name, resources)
        shutil.copytree(ROOT / "notices", resources / "notices")
        shutil.copy2(HERE / "requirements-mac.txt", resources)
        shutil.copy2(HERE / "runtime-notices.txt", resources)
        shutil.copy2(ROOT / "docs/install-mac.md", resources)
        fetch_notices(resources)
        data = {
            "version": version,
            "runtime": fingerprint(resources / "runtime"),
            "skill": fingerprint(resources / "skill"),
        }
        (resources / "manifest.json").write_text(json.dumps(data, indent=2))
        with (bundle / "Info.plist").open("wb") as f:
            plistlib.dump(
                {
                    "CFBundleExecutable": "Setup",
                    "CFBundleIconFile": "Turntable.icns",
                    "CFBundleIdentifier": "com.jaymargalus.turntable.setup",
                    "CFBundleInfoDictionaryVersion": "6.0",
                    "CFBundleName": APP,
                    "CFBundleDisplayName": APP,
                    "CFBundlePackageType": "APPL",
                    "CFBundleVersion": version,
                    "CFBundleShortVersionString": version,
                    "LSMinimumSystemVersion": MIN_OS,
                    "NSHighResolutionCapable": True,
                    "NSPrincipalClass": "NSApplication",
                    "CFBundleDevelopmentRegion": "en",
                },
                f,
            )
        run(
            "xcrun",
            "swiftc",
            "-O",
            "-target",
            f"arm64-apple-macosx{MIN_OS}",
            "-framework",
            "AppKit",
            HERE / "Setup.swift",
            "-o",
            executable,
        )
        sign(app, identity)
        run("/usr/bin/codesign", "--verify", "--deep", "--strict", app)
        archive = result / f"Turntable-Setup-{version}-macOS-arm64.zip"
        run("/usr/bin/ditto", "-c", "-k", "--norsrc", "--keepParent", app, archive)
        with ZipFile(archive) as z:
            if z.testzip() is not None:
                raise RuntimeError("Damaged installer archive.")
        if output.exists():
            raise FileExistsError(output)
        result.rename(output)
        print(output / archive.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--identity", help="Full Developer ID Application identity. Defaults to local ad-hoc signing."
    )
    args = parser.parse_args()
    build(args.wheel.expanduser().resolve(), args.output.expanduser().absolute(), args.identity)
