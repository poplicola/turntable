"""Check the benefit of compact ground views on identical camera paths.

From the Horizon folder, run python tests/render_benchmark.py or supply
specific island JSON paths. Both passes render the same art and use the
same palette fitting, focus weights, lenses, and 47-bank storage.
"""

import argparse
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import bank
from islands import B, frame
from orbit128 import pack, render, world


def compare(path):
    scene = world.load(path)
    # Reference format: independent VRAM pages and a fixed 96-tile transfer.
    start = perf_counter()
    with (
        patch.object(bank, "extra_tiles", return_value=[0] * 128),
        patch.object(bank, "share_ground", return_value=False),
    ):
        baseline, _ = bank.bake(scene)
    base_seconds = perf_counter() - start
    start = perf_counter()
    packed, _ = bank.bake(scene)
    packed_seconds = perf_counter() - start
    if not len(baseline) == len(packed) == 47 * B:
        raise ValueError("The two archives must fit the same bank budget")
    marks = world.cells(scene)
    cell = marks.index("@")
    sites = [k for k, mark in enumerate(marks) if mark in "@*>+"]
    pos = 5632 + 2 * cell
    inks = ((np.minimum(render._colors(scene), 248) + 4) & 248).astype(np.int16)
    sample = []
    previous = [None, None]
    last_target = None
    shared = 0
    for angle in range(128):
        raw, xy = render.indexed_render(scene, angle)
        x, y = map(int, xy[cell])
        x = min(96, max(0, x - 80))
        y = min(96, max(0, y - 72))
        target = inks[raw[y : y + 128, x : x + 160]]
        # The 21x20 neighborhoods are in background coordinates. This
        # tests the tile detail under each marker even when the initial
        # camera position can't see it. Each site carries the same weight.
        sx, sy = xy[sites].astype(int).T
        cols = (sx[:, None, None] + np.arange(-10, 11)).clip(0, 255)
        rows = (sy[:, None, None] + np.arange(-13, 7)[:, None]).clip(0, 223)
        local = inks[raw[rows, cols]]
        errors = []
        for j, blob in enumerate((baseline, packed)):
            page = frame(blob, angle, scene)
            if page[pos : pos + 2] != bytes(xy[cell]):
                raise ValueError(f"Changed anchor at angle {angle}")
            picture = np.asarray(pack.decode(page))
            view = picture[y : y + 128, x : x + 160]
            if j and page[4737] & 16:
                shared += 1
            if angle % 32:
                if last_target is None or previous[j] is None:
                    raise ValueError("Missing preceding camera angle")
                # Count visible flashes only where the reference pixel
                # has the same RGB555 color on consecutive headings.
                stable = (target == last_target).all(axis=2)
                change = abs(view.astype(np.int16) - previous[j]).max(axis=2)
                errors.append(
                    float(((change >= 64) & stable).sum()) / max(1, int(stable.sum()))
                )
            previous[j] = view
            delta = np.abs(view - target)
            edges = np.abs(picture[rows, cols] - local)
            errors.extend(
                (
                    float(delta.mean()),
                    float((delta.max(axis=2) > 64).mean()),
                    float((edges.max(axis=3) > 64).mean()),
                )
            )
        last_target = target
        if not angle % 32:
            continue
        extra = packed[angle // 4 * B + (angle % 4) * 3584 + 3583]
        sample.append([extra, *errors])
    return dict(
        island=path.name,
        borrowed_views=shared,
        reference_seconds=round(base_seconds, 3),
        packed_seconds=round(packed_seconds, 3),
        sample=np.asarray(sample),
    )


def run(paths):
    reports = [compare(p) for p in paths]
    extra, flash_a, mae_a, bad_a, sites_a, flash_b, mae_b, bad_b, sites_b = (
        np.concatenate([r.pop("sample") for r in reports]).T
    )
    return dict(
        builds=reports,
        bytes_per_island=47 * B,
        moving_angles=len(extra),
        angles_using_spare_rows=int(np.count_nonzero(extra)),
        additional_tile_slots=int(extra.sum()),
        max_local_tiles=96 + int(extra.max()),
        # Among stable pixels in each moving frame, average the fraction
        # whose displayed color shifts by at least 64 on any channel.
        stable_pixel_flash_percent=dict(
            fixed=round(float(flash_a.mean() * 100), 4),
            packed=round(float(flash_b.mean() * 100), 4),
        ),
        interactive_large_error_percent=dict(
            fixed=round(float(sites_a.mean() * 100), 4),
            packed=round(float(sites_b.mean() * 100), 4),
        ),
        # Per color channel in RGB888, quantized to Game Boy Color precision.
        mean_absolute_error=dict(
            fixed=round(float(mae_a.mean()), 4), packed=round(float(mae_b.mean()), 4)
        ),
        # Count a pixel once when any channel misses by more than 64/255.
        large_error_percent=dict(
            fixed=round(float(bad_a.mean() * 100), 4),
            packed=round(float(bad_b.mean() * 100), 4),
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("islands", nargs="*", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            run(args.islands or sorted((ROOT / "islands").glob("*.json"))), indent=2
        )
    )
