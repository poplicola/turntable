"""Build a self-contained local release. Requires uv and the kit dependencies.

Run from the source root. Never replaces an existing output directory.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from turntable import __version__
from turntable.build import build, staging
from turntable.cartridge import NOTICE
from turntable.create import EXAMPLES, example
from turntable.kernel import templates
from turntable.world import load

FOLDER = "Turntable-v" + __version__.rsplit(".", 1)[0]
PATTERNS = (
    ".gitignore",
    "LICENSE",
    "README.md",
    "SKILL.md",
    "Start Here.txt",
    "make.py",
    "NOTICE.md",
    "pyproject.toml",
    "MANIFEST.in",
    "notices/*.txt",
    "docs/*.md",
    "docs/*.txt",
    "docs/*.json",
    "turntable/*.py",
    "turntable/*.txt",
    "turntable/*.js",
    "turntable/*.html",
    "turntable/*.json",
    "examples/*.json",
    "turntable/*.b64",
    "runtime/adventure/*.c",
    "runtime/adventure/*.h",
    "runtime/*.c",
    "runtime/*.h",
    "tests/*.py",
    "tests/*.c",
    "tests/*.cjs",
    "tests/*.md",
    "tools/*.py",
    "installer/*.py",
    "installer/*.swift",
    "installer/*.txt",
    "codex/Start Here.txt",
    "codex/.agents/plugins/marketplace.json",
    "codex/plugins/turntable/.codex-plugin/plugin.json",
    "codex/plugins/turntable/.mcp.json",
    "codex/plugins/turntable/start.py",
    "codex/plugins/turntable/assets/record.png",
    "skills/turntable/SKILL.md",
    "skills/turntable/agents/openai.yaml",
)


def checksums(folder):
    lines = []
    for file in sorted(folder.rglob("*")):
        if file.is_file():
            if file.is_symlink():
                raise ValueError(f"Unexpected symlink {file}")
            data = file.read_bytes()
            if os.fsencode(Path.home()) + b"/" in data or os.fsencode(folder.parent) in data:
                raise ValueError(f"Local path leaked in {file}")
            lines.append(sha256(data).hexdigest() + "  " + file.relative_to(folder).as_posix())
    (folder / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="ascii")


def make(dest):
    if not templates():
        raise RuntimeError("Regenerate linked runtime before release")
    base = dest / FOLDER
    dev = base / "Developer"
    dev.mkdir(parents=True)
    for pattern in PATTERNS:
        matches = sorted(ROOT.glob(pattern))
        if not matches:
            raise ValueError(f"No files for {pattern}")
        for f in matches:
            if f.is_symlink():
                raise ValueError(f"Unexpected link {f}")
            final = dev / f.relative_to(ROOT)
            final.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(f, final)
    for name in ("LICENSE", "NOTICE.md"):
        shutil.copyfile(ROOT / name, base / name)
    shutil.copytree(dev / "notices", base / "notices")
    shutil.copyfile(ROOT / "docs/start.txt", base / "Start Here.txt")
    # Use only allowlisted files. Local build directories and cached wheel
    # metadata must never influence the published package.
    with TemporaryDirectory() as workspace:
        source = Path(workspace) / "source"
        shutil.copytree(dev, source, copy_function=shutil.copyfile)
        dist = Path(workspace) / "wheel"
        subprocess.run(
            ["uv", "build", "--wheel", "--out-dir", str(dist)],
            cwd=source,
            env={**os.environ, "SOURCE_DATE_EPOCH": "1767225600"},
            check=True,
        )
        (artifact,) = dist.glob("turntable_gbc-*.whl")
        shutil.copyfile(artifact, dev / artifact.name)
    (wheel,) = dev.glob("turntable_gbc-*.whl")
    with ZipFile(wheel) as z:
        for f in sorted(
            (*dev.glob("turntable/*"), *dev.glob("examples/*"), *dev.glob("runtime/**/*"))
        ):
            if not f.is_file():
                continue
            member = f.relative_to(dev).as_posix()
            if (
                z.read(member if member.startswith("turntable/") else "turntable/" + member)
                != f.read_bytes()
            ):
                raise ValueError(f"Stale wheel content {f}")
    for name in (*EXAMPLES, "clockwork"):
        src = dest / "evidence" / name
        w = load(ROOT / "docs/clockwork.json") if name == "clockwork" else example(name)
        title = w["title"].title()
        info = build(w, src, verify=True)
        if not info["gameplay"]["won"] or NOTICE not in (src / "game.gbc").read_bytes():
            raise RuntimeError("Unverified or uncredited game")
        folder = base / "Games" / title
        folder.mkdir(parents=True)
        for path, filename in [
            ("game.gbc", title + ".gbc"),
            ("world.json", title + ".json"),
            ("test/proof.png", "Playtest.png"),
        ]:
            shutil.copyfile(src / path, folder / filename)
        if name == "lighthouse":
            shutil.copyfile(src / "test/camera.png", folder / "Camera.png")
            shutil.copyfile(src / "inspector.html", base / "Turntable.html")
        print(name, info["rom"]["sha256"], flush=True)
    from turntable.adventure import build as assemble

    for name in ("castle", "star-salvage"):
        src = dest / "evidence" / name
        doc = json.loads((ROOT / "turntable" / f"{name}.json").read_text())
        title = doc["worlds"][0]["title"].title()
        report = assemble(doc, src, verify=True)
        folder = base / "Games" / title
        folder.mkdir()
        for path, filename in [
            ("game.gbc", title + ".gbc"),
            ("adventure.json", title + ".json"),
            ("test/proof.png", "Playtest.png"),
            ("test/buttons.json", "Replay.json"),
        ]:
            shutil.copyfile(src / path, folder / filename)
        print(name, report["sha256"], flush=True)
    from turntable.journey import journey

    maps = [ROOT / "examples" / f"duck-{i}.json" for i in (1, 2, 3)]
    trip = dest / "evidence" / "duck-post"
    linked = journey([load(p) for p in maps], trip, record=True)
    folder = base / "Games" / "Duck Post"
    folder.mkdir()
    shutil.copyfile(trip / "game.gbc", folder / "Duck Post.gbc")
    for p in maps:
        shutil.copyfile(p, folder / p.name)
    shutil.copyfile(trip / "playthrough.gif", folder / "Duck Post.gif")
    print("Duck Post", linked["rom"]["sha256"], flush=True)
    # Keep the CLI plugin separate from the offline editor. The two
    # distribution formats share the exact same audited wheel.
    from plugin import package

    package(wheel, dest / "Codex")
    checksums(base)
    archive = dest / (FOLDER + ".zip")
    with ZipFile(archive, "x", compression=ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(base.rglob("*")):
            if f.is_file():
                entry = ZipInfo(f.relative_to(dest).as_posix(), (2026, 1, 1, 0, 0, 0))
                z.writestr(entry, f.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(archive) as z:
        if z.testzip():
            raise ValueError("Archive verification failed")
    (dest / (archive.name + ".sha256")).write_text(
        sha256(archive.read_bytes()).hexdigest() + "  " + archive.name + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    with staging(args.output.resolve()) as folder:
        make(folder)
    print(args.output / (FOLDER + ".zip"))
