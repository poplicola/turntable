"""Assemble a portable Turntable folder for a coding agent."""

import argparse
import hashlib
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from turntable import __version__
from turntable.build import staging
from turntable.kernel import templates

NAME = "Turntable-AI-v" + __version__.rsplit(".", 1)[0]


def package(out):
    if not templates():
        raise RuntimeError("Regenerate the linked runtime before packaging.")
    with staging(out) as dest:
        folder = dest / NAME
        # Source checkouts and extracted developer bundles keep the editor
        # beside the code and beside Developer/ respectively.
        editor = ROOT / "Turntable.html"
        if not editor.is_file() and ROOT.name == "Developer":
            editor = ROOT.parent / "Turntable.html"
        if not editor.is_file() or editor.is_symlink():
            raise ValueError("Build Turntable.html before packaging the AI kit")
        html = editor.read_bytes()
        if str(Path.home()).encode() + b"/" in html:
            raise ValueError("Local path found in Turntable.html")
        folder.mkdir()
        (folder / "Turntable.html").write_bytes(html)
        for pattern in (
            "make.py",
            "SKILL.md",
            "Start Here.txt",
            "LICENSE",
            "NOTICE.md",
            "notices/*.txt",
            "docs/world.schema.json",
            "docs/adventure.md",
            "docs/highlights.md",
            "docs/music.md",
            "docs/tides.md",
            "docs/diorama.md",
            "examples/*.json",
            "turntable/*.b64",
            "runtime/adventure/*.c",
            "runtime/adventure/*.h",
            "runtime/*.c",
            "runtime/*.h",
            "turntable/*.py",
            "turntable/*.txt",
            "turntable/*.js",
            "turntable/*.html",
            "turntable/*.json",
        ):
            files = sorted(ROOT.glob(pattern))
            if not files:
                raise ValueError(f"No matches for {pattern}")
            for path in files:
                rel = path.relative_to(ROOT)
                target = (
                    folder / rel
                    if pattern in ("make.py", "SKILL.md", "Start Here.txt")
                    else folder / "kit" / rel
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                if path.is_symlink() or str(Path.home()).encode() + b"/" in path.read_bytes():
                    raise ValueError(f"Unexpected local reference in {rel}")
                target.write_bytes(path.read_bytes())
        archive = dest / (NAME + ".zip")
        with ZipFile(archive, "x") as z:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    z.writestr(
                        ZipInfo(path.relative_to(dest).as_posix(), (2026, 1, 1, 0, 0, 0)),
                        path.read_bytes(),
                        compress_type=ZIP_DEFLATED,
                        compresslevel=9,
                    )
        with ZipFile(archive) as z:
            if z.testzip():
                raise ValueError("Damaged archive")
        (dest / (archive.name + ".sha256")).write_text(
            hashlib.sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n"
        )
    return out / (NAME + ".zip")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(package(parser.parse_args().output))
