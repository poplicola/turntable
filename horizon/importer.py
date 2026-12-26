"""Carry older Turntable maps into Horizon without touching the originals."""

from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
from json import loads, dumps

THEMES = {
    "coast": "harbor",
    "dusk": "lantern",
    "chase": "cinder",
    "lighthouse": "harbor",
}


def convert(source, number, notes, terrain):
    title = f"Island {number}"
    if not isinstance(source, dict) or not isinstance(source.get("map"), list):
        raise ValueError(f"{title} needs a map in Turntable JSON format")
    w = deepcopy(source)

    def note(message):
        notes.append(f"{title}. {message}")

    w["views"] = 128
    w["camera"] = "perspective"
    if terrain:
        w["terrain"] = terrain
        note("Set terrain to " + terrain + ".")
    if w.get("auto_walk"):
        note("Switched to manual movement.")
        w["auto_walk"] = False
    m = w.get("music")
    if isinstance(m, str) and m in THEMES:
        w["music"] = THEMES[m]
        note(f"Replaced the {m} backing with {w['music']}.")
    if isinstance(m, dict) and "backing" in m:
        name = m.pop("backing")
        m["theme"] = THEMES.get(name, name)
        if isinstance(m.get("notes"), list) and all(
            isinstance(s, str) for s in m["notes"]
        ):
            m["notes"] = " ".join(m["notes"])
        note(f"Kept the lead part and used {m['theme']} for the backing.")
    if w.get("seconds") and w.get("story", {}).get("intro"):
        w["story"].pop("intro")
        note("The countdown replaces the opening text.")
    if w.pop("postcards", None):
        note("The story ending replaces the older full-screen postcards.")
    cine = w.get("cinema", {})
    if not isinstance(cine, dict):
        raise ValueError("Expected cinema settings")
    scene = dict(
        zoom=True, flight=cine.get("flight"), shots=[], smooth=True, pocket=True
    )
    if cine.get("shots") or cine.get("orbit"):
        if number == 1:
            from orbit128.world import WALK

            grid = "".join(w["map"])
            if not grid or "@" not in grid:
                raise ValueError("Place the player on the map with @.")
            at = grid.index("@")
            targets = [i for i, c in enumerate(grid) if c in WALK and i != at]
            if not targets:
                raise ValueError("Add a path for the camera.")
            p = min(targets, key=lambda i: abs(i % 15 - 7) + abs(i // 15 - 7))
            scene.update(
                dive=True,
                light=cine.get("light", "dawn"),
                shots=[
                    dict(x=p % 15, z=p // 15, lens=0, frames=257, circle="swing-left"),
                    dict(x=at % 15, z=at // 15, lens=2, frames=50),
                ],
            )
            note("Restaged the opening as a ground orbit and a dive onto the player.")
        else:
            note("The opening movie plays on the first island only.")
    w["cinema"] = scene
    return w


def write(sources, dest, terrain=None, maps_only=False):
    from islands import inspect_campaign
    from workshop import compile_game, HERE

    if dest.exists():
        raise FileExistsError("Choose a fresh folder for the imported maps")
    notes = [
        "Converted the camera to 128 perspective views. Source files are unchanged."
    ]
    worlds = []
    for p in sources:
        if p.stat().st_size > 2**20:
            raise ValueError("Choose a Turntable JSON file up to 1 MiB")
        doc = loads(p.read_bytes())
        if isinstance(doc, dict) and "worlds" in doc:
            if set(doc) - {"worlds", "quests"}:
                raise ValueError("Unknown campaign fields")
            if "quests" in doc:
                notes.append(
                    "Only the original daytime maps were imported. The older adventure quest scripts remain in the source."
                )
            doc = doc["worlds"]
        if isinstance(doc, list):
            worlds.extend(doc)
        else:
            worlds.append(doc)
    if not 1 <= len(worlds) <= 5:
        raise ValueError("Choose one to five maps")
    maps = [convert(w, i, notes, terrain) for i, w in enumerate(worlds, 1)]
    with TemporaryDirectory() as td:
        files = []
        for i, w in enumerate(maps, 1):
            p = Path(td) / f"{i}.json"
            p.write_text(dumps(w, indent=2) + "\n", encoding="utf-8")
            files.append(p)
        try:
            inspect_campaign(files)
        except ValueError as exc:
            raise ValueError(str(exc).replace(str(Path(td)) + "/", "Island ")) from exc
        dest.mkdir(parents=True)
        folder = dest / "maps"
        folder.mkdir()
        for p in files:
            (folder / p.name).write_bytes(p.read_bytes())
    summary = "\n".join(notes) + "\n"
    (dest / "Changes.txt").write_text(summary, encoding="utf-8")
    print(summary, flush=True)
    if not maps_only:
        compile_game(folder, dest / "builds", HERE / "island-runtime.json", True)
