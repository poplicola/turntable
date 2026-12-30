"""Geometry checks without a cartridge, compiler or emulator."""

import json
from pathlib import Path

import numpy as np
from path import actors, camera, project, routes

route = json.loads((Path(__file__).parent / "sunspire.json").read_text())
poses = camera(route)
bases = poses[:, 1:]
np.testing.assert_allclose(bases @ bases.transpose(0, 2, 1) - np.eye(3), 0, atol=1e-12)
np.testing.assert_allclose(np.linalg.det(bases), 1)
assert np.min(np.sum(bases[:-1] * bases[1:], axis=2)) > 0.99
all_views, compiled, offsets = routes(route, poses)
assert len(all_views) == len(compiled) + 1
for start, end, maneuver, gate, x, y in route["choices"]:
    offset = offsets[start]
    branch = all_views[start+offset:end+offset]
    center = route["gates"][gate-1][0]
    assert compiled[center+offset,18] == 1 and compiled[center,18] == 0
    assert list(compiled[center+offset,4:6]) == [112+x,121+y]
    np.testing.assert_allclose(branch[0],all_views[start],atol=1e-10)
    joined = np.concatenate([branch, all_views[end:end+1]])[:,1:]
    np.testing.assert_allclose(np.linalg.det(joined),1,atol=1e-10)
    assert np.min(np.sum(joined[:-1] * joined[1:], axis=2)) > 0.99
    mid = (end-start)//2
    if maneuver == "LOOP":
        assert branch[mid,3,2] < -.99
    elif maneuver == "ROLL":
        assert branch[mid,2,1] < -.98
    else:
        assert branch[mid,0,1] < all_views[start+mid,0,1]-5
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
