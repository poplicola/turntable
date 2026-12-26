"""Move music and cues between versions of a game without replacing the maps."""

import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

import remix
import studio

FORMAT = "Turntable Score 1"


def collect(docs):
    """Use the same track order and defaults as the editor for a fresh remix."""
    with TemporaryDirectory() as dest:
        for name, doc in docs.items():
            if not remix.allowed(name):
                raise ValueError("Unknown project file")
            path = Path(dest) / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(json.dumps(doc), encoding="utf-8")
        return studio.collect(Path(dest))


def target(kit, track):
    label = kit["files"][track["file"]]["label"]
    if track["mode"] == "island":
        label = "maps/" + label
    return [label, track["mode"], track["path"]]


def apply(docs, score):
    """Match only locations generated from this project. Never follow input paths."""
    from soundtrack import compile_track

    if score.stat().st_size > remix.LIMIT:
        raise ValueError("Choose a music file under 1 MiB")
    data = json.loads(score.read_bytes())
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("Choose the file from Save music only in Sound studio")
    changes = data.get("changes")
    kit = collect(docs)
    if not isinstance(changes, list) or not 1 <= len(changes) <= len(kit["tracks"]):
        raise ValueError("Choose a score with edits for this project")
    index = {json.dumps(target(kit, t)): t for t in kit["tracks"]}
    result = deepcopy(docs)
    for change in changes:
        if not isinstance(change, dict) or set(change) != {"target", "music"}:
            raise ValueError("Expected a track and its music")
        track = index.pop(json.dumps(change["target"]), None)
        if not track:
            raise ValueError(
                "Missing or repeated track. Use the same game type and stage order."
            )
        file, _, keys = target(kit, track)
        dest = result[file]
        for key in keys:
            dest = dest[key]
        setting = change["music"]
        if not isinstance(setting, (str, dict)):
            raise ValueError("Choose a theme or an edited score")
        compile_track(setting, track["fallback"], track["variant"])
        dest["music"] = setting
    return result
