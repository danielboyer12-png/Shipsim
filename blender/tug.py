"""ASD harbour tug, 32 m. Run: venv/bin/python blender/tug.py [out.glb] [out.blend]"""
import math
import os
import sys

import bpy  # noqa: F401  (loads bmesh/mathutils)
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402

HALF_L = 16.0
HALF_B = 6.4


def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def zd(y):  # sheer line: height of the main deck edge above the waterline
    return 2.1 + 1.5 * clamp((y + 2) / 18) ** 2 + 0.15 * clamp((-y - 8) / 8) ** 2


ZD_BOW = zd(HALF_L)


def zbot(y):  # bottom of the hull at the centreline
    if y > 9.0:  # raked, rounded stem
        s = clamp((y - 9.0) / (HALF_L - 9.0), 0, 0.999)
        return ZD_BOW - (ZD_BOW + 2.6) * math.cos(math.asin(s))
    if y < -7.0:  # run rises to the shallow transom over the drives
        return -2.6 + 1.45 * ((-7.0 - y) / 9.0) ** 1.5
    return -2.6


def bdeck(y):  # half breadth at the deck edge
    if y > 3.0:
        return max(0.22, HALF_B * (1 - ((y - 3.0) / 13.15) ** 2.3) ** 0.5)
    if y < -7.0:
        return HALF_B * (1 - ((-7.0 - y) / 14.0) ** 2) ** 0.5
    return HALF_B


def nexp(y):  # section fullness: 2 = round V forward, 4 = boxy aft
    if y > 6:
        return 3.6 - 1.7 * clamp((y - 6) / 9)
    if y < -6:
        return 3.6 + 0.6 * clamp((-6 - y) / 10)
    return 3.6


def section_pt(y, th):
    """th in [-pi/2, pi/2]: -pi/2 port deck edge, 0 keel, +pi/2 starboard deck edge."""
    b, top, bot, n = bdeck(y), zd(y), zbot(y), nexp(y)
    s, c = abs(math.sin(th)), abs(math.cos(th))
    x = math.copysign(b * s ** (2 / n), th)
    z = top - (top - bot) * c ** (2 / n)
    return Vector((x, y, z))


def hb(y, z):  # half breadth at height z
    b, top, bot, n = bdeck(y), zd(y), zbot(y), nexp(y)
    if z <= bot:
        return 0.0
    f = clamp((top - z) / (top - bot))
    return b * (1 - f ** n) ** (1 / n)


def stations(n=110):
    out = []
    for i in range(n):
        t = i / (n - 1)
        out.append(-HALF_L + 2 * HALF_L * (0.5 - 0.5 * math.cos(math.pi * t)) * 0.997)
    return out


