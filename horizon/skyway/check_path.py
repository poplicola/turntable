"""Geometry checks without a cartridge, compiler or emulator."""

import json
from pathlib import Path

import numpy as np
from path import actors, camera, project

route = json.loads((Path(__file__).parent / "sunspire.json").read_text())
poses = camera(route)
bases = poses[:, 1:]
np.testing.assert_allclose(bases @ bases.transpose(0, 2, 1) - np.eye(3), 0, atol=1e-12)
np.testing.assert_allclose(np.linalg.det(bases), 1)
assert np.min(np.sum(bases[:-1] * bases[1:], axis=2)) > 0.99
np.testing.assert_allclose(
    poses[[304, 342, 380, 418], 3], [[0, 1, 0], [0, 0, -1], [0, -1, 0], [0, 0, 1]], atol=1e-12
)
for frame in poses[::7]:
    pos, right, up, forward = frame
    assert project(frame, pos - forward, route["focal"]) is None
    np.testing.assert_allclose(
        project(frame, pos + forward * 99 + right * 16 + up * 19, 99), [96, 53, 99], atol=1e-10
    )
cards = actors(route, poses)
for i, (at, x, y, drift) in enumerate(route["gates"]):
    assert list(cards[at, :10]) == [i, 0, drift, 8, 112 + x, 121 + y, 40, 32, 32, 40]
    assert abs(int(cards[at, 10]) - 80 - x) <= drift
    assert cards[at, 11] == 89 + y
for override in [
    {"goal": 13},
    {"start": [0, 1, 0]},
    {"keys": [[0, 0, 0, 0], [0, 0, 0, 10], [300, 0, 0, 0]]},
    {"gates": [[80, 54, 4, 5]], "goal": 1},
]:
    try:
        spec = route | override
        actors(spec, camera(spec))
    except ValueError:
        continue
    raise AssertionError(override)
print("Camera handedness, continuity, loop, depth, gate projections and invalid paths passed")
