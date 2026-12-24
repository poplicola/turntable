"""Run from a checkout with PYTHONPATH=. python tests/visual_sweep.py.

Read back all packed example views. Track 5x5 patches at walkable anchors
through each complete revolution including the last-to-first transition.
Compare only samples whose reference swatch stays the same in both frames.
"""

import json
from pathlib import Path

import numpy as np

import turntable
from turntable.cinema import lenses
from turntable.pack import pack_view
from turntable.render import _PATH, _colors, indexed_render
from turntable.world import WALK, validate


def audit(w):
    walk = np.array([i for i, c in enumerate("".join(w["map"])) if c in WALK])
    frames = {}
    errors = []
    clipped = 0
    peak = 0
    path = matched = 0
    for angle, lens in lenses(w):
        data, (im, xy), stats = pack_view(w, angle, lens)
        peak = max(peak, stats["tiles"])
        assert peak <= 240 and len(data) == 6371
        assert np.array_equal(np.frombuffer(data[5632:6082], np.uint8).reshape(225, 2), xy)
        errors.append(stats["error"])
        u, v = xy[walk].astype(int).T
        clipped += int(((u < 4) | (u > 252) | (v < 16) | (v >= 224)).sum())
        if lens not in (0, 1, 2):
            continue
        y = (v[:, None, None] + np.arange(-2, 3)[:, None]).clip(0, 223)
        x = (u[:, None, None] + np.arange(-2, 3)).clip(0, 255)
        raw = indexed_render(w, angle, lens=lens)[0]
        rgb = np.asarray(im)
        if w.get("cinema", {}).get("light") == "dawn":
            raw[:48] = 255
        trail = raw == _PATH
        path += int(trail.sum())
        matched += int((np.max(abs(rgb[trail].astype(int) - _colors(w)[_PATH]), axis=1) <= 32).sum())
        clip = np.frombuffer(data[6146:], np.uint8)[walk] // 42
        frames.setdefault(lens, []).append((raw[y, x], rgb[y, x], clip))
    flicker = flips = changed = samples = clips = total = 0
    for lens, cycle in frames.items():
        assert len(cycle) == w["views"]
        for i, (src, rgb, clip) in enumerate(cycle):
            prev, old, prior = cycle[i - 1]
            stable = (src == prev) & (src != 255)
            flicker += int(abs(rgb[stable].astype(int) - old[stable]).sum())
            samples += int(stable.sum())
            changed += int((clip != prior).sum())
            flips += int(((clip != prior) & (prior == cycle[(i + 1) % len(cycle)][2])).sum())
            clips += int((clip > 0).sum())
            total += len(clip)
    return {
        "pages": len(errors),
        "peak_tiles": peak,
        "mae": round(sum(errors) / len(errors), 4),
        "trail_recall": round(matched / max(1, path), 4),
        "stable_samples": samples,
        "temporal_mae": round(flicker / (3 * samples), 4),
        "anchor_samples": total,
        "out_of_bounds": clipped,
        "occluded": clips,
        "clip_changes": changed,
        "one_view_reversals": flips,
    }


if __name__ == "__main__":
    examples = Path(turntable.__file__).resolve().parents[1] / "examples"
    print(
        json.dumps(
            {
                p.stem: audit(validate(json.loads(p.read_text())))
                for p in sorted(examples.glob("*.json"))
            },
            indent=2,
        )
    )
