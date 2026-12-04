"""Motor superyacht, 60 m: navy hull, three white tiers with tinted glass bands, radar arch, twin screws."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 60.0, 10.5, 6.0, 3.3


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_white", house="house_white", funnel="house_white", deck="deck_grey")
    M["navy"] = S.mat("yacht_navy", "hull_yacht", rough=0.15)
    M["gloss"] = S.mat("yacht_white", color=(0.93, 0.93, 0.92), rough=0.15)
    M["teak"] = S.mat("teak", "deck_teak", rough=0.7, normal="teak_normal")
    M["tint"] = S.mat("tinted_glass", color=(0.03, 0.05, 0.07), rough=0.05, metal=0.6)
    M["pool"] = S.mat("pool", color=(0.1, 0.55, 0.65), rough=0.05)
    M["cushion"] = S.mat("cushion", color=(0.85, 0.82, 0.75), rough=0.9)
    M["gold"] = S.mat("gold_leaf", color=(0.85, 0.65, 0.2), rough=0.3, metal=1.0)
    M["anti"] = S.mat("antifouling_dk", "boot_black", rough=0.7, normal="steel_normal")
    root = S.empty("superyacht")
    H = S.DispHull(L, B, D, T, sheer_f=1.3, sheer_a=0.0, pm=(-0.3, 0.05), forefoot=0.8, transom=0.86,
                   transom_z=0.3, run=-0.55, n_mid=3.4, n_bow=2.0, n_stern=3.0, bow_exp=1.35, stern_exp=2.0)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 140)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["navy"])
    hull.merge()
    S.paint_zones(hull, (-0.3, 0.1),
                  lambda c: M["anti"] if c.z < -0.3 else (M["gloss"] if c.z < 0.1 else M["navy"]))
    hull.finish(root, smooth_angle=50)

    # ---------------------------------------------------------- main deck, bulwarks, swim platform
    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["teak"], camber=0.1)
    S.bulwark(dk, ys, H.edge, lambda y: 1.0, M["gloss"], M["gloss"], thick=0.15, y_range=(-h + 5.0, h), stays=0)
    for s in (-1, 1):  # polished rail cap on the bulwark
        pts = [(s * (H.bdeck(y) - 0.05), y, H.zd(y) + 1.04) for y in ys if -h + 5.0 < y < h - 0.6]
        dk.tube(pts, 0.06, M["teak"], seg=6)
    zt = H.zd(-h)
    dk.box((0, -h - 1.2, 0.35), (B * 0.75, 2.6, 0.3), M["teak"], bevel=0.05)  # swim platform
    for k in range(4):  # steps from platform to aft deck
        dk.box((s * 0 + 3.2, -h - 0.1 + 0.4 * k, 0.6 + 0.45 * (k + 1)), (1.2, 0.5, 0.1), M["teak"])
        dk.box((-3.2, -h - 0.1 + 0.4 * k, 0.6 + 0.45 * (k + 1)), (1.2, 0.5, 0.1), M["teak"])
    dk.box((0, -h - 0.02, (0.6 + zt) / 2), (4.0, 0.05, zt - 0.8), M["tint"])  # beach-club glazing
    dk.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- superstructure tiers
    ac = S.Part("house")
    z0 = H.zd(0)
    n = 10

    def ring(z, y0, y1, hw, nose, r=0.0):
        return (z, K.yprof(y0, y1, hw, nose, r, n))
    tiers = [  # y0, y1, hw, nose, height, rake
        (-17.0, 17.0, 4.6, 9.0, 3.1, 1.6),
        (-10.0, 12.0, 4.4, 7.0, 3.0, 2.2),
        (-3.0, 6.5, 3.8, 4.0, 2.6, 1.6),
    ]
    zz = z0
    decks = []
    for i, (y0, y1, hw, nose, ht, rake) in enumerate(tiers):
        def wall(dz, out=0.0, y0=y0, y1=y1, hw=hw, nose=nose, ht=ht, rake=rake):
            f = 0.3 * dz / 0.9 if dz < 0.9 else 0.3 + 0.7 * (dz - 0.9) / (ht - 0.9)
            return K.yprof(y0 - out, y1 - rake * f + out, hw - 0.1 * f + out, nose - rake * 0.4 * f + out, 0.0, n)
        K.tier(ac, [(zz + dz, wall(dz)) for dz in (0.0, 0.9, ht)], M["gloss"], cap_top=False)
        # tinted glass band all round, slightly proud of the wall
        K.tier(ac, [(zz + dz, wall(dz, 0.03)) for dz in (0.95, 0.951, ht - 0.35)
                    if dz in (0.95, ht - 0.35)] if ht - 0.35 <= 0.9 else
               [(zz + dz, wall(dz, 0.03)) for dz in (0.95, ht - 0.35)], M["tint"], cap_top=False)
        # overhanging deck above, extending aft over the open deck
        zt_ = zz + ht
        ext = 4.0 if i < 2 else 2.5
        sl = [ring(zt_, y0 - ext, y1 - rake + 0.5, hw + 0.25, nose - rake * 0.4 + 0.3),
              ring(zt_ + 0.25, y0 - ext, y1 - rake + 0.5, hw + 0.25, nose - rake * 0.4 + 0.3)]
        K.tier(ac, sl, M["gloss"], cap_top=False, cap_bot=True)
        ac.face([Vector(v) for v in [(x, y, zt_ + 0.25) for x, y in sl[1][1]]], M["teak"])
        # posts under the overhang
        for s in (-1, 1):
            ac.cyl((s * (hw - 0.2), y0 - ext + 0.4, zz), (s * (hw - 0.2), y0 - ext + 0.4, zt_), 0.1, M["gloss"], seg=10)
        # glass balustrade around the aft deck on the upper tiers
        if i > 0:
            yb0 = y0 - ext + 0.2
            for s in (-1, 1):
                ac.box((s * (hw + 0.1), y0 - ext / 2, zz + 0.5), (0.04, ext, 1.0), M["glass"])
            ac.box((0, yb0, zz + 0.5), (2 * hw + 0.2, 0.04, 1.0), M["glass"])
            ac.tube([(-hw - 0.1, y0, zz + 1.02), (-hw - 0.1, yb0, zz + 1.02), (hw + 0.1, yb0, zz + 1.02),
                     (hw + 0.1, y0, zz + 1.02)], 0.035, M["chrome"], seg=6)
        decks.append((zz, y0, ext))
        zz = zt_ + 0.25
    ztop = zz
    # aft deck furniture: sofa, table on main aft deck; loungers aft on the sun deck
    za, ya0, _ = decks[0]
    ac.box((0, ya0 - 1.0, za + 0.25), (5.0, 0.9, 0.5), M["cushion"], bevel=0.08)
    ac.box((0, ya0 - 3.0, za + 0.38), (2.4, 1.2, 0.06), M["teak"])
    ac.cyl((0, ya0 - 3.0, za), (0, ya0 - 3.0, za + 0.36), 0.12, M["chrome"], seg=8)
    zu, yu0, _ = decks[1]
    ac.box((0, yu0 - 1.0, zu + 0.25), (5.0, 0.9, 0.5), M["cushion"], bevel=0.08)
    # sun deck: spa pool, loungers, radar arch
    ac.box((0, -7.0, ztop + 0.45), (3.6, 2.8, 0.9), M["gloss"], bevel=0.1)
    ac.box((0, -7.0, ztop + 0.88), (3.2, 2.4, 0.04), M["pool"])
    for k in range(4):
        ac.box((-2.4 + 1.6 * k, -10.0, ztop + 0.2), (0.75, 1.9, 0.25), M["cushion"], bevel=0.05)
    ac.railing([(-3.9, -11.2, ztop), (3.9, -11.2, ztop)], M["chrome"], h=1.0, spacing=1.4)
    # radar arch
    arch = [(-3.0, 1.5, ztop), (-2.4, 0.5, ztop + 2.2), (-1.2, -0.2, ztop + 3.0), (1.2, -0.2, ztop + 3.0),
            (2.4, 0.5, ztop + 2.2), (3.0, 1.5, ztop)]
    ac.tube(arch, 0.32, M["gloss"], seg=12)
    ac.box((0, -0.2, ztop + 3.25), (2.6, 1.0, 0.25), M["gloss"], bevel=0.08)
    for dx, w in ((-0.8, 2.4), (0.9, 1.8)):
        ac.box((dx, -0.2, ztop + 3.5 + (0.3 if dx > 0 else 0)), (w, 0.16, 0.2), M["white"], bevel=0.05)
    for s in (-1, 1):
        ac.cyl((s * 1.6, -0.6, ztop + 3.35), (s * 1.6, -0.6, ztop + 3.6), 0.2, M["white"], seg=12)
        ac.sphere((s * 1.6, -0.6, ztop + 3.9), 0.5, M["white"], seg=14)  # satcom domes
    ac.cyl((0, 0.0, ztop + 3.4), (0, 0.0, ztop + 5.2), 0.06, M["chrome"], seg=8)
    ac.cyl((0, 0.0, ztop + 5.2), (0, 0.0, ztop + 5.45), 0.08, M["white_light"], seg=8)
    for s in (-1, 1):  # sidelights on the bridge sides
        lm = M["green_light"] if s > 0 else M["red_light"]
        ac.box((s * 4.48, 8.0, z0 + 3.3 + 1.6), (0.08, 0.3, 0.15), lm)
    ac.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- foredeck, tender, running gear
    g = S.Part("gear")
    zf = H.zd(24)
    for s in (-1, 1):
        K.windlass(g, M, s * 0.9, 26.5, H.zd(26.5), 0.7)
        K.bollard_pair(g, M, s * (H.bdeck(22) - 0.7), 22.0, H.zd(22), r=0.14)
        K.bollard_pair(g, M, s * (H.bdeck(-24) - 0.6), -24.0, H.zd(-24), r=0.14)
    # foredeck sunpad and tender in its cradle
    g.box((0, 20.0, H.zd(20) + 0.25), (4.0, 3.0, 0.5), M["cushion"], bevel=0.12)
    yt = 15.5
    g.box((0, yt, H.zd(yt) + 0.4), (2.2, 1.0, 0.8), M["gloss"], bevel=0.1)
    tb = [[Vector((0.95 * math.cos(a) * (1 - 0.3 * max(0, u) ** 2), yt + 3.4 * u,
                   H.zd(yt) + 1.35 + 0.5 * math.sin(a))) for a in [math.pi * k / 10 for k in range(11)]]
          for u in [-1 + 2 * i / 12 for i in range(13)]]
    for row in tb:
        for v in row:
            v.z = H.zd(yt) + 1.35 - 0.5 * abs(math.sin(math.atan2(v.z - H.zd(yt) - 1.35, v.x)))
    g.grid([[Vector((r.x, r.y, r.z)) for r in row] for row in tb], M["navy"], flip=True)
    g.box((0, yt - 0.3, H.zd(yt) + 1.55), (1.6, 5.4, 0.12), M["gloss"], bevel=0.04)
    g.box((0, yt + 0.5, H.zd(yt) + 1.85), (1.0, 0.8, 0.5), M["tint"], bevel=0.05)
    # twin shafts, props, rudders, stabiliser fins, bow thruster
    for s in (-1, 1):
        x = s * 2.4
        g.cyl((x, -14.0, H.zbot(-14) + 0.1), (x, -26.5, -2.4), 0.16, M["chrome"], seg=10)
        g.box((x, -24.0, (H.hb(-24, -1.0) and -1.4)), (0.12, 1.2, 1.6), M["anti"])  # shaft bracket
        K.propeller(g, M, (x, -26.8, -2.4), 1.0, blades=5, side=s)
        K.rudder(g, M, x, -28.4, -3.1, H.zbot(-28.4) + 0.1, 1.6, 0.22)
        g.box((s * (H.hb(0, -2.6) + 0.6), 2.0, -2.6), (1.3, 1.6, 0.08), M["anti"], bevel=0.03)  # fin
        bx = s * (H.hb(25, -1.8) + 0.01)
        g.cyl((bx, 25.0, -1.8), (bx + s * 0.02, 25.0, -1.8), 0.45, M["black"], seg=16)
    g.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "AURELIA", 0.9, 22.0, 1.9, m="gold")
    K.stern_name(nm, H, M, [("AURELIA", 0.8), ("GEORGE TOWN", 0.4)], ys[0], H.zd(ys[0]) - 0.7)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "superyacht.glb")))
