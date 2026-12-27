"""Hollow stone gates and octagonal lookout towers for highland maps."""
from math import sin, cos, pi
from .geometry import Raster
from .render import _LIGHT, _ROCK, _SHADE, _TREE, _INK, _PATH, _ROOF, _GRASS


def draw(pixels, depth, c, s, view, x, z, height, kind, amount=1):
    mesh = Raster(pixels, depth, c, s, view)
    cx, cz = x - 7, z - 7
    height_scale = .46 + .54 * min(1, max(0, amount))
    rotate = (x + z) % 2
    def point(a, b, h):
        if rotate:
            a, b = -b, a
        return cx + a, cz + b, height + h * height_scale
    def quad(points, ink):
        mesh.quad([point(*p) for p in points], ink)
    outlines = []
    def line(a,b,ink=_INK):
        outlines.append((point(*a),point(*b),ink))
    def block(x0, z0, x1, z1, low, high):
        sides = ((x0,z0),(x1,z0),(x1,z1),(x0,z1))
        for i,(a,b) in enumerate(sides):
            u,v=sides[(i+1)%4]
            quad([(a,b,low),(u,v,low),(u,v,high),(a,b,high)], _LIGHT if (i+rotate)%4 in (0,3) else _ROCK)
        quad([(a,b,high) for a,b in sides], _LIGHT)
    if kind == 'H':
        # The opening is actual empty space, including both reveals and soffit.
        for side in (-1,1):
            a,b=sorted((side*.29,side*.53))
            block(a,-.32,b,.32,0,.88)
            block(a-.06,-.38,b+.06,.38,0,.16)
            block(a-.035,-.36,b+.035,.36,.70,.83)
        for k in range(7):
            a,b=k*pi/7,(k+1)*pi/7
            inner=[(.29*cos(t),.88+.29*sin(t)) for t in (a,b)]
            outer=[(.53*cos(t),.88+.53*sin(t)) for t in (a,b)]
            for side in (-.32,.32):
                quad([(inner[0][0],side,inner[0][1]),(inner[1][0],side,inner[1][1]),
                      (outer[1][0],side,outer[1][1]),(outer[0][0],side,outer[0][1])],_LIGHT if side<0 else _ROCK)
            for ring,ink in ((inner,_TREE),(outer,_LIGHT)):
                quad([(ring[0][0],-.32,ring[0][1]),(ring[1][0],-.32,ring[1][1]),
                      (ring[1][0],.32,ring[1][1]),(ring[0][0],.32,ring[0][1])],ink)
        # Dark reveals stay legible when the arch is only a few pixels wide.
        for side in (-.32,.32):
            for a in (-.29,.29):
                line((a,side,0),(a,side,.88))
            for k in range(7):
                a,b=k*pi/7,(k+1)*pi/7
                for radius in (.29,.53):
                    line((radius*cos(a),side,.88+radius*sin(a)),(radius*cos(b),side,.88+radius*sin(b)))
            for a in (-.53,.53):
                line((a,side,0),(a,side,.88))
        # Short joints reveal the side wall when the opening turns edge-on.
        for side in (-.53,.53):
            for level in (.30,.55,.79):
                line((side,-.31,level),(side,.31,level),_TREE)
            line((side,0,.30),(side,0,.55),_TREE)
        # Broken corner blocks and moss distinguish the gate from a new house.
        block(-.5,-.26,-.26,.26,1.25,1.49)
        block(.25,-.26,.48,.26,1.27,1.38)
        # A broken terracotta coping separates the ruins from the live gate.
        quad([(-.50,-.28,1.50),(-.24,-.28,1.50),(-.24,.28,1.50),(-.50,.28,1.50)],_ROOF)
        quad([(.24,-.28,1.39),(.50,-.28,1.39),(.50,.28,1.39),(.24,.28,1.39)],_ROOF)
        for side in (-.33,.33):
            line((-.53,side,.02),(-.29,side,.02))
            line((.29,side,.02),(.53,side,.02))
        quad([(-.49,-.31,.19),(-.34,-.31,.19),(-.34,.15,.19),(-.49,.15,.19)],_SHADE)
    else:
        ring=[(.46*cos(i*pi/4+pi/8),.46*sin(i*pi/4+pi/8)) for i in range(8)]
        def drum(radius,low,high):
            for i,(a,b) in enumerate(ring):
                u,v=ring[(i+1)%8]
                tone=_LIGHT if a+b+u+v<-.1 else _ROCK
                quad([(a*radius,b*radius,low),(u*radius,v*radius,low),
                      (u*radius,v*radius,high),(a*radius,b*radius,high)],tone)
            # Triangles support non-quad top polygons.
            for i,(a,b) in enumerate(ring):
                u,v=ring[(i+1)%8]
                mesh.triangle(point(0,0,high),point(a*radius,b*radius,high),point(u*radius,v*radius,high),_LIGHT)
        drum(1.22,0,.18);drum(1,.18,1.42);drum(1.18,1.42,1.59)
        for i,(a,b) in enumerate(ring):
            u,v=ring[(i+1)%8]
            for h,radius in ((.18,1),(1.42,1),(1.59,1.18),(2.02,1.2),(2.15,1.2)):
                line((a*radius,b*radius,h),(u*radius,v*radius,h))
            if i%2==0:
                line((a,b,.18),(a,b,1.42),_GRASS)
        # Slit windows sit on the individual facets instead of facing the camera.
        for i,(a,b) in enumerate(ring):
            u,v=ring[(i+1)%8]
            mid=((a+u)/2,(b+v)/2)
            line((mid[0],mid[1],.78),(mid[0],mid[1],1.12))
            if i%2==0:
                line((a,b,.65),(u,v,.65),_TREE)
        # Four open windows support the separate cornice, with sky behind them.
        for a,b in ((-.27,-.27),(-.27,.27),(.27,-.27),(.27,.27)):
            block(a-.09,b-.09,a+.09,b+.09,1.58,2.02)
        drum(1.2,2.02,2.15)
        for i in range(0,8,2):
            a,b=ring[i]
            block(a-.10,b-.10,a+.10,b+.10,2.15,2.34)
        # A small terracotta cap gives the tower a navigational color accent.
        for i,(a,b) in enumerate(ring):
            u,v=ring[(i+1)%8]
            mesh.triangle(point(a*.82,b*.82,2.16),point(u*.82,v*.82,2.16),point(0,0,2.68),_ROOF if i<4 else _ROCK)

    for a,b,ink in outlines:
        mesh.line(a,b,ink)
