"""Cruise ship, 300 m: white hull, balconied superstructure, lifeboats under the overhang, pool decks,
waterslides, big funnel, twin azimuth pods."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 300.0, 38.0, 11.2, 8.6
DH = 2.9  # deck height
N = 10    # outline resolution


def lerp(a, b, t):
    return a + (b - a) * t


def block(p, M, z0, ndeck, y0, y1, hw, nose, rake=0.0, aft_r=0.0, glass=True, cap=True):
    """Stack of decks from a plan outline; the front recedes by `rake` per deck. Returns the top z."""
    def prof(dz, out=0.0):
        t = dz / DH
        return K.yprof(y0 - out, y1 - rake * t + out, hw + out, nose - rake * t * 0.5 + out, aft_r, N)
    zt = z0 + ndeck * DH
    K.tier(p, [(z0 + DH * i, prof(DH * i)) for i in range(ndeck + 1)], M["house"], cap_top=cap)
    if glass:
        for i in range(ndeck):
            K.tier(p, [(z0 + DH * i + 0.9, prof(DH * i + 0.9, 0.05)), (z0 + DH * i + 2.2, prof(DH * i + 2.2, 0.05))],
                   M["glass_d"], cap_top=False)
    return zt


def build(out):
    S.reset()
    M = S.std_materials(hull="ferry_white", house="house_white", funnel="house_white", deck="deck_grey")
    M["glass_d"] = S.mat("tinted_glass", color=(0.04, 0.07, 0.1), rough=0.05, metal=0.5)
    M["navy"] = S.mat("cruise_navy", "hull_navy", rough=0.4, normal="steel_normal")
    M["anti"] = S.mat("antifouling_dk", "boot_black", rough=0.7, normal="steel_normal")
    M["pool"] = S.mat("pool", color=(0.1, 0.55, 0.7), rough=0.05)
    M["teak"] = S.mat("teak", "deck_teak", rough=0.7, normal="teak_normal")
    M["court"] = S.mat("court", color=(0.15, 0.45, 0.3), rough=0.8)
    M["slide_a"] = S.mat("slide_a", color=(0.95, 0.45, 0.05), rough=0.3)
    M["slide_b"] = S.mat("slide_b", color=(0.1, 0.4, 0.85), rough=0.3)
    M["slide_c"] = S.mat("slide_c", color=(0.9, 0.85, 0.1), rough=0.3)
    M["yellow"] = M["orange"]
    root = S.empty("cruise")
    H = S.DispHull(L, B, D, T, sheer_f=1.2, sheer_a=0.4, pm=(-0.4, 0.38), forefoot=0.88, transom=0.86,
                   transom_z=1.2, run=-0.6, n_mid=10, n_bow=2.2, n_stern=3.0, bow_exp=1.8, stern_exp=2.0)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 180)

    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    K.bulb(hull, M, 130.0, 154.0, -5.4, 2.6, 3.2, M["hull"])
    hull.merge()
    S.paint_zones(hull, (-0.4, 0.4), lambda c: M["anti"] if c.z < -0.4 else (M["navy"] if c.z < 0.4 else M["hull"]))
    hull.finish(root, smooth_angle=45)

    # ---------------------------------------------------------- superstructure blocks
    ss = S.Part("superstructure")
    z0 = H.zd(0)
    # deck 3: full-width promenade deck with windows
    za = block(ss, M, z0, 1, -146.0, 112.0, 18.6, 42.0)
    # decks 4-5: inboard, leaving room for lifeboats under the overhang
    zb = block(ss, M, za, 2, -144.0, 108.0, 14.0, 34.0)
    # decks 6-14: balcony block in three terraced stacks, front raked
    z = zb
    for k, (y0, n) in enumerate(((-140.0, 3), (-134.0, 3), (-126.0, 3))):
        z = block(ss, M, z, n, y0, 104.0 - 7.0 * k, 19.0, 36.0 - 4.0 * k, rake=2.2)
    zc = z
    # decks 15-17: pool and sports decks block, narrower
    zd_ = block(ss, M, zc, 2, -96.0, 58.0, 15.5, 24.0, rake=1.5)
    zs = block(ss, M, zd_, 1, -60.0, 42.0, 11.0, 18.0)
    ss.fit_to_hull(margin=0.1, step=3.0)
    ss.finish(root, smooth_angle=30)

    # ---------------------------------------------------------- balconies, bridge, lifeboats
    bal = S.Part("balconies")
    z = zb
    for k, (y0, n) in enumerate(((-140.0, 3), (-134.0, 3), (-126.0, 3))):
        y1s = 104.0 - 7.0 * k - (36.0 - 4.0 * k) - 2.0
        for i in range(n):
            zz = z + DH * i
            for s in (-1, 1):
                x = s * 19.0
                bal.box((x + s * 0.7, (y0 + 3 + y1s) / 2, zz + 0.1), (1.4, y1s - y0 - 3, 0.2), M["house"])
                bal.box((x + s * 1.37, (y0 + 3 + y1s) / 2, zz + 0.65), (0.06, y1s - y0 - 3, 0.9), M["glass"])
                yy = y0 + 3
                while yy < y1s:
                    bal.box((x + s * 0.7, yy, zz + 1.2), (1.4, 0.12, 2.2), M["house"])
                    yy += 4.0
        z += DH * n
    # bridge with wings across the full beam at the front of deck 11
    zbr = zb + 5 * DH
    ybr = 86.0
    bal.box((0, ybr, zbr + DH / 2), (2 * 22.5, 5.0, DH), M["house"], bevel=0.2)
    bal.box((0, ybr + 2.53, zbr + 1.8), (2 * 22.5 - 0.4, 0.06, 1.6), M["glass_d"])
    for s in (-1, 1):
        bal.box((s * 22.53, ybr, zbr + 1.8), (0.06, 4.6, 1.6), M["glass_d"])
        lm = M["green_light"] if s > 0 else M["red_light"]
        bal.box((s * 22.6, ybr - 1.6, zbr + 3.1), (0.1, 0.4, 0.3), lm)
    # lifeboats and tenders hanging in davits along decks 4-5
    for s in (-1, 1):
        for k in range(9):
            y = -92.0 + 18.0 * k
            zl = za + 1.4
            x = s * 16.8
            rows = []
            for i in range(11):
                u = -1 + 2 * i / 10
                w = 1.6 * (1 - 0.65 * abs(u) ** 2.2)
                rows.append([Vector((x + w * math.cos(a), y + 5.0 * u, zl + 1.1 * math.sin(a) * (1 if a < math.pi else 0.8)))
                             for a in [2 * math.pi * j / 14 for j in range(14)]])
            bal.grid(rows, M["orange"], close_v=True, flip=True)
            bal.box((x, y, zl + 1.0), (2.6, 7.0, 0.5), M["white"], bevel=0.2)
            for dy in (-3.5, 3.5):  # davit arms
                bal.cyl((s * 14.1, y + dy, za), (x, y + dy, zb - 0.6), 0.2, M["steel"], seg=8)
    bal.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- top decks: pools, slides, funnel, mast
    tp = S.Part("top")
    for y, w, l in ((-10.0, 12.0, 20.0), (20.0, 8.0, 10.0)):
        tp.box((0, y, zs + 0.5), (w + 1.0, l + 1.0, 1.0), M["house"], bevel=0.1)
        tp.box((0, y, zs + 1.0), (w, l, 0.04), M["pool"])
    tp.face([Vector((-15.4, -94.0, zd_ + 0.02)), Vector((15.4, -94.0, zd_ + 0.02)), Vector((15.4, -62.0, zd_ + 0.02)),
             Vector((-15.4, -62.0, zd_ + 0.02))], M["teak"])
    for k in range(8):  # sun loungers
        for s in (-1, 1):
            tp.box((s * 13.0, -55.0 + 4.0 * k, zs - DH + 0.15), (0.8, 2.0, 0.3), M["white"])
    tp.box((0, -80.0, zd_ + 0.2), (14.0, 20.0, 0.1), M["court"])  # sports court
    for s in (-1, 1):
        tp.railing([(s * 15.3, -94.0, zd_), (s * 15.3, 30.0, zd_)], M["glass"], h=1.2, spacing=3.0)
    # waterslides: twisting tubes from a tower
    tw = (10.0, 32.0)
    tp.box((tw[0], tw[1], zs + 4.0), (3.0, 3.0, 8.0), M["house"])
    for mm, phase, rad in ((M["slide_a"], 0.0, 6.0), (M["slide_b"], 2.0, 8.0), (M["slide_c"], 4.0, 4.5)):
        path = []
        for i in range(60):
            t = i / 59
            a = phase + t * 4 * math.pi
            path.append((tw[0] - rad * 0.6 + rad * math.cos(a) * 0.8, tw[1] - 8.0 + rad * math.sin(a),
                         zs + 8.0 - 7.5 * t))
        tp.tube(path, 0.55, mm, seg=10)
    # funnel aft
    K.funnel(tp, M, -78.0, 4.5, 9.0, zd_, zd_ + 16.0, body="house", top="black", band="navy", rake=0.25, pipes=4)
    # radar mast above the bridge
    K.mast(tp, M, 0, 36.0, zs, 10.0, yard=4.0, radars=((-4.0, 2.0, 5.0), (4.0, -1.0, 4.0)), lights=3)
    for s in (-1, 1):
        tp.cyl((s * 7.0, 30.0, zs), (s * 7.0, 30.0, zs + 2.0), 0.4, M["white"], seg=12)
        tp.sphere((s * 7.0, 30.0, zs + 3.2), 1.6, M["white"], seg=16)  # satcom domes
    tp.finish(root, smooth_angle=35)

    # ---------------------------------------------------------- foredeck, mooring, pods, thrusters
    g = S.Part("gear")
    zf = H.zd(130)
    for s in (-1, 1):
        K.windlass(g, M, s * 3.5, 132.0, zf, 2.0)
        K.bollard_pair(g, M, s * (H.bdeck(125) - 1.5), 125.0, H.zd(125), r=0.35)
        y, z = 140.0, H.zd(140) - 2.6
        x = s * (H.hb(y, z) + 0.1)
        g.box((x, y, z), (0.2, 2.4, 2.0), M["black"], bevel=0.1)
        for yt in (135.0, 130.0, 125.0):
            bx = s * (H.hb(yt, -4.5) + 0.02)
            g.cyl((bx, yt, -4.5), (bx + s * 0.03, yt, -4.5), 1.3, M["black"], seg=20)
        K.azimuth(g, M, s * 8.0, -138.0, -7.6, H.zbot(-138) + 0.4, 2.8, pod=True, side=s)
    S.deck_surface(g, [y for y in ys if y > 100.0], H.edge, M["deck"], camber=0.2)
    S.bulwark(g, ys, H.edge, lambda y: 1.2, M["hull"], M["house"], y_range=(112.0, h), stays=2.0, closed=False)
    g.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "OCEAN HARMONY", 3.2, 118.0, 1.5, m="navy")
    K.stern_name(nm, H, M, [("OCEAN HARMONY", 2.2), ("NASSAU", 1.4)], ys[0], H.zd(ys[0]) - 1.2)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "cruise.glb")))
