"""Supramax bulk carrier, 190 m: five holds with folding hatch covers, four deck cranes, aft house."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 190.0, 32.3, 18.0, 12.5
FC_Y, FC_H = 80.0, 2.8
HOUSE = (-84.0, -70.0)
HOLDS = [(-62.0, -42.0), (-35.0, -12.0), (-5.0, 18.0), (25.0, 48.0), (55.0, 75.0)]


def crane(p, M, y, z, side=1, slew=0.0):
    """Deck crane: pedestal, cab with machinery house, lattice-free box jib lowered to a rest."""
    p.cyl((0, y, z), (0, y, z + 8.0), 1.6, M["yellow"], seg=20)
    p.cyl((0, y, z + 8.0), (0, y, z + 8.6), 2.0, M["yellow"], seg=20)
    ca, sa = math.cos(slew), math.sin(slew)
    def r(x, yy, zz):
        return Vector((x * ca - yy * sa, y + x * sa + yy * ca, zz))
    zc = z + 8.6
    p.box((r(0, -1.0, 0).x, r(0, -1.0, 0).y, zc + 2.0), (4.6, 6.0, 4.0), M["yellow"], rot_z=slew, bevel=0.15)
    p.box((r(-2.0, 1.6, 0).x, r(-2.0, 1.6, 0).y, zc + 2.6), (1.6, 2.2, 2.4), M["yellow"], rot_z=slew, bevel=0.1)
    p.box((r(-2.0, 2.72, 0).x, r(-2.0, 2.72, 0).y, zc + 3.0), (1.4, 0.05, 1.2), M["glass"], rot_z=slew)
    for s in (-1, 1):  # jib heel to tip
        a = r(s * 0.9, 1.0, zc + 1.2)
        b = r(s * 0.3, 27.0, zc - 4.5)
        p.cyl(a, b, 0.35, M["yellow"], seg=8, r2=0.22)
    for k in range(6):
        t = k / 5
        a = r(-0.9 + 0.6 * t, 1.0 + 26 * t, zc + 1.2 - 5.7 * t)
        b = r(0.9 - 0.6 * t, 1.0 + 26 * t, zc + 1.2 - 5.7 * t)
        p.cyl(a, b, 0.12, M["yellow"], seg=6)
    p.box((r(0, 0.0, 0).x, r(0, 0.0, 0).y, zc + 6.5), (0.8, 0.8, 5.0), M["yellow"])  # A-frame top
    p.tube([r(0, 0.0, zc + 9.0), r(0, 27.0, zc - 4.3)], 0.04, M["wire"], seg=4)
    p.tube([r(0, 27.0, zc - 4.5), r(0, 27.0, zc - 9.0)], 0.04, M["wire"], seg=4)
    p.box((r(0, 27.0, 0).x, r(0, 27.0, 0).y, zc - 9.3), (0.8, 0.6, 0.6), M["black"])


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_container_red", house="house_white", funnel="house_white", deck="deck_grey")
    M["hatch"] = S.mat("hatch", "hatch_grey", rough=0.6, normal="steel_normal")
    M["yellow"] = S.mat("funnel_yellow", "funnel_yellow", rough=0.45)
    root = S.empty("bulker")
    H = S.DispHull(L, B, D, T, sheer_f=1.8, sheer_a=0.4, pm=(-0.42, 0.55), forefoot=0.9, transom=0.72,
                   transom_z=4.0, run=-0.64, n_mid=16, n_bow=2.6, n_stern=2.4, bow_exp=2.0, stern_exp=2.4)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 170)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 83.0, 97.6, -8.0, 2.9, 3.8, M["hull"])
    rows = []
    for i in range(24):
        y = -54.0 - 33.0 * i / 23
        t = 0.4 + 2.2 * S.smooth((-54.0 - y) / 30)
        zb = -T + 1.4 * S.smooth((-75 - y) / 12)
        zt = H.zbot(y) + 1.0
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, zb)), Vector((t / 2, y, zb)), Vector((t / 2, y, zt))])
    vs, _ = hull.grid(rows, M["hull"], close_v=True)
    f = hull.bm.faces.new(list(vs[-1]))
    f.material_index = hull.mi(M["hull"])
    hull.merge()
    S.paint_zones(hull, (-5.0, -4.2), lambda c: M["anti"] if c.z < -5.0 else (M["boot"] if c.z < -4.2 else M["hull"]))
    hull.finish(root, smooth_angle=45)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.4)
    S.bulwark(dk, ys, H.edge, lambda y: 1.0, M["hull"], M["house"], y_range=(-h, FC_Y + 0.5), stays=2.5)
    fys = [y for y in ys if y >= FC_Y]
    S.bulwark(dk, ys, H.edge, lambda y: FC_H, M["hull"], M["house"], thick=0.3, y_range=(FC_Y, h), stays=0)
    fedge = lambda y: (H.bdeck(y) - 0.02, H.zd(y) + FC_H)
    S.deck_surface(dk, fys, fedge, M["deck"], camber=0.15)
    S.bulwark(dk, ys, fedge, lambda y: 1.2, M["hull"], M["house"], y_range=(FC_Y, h), stays=1.8)
    dk.finish(root, smooth_angle=40)

    # ---------------------------------------------------------- holds: coamings and folding covers
    hc = S.Part("hatches")
    hw = 9.0
    ch = 2.2
    for y0, y1 in HOLDS:
        zc = max(H.zd(y0), H.zd(y1)) + 0.2
        yc, ln = (y0 + y1) / 2, y1 - y0
        for s in (-1, 1):
            hc.box((s * hw, yc, zc + ch / 2), (0.35, ln, ch), M["hull"])
            hc.box((s * (hw + 0.45), yc, zc + ch - 0.15), (0.9, ln, 0.15), M["hull"])
            for yy in range(int(y0) + 2, int(y1), 3):
                hc.box((s * (hw + 0.5), yy, zc + ch * 0.45), (0.8, 0.08, ch * 0.85), M["hull"])
        for yy in (y0, y1):
            hc.box((0, yy, zc + ch / 2), (2 * hw + 0.35, 0.35, ch), M["hull"])
        # two pairs of folding panels meeting at the hold centre, each panel with ridges
        npan = 4
        pl = ln / npan
        for k in range(npan):
            yp = y0 + pl * (k + 0.5)
            zt = zc + ch + 0.5
            hc.box((0, yp, zt), (2 * hw + 0.8, pl - 0.1, 1.0), M["hatch"], bevel=0.08)
            for j in range(7):
                hc.box((-hw + 1.2 + j * (2 * hw - 2.4) / 6, yp, zt + 0.55), (0.2, pl - 0.5, 0.14), M["hatch"])
            hc.box((0, yp, zt + 0.55), (2 * hw - 0.6, 0.2, 0.12), M["hatch"])
            for s in (-1, 1):
                hc.cyl((s * (hw + 0.45), yp - pl * 0.3, zt - 0.3), (s * (hw + 0.6), yp - pl * 0.3, zt - 0.3),
                       0.22, M["black"], seg=10)
        # hydraulic hinge cylinders at the panel joints
        for s in (-1, 1):
            hc.cyl((s * (hw + 0.6), y0 + pl, zc + ch), (s * (hw + 0.6), y0 + pl + 1.6, zc + ch + 0.4), 0.15,
                   M["steel"], seg=8)
            hc.cyl((s * (hw + 0.6), y1 - pl, zc + ch), (s * (hw + 0.6), y1 - pl - 1.6, zc + ch + 0.4), 0.15,
                   M["steel"], seg=8)
    # cross-deck strips: air pipes, vent heads, walkways
    for k in range(len(HOLDS) - 1):
        ya_, yb_ = HOLDS[k][1], HOLDS[k + 1][0]
        for s in (-1, 1):
            for xo in (11.5, 14.0):
                x = s * xo
                hc.cyl((x, (ya_ + yb_) / 2 - 1.2, H.zd(ya_)), (x, (ya_ + yb_) / 2 - 1.2, H.zd(ya_) + 1.2), 0.25, M["house"], seg=10)
                hc.box((x, (ya_ + yb_) / 2 - 1.2, H.zd(ya_) + 1.35), (0.7, 0.4, 0.35), M["house"])
    hc.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- cranes between the holds
    cr = S.Part("cranes")
    for k in range(4):
        y = (HOLDS[k][1] + HOLDS[k + 1][0]) / 2
        crane(cr, M, y, H.zd(y), slew=0.0)
        # jib rest on the next hatch's forward coaming
        yr = y + 26.0
        cr.box((0, yr, H.zd(yr) + 5.0), (1.2, 0.8, 10.0 - 6.5 + 2.0), M["yellow"])
    cr.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- forecastle, house, stern
    fo = S.Part("forecastle")
    zf = H.zd(86) + FC_H
    for s in (-1, 1):
        K.windlass(fo, M, s * 3.6, 86.0, zf, 2.0)
        K.chain(fo, M, (s * 3.6, 87.5, zf + 1.0), (s * 4.6, 90.5, zf + 0.05), r=0.1)
        y, z = 90.0, H.zd(90) - 2.6
        x = s * (H.hb(y, z) + 0.1)
        fo.box((x, y, z), (0.2, 2.4, 2.0), M["black"], bevel=0.1)
        K.bollard_pair(fo, M, s * (H.bdeck(83) - 1.5), 83.0, H.zd(83) + FC_H, r=0.35)
        for yy in (-20.0, 50.0, -88.0):
            K.bollard_pair(fo, M, s * (H.bdeck(yy) - 1.5), yy, H.zd(yy), r=0.35)
    K.mast(fo, M, 0, 91.0, zf, 9.0, yard=1.5, radars=(), lights=2)
    fo.finish(root, smooth_angle=35)

    ac = S.Part("house")
    za = H.zd(-77)
    ya, yb = HOUSE
    lv = 2.9
    for i in range(5):
        hwh = 11.5 - 0.5 * max(0, i - 2)
        K.block(ac, ya + 1.0 * min(i, 2), yb, hwh, za + i * lv - 0.1, za + (i + 1) * lv, M["house"], M["glass"],
                rows=(za + i * lv + 1.5,), win=(1.0, 1.0, 2.2), front=True, back=(i == 0))
        ac.railing([(-hwh + 0.1, ya + 1.2 + 1.0 * min(i, 2), za + (i + 1) * lv),
                    (hwh - 0.1, ya + 1.2 + 1.0 * min(i, 2), za + (i + 1) * lv)], M["house"], h=1.0, spacing=1.6)
    zb = za + 5 * lv
    ztop = K.wheelhouse(ac, M, yb - 7.0, yb - 0.8, 9.5, zb, h=3.0, wing_hw=B / 2 + 0.3, rake=0.5)
    K.mast(ac, M, 0, yb - 4.0, ztop, 7.0, yard=3.0, radars=((-3.0, 1.4, 4.0), (3.0, -1.0, 3.2)))
    for s in (-1, 1):
        K.davit_boat(ac, M, s * 12.3, ya + 6.0, za + lv, L=6.0, s=s)
    ac.finish(root, smooth_angle=30)

    st = S.Part("stern_gear")
    K.funnel(st, M, ya + 2.5, 2.4, 3.2, za + 4 * lv, za + 4 * lv + 11.0, body="house", top="black", band="hull",
             rake=0.1, pipes=3)
    K.freefall_lifeboat(st, M, -92.2, H.zd(-93) + 7.0, L=8.5, B=3.0, angle=0.55)
    st.cyl((0, -68.0, -7.6), (0, -86.0, -7.6), 1.4, M["anti"], seg=16, r2=1.0)
    K.propeller(st, M, (0, -87.4, -7.6), 3.6, blades=4, side=1)
    K.rudder(st, M, 0, -92.4, -11.5, H.zbot(-92.4) + 0.6, 6.4, 1.1)
    st.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "IRON MAJESTY", 2.4, 66.0, 4.5)
    K.stern_name(nm, H, M, [("IRON MAJESTY", 1.6), ("MAJURO", 1.0)], ys[0], H.zd(ys[0]) - 2.5)
    K.draft_marks(nm, H, M, 87.0, (2, 4, 6, 8, 10, 12))
    K.draft_marks(nm, H, M, -87.0, (4, 6, 8, 10, 12))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "bulker.glb")))
