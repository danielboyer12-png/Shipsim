"""Harbour fireboat, 30 m: red hull, white house, monitor tower, twin ducted azimuth drives."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 30.0, 10.0, 4.5, 2.8


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_red", house="house_white", funnel="house_white", deck="deck_grey")
    M["anti"] = S.mat("antifouling_dk", "boot_black", rough=0.7, normal="steel_normal")
    M["boot"] = S.mat("boot_white", "house_white", rough=0.5, normal="steel_normal")
    M["gold"] = S.mat("gold_leaf", color=(0.85, 0.65, 0.2), rough=0.3, metal=1.0)
    root = S.empty("fireboat")
    H = S.DispHull(L, B, D, T, sheer_f=1.0, sheer_a=0.15, pm=(-0.45, 0.15), forefoot=0.6, transom=0.82,
                   transom_z=-1.3, run=-0.4, n_mid=3.4, n_bow=2.1, n_stern=3.6, bow_exp=1.6, stern_exp=2.2)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 110)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    rows = []  # skeg
    for i in range(12):
        y = -2.0 - 8.0 * i / 11
        zt = H.zbot(y) + 0.3
        t = 0.35
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, -T)), Vector((t / 2, y, -T)), Vector((t / 2, y, zt))])
    hull.grid(rows, M["hull"], close_v=True)
    hull.merge()
    S.paint_zones(hull, (-0.5, -0.25),
                  lambda c: M["anti"] if c.z < -0.5 else (M["boot"] if c.z < -0.25 else M["hull"]))
    hull.finish(root, smooth_angle=40)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.12)
    S.bulwark(dk, ys, H.edge, lambda y: 1.0, M["hull"], M["house"], y_range=(-h, h), stays=1.3)
    # heavy fender belt
    for s in (-1, 1):
        pts = [(s * (H.bdeck(y) + 0.15), y, H.zd(y) - 0.25) for y in ys if -h + 0.3 < y < h - 2.0]
        dk.tube(pts, 0.2, M["black"], seg=10)
        pts = [(s * (H.bdeck(y) + 0.03), y, H.zd(y) - 0.8) for y in ys if -h + 0.6 < y < h - 3.5]
        dk.tube(pts, 0.05, M["gold"], seg=6)  # gold cove line
    dk.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- deckhouse, wheelhouse, tower
    ac = S.Part("house")
    za = H.zd(2)
    y0, y1 = -3.5, 8.5
    K.block(ac, y0, y1, 4.0, za - 0.05, za + 2.6, M["house"], M["glass"], rows=(za + 1.4,),
            win=(0.8, 0.8, 1.4), front=True, back=True)
    ac.box((0, y0 + 0.2, za + 2.6 + 0.05), (8.2, 0.4, 0.1), M["hull"])  # red trim band
    zb = za + 2.6
    ztop = K.wheelhouse(ac, M, 2.5, 8.0, 3.6, zb, h=2.7, wing_hw=4.6, rake=0.45, mat="hull")
    ac.railing([(-3.9, -3.3, zb), (3.9, -3.3, zb)], M["house"], h=1.0, spacing=1.2)
    for s in (-1, 1):
        ac.railing([(s * 3.9, -3.3, zb), (s * 3.9, 2.4, zb)], M["house"], h=1.0, spacing=1.2)
    # monitor tower: four-legged lattice mast with a platform
    yt, zt0, ht = -1.0, zb, 9.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            ac.cyl((sx * 1.2, yt + sy * 1.0, zt0), (sx * 0.7, yt + sy * 0.6, zt0 + ht), 0.12, M["house"], seg=10)
    for k in range(1, 6):
        z = zt0 + ht * k / 6
        w = 1.2 - 0.5 * k / 6
        d = 1.0 - 0.4 * k / 6
        ac.tube([(-w, yt - d, z), (w, yt - d, z), (w, yt + d, z), (-w, yt + d, z)], 0.05, M["house"], seg=6,
                closed=True)
    zp = zt0 + ht
    ac.box((0, yt, zp), (3.0, 2.6, 0.15), M["deck"])
    ac.railing([(-1.5, yt - 1.3, zp), (1.5, yt - 1.3, zp), (1.5, yt + 1.3, zp), (-1.5, yt + 1.3, zp)],
               M["house"], h=1.0, closed=True, spacing=0.8)
    # fire main riser up the tower
    ac.tube([(0.3, yt - 0.7, zt0), (0.3, yt - 0.4, zp)], 0.14, M["winch"], seg=10)
    K.monitor(ac, M, -0.8, yt + 0.4, zp, yaw=-0.5, elev=0.2, s=1.6)
    K.monitor(ac, M, 0.8, yt + 0.4, zp, yaw=0.5, elev=0.2, s=1.6)
    K.mast(ac, M, 0, yt - 0.6, zp + 0.1, 3.0, yard=1.0, radars=(), lights=3)
    # radar and searchlights on the wheelhouse roof, two roof monitors
    K.mast(ac, M, 0, 4.0, ztop, 2.0, yard=1.0, radars=((0, 0.4, 1.8),), lights=0)
    K.monitor(ac, M, -2.4, 7.0, ztop, yaw=-0.3, elev=0.15, s=1.3)
    K.monitor(ac, M, 2.4, 7.0, ztop, yaw=0.3, elev=0.15, s=1.3)
    for s in (-1, 1):
        ac.cyl((s * 1.6, 7.3, ztop), (s * 1.6, 7.6, ztop + 0.35), 0.25, M["chrome"], seg=12)
        ac.box((s * 3.2, 5.0, ztop + 0.15), (0.3, 0.3, 0.3), M["red_light"])  # emergency lights
    # exhausts at the aft corners of the house
    for s in (-1, 1):
        ac.cyl((s * 3.0, y0 + 0.4, zb), (s * 3.0, y0 + 0.3, zb + 2.0), 0.2, M["steel"], seg=10)
    ac.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- deck gear
    g = S.Part("gear")
    zf = H.zd(12)
    K.monitor(g, M, 0, 12.5, zf + 0.8, yaw=0.0, elev=0.25, s=1.5)
    g.cyl((0, 12.5, zf), (0, 12.5, zf + 0.8), 0.3, M["house"], seg=14)
    K.windlass(g, M, 0, 10.5, zf, 0.8)
    for s in (-1, 1):
        K.bollard_pair(g, M, s * (H.bdeck(9.5) - 0.8), 9.5, H.zd(9.5), r=0.16)
        K.bollard_pair(g, M, s * (H.bdeck(-12) - 0.8), -12.0, H.zd(-12), r=0.16)
    za2 = H.zd(-9)
    for s in (-1, 1):  # aft monitors and hose reels
        K.monitor(g, M, s * 2.8, -12.5, za2 + 0.6, yaw=math.pi + s * 0.6, elev=0.25, s=1.2)
        g.cyl((s * 2.8, -12.5, za2), (s * 2.8, -12.5, za2 + 0.6), 0.25, M["house"], seg=12)
        g.cyl((s * 0.6, -7.5, za2 + 0.9), (s * 2.6, -7.5, za2 + 0.9), 0.75, M["winch"], seg=20)
        g.cyl((s * 0.8, -7.5, za2 + 0.9), (s * 2.4, -7.5, za2 + 0.9), 0.8, M["orange"], seg=20)
        for xx in (0.6, 2.6):
            g.box((s * xx, -7.5, za2 + 0.5), (0.1, 0.9, 1.0), M["winch"])
    # manifold with hose connections on the aft deck
    g.box((0, -10.0, za2 + 0.4), (1.6, 0.8, 0.8), M["winch"], bevel=0.05)
    for k in range(4):
        g.cyl((-0.6 + 0.4 * k, -10.4, za2 + 0.5), (-0.6 + 0.4 * k, -10.7, za2 + 0.5), 0.08, M["chrome"], seg=8)
    # ladders, life rings
    for s in (-1, 1):
        g.torus((s * 4.05, 1.0, za + 1.6), 0.32, 0.07, M["orange"], axis="x", seg=16, rseg=6)
    # twin ducted azimuth drives and a skeg
    for s in (-1, 1):
        y = -11.8
        K.azimuth(g, M, s * 3.0, y, -2.9, H.zbot(y) + 0.2, 0.95, ducted=True, side=s)
    g.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "FIREBOAT 1", 0.7, 3.0, 1.6)
    K.hull_name(nm, H, M, "FIRE RESCUE", 0.5, 10.5, 1.4, m="gold")
    K.stern_name(nm, H, M, [("FIREBOAT 1", 0.6), ("KINGSTON", 0.4)], ys[0], H.zd(ys[0]) - 0.9)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "fireboat.glb")))
