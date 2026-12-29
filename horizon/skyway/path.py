"""Keyframes use continuous degrees, including beyond 360. The local frame
is analytic at vertical pitch so the horizon never snaps at the poles."""

import math

import numpy as np


def spline(keys, t):
    a = np.array(keys, dtype=float)
    x, y = a[:, 0], a[:, 1:]
    if (
        not np.all(np.isfinite(a))
        or x[0] != 0
        or np.any(np.diff(x) <= 0)
        or np.any(np.floor(x) != x)
        or len(a) < 2
    ):
        raise ValueError("Camera keys must start at 0 and increase in whole frames")
    tangent = np.gradient(y, x, axis=0)
    j = np.searchsorted(x, t, "right").clip(1, len(a) - 1)
    h = x[j] - x[j - 1]
    u = (t - x[j - 1]) / h
    return (
        (1 - u) ** 2 * (1 + 2 * u) * y[j - 1].T
        + u * u * (3 - 2 * u) * y[j].T
        + (u * (1 - u) * h) * ((1 - u) * tangent[j - 1].T - u * tangent[j].T)
    ).T


def camera(spec):
    keys = spec["keys"]
    if len(keys) < 2 or any(len(k) != 4 or type(k[0]) != int for k in keys):
        raise ValueError("Each key needs an integer frame index, yaw, pitch and bank")
    if len(spec["start"]) != 3 or not np.all(np.isfinite(spec["start"])):
        raise ValueError("Start needs three finite world coordinates")
    if type(spec["seed"]) != int or not 0 <= spec["seed"] <= 2147483647:
        raise ValueError("Seed must be a nonnegative 31-bit integer")
    n = keys[-1][0]
    if not 120 <= n <= 1536 or not 65 <= spec["focal"] <= 160 or not 0.25 <= spec["speed"] <= 2:
        raise ValueError("Use 120–1536 views, focal 65–160 and speed 0.25–2")
    t = np.arange(n + 1)
    yaw, pitch, bank = np.radians(spline(keys, t)).T
    cy, cp, cb = np.cos([yaw, pitch, bank])
    sy, sp, sb = np.sin([yaw, pitch, bank])
    fw = np.array([sy * cp, sp, cy * cp]).T
    right = np.array([cy, sy * 0, -sy]).T
    up = np.cross(fw, right)
    r = cb[:, None] * right - sb[:, None] * up
    u = sb[:, None] * right + cb[:, None] * up
    pos = np.empty_like(fw)
    pos[0] = spec["start"]
    pos[1:] = pos[0] + np.cumsum((fw[1:] + fw[:-1]) * (spec["speed"] * 0.5), axis=0)
    if not np.isfinite(pos).all() or pos[:, 1].min() < 4:
        raise ValueError(
            f"Flight touches water. Raise start by {math.ceil(5 - pos[:, 1].min())} units"
        )
    return np.stack([pos, r, u, fw], axis=1)


def project(frame, pt, focal):
    pos, r, u, f = frame
    d = pt - pos
    depth = f @ d
    if depth < 1:
        return None
    return np.array([80 + (r @ d) * focal / depth, 72 - (u @ d) * focal / depth, depth])


def actors(spec, cam):
    """Store an origin and two projected axes per beacon. A variable glide
    offset is applied on cartridge. The final pose is the collision pose."""
    n = len(cam) - 1
    out = np.zeros((n, 128), dtype="u1")
    out[:, 0] = 255
    out[:, 12] = np.clip(5 + np.rint(cam[:-1, 3, 1] * 2), 3, 7).astype("u1") * 16 + 4
    prev = -15
    gates = spec["gates"]
    if type(spec["goal"]) != int or not 1 <= spec["goal"] <= len(gates) <= 24:
        raise ValueError("Check beacon count or goal")
    for i, (at, x, y, amplitude) in enumerate(gates):
        if any(type(k) != int for k in (at, x, y, amplitude)) or amplitude < 0:
            raise ValueError("Use whole numbers for crossings and a nonnegative drift")
        if not prev + 68 <= at < n - 8 or abs(x) + amplitude > 54 or not -32 <= y <= 32:
            raise ValueError(f"Beacon {i + 1} is unreachable or too close to another")
        prev = at
        pos, r, u, fw = cam[at]
        f = spec["focal"]
        unit = 13 / f
        origin = pos + fw * 13 + r * (x * unit) - u * ((y + 17) * unit)
        for j in range(max(0, at - 66), at + 1):
            center = project(cam[j], origin, f)
            if center is None:
                continue
            ax = project(cam[j], origin + r * (unit * 8), f)
            ay = project(cam[j], origin - u * (unit * 8), f)
            if ax is None or ay is None:
                continue
            if not (-25 < center[0] < 185 and -20 < center[1] < 165):
                continue
            vals = [*np.rint(center[:2]), *np.rint((ax - center)[:2]), *np.rint((ay - center)[:2])]
            if any(v < -32 or v > 223 for v in vals):
                continue
            out[j, :10] = [
                i,
                at - j,
                int(amplitude),
                round(8 * min(1, 13 / center[2])),
                *[int(v + 32) for v in vals],
            ]
        wobble = round(16 * math.sin((at // 2 % 32) * math.pi / 16)) * amplitude // 16
        out[out[:, 0] == i, 10:12] = [80 + x + wobble, 89 + y]
        if out[at, 0] != i:
            raise ValueError("Missing crossing")
    return out
