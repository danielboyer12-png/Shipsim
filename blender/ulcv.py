"""Ultra-large container ship, 400 m, ~24,000 TEU: bridge house forward of midships, engine casing and
funnel aft, 24 rows across, stacks up to 8 high on deck."""
import os
import random
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 400.0, 61.0, 33.0, 16.0
FC_Y, FC_H = 180.0, 3.0
BRIDGE = (54.0, 70.0)     # deckhouse
CASING = (-150.0, -132.0)  # engine casing / funnel
CW, CL, CH = 2.438, 12.19, 2.59
BAY = 13.6


def build(out):
    S.reset()
    random.seed(23)
    M = S.std_materials(hull="hull_grey", house="house_white", funnel="house_white", deck="deck_grey")
    M["hatch"] = S.mat("hatch", "hatch_grey", rough=0.6, normal="steel_normal")
    M["navy"] = S.mat("ulcv_navy", "hull_navy", rough=0.4, normal="steel_normal")
    conts = [S.mat("cont_" + c, "cont_" + c, rough=0.55, normal="container_normal", nstrength=1.0)
             for c in ("red", "blue", "green", "grey", "white", "orange", "teal", "brown")]
    weights = [2, 4, 2, 3, 2, 1, 2, 3]
    root = S.empty("ulcv")
    H = S.DispHull(L, B, D, T, sheer_f=1.5, sheer_a=0.4, pm=(-0.32, 0.3), forefoot=0.9, transom=0.9,
                   transom_z=3.0, run=-0.5, n_mid=14, n_bow=2.3, n_stern=2.2, bow_exp=1.5, stern_exp=2.6)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 200)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 172.0, 203.0, -10.0, 4.6, 6.0, M["hull"])
    rows = []
    for i in range(26):
        y = -110.0 - 75.0 * i / 25
        t = 0.8 + 4.0 * S.smooth((-110.0 - y) / 65)
        zb = -T + 2.5 * S.smooth((-150 - y) / 35)
        zt = H.zbot(y) + 1.5
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, zb)), Vector((t / 2, y, zb)), Vector((t / 2, y, zt))])
    vs, _ = hull.grid(rows, M["hull"], close_v=True)
    f = hull.bm.faces.new(list(vs[-1]))
    f.material_index = hull.mi(M["hull"])
    hull.merge()
    S.paint_zones(hull, (-3.0, 1.5),
                  lambda c: M["anti"] if c.z < -3.0 else (M["boot"] if c.z < 1.5 else M["hull"]))
    hull.finish(root, smooth_angle=45)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.4)
    S.bulwark(dk, ys, H.edge, lambda y: 1.2, M["hull"], M["house"], y_range=(-h, FC_Y + 0.5), stays=3.0)
    fys = [y for y in ys if y >= FC_Y]
    S.bulwark(dk, ys, H.edge, lambda y: FC_H, M["hull"], M["house"], thick=0.35, y_range=(FC_Y, h), stays=0)
    fedge = lambda y: (H.bdeck(y) - 0.02, H.zd(y) + FC_H)
    S.deck_surface(dk, fys, fedge, M["deck"], camber=0.2)
    S.bulwark(dk, ys, fedge, lambda y: 1.3, M["hull"], M["house"], y_range=(FC_Y, h), stays=2.0)
    zf = H.zd(FC_Y) + FC_H
    bw = S.Part("breakwater")
    bw.box((0, FC_Y + 2.0, zf + 2.0), (B - 10.0, 0.4, 4.0), M["house"])  # breakwater
    for k in range(13):
        bw.box((-B / 2 + 6 + k * (B - 12) / 12, FC_Y + 2.7, zf + 1.8), (0.2, 1.4, 3.6), M["house"])
    bw.fit_to_hull(margin=0.5, clamp=True)
    bw.finish(root, smooth_angle=40)
    dk.finish(root, smooth_angle=40)

    # ---------------------------------------------------------- bays: hatches, lashing bridges, containers
    cg = S.Part("cargo")
    bays = []
    y = -h + 18.0
    while y + BAY < FC_Y - 1.0:
        yc = y + BAY / 2
        if not (BRIDGE[0] - 1 < yc + BAY / 2 and yc - BAY / 2 < BRIDGE[1] + 1) and \
           not (CASING[0] - 1 < yc + BAY / 2 and yc - BAY / 2 < CASING[1] + 1):
            bays.append(yc)
        y += BAY
    zc = H.zd(0) + 0.3
    for yc in bays:
        hw = min(H.bdeck(yc + BAY / 2), H.bdeck(yc - BAY / 2)) - 1.6
        if hw < 6:
            continue
        cg.box((0, yc, zc + 0.9), (2 * hw, BAY - 1.6, 1.8), M["hull"])
        for j in range(4):
            xc = -hw + 2 * hw * (j + 0.5) / 4
            cg.box((xc, yc, zc + 2.0), (2 * hw / 4 - 0.2, BAY - 1.4, 0.5), M["hatch"])
        yl = yc - BAY / 2
        for k in range(9):  # lashing bridge, two tiers
            cg.box((-hw + 2 * hw * k / 8, yl, zc + 5.0), (0.3, 0.3, 7.6), M["hatch"])
        for zz in (zc + 4.5, zc + 8.8):
            cg.box((0, yl, zz), (2 * hw, 1.0, 0.15), M["hatch"])
        nrows = min(24, int(2 * hw / (CW + 0.03)))
        # line of sight from the bridge: lower stacks right ahead of it and toward the bow
        maxt = 8
        if yc > BRIDGE[1]:
            maxt = 7 if yc < 120 else (6 if yc < 160 else 4)
        if yc < CASING[0]:
            maxt = 6
        for r in range(nrows):
            x = (r - (nrows - 1) / 2) * (CW + 0.03)
            tiers = max(0, maxt - random.choice([0, 0, 0, 0, 1, 1, 2, 3])) if random.random() > 0.03 else 0
            for t in range(tiers):
                m = random.choices(conts, weights)[0]
                cz = zc + 2.25 + CH * (t + 0.5) + 0.02 * t
                cg.box((x, yc, cz), (CW, CL, CH), m)
    cg.finish(root, smooth_angle=20)

    # ---------------------------------------------------------- forecastle gear
    fo = S.Part("forecastle")
    for s in (-1, 1):
        K.windlass(fo, M, s * 5.0, 190.0, zf, 2.6)
        K.chain(fo, M, (s * 5.0, 192.0, zf + 1.3), (s * 6.0, 196.0, H.zd(196) + FC_H + 0.05), r=0.14)
        K.bollard_pair(fo, M, s * (H.bdeck(186) - 2.0), 186.0, zf, r=0.45)
        y, z = 195.5, H.zd(195.5) - 3.2
        x = s * (H.hb(y, z) + 0.1)
        fo.box((x, y, z), (0.3, 3.2, 2.6), M["black"], bevel=0.12)
        for yt in (185.0, 180.0):
            bx = s * (H.hb(yt, -8.0) + 0.02)
            fo.cyl((bx, yt, -8.0), (bx + s * 0.03, yt, -8.0), 1.6, M["black"], seg=20)
        for yy in (-195.0, -60.0, 20.0, 120.0):
            K.bollard_pair(fo, M, s * (H.bdeck(yy) - 2.0), yy, H.zd(yy), r=0.45)
    K.mast(fo, M, 0, 196.0, zf, 12.0, yard=2.0, radars=(), lights=2)
    fo.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- bridge deckhouse
    ac = S.Part("house")
    za = H.zd(60)
    ya, yb = BRIDGE
    lv = 2.9
    nlv = 12
    for k in range(nlv):
        hw = 12.0 if k < 2 else 10.0
        K.block(ac, ya + (0 if k < 2 else 1.5), yb, hw, za + k * lv - (0.1 if k == 0 else 0), za + (k + 1) * lv,
                M["house"], M["glass"], rows=(za + k * lv + 1.5,), win=(1.1, 1.0, 2.0), front=True, back=True)
    zb = za + nlv * lv
    ztop = K.wheelhouse(ac, M, yb - 9.0, yb - 0.5, 11.0, zb, h=3.2, wing_hw=B / 2 + 0.5, rake=0.5)
    for s in (-1, 1):  # wing supports
        ac.cyl((s * 14.0, yb - 2.0, zb - 8.0), (s * (B / 2 - 1.0), yb - 2.0, zb - 0.2), 0.35, M["house"], seg=10)
        for k in range(nlv):  # outside stairs on the aft face
            ac.tube([(s * (5 + 2 * (k % 2)), ya - 0.4, za + k * lv), (s * (7 - 2 * (k % 2)), ya - 0.4, za + (k + 1) * lv)],
                    0.06, M["steel"], seg=6)
    K.mast(ac, M, 0, yb - 6.0, ztop, 8.0, yard=3.5, radars=((-3.5, 1.6, 4.5), (3.5, -1.2, 3.6)))
    ac.sphere((-6.0, yb - 3.0, ztop + 1.0), 0.9, M["white"], seg=16)
    ac.sphere((6.0, yb - 3.0, ztop + 0.8), 0.7, M["white"], seg=14)
    for s in (-1, 1):
        K.davit_boat(ac, M, s * 13.0, ya + 4.0, za + lv, L=6.5, s=s)
    ac.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- engine casing, funnel, stern gear
    st = S.Part("stern_gear")
    zcs = H.zd(-140)
    yc0, yc1 = CASING
    K.block(st, yc0, yc1, 9.0, zcs - 0.1, zcs + 14.0, M["house"], M["glass"], rows=(), front=True, back=True)
    K.funnel(st, M, (yc0 + yc1) / 2, 4.0, 6.5, zcs + 14.0, zcs + 30.0, body="house", top="black", band="navy",
             rake=0.06, pipes=4)
    K.freefall_lifeboat(st, M, -201.5, H.zd(-202) + 9.0, L=10.0, B=3.4, angle=0.55)
    for s in (-1, 1):
        K.windlass(st, M, s * 9.0, -194.0, H.zd(-194), 2.2)
    st.cyl((0, -180.0, -9.0), (0, -193.0, -9.0), 2.2, M["anti"], seg=18, r2=1.5)
    K.propeller(st, M, (0, -194.0, -9.0), 5.4, blades=6, side=1)
    K.rudder(st, M, 0, -200.5, -15.0, H.zbot(-200.5) + 0.8, 9.0, 1.6)
    st.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "OCEANLINK VANGUARD", 3.0, 160.0, 3.0)
    for s in (-1, 1):
        def side_word(u, v, s=s):
            yy = -10.0 + s * u
            zz = H.zd(yy) - 12.0 + v
            return Vector((s * (H.hb(yy, zz) + 0.08), yy, zz))
        S.add_text(nm, "OCEANLINK", 9.0, M["navy"], side_word)
    K.stern_name(nm, H, M, [("OCEANLINK VANGUARD", 2.4), ("MONROVIA", 1.6)], ys[0], H.zd(ys[0]) - 3.0)
    K.draft_marks(nm, H, M, 192.0, (2, 4, 6, 8, 10, 12, 14))
    K.draft_marks(nm, H, M, -190.0, (6, 8, 10, 12, 14))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "ulcv.glb")))