def build(out_glb, out_blend=None):
    S.reset()
    M = S.std_materials(hull="hull_navy", house="house_white", funnel="funnel_yellow",
                        deck="deck_green")
    M["console"] = S.mat("console", color=(0.32, 0.34, 0.35), rough=0.6)
    root = S.empty("tug")
    ys = stations()
    K = 22
    ths = [math.pi / 2 * (k / K) for k in range(-K, K + 1)]

    # ------------------------------------------------------------ hull shell
    hull = S.Part("hull")
    rows = [[section_pt(y, th) for th in ths] for y in ys]
    vs, _ = hull.grid(rows, M["hull"])
    for ring, rev in ((vs[0], False), (vs[-1], True)):  # transom and stem caps
        f = hull.bm.faces.new(list(reversed(ring)) if rev else ring)
        f.material_index = hull.mi(M["hull"])
        hull._uv(f)
    # skeg / box keel under the forebody
    prof = [(-5.0, -2.55), (-3.0, -3.2), (8.0, -3.2), (10.5, -2.4), (10.0, -2.0), (-5.0, -2.0)]
    t = 0.28
    sk = [[Vector((sx, y, z)) for y, z in prof] for sx in (-t, t)]
    hull.grid(sk, M["hull"], close_v=True)
    for side, sx in ((0, -t), (1, t)):
        ring = [hull.bm.verts.new((sx, y, z)) for y, z in prof]
        f = hull.bm.faces.new(ring if side else list(reversed(ring)))
        f.material_index = hull.mi(M["hull"])
        hull._uv(f)
    hull.merge()
    bm = hull.bm
    cuts = (-0.35, 0.45, 1.55)

    mi_anti, mi_boot, mi_hull = hull.mi(M["anti"]), hull.mi(M["boot"]), hull.mi(M["hull"])
    mi_band = hull.mi(M["white"])

    def zone(c):
        if c.z < cuts[0]:
            return mi_anti
        if c.z < cuts[1]:
            return mi_boot
        return mi_hull

    S.bisect_assign(bm, zone, cuts)
    for f in bm.faces:
        hull._uv(f)
    hull.finish(root, smooth_angle=50)

    # ------------------------------------------------------------ deck
    deck = S.Part("deck")
    NA = 12
    drows = []
    for y in ys:
        b = bdeck(y) - 0.02
        drows.append([Vector((b * (2 * j / NA - 1), y,
                              zd(y) + 0.12 * (1 - (2 * j / NA - 1) ** 2) * min(1, b / 3)))
                      for j in range(NA + 1)])
    deck.grid(drows, M["deck"])
    deck.finish(root, smooth_angle=60)

    # ------------------------------------------------------------ bulwark
    bw = S.Part("bulwark")
    loop = [Vector((bdeck(y), y, zd(y))) for y in ys] + \
           [Vector((-bdeck(y), y, zd(y))) for y in reversed(ys)]
    n = len(loop)
    outer_rows, inner_rows = [], []
    for i, p in enumerate(loop):
        a, b2 = loop[i - 1], loop[(i + 1) % n]
        tg = (b2 - a)
        tg.z = 0
        tg.normalize()
        nrm = Vector((tg.y, -tg.x, 0))  # outward for a CCW loop seen from above
        if nrm.dot(Vector((p.x, p.y * 0.3, 0))) < 0:
            nrm = -nrm
        h = 1.05 if p.y > 2 else 0.95
        ob = p
        ot = p + nrm * 0.04 + Vector((0, 0, h))
        it = ot - nrm * 0.2
        ib = p - nrm * 0.16 + Vector((0, 0, 0.1))
        outer_rows.append([ob, ot, it])
        inner_rows.append([it, ib])
    bw.grid(outer_rows, M["hull"], close_u=True)
    bw.grid(inner_rows, M["house"], close_u=True)
    # bulwark stays on the inside every ~1.4 m
    acc = 0.0
    for i in range(n):
        acc += (loop[i] - loop[i - 1]).length
        if acc > 1.4:
            acc = 0.0
            p = loop[i]
            inward = Vector((-p.x, 0, 0)).normalized() if abs(p.x) > 0.5 else Vector((0, -1, 0))
            c = p + inward * 0.35 + Vector((0, 0, 0.5))
            ang = math.atan2(inward.y, inward.x)
            bw.box(c - inward * 0.08, (0.22, 0.05, 0.85), M["house"], rot_z=ang)
    # freeing ports: dark slots along the lower outer bulwark aft
    for side in (-1, 1):
        for y in (-12.0, -9.5, -7.0, -4.5):
            x = side * (bdeck(y) + 0.045)
            bw.box((x, y, zd(y) + 0.18), (0.02, 0.9, 0.22), M["black"])
    bw.finish(root, smooth_angle=40)

    # ------------------------------------------------------------ fenders
    fe = S.Part("fenders")
    # big cylindrical bow fender riding on the bulwark top
    path = []
    fys = [v for v in ys if v > 7.0]
    for y in fys:
        path.append(Vector((bdeck(y) + 0.45, y, zd(y) + 0.55)))
    tip = Vector((0, HALF_L + 0.5, ZD_BOW + 0.55))
    bowpath = path + [tip] + [Vector((-p.x, p.y, p.z)) for p in reversed(path)]
    fe.tube(bowpath, 0.55, M["rubber"], seg=14)
    # block fenders below the bow cylinder
    for y in [v for v in ys if 9.0 < v < 15.0][::3]:
        z = zd(y) - 0.45
        for side in (-1, 1):
            x = side * (hb(y, z) + 0.2)
            fe.box((x, y, z), (0.4, 0.45, 0.65), M["rubber"], bevel=0.05,
                   rot_z=math.atan2(1, side * 0.0 + 1e-6) * 0)
    fe.box((0, HALF_L - 0.05, ZD_BOW - 0.5), (0.9, 0.5, 0.7), M["rubber"], bevel=0.06)
    # W-fender rubbing band along each side
    for side in (-1, 1):
        pts = []
        for y in [v for v in ys if -15.4 < v < 8.0]:
            z = zd(y) - 0.25
            pts.append(Vector((side * (hb(y, z) + 0.18), y, z)))
        fe.tube(pts, 0.22, M["rubber"], seg=10)
    # stern fender around the transom quarters
    sp = []
    for y in [v for v in ys if v < -12.5]:
        sp.append(Vector((bdeck(y) + 0.35, y + 0.0, zd(y) + 0.1)))
    yT = ys[0] - 0.4
    sternpath = list(reversed(sp))[:-1] + [Vector((bdeck(ys[0]) * 0.9, yT, zd(ys[0]) + 0.1)),
                                           Vector((-bdeck(ys[0]) * 0.9, yT, zd(ys[0]) + 0.1))] + \
        [Vector((-p.x, p.y, p.z)) for p in sp[1:]]
    fe.tube(sternpath, 0.42, M["rubber"], seg=12)
    # truck tyres hanging on chains along the sides
    for side in (-1, 1):
        for y in (-10.5, -6.0, -1.5, 3.0):
            z = zd(y) - 1.05
            x = side * (hb(y, z) + 0.22)
            fe.torus((x, y, z), 0.42, 0.16, M["rubber"], axis="x", seg=16, rseg=8)
            xt = side * (bdeck(y) + 0.08)
            fe.tube([(x, y, z + 0.5), (xt, y, zd(y) + 0.95)], 0.02, M["wire"], seg=4)
    fe.finish(root, smooth_angle=60)

    # ------------------------------------------------------------ names
    nm = S.Part("names")
    white = M["white"]
    for side in (-1, 1):
        def bow_map(u, v, side=side):
            y = 9.2 + side * u
            z = zd(y) - 1.5 + v
            return Vector((side * (hb(y, z) + 0.05), y, z))
        S.add_text(nm, "CORAL BAY", 0.62, white, bow_map)
    ys0 = ys[0] - 0.012

    def stern_map(u, v, zc=0.0):
        return Vector((u, ys0, zc + v))
    S.add_text(nm, "CORAL BAY", 0.55, white, lambda u, v: stern_map(u, v, zd(ys[0]) - 0.95))
    S.add_text(nm, "KINGSTON", 0.36, white, lambda u, v: stern_map(u, v, zd(ys[0]) - 1.5))
    # draft marks at the stem
    for k, dm in enumerate((1, 2)):
        z = -dm + 0.0
        y = 13.0 + 0.0
        for side in (-1, 1):
            def dmap(u, v, z=z, side=side):
                yy = 11.0 + side * u
                zz = z + v
                return Vector((side * (hb(yy, zz) + 0.05), yy, zz))
            S.add_text(nm, "%dM" % dm, 0.2, white, dmap)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)

    # ------------------------------------------------------------ deckhouse
    ho = S.Part("deckhouse")
    zh0, zh1 = 1.9, 4.75
    hp = [(-4.3, -3.2), (4.3, -3.2), (4.3, 4.6), (3.9, 5.9), (2.6, 7.0), (-2.6, 7.0),
          (-3.9, 5.9), (-4.3, 4.6)]
    ho.extrude_profile(hp, zh0, zh1, M["house"])
    # roof edge coaming
    ring = [(x * 1.02, y * 1.0 + (0.08 if y > 0 else -0.08)) for x, y in hp]
    ho.extrude_profile(ring, zh1, zh1 + 0.12, M["house"])
    ho.extrude_profile([(x * 1.0, y) for x, y in ring], zh1 + 0.12, zh1 + 0.14, M["deck"])
    # portholes, doors
    for side in (-1, 1):
        x = side * 4.3
        for y in (-1.0, 0.6, 2.2, 3.8):
            ho.cyl((x, y, 3.55), (x + side * 0.06, y, 3.55), 0.24, M["steel"], seg=16)
            ho.cyl((x + side * 0.06, y, 3.55), (x + side * 0.075, y, 3.55), 0.19, M["glass"], seg=16)
        ho.box((x + side * 0.04, -2.3, 3.15), (0.08, 0.95, 2.0), M["steel"], bevel=0.02)
        ho.box((x + side * 0.08, -2.3, 3.6), (0.02, 0.4, 0.45), M["glass"])
        ho.box((x + side * 0.1, -2.62, 3.1), (0.06, 0.06, 0.2), M["black"])
        # ladder to the upper deck
        for k in range(8):
            z = 2.3 + k * 0.32
            ho.cyl((x + side * 0.12, -0.25, z), (x + side * 0.12, 0.25, z), 0.02, M["steel"], seg=6)
        for yy in (-0.27, 0.27):
            ho.cyl((x + side * 0.12, yy, 2.2), (x + side * 0.12, yy, 5.7), 0.03, M["steel"], seg=6)
        # life ring
        ho.torus((x + side * 0.12, 1.4, 2.95), 0.3, 0.07, M["orange"], axis="x")
    ho.box((0, -3.24, 3.15), (0.95, 0.08, 2.0), M["steel"], bevel=0.02)
    ho.box((0, -3.29, 3.6), (0.4, 0.02, 0.45), M["glass"])
    # railing around the upper deck
    rp = [(x * 1.0, y) for x, y in hp]
    ho.railing([(x, y + (0.0), zh1 + 0.12) for x, y in rp], M["house"], h=1.0, closed=True,
               spacing=1.4)
    ho.finish(root, smooth_angle=30)

    # ------------------------------------------------------------ wheelhouse
    wh = S.Part("wheelhouse")
    z0, zw0, zw1, z1 = zh1 + 0.12, 5.65, 7.05, 7.4
    wp = [(-3.1, 0.4), (3.1, 0.4), (3.65, 1.0), (3.65, 4.9), (2.9, 5.85), (-2.9, 5.85),
          (-3.65, 4.9), (-3.65, 1.0)]
    cy = 3.1
    rake = 1.085

    def scaled(p, k):
        return (p[0] * k, cy + (p[1] - cy) * k)

    wh.extrude_profile(wp, z0, zw0, M["house"], cap=False)
    # sill
    wh.extrude_profile([scaled(p, 1.02) for p in wp], zw0 - 0.06, zw0, M["house"], cap=False)
    # glass band, raked outward
    bot = [Vector((p[0], p[1], zw0)) for p in wp]
    top = [Vector((*scaled(p, rake), zw1)) for p in wp]
    wh.grid([[b, t] for b, t in zip(bot, top)], M["glass"], close_u=True)
    # window posts: corners and mid-panel mullions
    for i in range(len(wp)):
        a, b2 = Vector(wp[i]), Vector(wp[(i + 1) % len(wp)])
        L = (b2 - a).length
        k = max(1, int(round(L / 1.6)))
        for j in range(k):
            p = a + (b2 - a) * (j / k)
            pt = Vector(scaled(p, rake))
            wh.cyl((p.x, p.y, zw0 - 0.02), (pt.x, pt.y, zw1 + 0.02), 0.06, M["black"], seg=4,
                   cap=False)
    # header band
    wh.extrude_profile([scaled(p, rake) for p in wp], zw1, z1, M["house"], cap=False)
    # roof with visor overhang
    roof = [scaled(p, rake + 0.06) for p in wp]
    wh.extrude_profile(roof, z1, z1 + 0.14, M["house"])
    # floor inside so the house is not hollow-looking through glass
    wh.extrude_profile([scaled(p, 0.99) for p in wp], z0 + 0.02, z0 + 0.04, M["deck"])
    # helm console along the front windows, wing consoles, and the captain's chair
    wh.box((0, 5.35, z0 + 0.48), (5.0, 0.7, 0.95), M["console"], bevel=0.04)
    for k in range(6):
        wh.box((-1.9 + 0.76 * k, 5.3, z0 + 0.96), (0.6, 0.4, 0.03), M["black"])
    for side in (-1, 1):
        wh.box((side * 3.0, 3.2, z0 + 0.5), (0.7, 2.6, 1.0), M["console"], bevel=0.04)
        wh.cyl((side * 0.7, 4.55, z0 + 1.08), (side * 0.7, 4.55, z0 + 1.35), 0.05, M["black"], seg=6)
    wh.cyl((0, 4.3, z0), (0, 4.3, z0 + 0.55), 0.08, M["steel"], seg=8)
    wh.box((0, 4.3, z0 + 0.62), (0.6, 0.6, 0.14), M["black"], bevel=0.05)
    wh.box((0, 4.0, z0 + 1.0), (0.6, 0.12, 0.75), M["black"], bevel=0.05)
    # wipers on the front windows
    for x in (-2.0, -0.6, 0.6, 2.0):
        y0 = 5.85 + (5.85 - cy) * 0.012
        wh.cyl((x, y0 + 0.03, zw0 + 0.12), (x + 0.25, y0 + 0.06, zw0 + 0.6), 0.012, M["black"],
               seg=4)
    # sidelights on the wheelhouse wings
    for side, m in ((1, M["green_light"]), (-1, M["red_light"])):
        x = side * 3.75
        wh.box((x + side * 0.12, 4.7, zw0 - 0.3), (0.06, 0.6, 0.35), M["black"])
        wh.box((x + side * 0.05, 4.9, zw0 - 0.3), (0.12, 0.15, 0.18), m)
    wh.finish(root, smooth_angle=30)

    # ------------------------------------------------------------ roof gear
    rg = S.Part("roof_gear")
    zr = z1 + 0.14
    roof_rail = [(p[0] * 0.95, cy + (p[1] - cy) * 0.95, zr) for p in [scaled(q, rake) for q in wp]]
    rg.railing(roof_rail, M["house"], h=0.9, closed=True, spacing=1.5, mid=True)
    # mast
    mb = Vector((0, 3.3, zr))
    rg.cyl(mb, mb + Vector((0, -0.4, 4.6)), 0.16, M["house"], seg=12, r2=0.1)
    for dx in (-1.4, 1.4):  # mast legs
        rg.cyl((dx, 2.4, zr), (0, 3.05, zr + 2.4), 0.07, M["house"], seg=8)
    rg.cyl((-1.5, 3.05, zr + 2.9), (1.5, 3.05, zr + 2.9), 0.06, M["house"], seg=8)  # yard
    rg.box((0, 3.18, zr + 3.4), (0.8, 0.5, 0.06), M["house"])  # light platform
    for k, z in enumerate((zr + 3.65, zr + 4.15, zr + 4.6)):
        rg.cyl((0, 3.3 - 0.07 * k, z - 0.1), (0, 3.3 - 0.07 * k, z + 0.12), 0.09, M["white_light"],
               seg=10)
    rg.sphere((0, 2.95, zr + 4.75), 0.1, M["white_light"])  # anchor light
    for dx in (-1.3, -0.7, 0.7, 1.3):  # antennas
        rg.cyl((dx, 3.05, zr + 2.9), (dx, 3.05, zr + 4.1), 0.015, M["black"], seg=4)
        rg.sphere((dx, 3.05, zr + 4.1), 0.025, M["black"], seg=6)
    # radar scanners on pedestals
    for x, y, w in ((-1.2, 1.6, 2.4), (1.2, 4.8, 1.8)):
        rg.cyl((x, y, zr), (x, y, zr + 0.55), 0.15, M["house"], seg=10)
        rg.box((x, y, zr + 0.62), (0.45, 0.4, 0.22), M["white"], bevel=0.03)
        rg.box((x, y, zr + 0.82), (w, 0.16, 0.2), M["white"], bevel=0.05)
    # GPS / satcom domes
    rg.sphere((2.4, 2.0, zr + 0.35), 0.28, M["white"], seg=14)
    rg.cyl((2.4, 2.0, zr), (2.4, 2.0, zr + 0.2), 0.12, M["house"], seg=8)
    rg.sphere((-2.4, 4.2, zr + 0.2), 0.12, M["white"], seg=10)
    # searchlights at the front corners
    for side in (-1, 1):
        b = Vector((side * 2.6, 5.4, zr))
        rg.cyl(b, b + Vector((0, 0, 0.4)), 0.05, M["black"], seg=8)
        rg.cyl(b + Vector((0, -0.2, 0.55)), b + Vector((0, 0.25, 0.55)), 0.17, M["steel"], seg=14)
        rg.cyl(b + Vector((0, 0.25, 0.55)), b + Vector((0, 0.27, 0.55)), 0.14, M["white_light"],
               seg=14)
    # horn
    rg.cyl((0.6, 5.3, zr + 0.3), (0.6, 5.7, zr + 0.3), 0.06, M["steel"], seg=8, r2=0.12)
    rg.finish(root, smooth_angle=40)

    # ------------------------------------------------------------ funnels and fire monitor
    fu = S.Part("funnels")
    fprof = [(-0.5, -0.9), (0.5, -0.9), (0.62, -0.5), (0.62, 0.6), (0.4, 0.95), (-0.4, 0.95),
             (-0.62, 0.6), (-0.62, -0.5)]
    for side in (-1, 1):
        cx, cy2 = side * 2.75, -1.6
        prof = [(cx + x, cy2 + y) for x, y in fprof]
        fu.extrude_profile(prof, zh1 + 0.1, 8.0, M["funnel"], cap=False)
        fu.extrude_profile([(cx + x * 1.03, cy2 + y * 1.03) for x, y in fprof], 8.0, 8.7,
                           M["black"])
        for dy in (-0.35, 0.35):
            fu.cyl((cx, cy2 + dy, 8.5), (cx, cy2 + dy - 0.1, 9.1), 0.17, M["steel"], seg=12)
            fu.cyl((cx, cy2 + dy - 0.1, 9.1), (cx, cy2 + dy - 0.1, 9.12), 0.13, M["black"], seg=12)
        fu.box((cx, cy2 + 0.97, 7.0), (0.6, 0.05, 0.5), M["steel"])  # louvre
        for k in range(5):
            fu.box((cx, cy2 + 1.0, 6.82 + k * 0.09), (0.56, 0.02, 0.03), M["black"])
    # fire-fighting monitor platform aft of the funnels
    fu.box((0, -2.6, 5.55), (1.6, 1.4, 0.08), M["steel"])
    for dx in (-0.65, 0.65):
        for dy in (-3.2, -2.0):
            fu.cyl((dx, dy, zh1 + 0.12), (dx, dy, 5.5), 0.05, M["house"], seg=6)
    fu.cyl((0, -2.6, 5.6), (0, -2.6, 6.1), 0.14, M["winch"], seg=12)
    fu.cyl((0, -2.6, 6.2), (0, -1.7, 6.55), 0.11, M["winch"], seg=12, r2=0.07)
    fu.sphere((0, -2.6, 6.15), 0.2, M["winch"])
    fu.finish(root, smooth_angle=35)

    # ------------------------------------------------------------ foredeck: winch, staple, bitts
    fd = S.Part("foredeck")
    yw, zdw = 10.2, zd(10.2)
    # winch frame
    for x in (-1.6, 1.6):
        fd.box((x, yw, zdw + 0.65), (0.18, 1.5, 1.3), M["winch"], bevel=0.04)
    fd.box((0, yw, zdw + 0.08), (3.6, 1.7, 0.16), M["winch"], bevel=0.03)
    fd.cyl((-1.5, yw, zdw + 0.85), (1.5, yw, zdw + 0.85), 0.32, M["winch"], seg=20)
    for x in (-1.35, 1.35):  # flanges
        fd.cyl((x - 0.05, yw, zdw + 0.85), (x + 0.05, yw, zdw + 0.85), 0.68, M["winch"], seg=24)
    fd.cyl((-1.28, yw, zdw + 0.85), (1.28, yw, zdw + 0.85), 0.52, M["wire"], seg=24)  # wound line
    fd.cyl((1.7, yw, zdw + 0.85), (2.4, yw, zdw + 0.85), 0.28, M["steel"], seg=14)  # gearbox
    fd.box((2.25, yw, zdw + 0.45), (0.5, 0.9, 0.8), M["winch"], bevel=0.04)
    # tow line from drum to the bow staple
    fd.tube([(0.1, yw + 0.4, zdw + 1.3), (0.05, 13.0, zd(13) + 1.2), (0, 14.6, zd(14.6) + 1.25)],
            0.05, M["rope"], seg=8)
    # bow staple / fairlead
    ys2 = 14.6
    fd.tube([(-0.7, ys2, zd(ys2)), (-0.7, ys2, zd(ys2) + 1.0), (-0.45, ys2, zd(ys2) + 1.45),
             (0.45, ys2, zd(ys2) + 1.45), (0.7, ys2, zd(ys2) + 1.0), (0.7, ys2, zd(ys2))],
            0.14, M["winch"], seg=14)
    # bitts and fairleads around the deck
    for y in (12.6, 6.5, -6.5, -12.5):
        for side in (-1, 1):
            x = side * (bdeck(y) - 0.8)
            for dy in (-0.3, 0.3):
                fd.cyl((x, y + dy, zd(y) - 0.05), (x, y + dy, zd(y) + 0.55), 0.14, M["black"],
                       seg=14)
                fd.cyl((x, y + dy, zd(y) + 0.55), (x, y + dy, zd(y) + 0.6), 0.19, M["black"],
                       seg=14)
            fd.box((x, y, zd(y) + 0.04), (0.45, 1.0, 0.1), M["black"], bevel=0.02)
    # anchors in hawse pockets
    for side in (-1, 1):
        y, z = 13.2, zd(13.2) - 0.9
        x = side * (hb(13.2, z) + 0.05)
        fd.box((x, y, z), (0.12, 0.9, 0.8), M["black"], bevel=0.05)
        fd.box((x + side * 0.08, y, z - 0.05), (0.12, 0.6, 0.55), M["steel"], bevel=0.04)
    # anchor windlass chain pipes
    for side in (-1, 1):
        fd.cyl((side * 0.9, 12.0, zd(12)), (side * 0.9, 12.0, zd(12) + 0.25), 0.2, M["steel"],
               seg=12)
    fd.finish(root, smooth_angle=35)

    # ------------------------------------------------------------ aft deck
    ad = S.Part("aftdeck")
    yh = -7.5
    ad.cyl((0, yh, zd(yh) - 0.05), (0, yh, zd(yh) + 0.9), 0.35, M["winch"], seg=16)  # hook post
    ad.box((0, yh - 0.4, zd(yh) + 1.0), (0.4, 1.0, 0.35), M["winch"], bevel=0.05)
    ad.tube([(0, yh - 0.9, zd(yh) + 1.0), (0, yh - 1.15, zd(yh) + 0.7), (0, yh - 0.95, zd(yh) + 0.45)],
            0.07, M["steel"], seg=8)
    # towing arch rail across the aft deck (protects the deckhouse)
    yb = -4.5
    arch = [(-4.6, yb, zd(yb)), (-4.4, yb, zd(yb) + 1.6), (-2.5, yb, zd(yb) + 2.0),
            (2.5, yb, zd(yb) + 2.0), (4.4, yb, zd(yb) + 1.6), (4.6, yb, zd(yb))]
    ad.tube(arch, 0.13, M["winch"], seg=12)
    # stern H-bitt / roller
    y = -15.1
    for x in (-1.2, 1.2):
        ad.cyl((x, y, zd(y) - 0.05), (x, y, zd(y) + 0.9), 0.18, M["black"], seg=14)
    ad.cyl((-1.3, y, zd(y) + 0.75), (1.3, y, zd(y) + 0.75), 0.13, M["black"], seg=14)
    # capstan
    ad.cyl((2.5, -11.0, zd(-11)), (2.5, -11.0, zd(-11) + 0.55), 0.3, M["steel"], seg=16, r2=0.24)
    ad.cyl((2.5, -11.0, zd(-11) + 0.55), (2.5, -11.0, zd(-11) + 0.65), 0.34, M["steel"], seg=16)
    # coiled line on the aft deck
    for k in range(4):
        ad.torus((-2.4, -11.2, zd(-11.2) + 0.08 + 0.09 * k), 0.55 - 0.02 * k, 0.045, M["rope"],
                 axis="z", seg=20, rseg=6)
    # liferaft canisters in cradles on the deckhouse roof aft
    for x in (-3.3, 3.3):
        ad.box((x, -2.6, zh1 + 0.24), (0.9, 1.5, 0.2), M["steel"])
        ad.cyl((x, -3.25, zh1 + 0.62), (x, -1.95, zh1 + 0.62), 0.33, M["white"], seg=18)
        for yy in (-3.0, -2.2):
            ad.torus((x, yy, zh1 + 0.62), 0.34, 0.02, M["black"], axis="y", seg=18, rseg=4)
    # deck hatch and vents
    ad.box((0, -11.5, zd(-11.5) + 0.25), (1.4, 1.4, 0.5), M["deck"], bevel=0.05)
    for x in (-3.0, 3.0):
        ad.cyl((x, -13.4, zd(-13.4)), (x, -13.4, zd(-13.4) + 0.9), 0.18, M["house"], seg=12)
        ad.tube([(x, -13.4, zd(-13.4) + 0.9), (x, -13.25, zd(-13.4) + 1.12), (x, -13.0, zd(-13.4) + 1.05)],
                0.18, M["house"], seg=12)
    ad.finish(root, smooth_angle=35)

    # ------------------------------------------------------------ azimuth drives
    az = S.Part("azimuth")
    for side in (-1, 1):
        x, yc, zc = side * 3.0, -11.8, -3.95
        zt = zbot(yc) + 0.2
        # streamlined strut
        az.box((x, yc + 0.3, (zt + zc) / 2), (0.42, 1.2, zt - zc), M["anti"], bevel=0.15)
        az.cyl((x, yc + 0.9, zc), (x, yc - 0.6, zc), 0.42, M["anti"], seg=18)  # gondola
        az.cyl((x, yc + 0.9, zc), (x, yc + 1.35, zc), 0.42, M["anti"], seg=18, r2=0.05)
        # Kort nozzle: outer and inner shells
        yn0, yn1 = yc - 0.15, yc - 1.25
        az.cyl((x, yn0, zc), (x, yn1, zc), 1.32, M["anti"], seg=36, cap=False, r2=1.22)
        az.cyl((x, yn1, zc), (x, yn0, zc), 1.08, M["anti"], seg=36, cap=False, r2=1.14)
        az.torus((x, yn0, zc), 1.24, 0.09, M["anti"], axis="y", seg=36, rseg=6)
        az.torus((x, yn1, zc), 1.15, 0.07, M["anti"], axis="y", seg=36, rseg=6)
        # propeller
        hubc = Vector((x, yc - 0.75, zc))
        az.cyl(hubc + Vector((0, 0.15, 0)), hubc - Vector((0, 0.35, 0)), 0.24, M["bronze"], seg=14,
               r2=0.08)
    az.finish(root, smooth_angle=40)
    _blades(root, M)

    if out_blend:
        import bpy
        bpy.ops.wm.save_as_mainfile(filepath=out_blend)
    S.export_glb(out_glb)


def _blades(root, M):
    """Four-blade skewed propellers inside the nozzles."""
    p = S.Part("propellers")
    for side in (-1, 1):
        x, yc, zc = side * 3.0, -12.55, -3.95
        for k in range(4):
            a0 = k * math.pi / 2 + 0.3 * side
            rows = []
            for r in [0.22 + 0.82 * i / 6 for i in range(7)]:
                chord = 0.42 * math.sin(math.pi * min(0.98, (r - 0.12) / 0.92)) + 0.06
                pitch = math.atan2(1.0, 2 * math.pi * r * 0.6) * side
                skew = 0.25 * (r - 0.22)
                row = []
                for c in (-0.5, 0.5):
                    ang = a0 + skew + c * chord / r * math.cos(pitch)
                    dy = c * chord * math.sin(pitch)
                    row.append(Vector((x + r * math.cos(ang), yc + dy, zc + r * math.sin(ang))))
                rows.append(row)
            p.grid(rows, M["bronze"])
            p.grid([list(reversed(r)) for r in rows], M["bronze"])  # back face
    p.finish(root, smooth_angle=60, recalc=False)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "tug.glb")
    blend = sys.argv[2] if len(sys.argv) > 2 else None
    build(os.path.abspath(out), blend)
