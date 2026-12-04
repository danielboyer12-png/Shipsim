"""Pilot boat, 16.5 m, deep-V planing hull, twin waterjets.
Run: venv/bin/python blender/pilot.py [out.glb]"""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 16.5, 5.2, 2.6, 1.0


def build(out):
    S.reset()
    M = S.std_materials(hull="pilot_black", house="orange", funnel="orange", deck="deck_grey")
    M["cabin"] = M["orange"]
    root = S.empty("pilot")
    H = S.PlaningHull(L, B, D, T, beta_aft=19, beta_bow=48, chine_frac=0.84, sheer=0.55,
                      transom_frac=0.9, keel_rise=0.2)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 90)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    hull.merge()
    S.paint_zones(hull, (0.05,), lambda c: M["anti"] if c.z < 0.05 else M["hull"])
    hull.finish(root, smooth_angle=28)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.08)
    # heavy D fender all round the sheer, and a lower rubbing strake
    loop = [Vector((H.bd(y) + 0.16, y, H.zd(y) - 0.05)) for y in ys]
    loop += [Vector((-p.x, p.y, p.z)) for p in reversed(loop)]
    dk.tube(loop, 0.2, M["rubber"], seg=10, closed=True)
    for s in (-1, 1):
        pts = [(s * (H.hb(y, H.zd(y) - 0.55) + 0.06), y, H.zd(y) - 0.55) for y in ys if -7.5 < y < 5.5]
        dk.tube(pts, 0.07, M["rubber"], seg=8)
    # boarding rails along the foredeck and side decks
    for s in (-1, 1):
        rp = [(s * (H.bd(y) - 0.25), y, H.zd(y)) for y in (-1.0, 1.5, 3.5, 5.0, 6.2)]
        dk.railing(rp, M["steel"], h=0.95, spacing=1.2, r=0.03)
    dk.railing([(-1.2, -7.9, H.zd(-7.9)), (1.2, -7.9, H.zd(-7.9))], M["steel"], h=0.8, spacing=0.8, r=0.03)
    # bow bitt and cleats
    K.bollard_pair(dk, M, 0, 6.6, H.zd(6.6), r=0.09, h=0.3, m="steel")
    for s in (-1, 1):
        for y in (-6.5, 0.5):
            dk.box((s * (H.bd(y) - 0.3), y, H.zd(y) + 0.08), (0.12, 0.4, 0.1), M["steel"])
    # aft engine room hatch and swim platform
    dk.box((0, -5.2, H.zd(-5.2) + 0.25), (2.6, 3.0, 0.5), M["deck"], bevel=0.06)
    dk.box((0, -h - 0.35, -0.05), (B * 0.7, 0.7, 0.12), M["deck"])
    dk.finish(root, smooth_angle=35)

    # ------------------------------------------------ wheelhouse
    wh = S.Part("wheelhouse")
    zw = H.zd(0.5)
    ztop = K.wheelhouse(wh, M, -2.6, 3.0, 1.95, zw, h=2.35, rake=0.4, visor=0.35, mat="cabin", posts=1.0)
    # aft door and windows
    wh.box((0, -2.62, zw + 1.05), (0.8, 0.06, 1.9), M["steel"])
    wh.box((0, -2.66, zw + 1.5), (0.5, 0.02, 0.6), M["glass"])
    # roof gear: radar, mast with pilot lights (white over red), searchlight, horn
    wh.railing([(-1.8, -2.4, ztop), (-1.8, 2.8, ztop), (1.8, 2.8, ztop), (1.8, -2.4, ztop)], M["steel"],
               h=0.35, closed=True, spacing=1.0, r=0.025, mid=False)
    wh.cyl((0, 1.6, ztop), (0, 1.6, ztop + 0.35), 0.12, M["white"], seg=10)
    wh.box((0, 1.6, ztop + 0.45), (1.8, 0.14, 0.16), M["white"], bevel=0.04)
    wh.cyl((0, -1.2, ztop), (0, -1.4, ztop + 2.3), 0.07, M["white"], seg=8)
    wh.cyl((-0.6, -1.25, ztop + 1.5), (0.6, -1.25, ztop + 1.5), 0.04, M["white"], seg=6)
    wh.cyl((0, -1.38, ztop + 2.05), (0, -1.38, ztop + 2.2), 0.07, M["white_light"], seg=10)
    wh.cyl((0, -1.36, ztop + 1.75), (0, -1.36, ztop + 1.9), 0.07, M["red_light"], seg=10)
    wh.cyl((0, -1.33, ztop + 1.3), (0, -1.33, ztop + 1.42), 0.06, M["white_light"], seg=10)
    for s in (-1, 1):
        wh.cyl((s * 1.2, 2.3, ztop), (s * 1.2, 2.3, ztop + 0.25), 0.04, M["black"], seg=6)
        wh.cyl((s * 1.2, 2.15, ztop + 0.35), (s * 1.2, 2.5, ztop + 0.35), 0.11, M["steel"], seg=12)
        wh.cyl((s * 0.6, -1.25, ztop + 1.5), (s * 0.6, -1.25, ztop + 2.4), 0.012, M["black"], seg=4)
        lm = M["green_light"] if s > 0 else M["red_light"]
        wh.box((s * 1.99, 2.4, zw + 2.0), (0.06, 0.2, 0.12), lm)
    wh.sphere((0.9, 0.0, ztop + 0.2), 0.18, M["white"], seg=12)
    wh.finish(root, smooth_angle=30)

    # ------------------------------------------------ waterjets
    wj = S.Part("waterjets")
    for s in (-1, 1):
        x = s * 1.2
        y0 = -h
        wj.cyl((x, y0 + 0.05, -0.35), (x, y0 - 0.55, -0.35), 0.28, M["steel"], seg=16, r2=0.22)
        wj.cyl((x, y0 - 0.55, -0.35), (x, y0 - 0.9, -0.35), 0.24, M["steel"], seg=16, r2=0.2)
        # reversing bucket
        wj.tube([(x - 0.3, y0 - 0.6, -0.05), (x - 0.32, y0 - 1.05, -0.3), (x - 0.25, y0 - 1.05, -0.6)], 0.04, M["steel"], seg=6)
        wj.tube([(x + 0.3, y0 - 0.6, -0.05), (x + 0.32, y0 - 1.05, -0.3), (x + 0.25, y0 - 1.05, -0.6)], 0.04, M["steel"], seg=6)
        wj.box((x, y0 - 1.08, -0.4), (0.62, 0.06, 0.5), M["steel"], bevel=0.02)
        wj.box((x, y0 - 0.25, 0.05), (0.3, 0.5, 0.3), M["steel"], bevel=0.04)
    wj.finish(root, smooth_angle=40)

    nm = S.Part("names")
    for s in (-1, 1):
        def mp(u, v, s=s):
            return Vector((s * (1.95 + 0.05), 0.2 + s * u, zw + 0.25 + v))
        S.add_text(nm, "PILOT", 0.6, M["black"], mp)
        def mp2(u, v, s=s):
            yy = 3.3 + s * u
            zz = H.zd(yy) - 0.5 + v
            return Vector((s * (H.hb(yy, zz) + 0.04), yy, zz))
        S.add_text(nm, "PILOT 4", 0.3, M["white"], mp2)
    S.add_text(nm, "KINGSTON PILOTS", 0.22, M["white"], lambda u, v: Vector((u, ys[0] - 0.03, H.zd(ys[0]) - 0.55 + v)))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "pilot.glb")))
