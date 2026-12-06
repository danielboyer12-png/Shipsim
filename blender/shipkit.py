"""Reusable ship components built on shiplib.Part (x starboard, y forward, z up)."""
import math

import bpy  # noqa: F401
from mathutils import Vector

import shiplib as S


def block(p, y0, y1, hw, z0, z1, m, glass=None, rows=(), win=(1.0, 1.1, 0.8), front=True,
          back=False, sides=True, bevel=0.08, front_win=None, hw_top=None):
    """Superstructure block with rectangular window rows. rows = window centre heights."""
    p.box((0, (y0 + y1) / 2, (z0 + z1) / 2), (2 * hw, y1 - y0, z1 - z0), m, bevel=bevel)
    if not glass:
        return
    w, h, gap = win
    for zc in rows:
        if sides:
            n = int((y1 - y0 - 1.0) // (w + gap))
            if n > 0:
                start = (y0 + y1) / 2 - (n * (w + gap) - gap) / 2
                for k in range(n):
                    yc = start + k * (w + gap) + w / 2
                    for s in (-1, 1):
                        p.box((s * (hw + 0.012), yc, zc), (0.03, w, h), glass)
        for face, ok in ((y1, front), (y0, back)):
            if not ok:
                continue
            fw = front_win or (w, h, gap)
            n = int((2 * hw - 1.0) // (fw[0] + fw[2]))
            start = -(n * (fw[0] + fw[2]) - fw[2]) / 2
            for k in range(n):
                xc = start + k * (fw[0] + fw[2]) + fw[0] / 2
                p.box((xc, face + (0.012 if face == y1 else -0.012), zc), (fw[0], 0.03, fw[1]), glass)


def deck_rail(p, pts, m, h=1.0, closed=False, spacing=1.6):
    p.railing(pts, m, h=h, closed=closed, spacing=spacing, r=0.025)


def wheelhouse(p, M, y0, y1, hw, z0, h=2.9, wing_hw=None, rake=0.35, visor=0.6, mat="house",
               posts=1.4):
    """Enclosed bridge with a raked front window band, side windows, bridge wings and a visor."""
    z1 = z0 + h
    zs0, zs1 = z0 + 1.15, z0 + h - 0.35
    m = M[mat]
    # lower walls and back
    for s in (-1, 1):
        p.box((s * (hw - 0.1), (y0 + y1) / 2, z0 + 0.575), (0.2, y1 - y0, 1.15), m, bevel=0.03)
    for yy in (y0 + 0.1, y1 - 0.1):
        p.box((0, yy, z0 + 0.575), (2 * hw, 0.2, 1.15), m, bevel=0.03)
    p.box((0, y0 + 0.1, (zs0 + zs1) / 2), (2 * hw, 0.2, zs1 - zs0), m)  # back wall
    for s in (-1, 1):  # corner posts
        for yy in (y0 + 0.1, y1 - 0.05):
            p.box((s * (hw - 0.06), yy, (zs0 + zs1) / 2), (0.12, 0.12, zs1 - zs0), M["black"])
    p.box((0, (y0 + y1) / 2, zs1 + 0.175), (2 * hw, y1 - y0 + 2 * rake * 0.3, 0.35), m, bevel=0.04)
    # raked front glass band
    a = [Vector((-hw, y1, zs0)), Vector((hw, y1, zs0)), Vector((hw, y1 + rake, zs1)),
         Vector((-hw, y1 + rake, zs1))]
    p.face(a, M["glass"])
    p.face(list(reversed(a)), M["glass"])
    n = max(2, int(2 * hw / posts))
    for k in range(n + 1):
        x = -hw + 2 * hw * k / n
        p.cyl((x, y1, zs0), (x, y1 + rake, zs1), 0.05, M["black"], seg=4, cap=False)
    # side windows (glass panels on the side walls)
    nside = max(1, int((y1 - y0 - 0.8) / 1.3))
    for s in (-1, 1):
        for k in range(nside):
            yc = y1 - 0.8 - k * 1.3
            p.box((s * (hw - 0.03), yc, (zs0 + zs1) / 2), (0.04, 1.3, zs1 - zs0), M["glass"])
            p.box((s * (hw - 0.03), yc - 0.65, (zs0 + zs1) / 2), (0.08, 0.08, zs1 - zs0), M["black"])
        gl0, gl1 = y0 + 0.2, y1 - 0.8 - (nside - 1) * 1.3 - 0.65
        if gl1 > gl0:
            p.box((s * (hw - 0.03), (gl0 + gl1) / 2, (zs0 + zs1) / 2), (0.04, gl1 - gl0, zs1 - zs0), M["glass"])
        p.box((s * (hw - 0.03), y1 - 0.12, (zs0 + zs1) / 2), (0.04, 0.2, zs1 - zs0), M["glass"])
    # visor roof
    p.box((0, (y0 + y1) / 2 + visor / 2, z1 + 0.1), (2 * hw + 0.4, y1 - y0 + visor + rake, 0.2), m,
          bevel=0.04)
    # wings
    if wing_hw and wing_hw > hw + 0.3:
        for s in (-1, 1):
            wx = (hw + wing_hw) / 2
            p.box((s * wx, y1 - 1.4, z0 - 0.1), (wing_hw - hw, 2.6, 0.2), m)
            p.box((s * wx, y1 - 0.12, z0 + 0.55), (wing_hw - hw, 0.12, 1.1), m)
            p.box((s * (wing_hw - 0.06), y1 - 1.4, z0 + 0.55), (0.12, 2.6, 1.1), m)
            p.box((s * (wing_hw - 0.6), y1 - 0.9, z0 + 0.6), (0.6, 0.5, 1.0), M["console"])
            # wing roof
            p.box((s * wx, y1 - 1.2, z1 + 0.05), (wing_hw - hw, 2.4, 0.12), m)
            # sidelights
            lm = M["green_light"] if s > 0 else M["red_light"]
            p.box((s * (wing_hw + 0.08), y1 - 1.6, z0 + 1.6), (0.06, 0.5, 0.3), M["black"])
            p.box((s * (wing_hw + 0.06), y1 - 1.4, z0 + 1.6), (0.1, 0.16, 0.16), lm)
    # interior: floor and console behind the glass
    p.box((0, (y0 + y1) / 2, z0 + 0.02), (2 * hw - 0.2, y1 - y0 - 0.2, 0.04), M["deck"])
    p.box((0, y1 - 0.5, z0 + 0.5), (min(2 * hw - 1.0, 6.0), 0.7, 1.0), M["console"], bevel=0.04)
    for k in range(int(min(2 * hw - 1.0, 6.0) / 0.8)):
        p.box((-min(2 * hw - 1.0, 6.0) / 2 + 0.4 + 0.8 * k, y1 - 0.55, z0 + 1.01), (0.6, 0.4, 0.03),
              M["black"])
    return z1 + 0.2


def mast(p, M, x, y, z, h, yard=1.6, radars=((0, -1.0, 2.4),), lights=3):
    p.cyl((x, y, z), (x, y - 0.3, z + h), 0.18, M["house"], seg=12, r2=0.1)
    p.cyl((x - yard, y - 0.15, z + h * 0.7), (x + yard, y - 0.15, z + h * 0.7), 0.06, M["house"], seg=8)
    p.box((x, y - 0.05, z + h * 0.55), (1.0, 0.7, 0.06), M["house"])
    for k in range(lights):
        zz = z + h * 0.78 + k * 0.45
        p.cyl((x, y - 0.25 * (zz - z) / h, zz - 0.1), (x, y - 0.25 * (zz - z) / h, zz + 0.12), 0.09,
              M["white_light"], seg=10)
    for dx, dy, w in radars:
        rx, ry = x + dx, y + dy
        p.cyl((rx, ry, z), (rx, ry, z + 0.6), 0.15, M["house"], seg=10)
        p.box((rx, ry, z + 0.68), (0.45, 0.4, 0.22), M["white"], bevel=0.03)
        p.box((rx, ry, z + 0.88), (w, 0.16, 0.2), M["white"], bevel=0.05)
    for dx in (-yard * 0.8, -yard * 0.4, yard * 0.4, yard * 0.8):
        p.cyl((x + dx, y - 0.15, z + h * 0.7), (x + dx, y - 0.15, z + h * 0.7 + 1.1), 0.015, M["black"], seg=4)


def funnel(p, M, y, hw, hl, z0, z1, body="funnel", top="black", band=None, rake=0.15, pipes=2):
    prof = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        prof.append((hw * math.copysign(abs(math.cos(a)) ** 0.5, math.cos(a)),
                     hl * math.copysign(abs(math.sin(a)) ** 0.5, math.sin(a))))
    dz = z1 - z0
    bot = [Vector((x, y + yy, z0)) for x, yy in prof]
    top_ = [Vector((x, y + yy - rake * dz, z1)) for x, yy in prof]
    zt = z1 - 0.9
    mid = [Vector((x, y + yy - rake * (zt - z0), zt)) for x, yy in prof]
    p.grid([[b, mm] for b, mm in zip(bot, mid)], M[body], close_u=True)
    p.grid([[mm, t] for mm, t in zip(mid, top_)], M[top], close_u=True)
    p.face(list(reversed(top_)), M["black"])
    if band:
        zb0, zb1 = z0 + dz * 0.45, z0 + dz * 0.62
        ring = [[Vector((x * 1.015, y + yy * 1.015 - rake * (zb - z0), zb)) for zb in (zb0, zb1)]
                for x, yy in prof]
        p.grid(ring, M[band], close_u=True)
    for k in range(pipes):
        px = (k - (pipes - 1) / 2) * hw * 0.8
        p.cyl((px, y - rake * dz, z1 - 0.3), (px, y - rake * dz - 0.15, z1 + 0.8), min(hw, hl) * 0.25,
              M["steel"], seg=12)


def bulb(p, M, y0, y1, zc, rx, rz, m, n=18, seg=20):
    """Bulbous bow from y0 (inside hull) to tip y1."""
    rows = []
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        k = (1 - t ** 2.2) ** 0.5 if t > 0.0 else 1.0
        k = max(k, 0.0)
        rows.append([Vector((rx * k * math.cos(a), y, zc + rz * k * math.sin(a) + 0.15 * rz * t))
                     for a in [2 * math.pi * j / seg for j in range(seg)]])
    p.grid(rows, m, close_v=True, flip=True)


def propeller(p, M, c, R, blades=4, hub=None, side=1, mat="bronze"):
    x, yc, zc = c
    hub = hub or R * 0.2
    p.cyl((x, yc + R * 0.25, zc), (x, yc - R * 0.35, zc), hub, M[mat], seg=14, r2=hub * 0.35)
    for k in range(blades):
        a0 = k * 2 * math.pi / blades + 0.3 * side
        rows = []
        for i in range(7):
            r = hub + (R - hub) * i / 6
            chord = R * (0.55 * math.sin(math.pi * min(0.97, 0.15 + 0.85 * i / 6)) + 0.08)
            pitch = math.atan2(R * 1.0, 2 * math.pi * r * 0.7) * side
            skew = 0.3 * (r - hub) / R
            row = []
            for cc in (-0.5, 0.5):
                ang = a0 + skew + cc * chord / r * math.cos(pitch)
                dy = cc * chord * math.sin(pitch)
                row.append(Vector((x + r * math.cos(ang), yc + dy, zc + r * math.sin(ang))))
            rows.append(row)
        p.grid(rows, M[mat])
        p.grid([list(reversed(r)) for r in rows], M[mat])


def rudder(p, M, x, y, z0, z1, chord, thick, m="anti"):
    prof = []
    for k in range(12):
        t = k / 11
        prof.append((thick / 2 * 2.6 * (math.sqrt(t) - t) * 1.6, y + chord * 0.35 - chord * t))
    pts = [(x + a, b) for a, b in prof] + [(x - a, b) for a, b in reversed(prof[1:-1])]
    p.extrude_profile(pts, z0, z1, M[m])
    p.cyl((x, y + chord * 0.1, z1), (x, y + chord * 0.1, z1 + 0.8), thick * 0.4, M[m], seg=10)


def bollard_pair(p, M, x, y, z, r=0.2, h=0.6, m="black"):
    for dy in (-r * 1.8, r * 1.8):
        p.cyl((x, y + dy, z - 0.05), (x, y + dy, z + h), r, M[m], seg=14)
        p.cyl((x, y + dy, z + h), (x, y + dy, z + h + 0.06), r * 1.35, M[m], seg=14)
    p.box((x, y, z + 0.04), (r * 2.4, r * 7.6, 0.1), M[m], bevel=0.02)


def windlass(p, M, x, y, z, s=1.0):
    p.box((x, y, z + 0.35 * s), (0.9 * s, 1.0 * s, 0.7 * s), M["winch"], bevel=0.05)
    p.cyl((x - 0.9 * s, y, z + 0.6 * s), (x + 0.9 * s, y, z + 0.6 * s), 0.35 * s, M["winch"], seg=16)
    for dx in (-0.75, 0.75):
        p.cyl((x + dx * s - 0.05, y, z + 0.6 * s), (x + dx * s + 0.05, y, z + 0.6 * s), 0.55 * s,
              M["winch"], seg=18)
    p.cyl((x, y + 0.6 * s, z), (x, y + 0.6 * s, z + 0.3 * s), 0.25 * s, M["steel"], seg=12)


def chain(p, M, a, b, r=0.05):
    a, b = Vector(a), Vector(b)
    n = max(2, int((b - a).length / (r * 5)))
    for k in range(n):
        c = a + (b - a) * ((k + 0.5) / n)
        p.torus(c, r * 1.6, r * 0.5, M["wire"], axis="x" if k % 2 else "z", seg=8, rseg=4)


def freefall_lifeboat(p, M, y, z, L=7.5, B=2.6, angle=0.6):
    """Free-fall lifeboat on a stern launch ramp, nose down toward the stern."""
    ca, sa = math.cos(angle), math.sin(angle)

    def tr(v):  # tilt about x, boat points aft (-y) and down
        return Vector((v.x, y + (-v.y) * ca + 0, z + v.y * sa + v.z * ca))
    rows = []
    for i in range(13):
        t = i / 12
        yy = -L / 2 + L * t
        k = (1 - abs(2 * t - 1) ** 2.5) ** 0.5
        ring = []
        for j in range(16):
            a = 2 * math.pi * j / 16
            ring.append(tr(Vector((B / 2 * k * math.cos(a), yy, (1.4 if math.sin(a) > 0 else 0.9) * k *
                                   math.sin(a) + 0.2))))
        rows.append(ring)
    p.grid(rows, M["orange"], close_v=True, flip=True)
    for s in (-1, 1):  # ramp rails
        p.cyl(tr(Vector((s * B * 0.45, -L * 0.6, -1.0))), tr(Vector((s * B * 0.45, L * 0.6, -1.0))), 0.12,
              M["steel"], seg=8)
        for yy in (-L * 0.5, L * 0.5):
            p.cyl(tr(Vector((s * B * 0.45, yy, -1.0))), Vector((s * B * 0.45, y - yy * ca, z - 3.0)), 0.09,
                  M["steel"], seg=6)
    for j in range(4):
        p.box(tr(Vector((0, -L * 0.15 + j * 0.9, 1.45))), (0.6, 0.25, 0.25), M["glass"])


def davit_boat(p, M, x, y, z, L=5.0, s=1):
    for i, yy in enumerate((-L * 0.35, L * 0.35)):
        p.tube([(x, y + yy, z), (x, y + yy, z + 2.5), (x + s * 1.2, y + yy, z + 3.0)], 0.12, M["house"], seg=8)
    rows = []
    for i in range(11):
        t = i / 10
        yy = -L / 2 + L * t
        k = (1 - abs(2 * t - 1) ** 3) ** 0.5
        rows.append([Vector((x + s * 1.2 + 0.9 * k * math.cos(a), y + yy, z + 1.8 + 0.55 * k * math.sin(a)))
                     for a in [2 * math.pi * j / 14 for j in range(14)]])
    p.grid(rows, M["orange"], close_v=True, flip=True)


def hull_name(p, H, M, text, size, y, z_below_deck, side_list=(-1, 1), m="white"):
    """Name on both bows, wrapped onto the hull plating. Kept on the hull: the letters stay below
    the deck edge (not up on bulwarks or rails) and well above the waterline."""
    zd = min(H.zd(y + k) for k in (-size * len(text) * 0.4, 0.0, size * len(text) * 0.4))
    lo = 0.45 + 0.15 * size                 # clear of the waterline and the bow wave
    hi = zd - 0.25 - 0.1 * size             # under the deck edge
    if hi - lo < size:
        size = max(0.25, (hi - lo) * 0.9)
    base = min(max(H.zd(y) - z_below_deck, lo), hi - size)
    for side in side_list:
        def mp(u, v, side=side):
            yy = y + side * u
            zz = base + v
            return Vector((side * (H.hb(yy, zz) + 0.06), yy, zz))
        S.add_text(p, text, size, M[m], mp)


def stern_name(p, H, M, lines, y_stern, z_top):
    z = z_top
    for text, size in lines:
        S.add_text(p, text, size, M["white"], lambda u, v, z=z: Vector((u, y_stern - 0.06, z + v)), inward=(0.0, 1.0, 0.0))
        z -= size * 1.5


def draft_marks(p, H, M, y, depths, m="white"):
    for d in depths:
        for side in (-1, 1):
            def mp(u, v, side=side, d=d):
                yy = y + side * u
                zz = -d + v
                return Vector((side * (H.hb(yy, zz) + 0.05), yy, zz))
            S.add_text(p, "%dM" % d, 0.3, M[m], mp)


def container(p, M, c, size, m):
    p.box(c, size, m)
    # door end bars
    x, y, z = c
    p.box((x, y - size[1] / 2 - 0.01, z), (size[0] * 0.9, 0.02, size[2] * 0.92), M["steel"])


def azimuth(p, M, x, y, zc, zt, R, ducted=True, pod=False, side=1, m="anti"):
    """Azimuth drive (ducted) or pod under the hull. zt = hull bottom above it; prop faces aft."""
    L = R * 1.6 if pod else R * 0.9
    p.box((x, y + 0.2 * R, (zt + zc) / 2 + 0.2 * R), (0.3 * R, 1.1 * R, zt - zc + 0.4 * R), M[m], bevel=0.1 * R)
    p.cyl((x, y + L / 2, zc), (x, y - L / 2, zc), 0.34 * R, M[m], seg=18)
    p.cyl((x, y + L / 2, zc), (x, y + L / 2 + 0.35 * R, zc), 0.34 * R, M[m], seg=18, r2=0.04 * R)
    if pod:  # pulling propeller ahead of the pod (faces forward)
        p.cyl((x, y - L / 2, zc), (x, y - L / 2 - 0.3 * R, zc), 0.34 * R, M[m], seg=18, r2=0.06 * R)
        propeller(p, M, (x, y + L / 2 + 0.25 * R, zc), R, blades=4, side=side)
        p.box((x, y - L / 2 - 0.1 * R, zc - 0.55 * R), (0.12 * R, 0.6 * R, 0.6 * R), M[m])  # fin
        return
    yp = y - L / 2 - 0.1 * R
    propeller(p, M, (x, yp, zc), R * 0.92, blades=4, side=side)
    if ducted:
        yn0, yn1 = yp + 0.45 * R, yp - 0.45 * R
        p.cyl((x, yn0, zc), (x, yn1, zc), R * 1.2, M[m], seg=36, cap=False, r2=R * 1.11)
        p.cyl((x, yn1, zc), (x, yn0, zc), R * 0.98, M[m], seg=36, cap=False, r2=R * 1.04)
        p.torus((x, yn0, zc), R * 1.13, R * 0.08, M[m], axis="y", seg=36, rseg=6)
        p.torus((x, yn1, zc), R * 1.05, R * 0.06, M[m], axis="y", seg=36, rseg=6)


def monitor(p, M, x, y, z, yaw=0.0, elev=0.35, s=1.0, m="winch"):
    """Fire monitor: pedestal, swivel and nozzle barrel."""
    p.cyl((x, y, z), (x, y, z + 0.5 * s), 0.12 * s, M[m], seg=10)
    p.sphere((x, y, z + 0.55 * s), 0.17 * s, M[m], seg=10)
    d = Vector((math.sin(yaw) * math.cos(elev), math.cos(yaw) * math.cos(elev), math.sin(elev)))
    a = Vector((x, y, z + 0.55 * s))
    p.cyl(a, a + d * 0.9 * s, 0.09 * s, M[m], seg=10, r2=0.06 * s)
    p.cyl(a + d * 0.9 * s, a + d * 1.05 * s, 0.07 * s, M["chrome"], seg=10)


def yprof(y0, y1, hw, nose, aft_r=0.0, n=10):
    """Plan-view outline (CCW from above): straight sides, curved nose, rounded or square stern."""
    pts = []
    ys0 = y0 + aft_r
    ys1 = y1 - nose
    for k in range(n + 1):  # starboard side, aft to fwd
        pts.append((hw, ys0 + (ys1 - ys0) * k / n))
    for k in range(1, 2 * n):  # nose
        a = math.pi * k / (2 * n)
        pts.append((hw * math.cos(a), ys1 + nose * math.sin(a) ** 0.7))
    for k in range(n + 1):  # port side, fwd to aft
        pts.append((-hw, ys1 + (ys0 - ys1) * k / n))
    for k in range(1, 2 * n):  # stern
        a = math.pi + math.pi * k / (2 * n)
        if aft_r > 0:
            pts.append((hw * math.cos(a), ys0 + aft_r * math.sin(a)))
        else:
            pts.append((-hw + 2 * hw * k / (2 * n), y0))
    return pts


def tier(p, rings, m, cap_top=True, cap_bot=False):
    """Loft between plan outlines: rings = [(z, prof), ...] from bottom up, equal point counts."""
    rows = [[Vector((x, y, z)) for x, y in prof] for z, prof in rings]
    vs, fs = p.grid(rows, m, close_v=True, flip=True)
    mi = p.mi(m)
    for ring, ok, rev in ((vs[-1], cap_top, False), (vs[0], cap_bot, True)):
        if ok:
            f = p.bm.faces.new(list(reversed(ring)) if rev else ring)
            f.material_index = mi
            p._uv(f)
    return vs
