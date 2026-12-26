"""Offline editor for the branching quest and its two guide routes."""

import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile

import consolekit
import islands
from orbit128 import world
from orbit128.cartridge import BANK
import quest
import soundtrack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BOOK = "quest/story.json"


def folder_of(source):
    return source / "maps" if (source / "maps").is_dir() else source


def music(w, i, mode, trial=None):
    setting = soundtrack.island_setting(w, mode, trial)
    theme = soundtrack.island_theme(w, i, mode)
    return b"".join(soundtrack.compile_track(setting, theme, k) for k in range(256))


def pack(source, rom=None):
    folder = folder_of(source)
    days = sorted(folder.glob("*.json"))
    spec = quest.read(folder)
    if not spec:
        raise ValueError("Choose a connected quest with maps/quest/story.json")
    night, details = islands.inspect_campaign(days)
    trials = [d["course"] for d in details if d["voyage"] == "sky"]
    docs = {}

    def add(path, key):
        if path.resolve().is_relative_to(folder.resolve()):
            docs[key] = json.loads(path.read_bytes())
        else:
            raise ValueError("Keep all the maps inside this project")

    for part in ("", "night", "sky"):
        for i, d in enumerate(days, 1):
            p = folder / part / d.name
            if p.is_file():
                add(p, (Path(part) / f"{i}.json").as_posix())
    if rom is None:
        rom = islands.build(
            days, ROOT / "island-runtime.json", ROOT / ".cache" / "storybook"
        )
    bank = len(rom) // BANK
    maps = [world.load(d) for d in days]
    code = quest.encode(spec, maps)
    start = (bank - 3) * BANK + quest.OFFSET
    if rom[start : start + len(code)] != code:
        raise ValueError("The game doesn't match its story")
    stamp = ""
    tracks = {}
    for mode, files in enumerate((days, night)):
        for i, path in enumerate(files):
            data = world.load(path)
            if not mode:
                data["title"] = f"__NAME{i}__"
            data["music"] = "off"
            stamp += json.dumps(data, sort_keys=True, separators=(",", ":"))
    if trials:
        stamp += json.dumps(
            [{k: v for k, v in t.items() if k != "music"} for t in trials],
            sort_keys=True,
        )
    stamp += "QUEST002"
    original = stamp
    for i, w in enumerate(maps):
        original = original.replace(f"__NAME{i}__", w["title"])
        for mode in (0, 2):
            track = music(w, i, mode, trials[i] if mode == 2 and trials else None)
            tracks[str(i + mode * 5)] = base64.b64encode(track).decode()
    digest = sha256(original.encode() + code).digest()[:8]
    save = rom.index(digest, (bank - 6) * BANK, (bank - 5) * BANK)
    atlas = rom.index(b"TTATLAS0", (bank - 6) * BANK, (bank - 5) * BANK) + 8
    tunes = rom.index(soundtrack.MAGIC, (bank - 4) * BANK, (bank - 3) * BANK) + len(
        soundtrack.MAGIC
    )
    for i, w in enumerate(maps):
        field = (bank - 3) * BANK + 2048 * i + 16
        if rom[field : field + 17] != w["title"].encode().ljust(17, b"\0"):
            raise ValueError("Unexpected label position")
    import quest_art

    art = {
        key: getattr(quest_art, key.upper()).strip().splitlines()
        for key in (*quest.CAST, *quest.ENEMIES[1:])
    }
    return dict(
        art=art,
        spec=spec,
        docs=docs,
        titles=[w["title"] for w in maps],
        allowed=[
            "storm" not in w.get("encounter", {}) and world.cells(w).count("*") >= 2
            for w in maps
        ],
        actors=list(quest.CAST),
        enemies=list(quest.ENEMIES),
        start=start,
        save=save,
        stamp=stamp,
        tunes=tunes,
        atlas=atlas,
        record=(bank - 3) * BANK + 16,
        tracks=tracks,
        length=len(code),
        stage=[
            next(
                d["moves"]
                for d in details
                if d["voyage"] == "day" and d["file"] == p.name
            )
            for p in days
        ],
        rom=base64.b64encode(gzip.compress(rom, mtime=0, compresslevel=5)).decode(),
    )


def write(source, out, rom=None):
    if out.exists():
        raise FileExistsError("Choose a fresh filename")
    kit = pack(source, rom)
    html = (
        (HERE / "book.html")
        .read_text(encoding="utf-8")
        .replace("/*book*/", (HERE / "book.js").read_text(encoding="utf-8"))
    )
    html = html.replace(
        "/*campaign*/", json.dumps(kit, separators=(",", ":")).replace("<", r"\u003c")
    )
    html = consolekit.inject(html, '<button id="saveRom">', "()=>makeROM()")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x", encoding="utf-8") as f:
        f.write(html)
    print("Open", out.resolve())


def restore(path, out):
    if path.stat().st_size > 1048576:
        raise ValueError("Choose a Storybook project up to 1 MiB")
    doc = json.loads(path.read_bytes())
    if (
        not isinstance(doc, dict)
        or doc.get("format") != "Turntable Story 1"
        or not isinstance(doc.get("maps"), dict)
    ):
        raise ValueError("Choose a Storybook project")
    maps = doc["maps"]
    if not all(
        name == BOOK or re.fullmatch(r"(?:(?:night|sky)/)?[1-5]\.json", name)
        for name in maps
    ):
        raise ValueError("Unknown map name in Storybook project")
    if BOOK not in maps:
        raise ValueError("Missing story")
    if out.exists():
        raise FileExistsError("Choose an unused folder")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp)
        for name, data in maps.items():
            p = src / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        islands.inspect_campaign(sorted(src.glob("*.json")))
        import shutil

        shutil.copytree(src, out / "maps")
    return out / "maps"
