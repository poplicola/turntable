"""Reopen a Field Kit project without needing to know the starter or its commands."""

from pathlib import Path
import json
import re
from subprocess import run
from sys import executable
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
FILES = {
    "courses.json": "race-build",
    "flightway.json": "flightway-build",
    "rescue.json": "flightway-build",
    "depths.json": "depths-build",
    "project.json": "arcade",
    "maps/1.json": "build",
}
LIMIT = 1024 * 1024


def allowed(name):
    return (
        name in FILES
        or name in ("maps/quest/story.json", "prompt.json")
        or re.fullmatch(r"maps/(?:(?:night|sky)/)?[1-5]\.json", name)
    )


def read(source):
    """Read only the known project JSON, never extract arbitrary archive entries."""
    docs = {}

    def add(name, data):
        if name in docs or not allowed(name) or len(data) > LIMIT:
            raise ValueError("Choose a Field Kit project with one copy of each file")
        doc = json.loads(data)
        if not isinstance(doc, (dict, list)):
            raise ValueError("Expected a project document in " + name)
        docs[name] = doc

    if source.is_dir():
        for key in [
            *FILES,
            "prompt.json",
            "maps/quest/story.json",
            *(
                f"maps/{part}{i}.json"
                for part in ("", "night/", "sky/")
                for i in range(1, 6)
            ),
        ]:
            path = source / key
            if key in docs or not path.is_file():
                continue
            if path.stat().st_size > LIMIT or not path.resolve().is_relative_to(
                source.resolve()
            ):
                raise ValueError("Choose a project with local inputs under 1 MiB")
            add(key, path.read_bytes())
    elif source.suffix.lower() == ".json":
        import coastline

        for i, island in enumerate(coastline.read_project(source), 1):
            docs[f"maps/{i}.json"] = island
    else:
        if source.stat().st_size > 8 * LIMIT:
            raise ValueError("Use the Project ZIP under a game")
        try:
            with ZipFile(source) as z:
                if len(z.infolist()) > 48:
                    raise ValueError("Use a single Project ZIP")
                prefix = None
                for f in z.infolist():
                    front, _, key = f.filename.partition("/")
                    if not front or front in (".", "..") or "\\" in front:
                        raise ValueError("Unexpected project name")
                    if not key and f.is_dir():
                        continue
                    if prefix is None:
                        prefix = front
                    if front != prefix:
                        raise ValueError("Use a single project")
                    if key == "BUILD.txt" or f.is_dir():
                        continue
                    if not allowed(key) or f.file_size > LIMIT or f.flag_bits & 1:
                        raise ValueError("Unexpected file in Project ZIP")
                    add(key, z.read(f))
        except (BadZipFile, NotImplementedError) as exc:
            raise ValueError("Choose a Project ZIP from the Field Kit") from exc
    match = set(docs) & FILES.keys()
    if len(match) != 1:
        raise ValueError("Choose the Project ZIP or its unzipped game folder")
    key = match.pop()
    if any(k.startswith("maps/") for k in docs) and key != "maps/1.json":
        raise ValueError("Use one game at a time")
    return FILES[key], docs


def build(source, out, score=None):
    from consolekit import standalone
    from fieldwork import resolve

    cmd, docs = read(source)
    if score is not None:
        import scorecopy

        docs = scorecopy.apply(docs, score)
    out = out.resolve()
    out.mkdir(parents=True)
    draft = out / "Project"
    for key, doc in docs.items():
        path = draft / key
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("x", encoding="utf-8") as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
            f.write("\n")
    if cmd == "arcade":
        target = out / "Build"
        job = [
            HERE / "arcade.py",
            "build",
            draft / "project.json",
            "--no-video",
            "-o",
            target,
        ]
    else:
        target = draft
        job = [HERE / "workshop.py", cmd, draft / "maps" if cmd == "build" else draft]
    if run([executable, "-X", "utf8", *job], cwd=HERE).returncode:
        raise ValueError(
            "Check the builder message above. Your original project is unchanged."
        )
    rom = resolve(target)
    standalone(rom, out / "Play.html", run="auto")
    if (rom.parent / "replay" / "alternate" / "inputs.json").exists():
        standalone(rom, out / "Other guide.html", run="alternate")
        import storybook

        storybook.write(draft, out / "Storybook.html", rom.read_bytes())
    if source.suffix.lower() == ".json" and source.is_file():
        project = out / "Island Studio.json"
        with project.open("x", encoding="utf-8") as f:
            json.dump(list(docs.values()), f, indent=2, ensure_ascii=False)
            f.write("\n")
        print("Reopen in Island Studio", project)
    print("Edit", draft)
    print("ROM", rom)
    print("Open", out / "Play.html")
    return rom
