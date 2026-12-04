"""Crew transfer catamaran, 27 m: twin aluminium demihulls, fendered bow, forward cabin, waterjets."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 27.0, 10.0, 3.6, 1.6
DX = 3.5          # demihull centreline offset
BH = 3.0          # demihull beam


class Outer:
    """Hull surface lookup for the outboard side of a demihull (for names)."""

    def __init__(self, H):
        self.H = H

    def zd(self, y):
        return self.H.zd(y)

    def hb(self, y, z):
        return DX + self.H.hb(y, z)


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_grey", house="house_white", funnel="house_white", deck="deck_grey")
    M["accent"] = M["orange"]
    root = S.empty("ctv")
    H = S.DispHull(L, BH, D, T, sheer_f=0.6, sheer_a=0.0, pm=(-0.6, 0.15), forefoot=0.55, transom=0.92,
                   transom_z=-0.9, run=-0.75, n_mid=2.6, n_bow=2.0, n_stern=3.0, bow_exp=1.4,
                   stern_exp=2.0)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 90)

    hull = S.Part("hull")
    for s in (-1, 1):
        S.loft(hull, ys, lambda y, s=s: [Vector((p.x + s * DX, p.y, p.z)) for p in H.section(y)], M["hull"])
    hull.merge()
    S.paint_zones(hull, (-0.25, 0.35),
                  lambda c: M["anti"] if c.z < -0.25 else (M["boot"] if c.z < 0.35 else M["hull"]))
    hull.finish(root, smooth_angle=40)

    # ---------------------------------------------------------- bridging deck, wet deck, fenders
    dk = S.Part("deck")
    yb0, yb1 = -h + 0.1, 9.5           # extent of the cross structure
    zw = 1.25                          # wet-deck underside
    ysel = [y for y in ys if yb0 <= y <= yb1]

    def edge(y):
        return min(B / 2, DX + H.bdeck(y)), H.zd(y)
    S.deck_surface(dk, ysel, edge, M["deck"], camber=0.05)
    # wet deck tunnel roof and the forward wet-deck face (rises at the bow to shed slamming)
    rows = [[Vector((-DX, y, zw + 0.5 * S.smooth((y - 4) / 5.5))), Vector((DX, y, zw + 0.5 * S.smooth((y - 4) / 5.5)))]
            for y in ysel]
    dk.grid(rows, M["hull"], flip=True)
    fz = zw + 0.5
    dk.face([Vector((-DX, yb1, fz)), Vector((DX, yb1, fz)), Vector((DX, yb1, H.zd(yb1))),
             Vector((-DX, yb1, H.zd(yb1)))], M["hull"])
    # demihull foredecks ahead of the cross structure
    for s in (-1, 1):
        fys = [y for y in ys if y >= yb1 - 0.2]
        rows = []
        for y in fys:
            b = H.bdeck(y) - 0.02
            rows.append([Vector((s * DX + b * (2 * j / 6 - 1), y, H.zd(y) + 0.01)) for j in range(7)])
        dk.grid(rows, M["deck"])
    # bow fender beam across both bows, the push-on fender for turbine landings
    yf = 11.6
    zf = H.zd(yf)
    dk.box((0, yf - 0.4, zf - 0.35), (2 * DX + 0.6, 0.8, 0.9), M["hull"], bevel=0.08)
    dk.cyl((-DX - 0.4, yf + 0.25, zf - 0.3), (DX + 0.4, yf + 0.25, zf - 0.3), 0.42, M["rubber"], seg=18)
    for s in (-1, 1):  # vertical bow rubbers on the stems
        dk.cyl((s * DX, h - 0.6, H.zd(h) - 0.2), (s * DX, h - 1.4, 0.2), 0.32, M["rubber"], seg=14)
        dk.sphere((s * (DX + 0.4), yf + 0.25, zf - 0.3), 0.42, M["rubber"], seg=14)
    # side D-fenders along the sheer
    for s in (-1, 1):
        pts = [(s * (DX + H.bdeck(y) + 0.12), y, H.zd(y) - 0.15) for y in ys if -h + 0.4 < y < h - 1.8]
        dk.tube(pts, 0.17, M["rubber"], seg=10)
        # orange accent stripe just above the fender
        pts2 = [(s * (DX + H.bdeck(y) + 0.02), y, H.zd(y) + 0.1) for y in ys if -h + 0.4 < y < h - 1.0]
        dk.tube(pts2, 0.06, M["accent"], seg=6)
    # deck rails around the open aft deck
    zd = H.zd(-3)
    for s in (-1, 1):
        dk.railing([(s * 4.8, -h + 0.5, H.zd(-h + 0.5)), (s * 4.8, -1.0, H.zd(-1.0))], M["house"], h=1.1,
                   spacing=1.5)
    dk.railing([(-4.8, -h + 0.5, H.zd(-h)), (-1.5, -h + 0.5, H.zd(-h))], M["house"], h=1.1, spacing=1.5)
    dk.railing([(1.5, -h + 0.5, H.zd(-h)), (4.8, -h + 0.5, H.zd(-h))], M["house"], h=1.1, spacing=1.5)
    dk.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- cabin and wheelhouse
    ac = S.Part("house")
    y0, y1 = -1.0, 8.2
    za = H.zd(3)
    hw = 4.3
    K.block(ac, y0, y1, hw, za - 0.05, za + 2.4, M["house"], M["glass"], rows=(za + 1.2,),
            win=(1.3, 0.9, 0.6), front=True, back=True)
    # raked forward saloon face
    ac.face([Vector((-hw, y1, za + 0.4)), Vector((hw, y1, za + 0.4)), Vector((hw - 0.2, y1 - 0.6, za + 2.4)),
             Vector((-hw + 0.2, y1 - 0.6, za + 2.4))], M["house"])
    ztop = K.wheelhouse(ac, M, 1.5, 6.5, 3.0, za + 2.4, h=2.5, wing_hw=None, rake=0.5)
    # aft-facing wheelhouse windows for watching the deck
    ac.box((0, 1.52, za + 2.4 + 1.8), (4.0, 0.05, 0.9), M["glass"])
    ac.railing([(-3.0, 0.8, za + 2.4), (-4.1, 0.8, za + 2.4), (-4.1, 7.8, za + 2.4), (-3.1, 7.8, za + 2.4)],
               M["house"], h=1.0, spacing=1.2)
    ac.railing([(3.0, 0.8, za + 2.4), (4.1, 0.8, za + 2.4), (4.1, 7.8, za + 2.4), (3.1, 7.8, za + 2.4)],
               M["house"], h=1.0, spacing=1.2)
    K.mast(ac, M, 0, 3.0, ztop, 3.2, yard=1.2, radars=((0, 0.8, 1.6),), lights=2)
    ac.box((0, 2.0, ztop + 0.1), (1.8, 0.8, 0.25), M["orange"])  # search light / flood bar
    for s in (-1, 1):
        ac.cyl((s * 1.4, 2.0, ztop), (s * 1.4, 2.0, ztop + 0.5), 0.2, M["white"], seg=12)  # satcom domes
        ac.sphere((s * 1.4, 2.0, ztop + 0.6), 0.32, M["white"], seg=12)
        # engine room exhaust stacks on each hull
        ac.box((s * DX, -2.0, H.zd(-2) + 0.7), (1.0, 0.9, 1.4), M["house"], bevel=0.08)
        ac.cyl((s * DX, -2.1, H.zd(-2) + 1.3), (s * DX, -2.3, H.zd(-2) + 2.1), 0.16, M["steel"], seg=10)
    ac.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- aft deck cargo gear, jets
    gx = S.Part("gear")
    zc = H.zd(-8)
    # deck crane on the starboard quarter
    gx.cyl((3.6, -9.5, zc), (3.6, -9.5, zc + 1.4), 0.35, M["orange"], seg=14)
    gx.box((3.6, -9.5, zc + 1.6), (0.8, 0.9, 0.5), M["orange"], bevel=0.05)
    gx.cyl((3.6, -9.5, zc + 1.7), (1.0, -7.0, zc + 3.0), 0.14, M["orange"], seg=8)
    gx.tube([(1.0, -7.0, zc + 3.0), (1.0, -7.0, zc + 1.6)], 0.012, M["wire"], seg=4)
    gx.box((1.0, -7.0, zc + 1.5), (0.18, 0.18, 0.25), M["black"])
    # a couple of cargo baskets and a container on deck
    gx.box((-2.0, -8.0, zc + 0.65), (2.4, 2.0, 1.3), M["steel"], bevel=0.03)
    gx.box((0.5, -11.0, zc + 0.5), (1.6, 1.2, 1.0), M["orange"], bevel=0.03)
    for x, y in ((-3.6, -12.0), (3.6, -12.0), (-3.6, -4.0), (3.6, -4.0)):
        K.bollard_pair(gx, M, x, y, H.zd(y), r=0.12, h=0.35)
    # waterjet nozzles and steering buckets at each transom
    for s in (-1, 1):
        yt = -h
        gx.box((s * DX, yt - 0.2, -0.35), (0.9, 0.4, 0.7), M["steel"], bevel=0.06)
        gx.cyl((s * DX, yt - 0.3, -0.35), (s * DX, yt - 1.0, -0.35), 0.32, M["steel"], seg=16, r2=0.26)
        gx.box((s * DX, yt - 1.15, -0.25), (0.7, 0.35, 0.8), M["steel"], bevel=0.05)
        # transom steps
        gx.box((s * DX, yt - 0.25, H.zd(yt) - 0.8), (1.6, 0.5, 0.08), M["deck"])
    gx.finish(root, smooth_angle=35)

    nm = S.Part("names")
    K.hull_name(nm, Outer(H), M, "SEA SPRINTER 3", 0.5, 2.0, 1.25)
    for s in (-1, 1):
        S.add_text(nm, "CTV", 0.45, M["white"], lambda u, v, s=s: Vector((s * DX + u, -h - 0.06, 1.0 + v)))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "ctv.glb")))
