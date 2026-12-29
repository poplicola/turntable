"""Pick a motion only when all the recorded lights pass five per-turn comparisons."""

import json
from collections import Counter
from pathlib import Path

import numpy as np


def rows(edition):
    path = Path(__file__).resolve().parent / (edition + ".jsonl")
    return [json.loads(line) for line in path.read_text().splitlines()]


def candidates(t):
    a = list(t["errors"].values())
    return {n: np.asarray([v[n][0] for v in a]) for n in a[0] if all(v[n][1] == 11 for v in a)}


def best(t):
    values = candidates(t)
    before = values["current"]
    allowed = [n for n, h in values.items() if np.all(h <= before)]
    return min(allowed, key=lambda n: values[n][:, 0].sum())


def offsets(t, name):
    if name == "current":
        return t["defaults"]
    if name == "fit":
        return t["fit"]
    step = {"eight": 8, "ten": 10, "eleven": 11}[name]
    return [v if abs(v) != 7 else int(np.sign(v) * step) for v in t["defaults"]]


def compare(edition):
    data = rows(edition)
    tallies = Counter()
    assert len(data) == 372
    for turn in data:
        tag = best(turn)
        tallies[tag] += 1
        motion = offsets(turn, tag)
        assert not motion[0] and not motion[-1] and max(map(abs, motion)) <= 14
    print(edition, dict(tallies))
    for light in ("dusk", "tide", "dawn"):
        part = [t for t in data if light in t["errors"]]
        a, b = [
            np.array([t["errors"][light][method(t)][0] for t in part])
            for method in [lambda t: "current", best]
        ]
        assert np.all(b <= a)
        effect = (1 - b.sum(0) / a.sum(0)) * 100
        print(light, len(part), effect.round(2).tolist())


if __name__ == "__main__":
    for edition in ("full", "lite"):
        compare(edition)
