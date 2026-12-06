"""RoPax car and passenger ferry, 120 m, twin CPP screws, bow and stern doors.
Run: venv/bin/python blender/ferry.py [out.glb]"""
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 120.0, 21.0, 14.5, 5.2
FB = 9.3   # car deck enclosure top (main deck edge) above the waterline


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_white", house="ferry_white", funnel="ferry_white", deck="deck_grey")
    M["blue"] = S.mat("ferry_blue", "hull_blue", rough=0.4, normal="steel_normal")
    M["door"] = S.mat("door_grey", "steel_grey", rough=0.5, normal="steel_normal")
    root = S.empty("ferry")
    H = S.DispHull(L, B, FB + T, T, sheer_f=0.9, sheer_a=0.0, pm=(-0.28, 0.25), forefoot=0.86,
                   transom=0.9, transom_z=1.0, run=-0.42, n_mid=8, n_bow=2.3, n_stern=3.2,
                   bow_exp=1.6, stern_exp=2.6)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 160)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 49.0, 61.8, -3.2, 1.7, 2.0, M["hull"])
    hull.merge()
    cuts = (-0.7, 1.1, 5.4, 6.6)

    def zone(c):
        if c.z < cuts[0]:
            return M["anti"]
        if c.z < cuts[1]:
            return M["blue"]
        if cuts[2] <= c.z < cuts[3]:
            return M["blue"]
        return M["hull"]
    S.paint_zones(hull, cuts, zone)
    hull.finish(root, smooth_angle=45)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.2)
    S.bulwark(dk, ys, H.edge, lambda y: 1.2, M["hull"], M["house"])
    # stern door (car ramp) outline and bow visor seam
    ys0 = ys[0] - 0.03
    dk.box((0, ys0, 4.4), (9.0, 0.06, 6.0), M["door"])
    for x in (-4.5, 4.5):
        dk.box((x, ys0 - 0.02, 4.4), (0.15, 0.06, 6.1), M["black"])
    dk.box((0, ys0 - 0.02, 7.45), (9.2, 0.06, 0.15), M["black"])
    for s in (-1, 1):  # visor seam lines on the bow
        pts = []
        for k in range(12):
            z = 1.5 + k * 0.7
            y = 51.0 + 0.25 * k
            q, hit = S.snap_to_hull(Vector((s * (H.hb(y, z) + 0.03), y, z)), (-s, 0, 0), reach=1.5, lift=0.02)
            if hit:
                pts.append(q)
        if len(pts) > 1:
            dk.tube(pts, 0.04, M["black"], seg=4)
        # side shell doors and hull cabin windows
        for y in (-30.0, 20.0):
            dk.box((s * (H.hb(y, 3.0) + 0.03), y, 3.0), (0.06, 3.0, 2.4), M["door"])
        for y in range(-40, 42, 2):
            z = 8.2
            dk.cyl((s * (H.hb(y, z) + 0.02), y, z), (s * (H.hb(y, z) + 0.06), y, z), 0.28, M["glass"], seg=12)
        bx = s * (H.hb(52.0, -2.8) + 0.02)
        for yy in (50.5, 53.5):
            dk.cyl((s * (H.hb(yy, -2.8) + 0.02), yy, -2.8), (s * (H.hb(yy, -2.8) + 0.05), yy, -2.8), 0.9,
                   M["black"], seg=20)
    dk.finish(root, smooth_angle=40)

    # ------------------------------------------------ passenger decks
    ac = S.Part("house")
    lv = 2.9
    z0 = H.zd(0) + 0.1
    decks = [(-50.0, 45.0, 10.2, (1.8, 1.2, 0.3)), (-44.0, 43.0, 10.0, (1.8, 1.2, 0.3)),
             (-22.0, 41.5, 9.2, (1.0, 1.0, 1.0))]
    for k, (ya, yb, hw, win) in enumerate(decks):
        zz = z0 + k * lv
        K.block(ac, ya, yb, hw, zz - 0.1, zz + lv, M["house"], M["glass"], rows=(zz + 1.55,),
                win=win, front=True, back=True, front_win=(1.8, 1.4, 0.2), bevel=0.25)
        ac.railing([(-hw + 0.1, ya + 0.1, zz + lv), (-hw + 0.1, yb - 0.1, zz + lv),
                    (hw - 0.1, yb - 0.1, zz + lv), (hw - 0.1, ya + 0.1, zz + lv)], M["house"], h=1.1,
                   closed=True, spacing=1.8)
    # blue band under the top deck windows
    ac.box((0, (decks[1][0] + decks[1][1]) / 2, z0 + 2 * lv - 0.25), (2 * 10.05, decks[1][1] - decks[1][0], 0.4), M["blue"])
    ac.fit_to_hull(margin=0.15)   # the deck houses follow the hull's taper towards the bow
    zb = z0 + 3 * lv
    ztop = K.wheelhouse(ac, M, 35.5, 41.0, 9.0, zb, h=3.0, wing_hw=B / 2 + 0.4, rake=0.5, mat="house")
    K.mast(ac, M, 0, 37.0, ztop, 6.5, yard=2.0, radars=((-2.2, 1.2, 3.2), (2.2, -0.8, 2.4)))
    # benches on the sun deck
    for y in range(-18, 30, 4):
        for x in (-6.0, 6.0):
            ac.box((x, y, zb + 0.25), (2.0, 0.5, 0.45), M["deck"])
    ac.finish(root, smooth_angle=30)

    # ------------------------------------------------ lifeboats, funnels, gear
    gr = S.Part("gear")
    for s in (-1, 1):
        for y in (-34.0, -24.0, 18.0, 28.0):
            K.davit_boat(gr, M, s * 9.0, y, z0 + lv, L=7.5, s=s)
        K.windlass(gr, M, s * 3.0, 52.0, H.zd(52), 1.4)
        K.bollard_pair(gr, M, s * (H.bdeck(56) - 1.2), 56.0, H.zd(56), r=0.26)
        K.bollard_pair(gr, M, s * (H.bdeck(-55) - 1.2), -55.0, H.zd(-55), r=0.26)
        K.windlass(gr, M, s * 5.0, -54.0, H.zd(-54), 1.2)
    gr.finish(root, smooth_angle=35)
    for s in (-1, 1):
        fp = S.Part("funnel_%s" % ("p" if s < 0 else "s"))
        K.funnel(fp, M, -34.0, 1.6, 3.0, z0 + 2 * lv, z0 + 2 * lv + 9.0, body="house", top="black",
                 band="blue", rake=0.12, pipes=2)
        ob = fp.finish(root, smooth_angle=35)
        ob.location.x = s * 4.2
    # underwater: twin shafts, A-brackets, props, rudders
    uw = S.Part("underwater")
    for s in (-1, 1):
        x = s * 4.6
        uw.cyl((x, -38.0, H.zbot(-38.0) + 0.3), (x, -55.0, -3.0), 0.35, M["steel"], seg=12)
        for dx in (-0.9, 0.9):
            uw.cyl((x + dx * 1.6, -53.0, H.zbot(-53.0) + 0.5), (x, -53.5, -3.0), 0.18, M["anti"], seg=8)
        K.propeller(uw, M, (x, -56.0, -3.0), 1.9, blades=4, side=s)
        K.rudder(uw, M, x, -58.6, -4.6, H.zbot(-58.6) + 0.3, 3.2, 0.6)
        uw.box((x * 0.4, -30.0, H.zbot(-30.0) - 0.3), (0.4, 20.0, 0.8), M["anti"])
    uw.finish(root, smooth_angle=40)

    nm = S.Part("names")
    for s in (-1, 1):
        def mp(u, v, s=s):
            yy = 0.0 + s * u
            zz = 2.4 + v
            return Vector((s * (H.hb(yy, zz) + 0.06), yy, zz))
        S.add_text(nm, "ISLAND SPIRIT", 2.6, M["blue"], mp)
    K.hull_name(nm, H, M, "ISLAND SPIRIT", 1.2, 46.0, 1.8, m="blue")
    K.stern_name(nm, H, M, [("ISLAND SPIRIT", 1.0), ("KINGSTON", 0.7)], ys[0], 9.0)
    K.draft_marks(nm, H, M, 50.0, (2, 4), m="black")
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "ferry.glb")))
