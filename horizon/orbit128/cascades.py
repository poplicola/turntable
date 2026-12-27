"""Depth-tested spillways authored on highland shoreline cells.

The compiler rasterizes world-space facets into the same depth buffer as the
terrain. Each curtain, rim and foam pool therefore turns and occludes with the
island; no foreground sprite or extra cartridge runtime work is required.
"""
import numpy as np
from .render import _DEEP, _WATER, _SURF, _LIGHT, _ROCK, _INK, _TREE, _SHADE

DIRECTIONS = {'north': (0, -1), 'east': (1, 0), 'south': (0, 1), 'west': (-1, 0)}


def validate(w, error):
    falls = w.get('waterfalls', [])
    if not isinstance(falls, list) or len(falls) > 4:
        raise error('waterfalls needs a list of up to four shoreline spillways')
    if falls and (w.get('terrain') != 'highlands' or w['camera'] != 'perspective'):
        raise error('waterfalls needs highlands terrain and a perspective camera')
    used = set()
    for f in falls:
        if (not isinstance(f, dict) or set(f) != {'x', 'z', 'edge'}
            or type(f['x']) is not int or type(f['z']) is not int
            or not isinstance(f['edge'], str) or f['edge'] not in DIRECTIONS):
            raise error('Each waterfall needs integer x, z and edge=north, east, south or west')
        x, z = f['x'], f['z']
        dx, dz = DIRECTIONS[f['edge']]
        if (not 1 <= x <= 13 or not 1 <= z <= 13
            or w['map'][z][x] not in '.=#'
            or int(w['heights'][z][x]) < 1
            or w['map'][z + dz][x + dx] != '~'):
            raise error('Place each waterfall on elevated ground, trail or rock beside water')
        if (x, z) in used:
            raise error('Use only one waterfall per shoreline cell')
        used.add((x, z))


def draw(pixels, depth, world, c, s, view):
    from .highlands import surface
    field, _ = surface(tuple(world['map']), tuple(world['heights']), world['theme'], world.get('shading', False))

    from .geometry import Raster
    mesh = Raster(pixels, depth, c, s, view)
    triangle, quad = mesh.triangle, mesh.quad

    for f in world.get('waterfalls', []):
        x, z = f['x'] - 7, f['z'] - 7
        dx, dz = DIRECTIONS[f['edge']]
        height = max(.35, field[f['z'] * 24 + 12, f['x'] * 24 + 12] / 256)
        def p(across, forward, h):
            return x + dx * forward - dz * across, z + dz * forward + dx * across, h
        # Stone cheeks give the stream a clear lip and side silhouette.
        for side in (-1, 1):
            a, b = sorted((side * .27, side * .38))
            quad([p(a, .08, height), p(b, .08, height), p(b, .62, height), p(a, .62, height)], _SHADE)
            quad([p(side * .38, .1, height), p(side * .38, .62, height), p(side * .38, .62, -.32), p(side * .38, .1, -.32)], _DEEP)
            quad([p(a, .62, height), p(b, .62, height), p(b, .62, -.32), p(a, .62, -.32)], _TREE)
        # A shallow channel is visible on the upper surface, then drops.
        quad([p(-.27, -.22, height + .018), p(.27, -.22, height + .018), p(.27, .64, height + .018), p(-.27, .64, height + .018)], _WATER)
        # Broken pale strands widen into the splash, avoiding a solid pillar.
        for segment in range(4):
            t0, t1 = segment / 4, (segment + 1) / 4
            h0, h1 = height * (1 - t0) - .34 * t0, height * (1 - t1) - .34 * t1
            f0, f1 = .65 + .13 * t0, .65 + .13 * t1
            width0, width1 = .27 + .08 * t0, .27 + .08 * t1
            shift0, shift1 = .025 * (segment % 2), .025 * ((segment + 1) % 2)
            for a, b, ink in ((-1, -.46, _SURF), (-.46, .12, _LIGHT), (.12, .72, _SURF), (.72, 1, _WATER)):
                quad([p(a * width0 + shift0, f0, h0 + .025), p(b * width0 + shift0, f0, h0 + .025),
                      p(b * width1 + shift1, f1, h1), p(a * width1 + shift1, f1, h1)], ink)
        # Fill the impact pool so the falling sheet visibly meets the sea.
        center = p(0, .86, -.32)
        for radius, ink in ((.43, _SURF), (.20, _LIGHT)):
            for k in range(12):
                a, b = k * np.pi / 6, (k + 1) * np.pi / 6
                triangle(center, p(np.cos(a) * radius, .86 + np.sin(a) * radius * .7, -.32),
                         p(np.cos(b) * radius, .86 + np.sin(b) * radius * .7, -.32), ink)
        # Broken outer ripple stays on the world water plane during a turn.
        radius = .63
        for k in range(16):
            if k in (2, 3, 9, 10):
                continue
            a, b = k * np.pi / 8, (k + 1) * np.pi / 8
            points = [p(np.cos(t) * r, .86 + np.sin(t) * r * .7, -.32)
                      for t, r in ((a, radius), (b, radius), (b, radius - .10), (a, radius - .10))]
            quad(points, _SURF)
