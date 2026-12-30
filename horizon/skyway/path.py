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


def routes(spec, original):
    """Generate a continuous cruise and optional detours with matched endpoints.

    A separate page address is enough to change the view, ring projections,
    wind and scoring together. Even lengths preserve VRAM page parity.
    """
    choices = spec.get("choices", [])
    if not choices:
        return original, actors(spec, original), {}
    n = len(original) - 1
    cruise = original.copy()
    if n % 2:
        raise ValueError("Cruise must have an even duration")
    stunt = cruise.copy()
    gates = list(spec["gates"])
    offsets, starts, extra, bonus, previous = {}, [], n, [], 0
    for a, b, kind, index, x, y in choices:
        if (not all(type(v) is int for v in (a,b,index,x,y))
                or [a,b,kind] not in spec["maneuvers"] or not previous < a < b < n
                or (a | b) & 1 or b-a < 64 or kind not in ("LOOP","DIVE","ROLL")
                or not 1 <= index <= len(gates)):
            raise ValueError("Check the maneuver window and bonus gate")
        at = gates[index - 1][0]
        if not a+60 <= at < b:
            raise ValueError("Show the whole bonus approach on its selected route")
        gates[index - 1] = [at, x, y, 0]
        bonus.append(at)
        offsets[a] = extra - a
        extra += b-a
        if extra > 1536:
            raise ValueError("Alternate views exceed the 8 MiB cartridge")
        starts.append(slice(a,b))
        previous=b
        t = np.linspace(0,2*np.pi,b-a+1)
        part=stunt[a:b+1]
        pos,r,u,f=part.transpose(1,0,2)
        if kind == "ROLL":
            # Zero extra angular velocity at both joins.
            angle=(t-np.sin(t)*0.72)[:,None]
            r[:],u[:]=r*np.cos(angle)+u*np.sin(angle),u*np.cos(angle)-r*np.sin(angle)
        elif kind == "LOOP":
            if not np.allclose(part[:,1:],part[0,1:]):
                raise ValueError("A loop needs a straight approach")
            # Slow cruise along the loop axis, with a smooth entry and
            # exit. The vertical arc has the same tangent at either end.
            axis=f[0].copy()
            step=spec["speed"]*(1-.86*np.sin(t/2)**.6)
            dist=np.cumsum((step[:-1]+step[1:])/2)
            shift=pos[0]+axis*dist[-1]-pos[-1]
            for path in (cruise,stunt):
                path[b:,0]+=shift
                path[a+1:b+1,0]=path[a,0]+dist[:,None]*axis
            pos[:]+=17*(np.sin(t)[:,None]*axis+(1-np.cos(t))[:,None]*u)
            slope=34*np.pi/(b-a)
            ang=np.arctan2(slope*np.sin(t), step+slope*np.cos(t))[:,None]
            u[:],f[:]=u*np.cos(ang)-f*np.sin(ang),f*np.cos(ang)+u*np.sin(ang)
        else:
            # Sweep down to the sea, then climb back onto the same course.
            h=min(32,float(pos[:,1].min())-6)
            if h<6:
                raise ValueError("A dive needs more altitude")
            pos[:,1]-=h*(1-np.cos(t))/2
            dy=-h*np.pi/(b-a)*np.sin(t)
            f[:,1]+=dy/spec["speed"]
            f[:]/=np.linalg.norm(f,axis=1)[:,None]
            r[:]=np.cross(u,f)
            r[:]/=np.linalg.norm(r,axis=1)[:,None]
            u[:]=np.cross(f,r)
        if not np.allclose(stunt[[a,b]],cruise[[a,b]],atol=1e-7):
            raise ValueError("Discontinuous maneuver")
    main=actors(spec,cruise)
    side=actors(spec | {"gates":gates},stunt)
    for at in bonus:
        side[at-60:at+1,18]=1
    poses=np.concatenate([cruise[:-1],*[stunt[s] for s in starts],cruise[-1:]])
    return poses,np.concatenate([main,*[side[s] for s in starts]]),offsets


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
        # The fixed crossing point is usable even when the hoop is behind
        # the camera. Adjacent approaches never overlap (68 views minimum).
        first = max(0, at - 60)
        out[first:at + 1, 13] = np.arange(at - first + 1, 0, -1)
        out[first:at + 1, 14:16] = out[at, 10:12]
        if out[at, 0] != i:
            raise ValueError("Missing crossing")
    # Optional precision lanes. Numbers are one-based in the course file.
    # Mark the same 61 views as the normal aim point, including occlusion.
    seen = set()
    for index, x, y in spec.get("doubles", []):
        if (any(type(v) is not int for v in (index, x, y))
                or not 1 <= index <= len(gates) or index in seen
                or abs(x) > 50 or abs(y) > 28):
            raise ValueError("Check the double gate number and its coordinates")
        seen.add(index)
        at = gates[index - 1][0]
        if abs(int(out[at, 14]) - (x + 80)) < 36:
            raise ValueError("Separate the two lanes by at least 36 pixels")
        out[max(0, at - 60):at + 1, 16:18] = x + 80, y + 89
    return out
