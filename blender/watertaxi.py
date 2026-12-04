"""Water taxi / harbour water bus, 15 m: long passenger cabin, open aft deck, single screw."""
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 15.0, 4.6, 2.0, 1.0


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_navy", house="house_white", funnel="funnel_yellow", deck="deck_grey")
    M["yellow"] = S.mat("taxi_yellow", "funnel_yellow", rough=0.35, normal="steel_normal", nstrength=0.2)
    M["seat"] = S.mat("seat_blue", color=(0.1, 0.25, 0.6), rough=0.5)
    root = S.empty("watertaxi")
    H = S.DispHull(L, B, D, T, sheer_f=0.35, sheer_a=0.05, pm=(-0.35, 0.15), forefoot=0.6, transom=0.86,
                   transom_z=0.15, run=-0.35, n_mid=3.4, n_bow=2.0, n_stern=3.6, bow_exp=1.6, stern_exp=2.0)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 90)
    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    # keel and skeg
    hull.box((0, 0.0, -T - 0.12), (0.2, 9.0, 0.3), M["hull"], bevel=0.06)
    hull.merge()
    S.paint_zones(hull, (-0.1, 0.35, 0.6), lambda c: M["anti"] if c.z < -0.1 else (M["boot"] if c.z < 0.35 else (M["yellow"] if c.z < 0.6 else M["hull"])))
    hull.finish(root, smooth_angle=40)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.06)
    S.bulwark(dk, ys, H.edge, lambda y: 0.9 if y < -2.5 else 0.25, M["hull"], M["house"], thick=0.08, stays=1.2)
    loop = [Vector((H.bdeck(y) + 0.1, y, H.zd(y) - 0.1)) for y in ys]
    loop += [Vector((-p.x, p.y, p.z)) for p in reversed(loop)]
    dk.tube(loop, 0.12, M["rubber"], seg=8, closed=True)
    zd = H.zd(0)
    # passenger cabin with a long window band, wheelhouse at the forward end
    y0, y1, hw = -2.5, 5.0, 2.05
    dk.box((0, (y0 + y1) / 2, zd + 0.5), (2 * hw, y1 - y0, 1.0), M["house"], bevel=0.05)
    for s in (-1, 1):
        n = 6
        for k in range(n):
            yc = y0 + 0.4 + k * (y1 - y0 - 0.8) / n + (y1 - y0 - 0.8) / n / 2
            dk.box((s * hw, yc, zd + 1.5), (0.04, (y1 - y0 - 0.8) / n - 0.12, 1.0), M["glass"])
            dk.box((s * hw, yc - (y1 - y0 - 0.8) / n / 2, zd + 1.5), (0.08, 0.1, 1.0), M["house"])
        dk.box((s * (hw - 0.04), y0 + 0.2, zd + 1.5), (0.08, 0.4, 1.0), M["house"])
        dk.box((s * (hw - 0.04), y1 - 0.2, zd + 1.5), (0.08, 0.4, 1.0), M["house"])
    dk.box((0, y0 + 0.06, zd + 1.5), (2 * hw, 0.12, 1.0), M["glass"])
    dk.box((0.0, y0 + 0.04, zd + 1.0), (0.9, 0.1, 2.0), M["steel"])  # aft door
    dk.face([Vector((-hw, y1, zd + 1.0)), Vector((hw, y1, zd + 1.0)), Vector((hw - 0.1, y1 + 0.35, zd + 2.0)), Vector((-hw + 0.1, y1 + 0.35, zd + 2.0))], M["glass"])
    dk.box((0, (y0 + y1) / 2 + 0.15, zd + 2.1), (2 * hw + 0.3, y1 - y0 + 0.6, 0.18), M["house"], bevel=0.06)
    dk.box((0, (y0 + y1) / 2 + 0.15, zd + 2.0), (2 * hw + 0.32, y1 - y0 + 0.62, 0.06), M["yellow"])
    # seats inside (seen through glass)
    for k in range(7):
        yy = y0 + 0.9 + k * 0.85
        for x in (-1.3, -0.75, 0.75, 1.3):
            dk.box((x, yy, zd + 0.85), (0.45, 0.45, 0.12), M["seat"])
            dk.box((x, yy - 0.22, zd + 1.1), (0.45, 0.08, 0.45), M["seat"])
    # helm
    dk.box((-1.0, y1 - 0.6, zd + 1.35), (1.4, 0.5, 0.6), M["console"])
    dk.cyl((-1.0, y1 - 0.85, zd + 1.7), (-1.0, y1 - 0.95, zd + 1.85), 0.18, M["black"], seg=14)
    # open aft deck: benches and canopy
    ya = -6.6
    for s in (-1, 1):
        dk.box((s * (H.bdeck(-5) - 0.45), -5.0, zd + 0.25), (0.5, 3.4, 0.5), M["seat"], bevel=0.04)
        for y in (-6.3, -3.0):
            dk.cyl((s * 1.85, y, zd), (s * 1.85, y, zd + 2.1), 0.035, M["steel"], seg=8)
    dk.box((0, -4.65, zd + 2.15), (3.9, 3.7, 0.06), M["yellow"])
    # roof gear
    K.mast(dk, M, 0, 3.6, zd + 2.2, 2.0, yard=0.8, radars=((0.0, 1.0, 1.2),), lights=1)
    for s, lm in ((1, M["green_light"]), (-1, M["red_light"])):
        dk.box((s * (hw + 0.05), y1 - 0.3, zd + 2.0), (0.06, 0.2, 0.12), lm)
    for s in (-1, 1):
        dk.torus((s * (hw + 0.06), -1.0, zd + 1.5), 0.25, 0.06, M["orange"], axis="x")
    dk.finish(root, smooth_angle=35)

    uw = S.Part("running_gear")
    K.propeller(uw, M, (0, -6.5, -0.6), 0.45, blades=4, hub=0.08)
    uw.cyl((0, -4.0, -0.75), (0, -6.4, -0.6), 0.06, M["steel"], seg=8)
    K.rudder(uw, M, 0, -7.0, -1.0, H.zbot(-7.0) + 0.1, 0.7, 0.1)
    uw.finish(root, smooth_angle=40)

    nm = S.Part("names")
    for s in (-1, 1):
        def mp(u, v, s=s):
            yy = 1.0 + s * u
            zz = 0.75 + v
            return Vector((s * (H.hb(yy, zz) + 0.05), yy, zz))
        S.add_text(nm, "HARBOUR WATER TAXI", 0.4, M["yellow"], mp)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "watertaxi.glb")))
