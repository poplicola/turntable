"""Keep a record of tested layouts outside the blind packet."""

import json
from hashlib import sha256

from fieldwork import read


def signature(stage):
    """Recognize a discarded layout even after another stage has changed."""
    return sha256(json.dumps(stage, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def layout(kind, data, index):
    if kind == "flightway":
        return signature(data["routes"][index]["gates"])
    if kind == "race":
        return signature(data[index]["gates"])
    if kind == "islands":
        return signature(data["maps"]["1.json"])
    if kind == "depths":
        return signature(data["nights"][index]["rows"])
    boards = [s for game in data for s in game["stages"]]
    return signature(boards[index])


def entry(trial, index, verdict=None):
    """Starting from a prior test is distinct from a reviewer picking a winner."""
    kept = trial["runs"][index]
    other = trial["runs"][1 - index]
    return {
        "stage": trial["plan"]["stage"],
        "focus": trial["plan"]["focus"],
        "change": trial["edit"]["change"],
        "result": trial["result"],
        "kept": ("Current", "Revision")[index] if verdict else None,
        "sha256": kept["sha256"],
        "skip": other.get("layout"),
        "next": verdict["next"] if verdict else [],
    }


def prior(root, proof):
    file = root / "selection.json"
    if file.is_file():
        decision = read(file)
        if decision.get("sha256") == proof["sha256"]:
            return decision
    elif root.name in ("Current", "Revision") and (root.parent / "session.json").is_file():
        # A tie or rejection promoted no build. Allow a new experiment
        # starting at either project, without repeating the other board.
        trial = read(root.parent / "session.json")
        if trial.get("schema") == 2:
            index = ("Current", "Revision").index(root.name)
            if trial["runs"][index]["sha256"] == proof["sha256"]:
                return {"history": [*trial["history"], entry(trial, index)]}
    return {}
