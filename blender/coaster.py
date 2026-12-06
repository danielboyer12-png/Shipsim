"""Coastal general cargo ship, 90 m, single box hold, aft accommodation.
Run: venv/bin/python blender/coaster.py [out.glb]"""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 90.0, 14.0, 7.5, 5.8
FC_Y, FC_H = 34.0, 2.4          # forecastle start and height
HOLD = (-21.0, 32.0)
HOUSE = (-40.5, -25.5)


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_green", house="house_white", funnel="house_white", deck="deck_grey")
    M["hatch"] = S.mat("hatch", "hatch_grey", rough=0.6, normal="steel_normal")
    root = S.empty("coaster")
    H = S.DispHull(L, B, D, T, sheer_f=0.8, sheer_a=0.25, pm=(-0.3, 0.42), forefoot=0.86, transom=0.8,
                   transom_z=0.9, run=-0.5, n_mid=10, n_bow=2.3, n_stern=2.2, bow_exp=1.7,
                   stern_exp=2.4)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 150)

    # ---------------------------------------------------------- hull, bulb, skeg
    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 37.0, 46.4, -3.7, 1.45, 1.9, M["hull"])
    rows = []
    for i in range(24):
        y = -22.0 - 17.5 * i / 23
        t = 0.25 + 1.1 * S.smooth((-22.0 - y) / 16)
        zb = -T + 0.7 * S.smooth((-30 - y) / 10)
        zt = H.zbot(y) + 0.6
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, zb)), Vector((t / 2, y, zb)),
                     Vector((t / 2, y, zt))])
    vs, _ = hull.grid(rows, M["hull"], close_v=True)
    f = hull.bm.faces.new(list(vs[-1]))
    f.material_index = hull.mi(M["hull"])
    hull.merge()
    S.paint_zones(hull, (-0.8, 0.5),
                  lambda c: M["anti"] if c.z < -0.8 else (M["boot"] if c.z < 0.5 else M["hull"]))
    hull.finish(root, smooth_angle=45)

    # ---------------------------------------------------------- deck, bulwarks, forecastle
    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.2)
    S.bulwark(dk, ys, H.edge, lambda y: 1.0, M["hull"], M["house"], y_range=(-h, FC_Y + 0.5))
    fys = [y for y in ys if y >= FC_Y]
    S.bulwark(dk, ys, H.edge, lambda y: FC_H, M["hull"], M["house"], thick=0.25, y_range=(FC_Y, h),
              stays=0)
    fedge = lambda y: (H.bdeck(y) - 0.02, H.zd(y) + FC_H)
    S.deck_surface(dk, fys, fedge, M["deck"], camber=0.1)
    S.bulwark(dk, ys, fedge, lambda y: 1.0, M["hull"], M["house"], y_range=(FC_Y, h), stays=1.4)
    # doors into the forecastle
    for s in (-1, 1):
        dk.box((s * 3.0, FC_Y - 0.13, H.zd(FC_Y) + 1.0), (0.9, 0.06, 1.9), M["steel"], bevel=0.02)
    dk.finish(root, smooth_angle=40)

    # ---------------------------------------------------------- hold, coaming and hatch covers
    hc = S.Part("hatch")
    zc = H.zd(0) + 0.15
    y0, y1 = HOLD
    hw = 5.7
    ch = 1.7
    for s in (-1, 1):
        hc.box((s * hw, (y0 + y1) / 2, zc + ch / 2), (0.3, y1 - y0, ch), M["hull"])
        hc.box((s * (hw + 0.35), (y0 + y1) / 2, zc + ch - 0.12), (0.7, y1 - y0, 0.12), M["hull"])
        for yy in range(int(y0) + 2, int(y1), 3):  # coaming brackets
            hc.box((s * (hw + 0.4), yy, zc + ch * 0.45), (0.6, 0.06, ch * 0.85), M["hull"])
    for yy in (y0, y1):
        hc.box((0, yy, zc + ch / 2), (2 * hw + 0.3, 0.3, ch), M["hull"])
    npan = 6
    pl = (y1 - y0) / npan
    for k in range(npan):
        yc = y0 + pl * (k + 0.5)
        zt = zc + ch + 0.45
        hc.box((0, yc, zt), (2 * hw + 0.6, pl - 0.12, 0.9), M["hatch"], bevel=0.06)
        hc.box((0, yc, zt + 0.5), (2 * hw - 0.4, pl - 0.7, 0.12), M["hatch"])
        for j in range(5):
            hc.box((-hw + 1.3 + j * (2 * hw - 2.6) / 4, yc, zt + 0.62), (0.18, pl - 0.6, 0.14), M["hatch"])
        for s in (-1, 1):  # cleats and wheels
            for dy in (-pl * 0.3, pl * 0.3):
                hc.cyl((s * (hw + 0.32), yc + dy, zt - 0.2), (s * (hw + 0.42), yc + dy, zt - 0.2), 0.16,
                       M["black"], seg=10)
    # hatch crane rails (gantry-free ship: just stanchions and walkway)
    for s in (-1, 1):
        x = s * (H.B / 2 - 0.6)
        hc.railing([(x, y0 - 1, H.zd(y0) + 0.0), (x, y1 + 1, H.zd(y1) + 0.0)], M["house"], h=1.0, spacing=2.0)
    hc.fit_to_hull(margin=0.6, clamp=True)
    hc.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- forecastle gear
    fo = S.Part("forecastle")
    zf = H.zd(41) + FC_H
    for s in (-1, 1):
        K.windlass(fo, M, s * 2.1, 40.0, zf, 1.1)
        K.chain(fo, M, (s * 2.1, 40.8, zf + 0.6), (s * 2.6, 42.8, zf + 0.05), r=0.06)
        fo.cyl((s * 2.6, 42.8, zf - 0.05), (s * 2.6, 42.8, zf + 0.12), 0.35, M["steel"], seg=14)
        K.bollard_pair(fo, M, s * (H.bdeck(38) - 1.1), 38.0, H.zd(38) + FC_H, r=0.22)
        # anchors in hull pockets
        y, z = 42.6, H.zd(42.6) - 1.4
        x = s * (H.hb(y, z) + 0.05)
        fo.box((x, y, z), (0.15, 1.3, 1.1), M["black"], bevel=0.08)
        fo.box((x + s * 0.12, y, z - 0.15), (0.16, 1.0, 0.7), M["black"], bevel=0.06)
        # bow thruster grille
        bx = s * (H.hb(39.0, -3.6) + 0.02)
        fo.cyl((bx, 39.0, -3.6), (bx + s * 0.03, 39.0, -3.6), 0.95, M["black"], seg=20)
    K.mast(fo, M, 0, 43.0, zf, 7.0, yard=1.2, radars=(), lights=2)
    fo.box((0, 44.6, zf + 0.6), (1.2, 0.5, 1.2), M["house"], bevel=0.05)  # bell / store
    fo.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- accommodation and bridge
    ac = S.Part("house")
    za = H.zd(-33)
    ya, yb = HOUSE
    lv = 2.8
    K.block(ac, ya, yb, 6.3, za - 0.1, za + lv, M["house"], M["glass"], rows=(za + 1.5,),
            win=(1.1, 1.0, 2.0), front=True, back=True)
    K.block(ac, ya + 1.0, yb, 6.0, za + lv, za + 2 * lv, M["house"], M["glass"], rows=(za + lv + 1.5,),
            win=(1.0, 1.0, 1.4), front=True)
    K.block(ac, ya + 2.5, yb - 1.0, 5.6, za + 2 * lv, za + 3 * lv, M["house"], M["glass"],
            rows=(za + 2 * lv + 1.5,), win=(1.0, 1.0, 1.4), front=True)
    zb = za + 3 * lv
    ztop = K.wheelhouse(ac, M, yb - 6.5, yb - 1.0, 5.4, zb, h=2.9, wing_hw=7.0, rake=0.4)
    # deck rails around open deck edges
    for zz, hw, y0_, y1_ in ((za + lv, 6.3, ya, yb), (za + 2 * lv, 6.0, ya + 1.0, yb), (zb, 5.6, ya + 2.5, yb - 1.0)):
        ac.railing([(-hw + 0.1, y0_ + 0.1, zz), (-hw + 0.1, y1_ - 0.1, zz), (hw - 0.1, y1_ - 0.1, zz),
                    (hw - 0.1, y0_ + 0.1, zz)], M["house"], h=1.0, closed=True, spacing=1.6)
    # external stair ladders
    for s in (-1, 1):
        for k in range(3):
            z0_ = za + k * lv
            ac.tube([(s * 6.9, yb - 2.5 - k, z0_), (s * 6.9, yb - 5.0 - k, z0_ + lv)], 0.04, M["steel"], seg=6)
    K.mast(ac, M, 0, yb - 4.5, ztop, 5.5, yard=1.8, radars=((-1.4, 1.2, 2.4), (1.4, -1.0, 1.8)))
    ac.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- funnel, boats, stern
    st = S.Part("stern_gear")
    K.funnel(st, M, ya + 4.5, 1.3, 1.9, zb, zb + 5.0, body="house", top="black", band="hull", rake=0.12)
    K.freefall_lifeboat(st, M, -43.6, H.zd(-44) + 4.2, L=6.5, B=2.4, angle=0.55)
    K.davit_boat(st, M, 6.5, yb - 2.0, za + lv, L=4.5, s=1)
    for s in (-1, 1):
        K.bollard_pair(st, M, s * (H.bdeck(-43) - 1.0), -43.0, H.zd(-43), r=0.22)
    # propeller, rudder, stern tube boss
    st.cyl((0, -38.0, -3.9), (0, -40.1, -3.9), 0.65, M["anti"], seg=16, r2=0.45)
    K.propeller(st, M, (0, -40.6, -3.9), 1.75, blades=4, side=1)
    K.rudder(st, M, 0, -43.2, -5.3, H.zbot(-43.2) + 0.3, 3.0, 0.55)
    st.finish(root, smooth_angle=40)

    # ---------------------------------------------------------- lettering
    nm = S.Part("names")
    K.hull_name(nm, H, M, "MARLIN TRADER", 1.0, 36.0, -0.6)
    K.stern_name(nm, H, M, [("MARLIN TRADER", 0.8), ("KINGSTON", 0.55)], ys[0], H.zd(ys[0]) - 1.2)
    K.draft_marks(nm, H, M, 40.0, (2, 4))
    K.draft_marks(nm, H, M, -40.0, (2, 4))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)

    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "coaster.glb")))
