"""Airlift. Author two-part flights and build a native rescue cartridge."""

from . import HERE, build, routes


def generate(seed="142", title="AIRLIFT", world_seed=317):
    """Make a gentle training river, then a canyon and a busy night port."""
    spec = routes.generate(seed, title, world_seed=world_seed)
    spec["mission"] = "rescue"
    plans = (
        ("FIRST LIFT", 14, [(0, 12, 9, 30), (-15, 13, 19, 33)]),
        ("SUNSET PASS", 12, [(-14, 14, 18, 36), (26, 10, -18, 35), (-24, 13, 26, 38)]),
        ("NIGHT SHIFT", 10, [(24, 12, -21, 39), (-29, 14, 20, 32),
                             (-18, 11, 35, 41), (-33, 13, 12, 37)]),
    )
    for i, (r, (name, radius, pairs)) in enumerate(zip(spec["routes"], plans, strict=True)):
        del r["gates"], r["need"]
        r["world"].update(towers=i + 1, width=(42, 48, 53)[i], turn=(17, 15, 12)[i])
        r.update(name=name, radius=radius, rescues=[
            dict(raft=[x, y], pad=[px, py]) for x, y, px, py in pairs
        ])
    return spec


def flight(spec):
    """Convert editable raft and pad positions into the engine's packed route."""
    routes._keys(spec, ("title", "routes", "mission"), "Rescue")
    if spec["mission"] != "rescue":
        raise ValueError("Expected a rescue mission")
    if not isinstance(spec["routes"], list) or not 1 <= len(spec["routes"]) <= 6:
        raise ValueError("Give the game one to six routes")
    tracks = []
    for i, route in enumerate(spec["routes"], 1):
        name = f"Route {i}"
        routes._keys(route, ("name", "rescues", "speed", "radius", "light"), name, ("music", "world", "hover"))
        r = dict(route)
        pairs = r.pop("rescues")
        if not isinstance(pairs, list) or not 2 <= len(pairs) <= 14:
            raise ValueError(f"{name} needs 2–14 rescues")
        gates = []
        for j, pair in enumerate(pairs, 1):
            label = f"{name} rescue {j}"
            routes._keys(pair, ("raft", "pad"), label)
            for target, low, high in (("raft", 10, 16), ("pad", 28, 46)):
                xy = pair[target]
                if not isinstance(xy, list) or len(xy) != 2:
                    raise ValueError(f"{label} {target} needs [x, altitude]")
                x, y = xy
                routes._number(x, label + " x", -44, 44)
                routes._number(y, label + " altitude", low, high)
                gates.append(dict(x=x, height=y, bend=x // 4))
        tracks.append(dict(r, gates=gates, need=len(gates)))
    plan = dict(title=spec["title"], routes=tracks)
    routes.check(plan)
    return plan


def cartridge(spec):
    plan = flight(spec)
    return build.cartridge(plan, HERE / "rescue-runtime.json", rescue=True)
