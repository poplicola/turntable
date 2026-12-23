"""Generate a camera path from projected map anchors, independent of frame rate."""

from .world import WorldError, cells, directions

# One copy in the director bank alongside the sprite loader. This fits
# 8 shots at 240 ticks, the return to the player, and a landing mask.
MAGIC = b"TTFILM01"
SIZE = 6144
TRACK = 237
RETURN = 48


def settings(raw, pickups, views):
    if not isinstance(raw, dict) or raw.keys() - {"zoom", "flight", "shots", "orbit"}:
        raise WorldError("cinema accepts zoom, flight, orbit and shots")
    zoom, flight, shots = raw.get("zoom", True), raw.get("flight"), raw.get("shots", [])
    if type(zoom) is not bool:
        raise WorldError("cinema.zoom must be true or false")
    if flight is not None and (type(flight) is not int or not 0 <= flight <= pickups):
        raise WorldError(f"cinema.flight must be null or an integer from 0 to {pickups}")
    if not isinstance(shots, list) or len(shots) > 8:
        raise WorldError("cinema.shots takes up to 8 shots")
    limits = {"x": (0, 14), "z": (0, 14), "lens": (0, 2), "frames": (12, 240)}
    for n, shot in enumerate(shots, 1):
        if not isinstance(shot, dict) or shot.keys() != limits.keys():
            raise WorldError(f"Camera shot {n} needs x, z, lens and frames")
        for key, (lo, hi) in limits.items():
            if type(shot[key]) is not int or not lo <= shot[key] <= hi:
                raise WorldError(f"Camera shot {n} needs integer {key} from {lo} to {hi}")
    orbit = raw.get("orbit", False)
    if type(orbit) is not bool:
        raise WorldError("cinema.orbit must be true or false")
    if orbit and (not shots or shots[0]["lens"] != 2 or shots[0]["frames"] < 2 * views + 1):
        raise WorldError(
            f"An opening orbit needs a sky shot first (lens 2, at least {2 * views + 1} frames)"
        )
    return {"zoom": zoom, "flight": flight, "shots": shots, "orbit": orbit}


def lenses(w):
    n = w["views"]
    for lens in range(3 if "cinema" in w else 1):
        for i in range(n):
            yield i, lens
    if "cinema" in w:
        for grade in (1, 2, 3, 5, 6, 7):
            for i in range(0, n, n // 4):
                yield i, grade / 4


def banks(w):
    if "cinema" in w:
        return 256 if w["views"] == 64 else 128
    return 2 * w["views"]


def track(w, pages):
    shots = w.get("cinema", {}).get("shots", [])
    if not shots:
        return b""
    north = {
        int(lens * 4): page for (angle, lens), page in zip(lenses(w), pages, strict=True) if not angle
    }
    camera = bytearray()
    start = cells(w).index("@")
    home = {"x": start % 15, "z": start // 15, "lens": 0, "frames": RETURN}
    prev = shots[0]
    for j, target in enumerate([*shots, home]):
        length = target["frames"]
        duration = length**3
        for tick in range(1, length + 1):
            # Smoothstep keeps the contact points still at each end of a shot.
            i = tick * tick * (3 * length - 2 * tick)
            # Keep all arithmetic integral, including ties on a descending pan.
            t = duration - i
            grade = (8 * (prev["lens"] * t + target["lens"] * i) + duration) // (2 * duration)
            buf = north[grade]
            # Sky has no pan. Its otherwise unused grade range carries
            # the orbit angle. Both ends face north, so the next zoom can
            # reuse the usual quarter-turn transition pages.
            angle = 0
            if not j and w["cinema"].get("orbit"):
                angle = ((tick - 1) * w["views"] // (length - 1)) % w["views"]
            camera.append(grade + angle)
            for axis, center, wide in ((0, 80, 48), (1, 72, 32)):

                def anchor(point, axis=axis, center=center, buf=buf):
                    xy = buf[5632 + 2 * (point["z"] * 15 + point["x"]) + axis]
                    return max(0, min(96, xy - center))

                mix = anchor(prev) * t + anchor(target) * i
                k = max(0, grade - 4)
                camera.append(((4 - k) * mix + wide * k * duration + 2 * duration) // (4 * duration))
        prev = target
    return bytes(camera)


def program(w, pages):
    scene = w["cinema"]
    path = track(w, pages)
    flights = scene["flight"]
    data = bytearray(MAGIC)
    data.extend([int(scene["zoom"]), 255 if flights is None else flights])
    data.extend((len(path) // 3).to_bytes(2, "little"))
    terrain = cells(w)
    reachable = directions(w, terrain.index(">"))
    for i, c in enumerate(terrain):
        data.append(2 if c in ".=@" and reachable[i] != 255 else int(c in "*>"))
    assert len(data) == TRACK
    data.extend(path)
    assert len(data) <= SIZE
    return data.ljust(SIZE, b"\0")
