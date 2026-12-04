"""Rescue RIB, 7.5 m, GRP deep-V with an inflatable collar and twin outboards.
Run: venv/bin/python blender/rib.py [out.glb]"""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 7.5, 2.7, 1.2, 0.35


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_grey", house="house_white", funnel="orange", deck="deck_grey")
    M["tube"] = S.mat("tube", "tube_orange", rough=0.55, normal="rubber_normal", nstrength=0.2)
    M["cowl"] = S.mat("cowl", color=(0.06, 0.06, 0.07), rough=0.3, metal=0.1)
    M["cowl_white"] = S.mat("cowl_white", color=(0.85, 0.86, 0.86), rough=0.3)
    root = S.empty("rib")
    # GRP hull is narrower than the overall beam: the collar adds ~0.5 m each side
    H = S.PlaningHull(L - 0.3, B - 0.9, 0.85, T, beta_aft=22, beta_bow=50, chine_frac=0.8, sheer=0.15,
                      transom_frac=0.93, keel_rise=0.15, kb=6, ks=4)
    h = (L - 0.3) / 2
    ys = S.stations(-h + 0.005, h - 0.005, 70)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    hull.merge()
    S.paint_zones(hull, (0.0,), lambda c: M["anti"] if c.z < 0.0 else M["hull"])
    hull.finish(root, smooth_angle=28)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.03, zoff=-0.12)
    # inflatable collar: tube round the sheer from both stern cones over the bow
    rr = 0.27
    pts = []
    for y in ys:
        if y < -h + 0.05:
            continue
        zt = H.zd(y) + 0.12 + 0.18 * S.clamp((y - 1.5) / 2.2) ** 1.5
        pts.append(Vector((H.bd(y) + 0.12, y, zt)))
    tip = Vector((0, h + 0.15, pts[-1].z + 0.02))
    path = [Vector((pts[0].x, pts[0].y - 0.55, pts[0].z))] + pts + [tip] + \
        [Vector((-p.x, p.y, p.z)) for p in reversed(pts)] + [Vector((-pts[0].x, pts[0].y - 0.55, pts[0].z))]
    vs = dk.tube(path, rr, M["tube"], seg=16)
    # stern cones
    for s in (-1, 1):
        c = Vector((s * pts[0].x, pts[0].y - 0.55, pts[0].z))
        dk.cyl(c, c + Vector((0, -0.35, 0)), rr, M["tube"], seg=16, r2=0.12)
    # rub strake and grab lines on the collar
    for s in (-1, 1):
        dk.tube([(s * (p.x + rr * 0.95), p.y, p.z - 0.05) for p in pts[2:-4]], 0.05, M["rubber"], seg=6)
        gl = [(s * (p.x + 0.02), p.y, p.z + rr + 0.03) for p in pts[6:-10:3]]
        dk.tube(gl, 0.012, M["rope"], seg=4)
    # console with windscreen, jockey seats, A-frame
    zf = H.zd(0) - 0.12
    dk.box((0, 0.6, zf + 0.5), (0.9, 0.9, 1.0), M["house"], bevel=0.08)
    dk.box((0, 0.9, zf + 1.02), (0.85, 0.5, 0.06), M["black"])
    sc = [Vector((-0.5, 1.15, zf + 1.0)), Vector((0.5, 1.15, zf + 1.0)), Vector((0.42, 0.95, zf + 1.45)),
          Vector((-0.42, 0.95, zf + 1.45))]
    dk.face(sc, M["glass"])
    dk.face(list(reversed(sc)), M["glass"])
    dk.tube([(-0.5, 1.15, zf + 1.0), (-0.42, 0.95, zf + 1.45), (0.42, 0.95, zf + 1.45), (0.5, 1.15, zf + 1.0)],
            0.02, M["steel"], seg=6)
    dk.cyl((0, 0.9, zf + 1.12), (0, 0.75, zf + 1.3), 0.2, M["black"], seg=16)  # wheel
    for y in (-0.5, -1.4):
        for x in (-0.35, 0.35):
            dk.box((x, y, zf + 0.45), (0.45, 0.6, 0.9), M["black"], bevel=0.1)
            dk.box((x, y + 0.05, zf + 0.95), (0.4, 0.4, 0.15), M["rubber"], bevel=0.06)
            dk.tube([(x - 0.2, y + 0.35, zf + 0.9), (x - 0.2, y + 0.38, zf + 1.15), (x + 0.2, y + 0.38, zf + 1.15),
                     (x + 0.2, y + 0.35, zf + 0.9)], 0.02, M["steel"], seg=6)
    ya = -h + 0.3
    for s in (-1, 1):
        dk.tube([(s * 1.0, ya, zf), (s * 0.85, ya + 0.1, zf + 1.6), (s * 0.6, ya + 0.1, zf + 1.85)], 0.045,
                M["steel"], seg=8)
    dk.cyl((-0.6, ya + 0.1, zf + 1.85), (0.6, ya + 0.1, zf + 1.85), 0.045, M["steel"], seg=8)
    dk.box((0, ya + 0.1, zf + 1.95), (0.9, 0.12, 0.12), M["white"], bevel=0.03)  # radar
    dk.cyl((0, ya + 0.1, zf + 2.0), (0, ya + 0.1, zf + 2.15), 0.06, M["white_light"], seg=10)
    dk.cyl((0.4, ya + 0.1, zf + 1.9), (0.4, ya + 0.1, zf + 2.0), 0.07, M["orange"], seg=10)  # strobe
    dk.cyl((-0.4, ya + 0.1, zf + 1.9), (-0.4, ya + 0.1, zf + 2.6), 0.01, M["black"], seg=4)
    for s, lm in ((1, M["green_light"]), (-1, M["red_light"])):
        dk.box((s * 0.47, 1.0, zf + 0.9), (0.03, 0.12, 0.08), lm)
    # bow locker and towing eye
    dk.box((0, 2.4, zf + 0.25), (0.9, 0.9, 0.5), M["house"], bevel=0.06)
    dk.finish(root, smooth_angle=35)

    # ------------------------------------------------ twin outboards
    ob = S.Part("outboards")
    for s in (-1, 1):
        x, y0 = s * 0.45, -h - 0.08
        zt = H.zd(-h) + 0.05
        ob.box((x, y0 - 0.12, zt - 0.1), (0.24, 0.24, 0.35), M["cowl"])  # bracket
        # cowling (rounded box), midsection, leg, gearcase, prop
        ob.box((x, y0 - 0.42, zt + 0.32), (0.56, 0.78, 0.6), M["cowl_white"], bevel=0.14)
        ob.box((x, y0 - 0.42, zt + 0.02), (0.5, 0.7, 0.04), M["cowl"])
        ob.box((x, y0 - 0.36, zt - 0.25), (0.38, 0.5, 0.5), M["cowl"], bevel=0.08)
        ob.box((x, y0 - 0.32, zt - 0.85), (0.14, 0.34, 0.8), M["cowl"], bevel=0.05)
        ob.box((x, y0 - 0.32, zt - 0.58), (0.4, 0.5, 0.03), M["cowl"])  # cavitation plate
        ob.cyl((x, y0 - 0.12, zt - 1.25), (x, y0 - 0.6, zt - 1.25), 0.09, M["cowl"], seg=12, r2=0.06)
        ob.box((x, y0 - 0.3, zt - 1.42), (0.05, 0.35, 0.25), M["cowl"])  # skeg
        K.propeller(ob, M, (x, y0 - 0.62, zt - 1.25), 0.19, blades=3, hub=0.05, side=s, mat="steel")
    ob.finish(root, smooth_angle=35)

    nm = S.Part("names")
    for s in (-1, 1):
        def mp(u, v, s=s):
            yy = 0.3 + s * u
            p = None
            for q in pts:
                if q.y >= yy:
                    p = q
                    break
            p = p or pts[-1]
            return Vector((s * (p.x + rr + 0.012), yy, p.z - 0.09 + v))
        S.add_text(nm, "RESCUE", 0.2, M["white"], mp)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "rib.glb")))
