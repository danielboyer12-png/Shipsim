"""Stern trawler, 25 m: forward wheelhouse, net drum, stern ramp, A-frame gantry, trawl doors."""
import math
import os
import sys

import bpy  # noqa: F401
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shiplib as S  # noqa: E402
import shipkit as K  # noqa: E402

L, B, D, T = 25.0, 7.5, 4.2, 3.2


def build(out):
    S.reset()
    M = S.std_materials(hull="hull_orange_red", house="house_white", funnel="house_white", deck="deck_grey")
    M["net"] = S.mat("net", color=(0.12, 0.35, 0.22), rough=0.95)
    M["buoy"] = M["orange"]
    root = S.empty("trawler")
    H = S.DispHull(L, B, D, T, sheer_f=1.1, sheer_a=0.1, pm=(-0.3, 0.1), forefoot=0.65, transom=0.86,
                   transom_z=0.9, run=-0.4, n_mid=3.2, n_bow=2.1, n_stern=3.4, bow_exp=1.7, stern_exp=2.0)
    h = L / 2
    ys = S.stations(-h + 0.01, h - 0.01, 100)
    hull = S.Part("hull")
    S.loft(hull, ys, H.section, M["hull"])
    rows = []
    for i in range(14):
        y = -4.0 - 6.6 * i / 13
        zt = H.zbot(y) + 0.3
        t = 0.3 + 0.4 * S.smooth((-4 - y) / 6)
        rows.append([Vector((-t / 2, y, zt)), Vector((-t / 2, y, -T)), Vector((t / 2, y, -T)), Vector((t / 2, y, zt))])
    vs, _ = hull.grid(rows, M["hull"], close_v=True)
    hull.merge()
    S.paint_zones(hull, (-0.4, 0.3), lambda c: M["anti"] if c.z < -0.4 else (M["boot"] if c.z < 0.3 else M["hull"]))
    hull.finish(root, smooth_angle=40)

    dk = S.Part("deck")
    S.deck_surface(dk, ys, H.edge, M["deck"], camber=0.1)
    S.bulwark(dk, ys, H.edge, lambda y: 1.15, M["hull"], M["house"], y_range=(-h + 1.2, h), stays=1.2)
    # stern ramp between the gantry legs
    za = H.zd(-11)
    ramp = [Vector((-1.2, -h + 2.5, za)), Vector((1.2, -h + 2.5, za)), Vector((1.2, -h, 0.9)), Vector((-1.2, -h, 0.9))]
    dk.face(ramp, M["steel"])
    dk.face(list(reversed(ramp)), M["steel"])
    for s in (-1, 1):
        dk.box((s * 1.3, -h + 1.2, za - 0.1), (0.15, 2.6, 0.6), M["hull"])
    # whaleback forecastle shelter, narrowed to the bow's taper
    wb = S.Part("shelter")
    wb.box((0, 10.0, H.zd(10) + 0.9), (5.4, 4.0, 1.8), M["house"], bevel=0.3)
    wb.fit_to_hull(margin=0.2, step=0.5)
    wb.finish(root, smooth_angle=35)
    # deckhouse and elevated wheelhouse forward
    zd = H.zd(4)
    K.block(dk, 1.0, 8.0, 3.0, zd - 0.1, zd + 2.4, M["house"], M["glass"], rows=(zd + 1.4,), win=(0.6, 0.6, 1.2), front=False, back=True)
    ztop = K.wheelhouse(dk, M, 3.0, 7.4, 2.7, zd + 2.4, h=2.5, wing_hw=3.4, rake=0.4)
    dk.railing([(-2.9, 1.1, zd + 2.4), (-2.9, 2.9, zd + 2.4), (2.9, 2.9, zd + 2.4), (2.9, 1.1, zd + 2.4)], M["house"], h=1.0, closed=False, spacing=1.0)
    K.mast(dk, M, 0, 5.0, ztop, 4.5, yard=1.4, radars=((-0.8, 1.2, 1.8), (0.9, -0.6, 1.4)), lights=3)
    for s in (-1, 1):  # deck floodlights on the mast
        dk.box((s * 0.6, 4.7, ztop + 3.0), (0.3, 0.2, 0.25), M["black"])
    # exhaust stack aft of the deckhouse
    K.funnel(dk, M, 0.3, 0.45, 0.6, zd + 2.4, zd + 5.2, body="house", top="black", band="hull", rake=0.1, pipes=1)
    # net drum
    yd = -4.5
    for x in (-2.0, 2.0):
        dk.box((x, yd, zd + 0.9), (0.2, 0.8, 1.8), M["winch"], bevel=0.04)
    dk.cyl((-1.9, yd, zd + 1.3), (1.9, yd, zd + 1.3), 0.45, M["winch"], seg=20)
    dk.cyl((-1.7, yd, zd + 1.3), (1.7, yd, zd + 1.3), 0.85, M["net"], seg=24)
    for x in (-1.85, 1.85):
        dk.cyl((x - 0.05, yd, zd + 1.3), (x + 0.05, yd, zd + 1.3), 1.05, M["winch"], seg=24)
    # trawl winches forward of the drum
    for s in (-1, 1):
        dk.cyl((s * 0.4, -0.5, zd + 0.6), (s * 2.2, -0.5, zd + 0.6), 0.45, M["winch"], seg=18)
        dk.cyl((s * 0.6, -0.5, zd + 0.6), (s * 2.0, -0.5, zd + 0.6), 0.55, M["wire"], seg=18)
        dk.box((s * 1.3, -0.5, zd + 0.15), (2.0, 1.2, 0.3), M["winch"])
    # A-frame gantry at the stern with blocks, and trawl doors hanging from the quarters
    yg = -h + 1.6
    zg = H.zd(yg)
    gp = [(-3.0, yg, zg), (-2.6, yg - 0.3, zg + 5.5), (2.6, yg - 0.3, zg + 5.5), (3.0, yg, zg)]
    dk.tube(gp, 0.22, M["winch"], seg=12)
    for s in (-1, 1):
        dk.cyl((s * 2.8, yg + 0.1, zg), (s * 2.7, yg + 2.6, zg + 4.0), 0.12, M["winch"], seg=8)
        dk.cyl((s * 1.6, yg - 0.5, zg + 5.3), (s * 1.6, yg - 0.5, zg + 4.6), 0.18, M["steel"], seg=12)
        dk.tube([(s * 1.9, -0.5, zd + 1.0), (s * 1.6, yg - 0.5, zg + 4.6)], 0.02, M["wire"], seg=4)
        door = Vector((s * (H.bdeck(-10.5) + 0.25), -10.5, zg - 0.2))
        dk.box(door, (0.18, 2.4, 1.6), M["steel"], bevel=0.05)
        dk.box(door + Vector((s * 0.12, 0, 0)), (0.06, 2.0, 1.2), M["winch"])
    # net hanging off the drum down the ramp, with floats
    dk.tube([(0, yd - 0.6, zd + 0.6), (0, -9.0, za + 0.2), (0, -h + 0.5, 1.2)], 0.25, M["net"], seg=10)
    for k in range(6):
        dk.sphere((-0.6 + 0.24 * k, -8.0 - 0.3 * k, za + 0.45), 0.13, M["buoy"], seg=10)
    dk.finish(root, smooth_angle=35)

    uw = S.Part("running_gear")
    uw.cyl((0, -10.6, -2.0), (0, -10.6 - 0.9, -2.0), 0.95, M["anti"], seg=24, cap=False, r2=0.9)
    uw.cyl((0, -11.5, -2.0), (0, -10.6, -2.0), 0.82, M["anti"], seg=24, cap=False)
    K.propeller(uw, M, (0, -11.05, -2.0), 0.78, blades=4, hub=0.16)
    K.rudder(uw, M, 0, -12.1, -2.9, H.zbot(-12.1) + 0.2, 1.4, 0.25)
    uw.finish(root, smooth_angle=40)

    nm = S.Part("names")
    K.hull_name(nm, H, M, "KJ 27 SEA HARVEST", 0.45, 8.0, 0.9)
    nm.finish(root, smooth_angle=None, merge=False, recalc=False)
    S.export_glb(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    build(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "ships", "models", "trawler.glb")))
