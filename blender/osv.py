"""Platform supply vessel, 85 m: forward accommodation, all-round DP bridge, long cargo deck, azimuths aft."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 85.0, 19.0, 8.0, 6.5


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_blue", house="house_white", funnel="house_white", deck="deck_grey")
    conts = [S.mat("cont_" + c, "cont_" + c, rough=0.55, normal="container_normal", nstrength=1.0)
             for c in ("red", "blue", "green", "orange", "white", "grey")]
    M["yellow"] = S.mat("funnel_yellow", "funnel_yellow", rough=0.45)
    root = S.empty("osv")
    H = S.DispHull(L, B, D, T, sheer_f=3.2, sheer_a=0.0, pm=(-0.55, 0.3), forefoot=0.86, transom=0.94,
                   transom_z=-1.6, run=-0.62, n_mid=10, n_bow=2.4, n_stern=6.0, bow_exp=1.7, stern_exp=2.5)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 150)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 35.5, 43.6, -3.8, 1.5, 2.2, M["hull"])
    hull.merge()
    S.paint_zones(hull, (-0.6, 0.8),
                  lambda c: M["anti"] if c.z < -0.6 else (M["boot"] if c.z < 0.8 else M["hull"]))
    hull.finish(root, smooth_angle=45)

    # ---------------------------------------------------------- deck, cargo rail, forecastle
    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.1)
    YA = 11.0  # front of the cargo deck / back of the accommodation
    S.bulwark(dk, ys, H.edge, lambda y: 1.3, M["hull"], M["house"], y_range=(YA - 1, h), stays=1.6)
    S.bulwark(dk, ys, H.edge, lambda y: 1.0, M["hull"], M["hull"], y_range=(-h, YA - 1), stays=0, thick=0.3)
    # cargo rails: heavy box rail along both sides of the cargo deck with crash posts
    zc = H.zd(-10)
    for s in (-1, 1):
        x = s * (B / 2 - 0.9)
        dk.box((x, (YA - h) / 2 - 0.5, zc + 1.6), (0.5, YA + h - 2, 0.4), M["yellow"])
        for y in range(int(-h + 2), int(YA), 4):
            dk.box((x, y, zc + 0.8), (0.4, 0.4, 1.6), M["yellow"])
        # pipe rack and vent heads for the below-deck tanks
        for y in range(int(-h + 4), int(YA - 2), 6):
            dk.cyl((s * (B / 2 - 0.35), y, zc + 1.0), (s * (B / 2 - 0.35), y, zc + 2.6), 0.18, M["house"], seg=10)
            dk.sphere((s * (B / 2 - 0.35), y, zc + 2.7), 0.25, M["house"], seg=10)
        dk.tube([(s * (B / 2 - 0.25), -h + 3, zc + 0.6), (s * (B / 2 - 0.25), YA - 2, zc + 0.6)], 0.15, M["steel"], seg=8)
        # hose stations
        dk.box((s * (B / 2 - 0.8), 3.0, zc + 0.6), (1.0, 2.0, 1.2), M["winch"], bevel=0.05)
    # tugger winches and stern rollers at the open stern
    for s in (-1, 1):
        dk.cyl((s * 5.5, -h + 1.0, zc + 0.6), (s * 2.5, -h + 1.0, zc + 0.6), 0.5, M["steel"], seg=16)
        dk.cyl((s * 1.0, -h + 6.0, zc + 0.7), (s * 3.0, -h + 6.0, zc + 0.7), 0.6, M["winch"], seg=16)
        dk.box((s * 2.0, -h + 6.0, zc + 0.3), (2.6, 1.6, 0.6), M["winch"])
    dk.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- deck cargo
    cg = S.Part("cargo")
    k = 0
    for y in (-30.0, -23.5):
        for x in (-5.4, -2.7, 2.7, 5.4):
            K.container(cg, M, (x, y, zc + 1.3), (2.44, 6.06, 2.59), conts[k % len(conts)])
            k += 1
    for j in range(3):  # pipe bundle
        for i in range(5 - j):
            x = -4.0 + 0.9 * i + 0.45 * j
            cg.cyl((x, -13.0, zc + 0.45 + 0.78 * j), (x, -1.0, zc + 0.45 + 0.78 * j), 0.43, M["steel"], seg=14)
    for x in (2.5, 5.5):
        cg.box((x, -8.0, zc + 0.15), (2.4, 9.0, 0.3), M["black"])  # dunnage
    cg.cyl((4.0, -10.5, zc + 1.8), (4.0, -5.5, zc + 1.8), 1.45, M["house"], seg=20)  # tank container
    cg.box((4.0, -8.0, zc + 1.6), (2.44, 6.06, 0.2), M["orange"])
    cg.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- accommodation and DP bridge
    ac = S.Part("house")
    z0 = H.zd(20)
    lv = 2.9
    ya, yb = YA, 31.0
    hw0 = 8.4
    for i in range(3):
        y0_ = ya
        y1_ = yb - i * 1.5
        hw = hw0 - 0.0 * i
        K.block(ac, y0_, y1_, hw, z0 + i * lv - 0.1, z0 + (i + 1) * lv, M["house"], M["glass"],
                rows=(z0 + i * lv + 1.5,), win=(1.0, 1.0, 1.6), front=True, back=True)
    ac.fit_to_hull(margin=0.15)   # house front follows the bow's taper
    zb = z0 + 3 * lv
    # bridge: forward-facing wheelhouse plus a full-width aft control station glazed toward the deck
    ztop = K.wheelhouse(ac, M, ya + 1.0, yb - 4.0, hw0 - 0.6, zb, h=3.0, wing_hw=B / 2 + 0.2, rake=0.5)
    zs0, zs1 = zb + 1.15, zb + 2.65
    ac.face([Vector((hw0 - 0.6, ya + 1.0, zs0)), Vector((-hw0 + 0.6, ya + 1.0, zs0)),
             Vector((-hw0 + 0.6, ya + 0.7, zs1)), Vector((hw0 - 0.6, ya + 0.7, zs1))], M["glass"])
    ac.face([Vector((-hw0 + 0.6, ya + 1.0, zs0)), Vector((hw0 - 0.6, ya + 1.0, zs0)),
             Vector((hw0 - 0.6, ya + 0.7, zs1)), Vector((-hw0 + 0.6, ya + 0.7, zs1))], M["glass"])
    ac.box((0, ya + 1.6, zb + 0.5), (6.0, 0.7, 1.0), M["console"], bevel=0.04)  # aft DP console
    # open deck and rails around the top of the accommodation
    ac.railing([(-hw0 + 0.1, ya + 0.1, zb), (hw0 - 0.1, ya + 0.1, zb)], M["house"], h=1.0, spacing=1.6)
    # exhaust casings at the aft corners
    K.funnel(ac, M, ya + 2.5, 1.2, 1.2, zb, zb + 5.0, body="house", top="black", band="hull", rake=0.0, pipes=2)
    K.mast(ac, M, 0, yb - 7.0, ztop, 7.5, yard=2.4, radars=((-2.0, 1.4, 3.0), (2.0, -1.0, 2.4)), lights=3)
    for s in (-1, 1):
        ac.cyl((s * 3.6, yb - 7.0, ztop), (s * 3.6, yb - 7.0, ztop + 0.8), 0.2, M["white"], seg=10)
        ac.sphere((s * 3.6, yb - 7.0, ztop + 1.2), 0.6, M["white"], seg=14)  # DP reference / satcom
        # rescue boat on davit on the house side, liferaft canisters
        K.davit_boat(ac, M, s * (hw0 + 0.9), 20.0, z0 + lv, L=5.5, s=s)
        for kk in range(3):
            ac.cyl((s * (hw0 + 0.4), 25.0 + 1.0 * kk, z0 + 2 * lv + 0.4), (s * (hw0 + 0.4), 25.0 + 1.0 * kk + 0.8,
                   z0 + 2 * lv + 0.4), 0.32, M["white"], seg=12)
    # stairs between levels at the back
    for s in (-1, 1):
        for k_ in range(3):
            ac.tube([(s * (hw0 - 1.5 - k_), ya - 0.4, z0 + k_ * lv), (s * (hw0 - 3.5 - k_), ya - 0.4, z0 + (k_ + 1) * lv)],
                    0.05, M["steel"], seg=6)
    ac.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- forecastle gear, crane, running gear
    g = S.Part("gear")
    zf = H.zd(36)
    for s in (-1, 1):
        K.windlass(g, M, s * 2.4, 36.0, zf, 1.4)
        K.chain(g, M, (s * 2.4, 37.0, zf + 0.7), (s * 2.9, 39.5, zf + 0.05), r=0.07)
        K.bollard_pair(g, M, s * (H.bdeck(34) - 1.2), 34.0, H.zd(34), r=0.24)
        K.bollard_pair(g, M, s * (B / 2 - 1.5), -h + 3.0, zc, r=0.26)
        y, z = 38.5, H.zd(38.5) - 1.8
        x = s * (H.hb(y, z) + 0.05)
        g.box((x, y, z), (0.15, 1.4, 1.2), M["black"], bevel=0.08)
        for yt in (34.0, 30.0):  # bow tunnel thrusters
            bx = s * (H.hb(yt, -3.2) + 0.02)
            g.cyl((bx, yt, -3.2), (bx + s * 0.03, yt, -3.2), 1.0, M["black"], seg=20)
    # provision crane on the port side behind the accommodation
    xc, ycr = -7.0, YA - 1.5
    g.cyl((xc, ycr, zc), (xc, ycr, zc + 4.0), 0.55, M["yellow"], seg=16)
    g.box((xc, ycr, zc + 4.4), (1.4, 1.6, 0.9), M["yellow"], bevel=0.08)
    g.cyl((xc, ycr, zc + 4.4), (xc + 4.0, ycr - 10.0, zc + 9.0), 0.25, M["yellow"], seg=10)
    g.tube([(xc + 4.0, ycr - 10.0, zc + 9.0), (xc + 4.0, ycr - 10.0, zc + 4.0)], 0.02, M["wire"], seg=4)
    g.box((xc + 4.0, ycr - 10.0, zc + 3.8), (0.3, 0.3, 0.4), M["yellow"])
    # azimuth drives aft
    for s in (-1, 1):
        y = -38.0
        K.azimuth(g, M, s * 5.0, y, -5.1, H.zbot(y) + 0.3, 1.5, ducted=True, side=s)
    g.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "NORTHERN SUPPORTER", 1.3, 22.0, 2.6)
    K.stern_name(nm, H, M, [("NORTHERN SUPPORTER", 0.9), ("KINGSTON", 0.6)], ys[0], H.zd(ys[0]) - 0.4)
    K.draft_marks(nm, H, M, 39.0, (2, 4, 6))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "osv.glb")))
