"""Sailing yacht, 12 m sloop: fin keel with bulb, spade rudder, deck-stepped mast."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B = 12.0, 3.9
TC, FB = 0.55, 1.1   # canoe body draft, freeboard


def foil(p, m, x, y_le, z0, z1, chord0, chord1, thick, sweep=0.0, n=10):
    """Vertical foil (keel/rudder) from z0 (root) to z1 (tip), leading edge at y_le."""
    rows = []
    for zi in (z0, z1):
        t = (zi - z0) / (z1 - z0)
        c = chord0 + (chord1 - chord0) * t
        le = y_le - sweep * t
        ring = []
        for k in range(n):
            u = k / (n - 1)
            hw = thick * c * 2.6 * (math.sqrt(u) - u) * 1.6
            ring.append(Vector((x + hw, le - c * u, zi)))
        for k in range(n - 2, 0, -1):
            u = k / (n - 1)
            hw = thick * c * 2.6 * (math.sqrt(u) - u) * 1.6
            ring.append(Vector((x - hw, le - c * u, zi)))
        rows.append(ring)
    vs, _ = p.grid(rows, m, close_v=True)
    f = p.bm.faces.new(vs[1])
    f.material_index = p.mi(m)


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_white", house="house_white", funnel="house_white", deck="deck_grey")
    M["hull"] = M["house"] = M["gelcoat"]
    M["teak"] = S.mat("teak", "deck_teak", rough=0.7, normal="teak_normal")
    M["navy"] = S.mat("yacht_navy", "hull_yacht", rough=0.2)
    M["alu"] = S.mat("alu", color=(0.78, 0.79, 0.8), rough=0.25, metal=0.9)
    M["sailcover"] = S.mat("sailcover", color=(0.08, 0.16, 0.36), rough=0.8)
    M["sail"] = S.mat("sail", "sail_cloth", rough=0.85)
    root = S.empty("sailyacht")
    H = S.DispHull(L, B, FB + TC, TC, sheer_f=0.25, sheer_a=0.05, pm=(-0.15, 0.05), forefoot=0.55, transom=0.8,
                   transom_z=0.3, run=-0.2, n_mid=2.6, n_bow=2.0, n_stern=3.0, bow_exp=1.5, stern_exp=2.2,
                   stem_top=1.0)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 90)
    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    foil(hull, M["hull"], 0, 1.0, -TC + 0.15, -1.75, 1.5, 0.9, 0.12, sweep=0.5)
    foil(hull, M["hull"], 0, -3.65, H.zbot(-4.0) + 0.1, -1.5, 0.75, 0.5, 0.12, sweep=0.2)
    # keel bulb
    rows = []
    for i in range(13):
        t = i / 12
        y = 0.9 - 1.9 * t
        r = 0.2 * math.sin(math.pi * min(1, t * 1.15)) ** 0.7 + 0.01
        rows.append([Vector((r * 1.1 * math.cos(a), y, -1.75 + r * 0.8 * math.sin(a) - 0.05)) for a in [2 * math.pi * j / 14 for j in range(14)]])
    hull.grid(rows, M["hull"], close_v=True, flip=True)
    hull.merge()
    S.paint_zones(hull, (0.0, 0.12), lambda c: M["gel_anti"] if c.z < 0.0 else (M["navy"] if c.z < 0.12 else M["hull"]))
    hull.finish(root, smooth_angle=40)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["teak"], camber=0.08)
    # toe rail
    S.bulwark(dk, ys, H.edge, lambda y: 0.06, M["teak"], M["teak"], thick=0.05, stays=0)
    zd = H.zd(0)
    # coachroof with windows
    dk.box((0, 0.6, zd + 0.3), (2.3, 4.6, 0.6), M["house"], bevel=0.15)
    for s in (-1, 1):
        dk.box((s * 1.155, 0.9, zd + 0.38), (0.03, 2.4, 0.18), M["glass"])
        dk.box((s * 1.155, -0.9, zd + 0.38), (0.03, 0.4, 0.14), M["glass"])
    dk.box((0, 2.9, zd + 0.42), (1.8, 0.03, 0.12), M["glass"])
    dk.box((0, 1.6, zd + 0.62), (0.5, 0.5, 0.04), M["glass"])  # hatch
    # cockpit coamings and benches, twin wheels
    for s in (-1, 1):
        dk.box((s * 1.05, -3.0, zd + 0.22), (0.08, 3.4, 0.44), M["house"])
        dk.box((s * 0.75, -2.6, zd + 0.02), (0.5, 2.4, 0.06), M["teak"])
        dk.torus((s * 0.6, -4.4, zd + 0.55), 0.45, 0.025, M["alu"], axis="y", seg=24, rseg=6)
        dk.cyl((s * 0.6, -4.3, zd + 0.55), (s * 0.6, -4.1, zd + 0.3), 0.04, M["alu"], seg=8)
    dk.box((0, -2.8, zd - 0.05), (1.0, 2.6, 0.08), M["teak"])  # cockpit sole (slightly sunk)
    # pulpit, pushpit, stanchions and lifelines
    zl = zd + 0.65
    for s in (-1, 1):
        st = [(s * (H.bdeck(y) - 0.06), y, H.zd(y)) for y in (-4.9, -3.3, -1.7, -0.1, 1.5, 3.1, 4.5)]
        for p in st:
            dk.cyl(p, (p[0], p[1], p[2] + 0.65), 0.015, M["alu"], seg=6)
        dk.tube([(p[0], p[1], p[2] + 0.65) for p in st], 0.006, M["wire"], seg=4)
        dk.tube([(p[0], p[1], p[2] + 0.35) for p in st], 0.006, M["wire"], seg=4)
    dk.tube([(-1.0, 4.6, H.zd(4.6) + 0.65), (-0.4, 5.6, H.zd(5.6) + 0.65), (0.4, 5.6, H.zd(5.6) + 0.65), (1.0, 4.6, H.zd(4.6) + 0.65)], 0.018, M["alu"], seg=6)
    dk.tube([(-1.6, -5.4, H.zd(-5.4) + 0.65), (-1.0, -5.85, H.zd(-5.85) + 0.7), (1.0, -5.85, H.zd(-5.85) + 0.7), (1.6, -5.4, H.zd(-5.4) + 0.65)], 0.018, M["alu"], seg=6)
    for x in (-1.6, -1.0, 1.0, 1.6):
        dk.cyl((x, -5.4 if abs(x) > 1.2 else -5.85, H.zd(-5.6)), (x, -5.4 if abs(x) > 1.2 else -5.85, H.zd(-5.6) + 0.65), 0.015, M["alu"], seg=6)
    # winches
    for s in (-1, 1):
        for y in (-2.2, -3.6):
            dk.cyl((s * 1.05, y, zd + 0.44), (s * 1.05, y, zd + 0.62), 0.09, M["alu"], seg=12, r2=0.07)
    # bow roller and anchor
    dk.box((0, 6.1, H.zd(6.0) + 0.05), (0.18, 0.5, 0.12), M["alu"])
    dk.finish(root, smooth_angle=40)

    rg = S.Part("rig")
    ym, zm = 1.3, zd + 0.6
    top = zm + 15.5
    rg.cyl((0, ym, zm), (0, ym - 0.05, top), 0.09, M["alu"], seg=12, r2=0.06)
    for k, zz in enumerate((zm + 5.5, zm + 10.5)):
        w = 1.0 - 0.3 * k
        rg.cyl((-w, ym - 0.1, zz), (w, ym - 0.1, zz), 0.025, M["alu"], seg=6)
    for s in (-1, 1):  # shrouds
        rg.tube([(s * 1.7, ym - 0.3, H.zd(1.0) + 0.05), (s * 1.0, ym - 0.1, zm + 5.5), (s * 0.7, ym - 0.1, zm + 10.5), (0, ym - 0.05, top - 0.3)], 0.006, M["wire"], seg=4)
    rg.cyl((0, 5.95, H.zd(5.9) + 0.1), (0, ym, top - 0.2), 0.03, M["sail"], seg=8)  # furled jib on forestay
    rg.cyl((0, 5.95, H.zd(5.9) + 0.35), (0, 5.6, H.zd(5.9) + 3.0), 0.08, M["sailcover"], seg=10, r2=0.05)
    rg.cyl((0, -5.9, H.zd(-5.9) + 0.6), (0, ym - 0.05, top), 0.005, M["wire"], seg=4)  # backstay
    zb = zm + 1.6
    rg.cyl((0, ym - 0.1, zb), (0, -3.6, zb + 0.1), 0.06, M["alu"], seg=10)  # boom
    rg.cyl((0, ym - 0.3, zb + 0.18), (0, -3.4, zb + 0.22), 0.2, M["sailcover"], seg=12, r2=0.12)  # main sail cover
    rg.cyl((0, ym - 0.4, zm + 0.2), (0, ym - 1.2, zb), 0.025, M["alu"], seg=6)  # vang
    rg.sphere((0, ym - 0.05, top + 0.05), 0.05, M["white_light"])
    rg.cyl((0, ym, top), (0, ym, top + 0.8), 0.008, M["black"], seg=4)
    for s, lm in ((1, M["green_light"]), (-1, M["red_light"])):
        rg.box((s * 0.25, 5.75, H.zd(5.75) + 0.75), (0.08, 0.1, 0.06), lm)
    rg.finish(root, smooth_angle=40)

    nm = S.Part("names")
    S.add_text(nm, "TRADEWIND", 0.3, M["navy"], lambda u, v: Vector((u, ys[0] - 0.02, H.zd(ys[0]) - 0.45 + v)))
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "sailyacht.glb")))
