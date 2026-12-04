"""Sport fishing boat, 12.2 m convertible: flybridge, tuna tower, outriggers, twin inboards."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 12.2, 4.3, 2.2, 1.1


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_white", house="house_white", funnel="house_white", deck="deck_grey")
    M["hull"] = M["house"] = M["gelcoat"]
    M["teak"] = S.mat("teak", "deck_teak", rough=0.7, normal="teak_normal")
    M["navy"] = S.mat("boot_navy", "hull_yacht", rough=0.25, normal="steel_normal", nstrength=0.1)
    M["alu"] = S.mat("alu", color=(0.78, 0.79, 0.8), rough=0.25, metal=0.9)
    M["cushion"] = S.mat("cushion", color=(0.85, 0.82, 0.74), rough=0.8)
    root = S.empty("sportfish")
    H = S.PlaningHull(L, B, D, T, beta_aft=16, beta_bow=46, chine_frac=0.86, sheer=0.55, transom_frac=0.92,
                      keel_rise=0.2)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 80)
    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    hull.merge()
    S.paint_zones(hull, (-0.05, 0.25), lambda c: M["anti"] if c.z < -0.05 else (M["navy"] if c.z < 0.25 else M["hull"]))
    hull.finish(root, smooth_angle=28)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["teak"], camber=0.05)
    S.bulwark(dk, ys, H.edge, lambda y: 0.55 if y < -1.0 else 0.12, M["hull"], M["house"], thick=0.1, stays=0)
    for s in (-1, 1):  # bow rail
        rp = [(s * (H.bd(y) - 0.08), y, H.zd(y) + 0.12) for y in (1.5, 3.0, 4.3, 5.3)] + [(s * 0.15, 5.95, H.zd(5.95) + 0.12)]
        dk.railing(rp, M["alu"], h=0.6, spacing=0.9, r=0.018, mid=False)
        # spray rails along the topsides
        dk.tube([(s * (H.hb(y, 0.45) + 0.03), y, 0.45) for y in ys if -5.9 < y < 4.5], 0.03, M["hull"], seg=6)
    zc = H.zd(-4)
    # transom door, fish boxes, fighting chair
    dk.box((0.6, ys[0] - 0.02, zc + 0.25), (0.6, 0.04, 0.5), M["house"])
    dk.cyl((0, -4.0, zc), (0, -4.0, zc + 0.45), 0.09, M["alu"], seg=10)
    dk.box((0, -4.0, zc + 0.55), (0.6, 0.6, 0.12), M["cushion"], bevel=0.04)
    dk.box((0, -4.3, zc + 0.85), (0.6, 0.1, 0.6), M["cushion"], bevel=0.04)
    for s in (-1, 1):
        dk.cyl((s * 0.32, -3.9, zc + 0.6), (s * 0.32, -3.6, zc + 0.6), 0.03, M["alu"], seg=6)
        for y in (-5.2, -2.6):  # rod holders
            dk.cyl((s * (H.bd(y) - 0.12), y, zc + 0.55), (s * (H.bd(y) - 0.08), y - 0.05, zc + 0.75), 0.025, M["alu"], seg=6)
    # anchor
    dk.box((0, 6.05, H.zd(6.05) - 0.1), (0.14, 0.4, 0.14), M["alu"])
    dk.finish(root, smooth_angle=35)

    # salon, flybridge, hardtop, tuna tower
    sa = S.Part("salon")
    zs = H.zd(0.5)
    sa.box((0, 0.9, zs + 0.95), (3.6, 5.0, 1.9), M["house"], bevel=0.15)
    for s in (-1, 1):
        sa.box((s * 1.81, 0.9, zs + 1.35), (0.03, 4.2, 0.75), M["glass"])
    sa.face([Vector((-1.6, 3.42, zs + 1.0)), Vector((1.6, 3.42, zs + 1.0)), Vector((1.4, 3.1, zs + 1.8)), Vector((-1.4, 3.1, zs + 1.8))], M["glass"])
    sa.box((0, -1.62, zs + 1.2), (2.6, 0.03, 1.5), M["glass"])  # aft salon glass door
    # foredeck cabin trunk with hatches
    sa.box((0, 4.1, H.zd(4.1) + 0.2), (2.2, 1.6, 0.4), M["house"], bevel=0.12)
    sa.box((0, 4.1, H.zd(4.1) + 0.42), (0.6, 0.6, 0.04), M["glass"])
    # flybridge deck overhanging the cockpit
    zf = zs + 1.9
    sa.box((0, 0.0, zf + 0.05), (3.7, 6.6, 0.12), M["house"], bevel=0.05)
    sa.box((0, 0.0, zf + 0.12), (3.5, 6.4, 0.02), M["teak"])
    for s in (-1, 1):
        sa.cyl((s * 1.75, -3.25, zf), (s * 1.75, -3.25, zs), 0.04, M["alu"], seg=8)
    sa.railing([(-1.8, -3.25, zf + 0.1), (-1.8, 3.2, zf + 0.1), (1.8, 3.2, zf + 0.1), (1.8, -3.25, zf + 0.1)], M["alu"], h=0.75, closed=True, spacing=1.2, r=0.02)
    sa.box((0, 2.2, zf + 0.55), (1.6, 0.6, 0.9), M["house"], bevel=0.08)  # helm console
    sa.box((0, 2.0, zf + 1.05), (1.2, 0.3, 0.03), M["black"])
    sa.cyl((0.3, 1.8, zf + 1.0), (0.3, 1.7, zf + 1.15), 0.16, M["alu"], seg=14)
    for x in (-0.55, 0.55):
        sa.box((x, 1.3, zf + 0.5), (0.6, 0.55, 0.15), M["cushion"], bevel=0.05)
        sa.box((x, 1.05, zf + 0.8), (0.6, 0.12, 0.5), M["cushion"], bevel=0.05)
        sa.cyl((x, 1.3, zf + 0.1), (x, 1.3, zf + 0.43), 0.05, M["alu"], seg=8)
    sa.box((0, -1.5, zf + 0.35), (3.0, 0.6, 0.45), M["cushion"], bevel=0.06)  # lounge
    # hardtop on four posts
    zh = zf + 2.1
    for s in (-1, 1):
        for y in (-0.8, 2.3):
            sa.cyl((s * 1.4, y, zf + 0.1), (s * 1.5, y - 0.1, zh), 0.045, M["alu"], seg=8)
    sa.box((0, 0.6, zh + 0.05), (3.3, 3.8, 0.1), M["house"], bevel=0.04)
    # tuna tower: four legs up to a small upper station
    zt = zh + 2.4
    for s in (-1, 1):
        for y in (-0.6, 2.0):
            sa.cyl((s * 1.5, y, zh), (s * 0.7, y * 0.5 + 0.35, zt), 0.04, M["alu"], seg=8)
    sa.box((0, 1.05, zt), (1.6, 1.4, 0.06), M["alu"])
    sa.railing([(-0.75, 0.4, zt), (-0.75, 1.7, zt), (0.75, 1.7, zt), (0.75, 0.4, zt)], M["alu"], h=0.8, closed=True, spacing=0.7, r=0.018, mid=True)
    sa.box((0, 1.5, zt + 0.45), (0.6, 0.25, 0.4), M["house"], bevel=0.04)
    sa.cyl((0, 1.0, zt + 0.85), (0, 1.0, zt + 1.6), 0.025, M["alu"], seg=6)
    sa.sphere((0, 1.0, zt + 1.65), 0.06, M["white_light"])
    # outriggers
    for s in (-1, 1):
        sa.cyl((s * 1.5, 1.6, zh - 0.3), (s * 4.6, -2.5, zh + 5.0), 0.03, M["alu"], seg=6, r2=0.015)
    # radar dome and antennas on the hardtop
    sa.cyl((0, 1.4, zh + 0.1), (0, 1.4, zh + 0.35), 0.28, M["white"], seg=16)
    sa.sphere((0, 1.4, zh + 0.35), 0.28, M["white"], seg=14)
    for s in (-1, 1):
        sa.cyl((s * 1.3, 0.0, zh + 0.1), (s * 1.6, -0.6, zh + 2.4), 0.02, M["white"], seg=6)
        lm = M["green_light"] if s > 0 else M["red_light"]
        sa.box((s * 1.82, 2.8, zs + 1.85), (0.04, 0.15, 0.08), lm)
    sa.finish(root, smooth_angle=35)

    uw = S.Part("running_gear")
    for s in (-1, 1):
        x = s * 0.95
        uw.cyl((x, -1.5, H.zk(-1.5) + 0.25 + 0.95 * math.tan(math.radians(16))), (x, -4.9, -0.85), 0.05, M["steel"], seg=8)
        uw.cyl((x, -4.3, -0.84), (x, -4.3, H.zk(-4.3) + 0.4), 0.04, M["bronze"], seg=6)
        K.propeller(uw, M, (x, -5.05, -0.86), 0.38, blades=4, hub=0.07, side=s)
        K.rudder(uw, M, x, -5.6, -1.05, -0.4, 0.45, 0.06, m="bronze")
    uw.finish(root, smooth_angle=40)

    nm = S.Part("names")
    S.add_text(nm, "REEL TIME", 0.35, M["navy"], lambda u, v: Vector((u, ys[0] - 0.02, H.zd(ys[0]) - 0.55 + v)))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "sportfish.glb")))
