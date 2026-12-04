"""Product tanker, 180 m: aft accommodation, cargo pipework, catwalk, manifold with hose cranes."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 180.0, 32.0, 17.0, 11.0
FC_Y, FC_H = 76.0, 2.6
HOUSE = (-80.0, -64.0)


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_navy", house="house_white", funnel="house_white", deck="deck_green")
    M["pipe"] = S.mat("pipe_grey", "steel_grey", rough=0.5, metal=0.3, normal="steel_normal")
    M["yellow"] = S.mat("funnel_yellow", "funnel_yellow", rough=0.45)
    M["boot"] = M["anti"]
    root = S.empty("tanker")
    H = S.DispHull(L, B, D, T, sheer_f=1.6, sheer_a=0.4, pm=(-0.42, 0.5), forefoot=0.9, transom=0.72,
                   transom_z=3.5, run=-0.62, n_mid=14, n_bow=2.6, n_stern=2.4, bow_exp=1.9, stern_exp=2.4)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 170)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 78.0, 92.6, -7.2, 2.8, 3.6, M["hull"])
    rows = []
    for i in range(24):
        y = -50.0 - 31.5 * i / 23
        t = 0.4 + 2.2 * S.smooth((-50.0 - y) / 30)
        zb = -T + 1.4 * S.smooth((-70 - y) / 12)
        zt = H.zbot(y) + 1.0
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, zb)), Vector((t / 2, y, zb)), Vector((t / 2, y, zt))])
    vs, _ = hull.grid(rows, M["hull"], close_v=True)
    f = hull.bm.faces.new(list(vs[-1]))
    f.material_index = hull.mi(M["hull"])
    hull.merge()
    S.paint_zones(hull, (-4.5,), lambda c: M["anti"] if c.z < -4.5 else M["hull"])
    hull.finish(root, smooth_angle=45)

    # ---------------------------------------------------------- deck, rails, forecastle
    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.4)
    for s in (-1, 1):  # open deck edge with rails (tankers have no bulwark on the cargo deck)
        pts = [(s * (H.bdeck(y) - 0.15), y, H.zd(y)) for y in ys if -h + 1 < y < FC_Y and int(y) % 3 == 0]
        dk.railing(pts, M["house"], h=1.1, spacing=3.0)
        dk.tube([(s * (H.bdeck(y) + 0.02), y, H.zd(y) - 0.1) for y in ys if -h + 1 < y < FC_Y], 0.12, M["house"],
                seg=6)
    fys = [y for y in ys if y >= FC_Y]
    S.bulwark(dk, ys, H.edge, lambda y: FC_H, M["hull"], M["house"], thick=0.3, y_range=(FC_Y, h), stays=0)
    fedge = lambda y: (H.bdeck(y) - 0.02, H.zd(y) + FC_H)
    S.deck_surface(dk, fys, fedge, M["deck"], camber=0.15)
    S.bulwark(dk, ys, fedge, lambda y: 1.2, M["hull"], M["house"], y_range=(FC_Y, h), stays=1.8)
    dk.finish(root, smooth_angle=40)

    # ---------------------------------------------------------- cargo pipework, catwalk, manifold
    pp = S.Part("pipework")
    zd0 = H.zd(0)
    y0, y1 = HOUSE[1] + 4.0, FC_Y - 2.0
    for k, x in enumerate((-4.2, -3.0, -1.8, 1.8, 3.0, 4.2)):  # cargo lines on pipe stools
        pp.tube([(x, y0, H.zd(y0) + 0.9), (x, y1, H.zd(y1) + 0.9)], 0.3, M["pipe"], seg=10)
    for y in range(int(y0) + 3, int(y1), 6):
        pp.box((0, y, H.zd(y) + 0.3), (9.4, 0.3, 0.6), M["pipe"])
        for s in (-1, 1):  # tank hatches and P/V vent posts
            for xo in (6.5, 11.0):
                pp.cyl((s * xo, y + 1.5, H.zd(y) + 0.2), (s * xo, y + 1.5, H.zd(y) + 0.8), 0.5, M["deck"], seg=12)
                pp.cyl((s * xo, y + 1.5, H.zd(y) + 0.8), (s * xo, y + 1.5, H.zd(y) + 0.9), 0.6, M["pipe"], seg=12)
    for y in range(int(y0) + 12, int(y1), 24):
        for s in (-1, 1):
            pp.cyl((s * 8.5, y, H.zd(y)), (s * 8.5, y, H.zd(y) + 5.0), 0.18, M["pipe"], seg=10)
            pp.cyl((s * 8.5, y, H.zd(y) + 5.0), (s * 8.5, y, H.zd(y) + 5.4), 0.32, M["yellow"], seg=10)
    # elevated catwalk on the centreline
    zc = 3.2
    pp.tube([(0, y0, H.zd(y0) + zc), (0, y1, H.zd(y1) + zc)], 0.02, M["house"], seg=4)
    for yy in range(int(y0), int(y1), 8):
        pp.box((0, yy + 4, H.zd(yy + 4) + zc), (1.2, 8.0, 0.1), M["deck"])
        pp.box((0, yy, H.zd(yy) + zc / 2), (0.3, 0.3, zc), M["house"])
    for s in (-1, 1):
        pp.railing([(s * 0.6, y0, H.zd(y0) + zc), (s * 0.6, y1, H.zd(y1) + zc)], M["house"], h=1.0, spacing=4.0)
    # midships manifold: risers out to both sides, platform, hose cranes, drip trays
    ym = -2.0
    for s in (-1, 1):
        for k in range(4):
            yy = ym - 3 + 2 * k
            pp.tube([(s * 1.8, yy, zd0 + 0.9), (s * 13.0, yy, zd0 + 1.4)], 0.25, M["pipe"], seg=10)
            pp.cyl((s * 13.0, yy, zd0 + 1.4), (s * 14.2, yy, zd0 + 1.4), 0.3, M["winch"], seg=12)
        pp.box((s * 13.6, ym, zd0 + 0.1), (2.4, 10.0, 0.2), M["steel"])
        # hose handling crane
        xc = s * 9.0
        pp.cyl((xc, ym + 6.0, zd0), (xc, ym + 6.0, zd0 + 6.0), 0.6, M["yellow"], seg=16)
        pp.box((xc, ym + 6.0, zd0 + 6.6), (1.6, 1.8, 1.4), M["yellow"], bevel=0.1)
        pp.cyl((xc, ym + 6.0, zd0 + 6.8), (xc + s * 7.0, ym - 2.0, zd0 + 15.0), 0.3, M["yellow"], seg=10)
        pp.tube([(xc + s * 7.0, ym - 2.0, zd0 + 15.0), (xc + s * 7.0, ym - 2.0, zd0 + 9.0)], 0.03, M["wire"], seg=4)
    # bow loading / forecastle gear
    zf = H.zd(82) + FC_H
    for s in (-1, 1):
        K.windlass(pp, M, s * 3.5, 82.0, zf, 2.0)
        K.chain(pp, M, (s * 3.5, 83.5, zf + 1.0), (s * 4.5, 86.5, zf + 0.05), r=0.1)
        y, z = 86.0, H.zd(86) - 2.6
        x = s * (H.hb(y, z) + 0.1)
        pp.box((x, y, z), (0.2, 2.4, 2.0), M["black"], bevel=0.1)
        K.bollard_pair(pp, M, s * (H.bdeck(79) - 1.5), 79.0, H.zd(79) + FC_H, r=0.35)
        for yy in (-40.0, 0.0, 40.0, -84.0):
            K.bollard_pair(pp, M, s * (H.bdeck(yy) - 1.4), yy, H.zd(yy), r=0.35)
    K.mast(pp, M, 0, 87.0, zf, 9.0, yard=1.5, radars=(), lights=2)
    pp.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- accommodation, funnel, stern
    ac = S.Part("house")
    za = H.zd(-72)
    ya, yb = HOUSE
    lv = 2.9
    for i in range(5):
        hw = 12.0 - 0.6 * max(0, i - 2)
        K.block(ac, ya + 1.0 * min(i, 2), yb, hw, za + i * lv - 0.1, za + (i + 1) * lv, M["house"], M["glass"],
                rows=(za + i * lv + 1.5,), win=(1.0, 1.0, 2.2), front=True, back=(i == 0))
    zb = za + 5 * lv
    ztop = K.wheelhouse(ac, M, yb - 7.0, yb - 0.8, 10.0, zb, h=3.0, wing_hw=B / 2 + 0.3, rake=0.5)
    for i in range(5):
        hw = 12.0 - 0.6 * max(0, i - 2)
        zz = za + (i + 1) * lv
        ac.railing([(-hw + 0.1, ya + 1.2, zz), (hw - 0.1, ya + 1.2, zz)], M["house"], h=1.0, spacing=1.6)
    K.mast(ac, M, 0, yb - 4.0, ztop, 7.0, yard=3.0, radars=((-3.0, 1.4, 4.0), (3.0, -1.0, 3.2)))
    for s in (-1, 1):
        K.davit_boat(ac, M, s * 12.8, ya + 6.0, za + lv, L=6.0, s=s)
    ac.finish(root, smooth_angle=30)

    st = S.Part("stern_gear")
    K.funnel(st, M, ya + 2.5, 2.6, 3.4, za + 4 * lv, za + 4 * lv + 12.0, body="house", top="black", band="yellow",
             rake=0.1, pipes=3)
    K.freefall_lifeboat(st, M, -87.2, H.zd(-88) + 7.0, L=8.5, B=3.0, angle=0.55)
    st.box((0, -84.0, H.zd(-84) + 4.0), (6.0, 2.0, 0.3), M["house"])  # davit platform / store
    st.cyl((0, -64.0, -7.0), (0, -82.0, -7.0), 1.3, M["anti"], seg=16, r2=0.9)
    K.propeller(st, M, (0, -83.2, -7.0), 3.4, blades=4, side=1)
    K.rudder(st, M, 0, -88.0, -10.5, H.zbot(-88.0) + 0.6, 6.0, 1.0)
    st.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "CARIBBEAN STAR", 2.2, 62.0, 4.2)
    K.stern_name(nm, H, M, [("CARIBBEAN STAR", 1.6), ("MONROVIA", 1.0)], ys[0], H.zd(ys[0]) - 2.5)
    K.draft_marks(nm, H, M, 82.0, (2, 4, 6, 8, 10))
    K.draft_marks(nm, H, M, -82.0, (4, 6, 8, 10))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "tanker.glb")))
