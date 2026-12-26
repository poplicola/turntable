"""Exact palette selection, shared patterns and cache recovery on small boards."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from cabinet import build, scenery
from cabinet.stages import MODES, project
from orbit128.pack import _reuse, _swatches


class BoardPacking(unittest.TestCase):
    def test_quantize_matches_per_pixel_costs(self):
        rng = np.random.default_rng(784)
        pixels = rng.integers(0, 28, (112, 160), dtype=np.uint8)
        tiles = pixels.reshape(14, 8, 20, 8).transpose(0, 2, 1, 3).reshape(280, 64)
        for mode in MODES:
            for stage in range(3):
                pal = scenery.palette(mode, stage)
                nearest, losses = _swatches(pal.tobytes(), pal.tobytes())
                groups = losses[tiles].sum(axis=1).argmin(axis=1)
                inks = nearest[tiles, groups[:, None]].reshape(-1, 8, 8)
                expected = (*_reuse(inks), groups)
                actual = scenery.quantize(pixels, pal)
                for a, b in zip(actual, expected, strict=True):
                    np.testing.assert_array_equal(a, b)

    def test_over_budget_preserves_shared_tiles(self):
        # Deliberately exceed the limits of a normal authored board.
        rng = np.random.default_rng(54)
        patterns = rng.integers(0, 4, (280, 8, 8), dtype=np.uint8)
        patterns[0].fill(0)
        view = (
            patterns,
            np.arange(280),
            np.zeros(280, int),
            np.ones(280, int),
            np.zeros(280, int),
        )
        atlas = {p.tobytes(): i for i, p in enumerate(patterns[: scenery.COMMON])}
        data, losses = scenery.encode(
            view, scenery.palette("golf", 0), 0, bytes(98), atlas
        )
        self.assertEqual(losses, 24)
        ids = np.frombuffer(data, np.uint8, 280, 3424) ^ 128
        np.testing.assert_array_equal(ids[:42], np.arange(214, 256))
        self.assertTrue((ids[42:] < 214).all())

    def test_rebuild_only_damaged_stage(self):
        game = project("vault")
        with TemporaryDirectory() as root:
            jobs = [
                ("vault", i, s, (Path(root), "test"))
                for i, s in enumerate(game["stages"])
            ]
            expected = build._pages(jobs, 1)
            path = build._cache_path(jobs[1])
            original = path.read_bytes()
            with (
                patch.object(build, "ProcessPoolExecutor", side_effect=AssertionError),
                patch.object(build, "pack_stage", wraps=scenery.pack_stage) as render,
            ):
                self.assertEqual(build._pages(jobs, 4), expected)
                render.assert_not_called()
                for broken in (original[:100], bytes(32) + original[32:]):
                    path.write_bytes(broken)
                    self.assertEqual(build._pages(jobs, 4), expected)
                    render.assert_called_once_with(*jobs[1][:3])
                    self.assertEqual(path.read_bytes(), original)
                    render.reset_mock()
