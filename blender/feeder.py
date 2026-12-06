"""Feeder container ship, 150 m, ~1100 TEU, aft accommodation, single slow-speed diesel.
Run: venv/bin/python blender/feeder.py [out.glb]"""
import os
import random
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 150.0, 23.0, 11.5, 8.5
FC_Y, FC_H = 63.0, 2.6
HOUSE = (-66.0, -54.0)
BAYS = (-51.5, 60.0)
CW, CL, CH = 2.438, 12.19, 2.59


def build(out):
    S.reset()
    random.seed(11)
    M = S.std_materials(hull="hull_blue", house="house_white", funnel="house_white", deck="deck_grey")
    M["hatch"] = S.mat("hatch", "hatch_grey", rough=0.6, normal="steel_normal")
    conts = [S.mat("cont_" + c, "cont_" + c, rough=0.55, normal="container_normal", nstrength=1.0)
             for c in ("red", "blue", "green", "grey", "white", "orange", "teal", "brown")]
    weights = [3, 3, 2, 3, 2, 1, 2, 2]
    root = S.empty("feeder")
    H = S.DispHull(L, B, D, T, sheer_f=1.4, sheer_a=0.3, pm=(-0.3, 0.3), forefoot=0.88, transom=0.86,
                   transom_z=1.2, run=-0.48, n_mid=12, n_bow=2.4, n_stern=2.1, bow_exp=1.55,
                   stern_exp=2.6)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 170)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 62.0, 77.6, -5.6, 2.3, 3.0, M["hull"])
    rows = []
    for i in range(26):
        y = -36.0 - 31.5 * i / 25
        t = 0.4 + 1.8 * S.smooth((-36.0 - y) / 28)
        zb = -T + 1.4 * S.smooth((-50 - y) / 17)
        zt = H.zbot(y) + 0.8
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, zb)), Vector((t / 2, y, zb)),
                     Vector((t / 2, y, zt))])
    vs, _ = hull.grid(rows, M["hull"], close_v=True)
    f = hull.bm.faces.new(list(vs[-1]))
    f.material_index = hull.mi(M["hull"])
    hull.merge()
    S.paint_zones(hull, (-2.0, 0.8),
                  lambda c: M["anti"] if c.z < -2.0 else (M["boot"] if c.z < 0.8 else M["hull"]))
    hull.finish(root, smooth_angle=45)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.3)
    S.bulwark(dk, ys, H.edge, lambda y: 1.1, M["hull"], M["house"], y_range=(-h, FC_Y + 0.5))
    fys = [y for y in ys if y >= FC_Y]
    S.bulwark(dk, ys, H.edge, lambda y: FC_H, M["hull"], M["house"], thick=0.3, y_range=(FC_Y, h), stays=0)
    fedge = lambda y: (H.bdeck(y) - 0.02, H.zd(y) + FC_H)
    S.deck_surface(dk, fys, fedge, M["deck"], camber=0.1)
    S.bulwark(dk, ys, fedge, lambda y: 1.1, M["hull"], M["house"], y_range=(FC_Y, h), stays=1.6)
    # breakwater at the aft end of the forecastle
    zf = H.zd(FC_Y) + FC_H
    bw = S.Part("breakwater")
    bw.box((0, FC_Y + 1.5, zf + 1.6), (B - 4.0, 0.3, 3.2), M["house"])
    for k in range(9):
        x = -B / 2 + 3 + k * (B - 6) / 8
        bw.box((x, FC_Y + 2.1, zf + 1.4), (0.15, 1.2, 2.8), M["house"])
    bw.fit_to_hull(margin=0.4, clamp=True)
    bw.finish(root, smooth_angle=40)
    dk.finish(root, smooth_angle=40)

    # ------------------------------------------------ hatch covers, lashing bridges and containers
    cg = S.Part("cargo")
    y0, y1 = BAYS
    nb = 8
    bl = (y1 - y0) / nb
    rows_n = 9
    zc = H.zd(0) + 0.2
    for b in range(nb):
        yc = y0 + bl * (b + 0.5)
        hw = min(H.bdeck(yc + bl / 2), H.bdeck(yc - bl / 2)) - 1.3
        # coaming
        cg.box((0, yc, zc + 0.8), (2 * hw, bl - 1.4, 1.6), M["hull"])
        # three hatch panels across
        for j in range(3):
            xc = -hw + (2 * hw) * (j + 0.5) / 3
            cg.box((xc, yc, zc + 1.9), (2 * hw / 3 - 0.15, bl - 1.2, 0.7), M["hatch"], bevel=0.05)
        # lashing bridge behind each bay
        yl = yc - bl / 2
        if b > 0:
            for s in (-1, 1):
                for k in range(5):
                    x = s * (k * hw / 4)
                    cg.box((x, yl, zc + 3.6), (0.2, 0.2, 7.0), M["hatch"])
            cg.box((0, yl, zc + 7.0), (2 * hw, 1.0, 0.15), M["hatch"])
            cg.railing([(-hw, yl - 0.5, zc + 7.1), (hw, yl - 0.5, zc + 7.1)], M["house"], h=1.0)
        # containers (40 ft) on deck, random stack heights, lower forward for visibility
        nrows = min(rows_n, int(2 * hw / (CW + 0.03)))
        maxt = 4 if b < nb - 2 else 3
        for r in range(nrows):
            x = (r - (nrows - 1) / 2) * (CW + 0.03)
            tiers = random.choice([maxt, maxt, maxt - 1, maxt - 1, maxt - 2, maxt]) if random.random() > 0.05 else 0
            for t in range(tiers):
                m = random.choices(conts, weights)[0]
                cz = zc + 2.25 + CH * (t + 0.5) + 0.02 * t
                cg.box((x, yc, cz), (CW, CL, CH), m)
    cg.finish(root, smooth_angle=20)

    # ------------------------------------------------ forecastle gear
    fo = S.Part("forecastle")
    for s in (-1, 1):
        K.windlass(fo, M, s * 3.0, 68.0, H.zd(68) + FC_H, 1.6)
        K.chain(fo, M, (s * 3.0, 69.2, H.zd(68) + FC_H + 0.9), (s * 3.6, 72.0, H.zd(72) + FC_H + 0.05), r=0.09)
        K.bollard_pair(fo, M, s * (H.bdeck(66) - 1.4), 66.0, H.zd(66) + FC_H, r=0.3)
        y, z = 72.5, H.zd(72.5) - 2.2
        x = s * (H.hb(y, z) + 0.05)
        fo.box((x, y, z), (0.2, 2.0, 1.6), M["black"], bevel=0.1)
        fo.box((x + s * 0.15, y, z - 0.2), (0.2, 1.5, 1.0), M["black"], bevel=0.08)
        bx = s * (H.hb(67.0, -5.5) + 0.02)
        fo.cyl((bx, 67.0, -5.5), (bx + s * 0.03, 67.0, -5.5), 1.25, M["black"], seg=20)
    K.mast(fo, M, 0, 72.0, H.zd(72) + FC_H, 9.0, yard=1.5, radars=(), lights=2)
    fo.finish(root, smooth_angle=35)

    # ------------------------------------------------ accommodation tower and bridge
    ac = S.Part("house")
    za = H.zd(-60)
    ya, yb = HOUSE
    lv = 2.8
    widths = [10.2, 9.6, 9.6, 9.2, 9.2, 8.8]
    for k, hw in enumerate(widths):
        K.block(ac, ya + (0.0 if k == 0 else 1.0), yb, hw, za + k * lv - (0.1 if k == 0 else 0),
                za + (k + 1) * lv, M["house"], M["glass"], rows=(za + k * lv + 1.5,),
                win=(1.1, 1.0, 1.5), front=True, back=k < 2)
    zb = za + len(widths) * lv
    ztop = K.wheelhouse(ac, M, yb - 7.5, yb - 0.5, 9.0, zb, h=3.0, wing_hw=B / 2 + 0.2, rake=0.45)
    for k, hw in enumerate(widths):
        zz = za + (k + 1) * lv
        ac.railing([(-hw + 0.1, ya + 1.1, zz), (-hw + 0.1, yb - 0.1, zz), (hw - 0.1, yb - 0.1, zz),
                    (hw - 0.1, ya + 1.1, zz)], M["house"], h=1.0, closed=True, spacing=1.8)
    for s in (-1, 1):  # outside stairs zig-zag on the aft face
        for k in range(len(widths)):
            ac.tube([(s * (4 + 2 * (k % 2)), ya + 0.6, za + k * lv), (s * (6 - 2 * (k % 2)), ya + 0.6, za + (k + 1) * lv)],
                    0.05, M["steel"], seg=6)
    K.mast(ac, M, 0, yb - 5.5, ztop, 6.5, yard=2.2, radars=((-2.0, 1.4, 3.2), (2.0, -1.2, 2.4)))
    # dome antennas
    ac.sphere((-4.0, yb - 2.0, ztop + 0.7), 0.6, M["white"], seg=16)
    ac.sphere((4.0, yb - 2.0, ztop + 0.5), 0.4, M["white"], seg=14)
    ac.finish(root, smooth_angle=30)

    st = S.Part("stern_gear")
    K.funnel(st, M, ya + 3.0, 2.4, 3.0, za + 4 * lv, zb + 5.5, body="house", top="black", band="hull", rake=0.1, pipes=3)
    K.freefall_lifeboat(st, M, -72.0, H.zd(-72) + 5.0, L=8.0, B=2.8, angle=0.55)
    K.davit_boat(st, M, 10.5, ya + 2.0, za + 2 * lv, L=5.0, s=1)
    for s in (-1, 1):
        K.windlass(st, M, s * 5.5, -70.0, H.zd(-70), 1.3)
        K.bollard_pair(st, M, s * (H.bdeck(-73) - 1.4), -73.0, H.zd(-73), r=0.3)
        K.bollard_pair(st, M, s * (H.bdeck(-50) - 1.4), -50.0, H.zd(-50), r=0.3)
    st.cyl((0, -66.5, -5.4), (0, -68.4, -5.4), 1.0, M["anti"], seg=18, r2=0.7)
    K.propeller(st, M, (0, -69.2, -5.4), 2.8, blades=5, side=1)
    K.rudder(st, M, 0, -73.0, -8.0, H.zbot(-73.0) + 0.4, 4.6, 0.8)
    st.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "BLUE HERON", 1.6, 60.0, -0.9)
    for s in (-1, 1):
        def side_word(u, v, s=s):
            yy = 5.0 + s * u
            zz = H.zd(yy) - 3.6 + v
            return Vector((s * (H.hb(yy, zz) + 0.06), yy, zz))
        S.add_text(nm, "CARIB FEEDER LINE", 2.4, M["white"], side_word)
    K.stern_name(nm, H, M, [("BLUE HERON", 1.2), ("KINGSTON", 0.8)], ys[0], H.zd(ys[0]) - 1.6)
    K.draft_marks(nm, H, M, 68.0, (2, 4, 6, 8))
    K.draft_marks(nm, H, M, -66.0, (2, 4, 6))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "feeder.glb")))
