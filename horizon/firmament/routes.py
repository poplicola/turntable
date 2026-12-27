"""Editable gate coordinates and rules for a Flightway cartridge."""

import random
import re

import soundtrack

from .land import LIGHTS
from . import world

THEMES = {"sun": "thermals", "ember": "regatta", "moon": "undertow"}


def generate(seed="142", title="FLIGHTWAY", world_seed=None):
    if world_seed is not None:
        _number(world_seed, "Landscape seed", 0, 65535)
    title = title.upper()
    rng = random.Random(str(seed))
    identity = soundtrack.signature(seed, title)
    routes = []
    for stage, (name, light, need, speed, radius, points) in enumerate([
        ("BRIGHT REACH", "sun", 5, 3, 15, [
            (0, 26), (-18, 28), (-28, 39), (0, 20), (25, 15), (34, 31), (12, 40), (0, 26)
        ]),
        ("CINDER RIDGE", "ember", 7, 4, 14, [
            (0, 23), (26, 36), (34, 18), (3, 12), (-30, 15), (-37, 34),
            (-5, 42), (33, 24), (22, 13), (-16, 20), (-32, 37)
        ]),
        ("STAR CHANNEL", "moon", 10, 5, 13, [
            (-14, 35), (25, 16), (39, 31), (0, 43), (-39, 24), (-17, 12),
            (30, 37), (14, 15), (-29, 14), (-38, 41), (0, 19), (38, 40),
            (0, 15), (-34, 34)
        ]),
    ]):
        direction = rng.choice((-1, 1))
        gates = []
        for i, (x, h) in enumerate(points):
            spread = 0 if i == 0 else 2 + stage
            x = direction * x + rng.randint(-spread, spread)
            h = min(45, max(11, h + rng.randint(-spread, spread)))
            bend = rng.randint(-11 - 2 * stage, 11 + 2 * stage)
            gates.append(dict(x=x, height=h, bend=bend))
        routes.append(
            dict(
                name=name,
                light=light,
                need=need,
                speed=speed,
                radius=radius,
                gates=gates,
                music=soundtrack.arrange(identity, THEMES[light], stage),
            )
        )
    if world_seed is not None:
        for i, route in enumerate(routes):
            route["world"] = world.variation(world_seed, i)
    return dict(title=title, routes=routes)


def _keys(data, keys, label, optional=()):
    if not isinstance(data, dict) or not set(keys) <= data.keys() <= set(keys) | set(optional):
        raise ValueError(f"{label} needs {', '.join(keys)}")


def _name(s, label, limit):
    if not isinstance(s, str) or not re.fullmatch(r"[A-Z0-9](?:[A-Z0-9 ]*[A-Z0-9])?", s) or len(s) > limit:
        raise ValueError(f"{label} needs 1–{limit} capital letters, digits or spaces")


def _number(n, label, lo, hi):
    if type(n) is not int or not lo <= n <= hi:
        raise ValueError(f"{label} needs a whole number from {lo} to {hi}")


def check(spec):
    _keys(spec, ("title", "routes"), "Game")
    _name(spec["title"], "Title", 15)
    routes = spec["routes"]
    if not isinstance(routes, list) or not 1 <= len(routes) <= 6:
        raise ValueError("Give the game one to six routes")
    for i, route in enumerate(routes, 1):
        label = f"Route {i}"
        _keys(route, ("name", "light", "need", "speed", "radius", "gates"), label, ("music", "world", "hover"))
        _name(route["name"], label, 14)
        if route["light"] not in tuple(LIGHTS):
            raise ValueError(f"{label} light needs sun, ember or moon")
        gates = route["gates"]
        if not isinstance(gates, list) or not 3 <= len(gates) <= 28:
            raise ValueError(f"{label} needs 3–28 gates")
        _number(route["need"], label + " need", 1, len(gates))
        _number(route["speed"], label + " speed", 3, 5)
        _number(route["radius"], label + " radius", 10, 16)
        for j, gate in enumerate(gates, 1):
            at = f"{label} gate {j}"
            _keys(gate, ("x", "height", "bend"), at)
            _number(gate["x"], at + " x", -44, 44)
            _number(gate["height"], at + " height", 10, 46)
            _number(gate["bend"], at + " bend", -16, 16)
        if "hover" in route:
            n = route["hover"]
            # JSON has one number type. Match the browser's whole-number
            # check even when a Python JSON parser returns 48.0 as a float.
            if type(n) not in (int, float) or not 0 <= n <= 90 or n != int(n):
                raise ValueError(f"{label} hover needs a whole number from 0 to 90")
            if 0 < n < 24:
                raise ValueError(f"{label} hover needs 0 or 24–90 frames")
        if "world" in route:
            world.check(route["world"], label + " landscape")
        soundtrack.validate(route.get("music", "auto"))


def encode(route):
    page = bytearray(256)
    name = route["name"].encode("ascii")
    page[: len(name)] = name
    page[16:21] = bytes((
        len(route["gates"]), route["need"], route["speed"],
        list(LIGHTS).index(route["light"]), route["radius"],
    ))
    page[25] = int(route.get("hover", 0))
    for i, gate in enumerate(route["gates"]):
        off = 32 + 3 * i
        page[off : off + 3] = bytes((gate["x"] & 255, gate["height"], gate["bend"] & 255))
    page[128:] = soundtrack.compile_track(route.get("music", "auto"), THEMES[route["light"]])
    return bytes(page)
