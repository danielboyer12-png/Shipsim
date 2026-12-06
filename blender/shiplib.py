"""Helpers for building ship models in Blender (bpy 5.x) and exporting GLB.

Coordinates: x starboard, y forward, z up, origin midships on the waterline.
The glTF exporter turns this into Godot's -Z forward, +X starboard, +Y up.
"""
import math
import os

import bpy  # noqa: F401  (loads bmesh/mathutils)
import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "textures")
UV_M = 6.0  # metres covered by one texture tile

_mats = {}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()


# ---------------------------------------------------------------- materials
def _img(name):
    path = os.path.join(TEX, name + ".png")
    img = bpy.data.images.get(name + ".png") or bpy.data.images.load(path)
    return img


def mat(name, tex=None, color=(0.8, 0.8, 0.8), rough=0.6, metal=0.0, normal=None,
        nstrength=0.6, emit=None, alpha=None):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if tex:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _img(tex)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*color, 1.0)
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = _img(normal)
        t.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstrength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1.0)
        b.inputs["Emission Strength"].default_value = 4.0
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    _mats[name] = m
    return m


def std_materials(hull="hull_navy", house="house_white", funnel="funnel_yellow",
                  deck="deck_green"):
    return {
        "anti": mat("antifouling", "hull_red", rough=0.7, normal="steel_normal"),
        "boot": mat("boot_top", "boot_black", rough=0.55, normal="steel_normal"),
        "hull": mat("hull_paint", hull, rough=0.45, normal="steel_normal"),
        "house": mat("house_paint", house, rough=0.4, normal="steel_normal", nstrength=0.3),
        "funnel": mat("funnel_paint", funnel, rough=0.4, normal="steel_normal", nstrength=0.3),
        "deck": mat("deck_paint", deck, rough=0.75, normal="deck_normal"),
        "steel": mat("bare_steel", "steel_grey", rough=0.5, metal=0.6, normal="steel_normal"),
        "winch": mat("winch_red", "winch_red", rough=0.45),
        "rubber": mat("rubber", "rubber", rough=0.9, normal="rubber_normal", nstrength=1.0),
        "orange": mat("orange", "orange", rough=0.5),
        "glass": mat("glass", color=(0.05, 0.1, 0.12), rough=0.04, metal=0.5, alpha=0.28),
        "black": mat("black", color=(0.02, 0.02, 0.02), rough=0.6),
        "chrome": mat("chrome", color=(0.8, 0.8, 0.8), rough=0.15, metal=1.0),
        "bronze": mat("bronze", color=(0.72, 0.5, 0.25), rough=0.25, metal=1.0),
        "white": mat("white_plain", color=(0.9, 0.9, 0.88), rough=0.4),
        "red_light": mat("nav_red", color=(0.8, 0.05, 0.05), emit=(1, 0.05, 0.05)),
        "green_light": mat("nav_green", color=(0.05, 0.8, 0.1), emit=(0.05, 1, 0.1)),
        "white_light": mat("nav_white", color=(1, 1, 0.9), emit=(1, 1, 0.85)),
        "rope": mat("rope", color=(0.55, 0.5, 0.38), rough=0.95),
        "wire": mat("wire", color=(0.25, 0.25, 0.25), rough=0.4, metal=0.8),
        "console": mat("console", color=(0.32, 0.34, 0.35), rough=0.6),
        "gelcoat": mat("gelcoat", color=(0.93, 0.93, 0.92), rough=0.18),
        "gel_anti": mat("gel_anti", color=(0.06, 0.1, 0.22), rough=0.7),
    }


# ---------------------------------------------------------------- objects
class Part:
    """Accumulates geometry in one bmesh with several materials."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.mats = []

    def mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def face(self, pts, m, uvmode="box"):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = self.mi(m)
        self._uv(f, uvmode)
        return f

    def _uv(self, f, mode="box"):
        f.normal_update()
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co
            if ax == 0:
                u, v = c.y, c.z
            elif ax == 1:
                u, v = c.x, c.z
            else:
                u, v = c.x, c.y
            l[self.uv].uv = (u / UV_M, v / UV_M)

    def grid(self, rows, m, close_u=False, close_v=False, flip=False, uvfn=None):
        """rows: list of lists of points (u index outer, v inner). Builds quads."""
        nu, nv = len(rows), len(rows[0])
        vs = [[self.bm.verts.new(p) for p in r] for r in rows]
        fs = []
        mi = self.mi(m)
        for i in range(nu - (0 if close_u else 1)):
            i2 = (i + 1) % nu
            for j in range(nv - (0 if close_v else 1)):
                j2 = (j + 1) % nv
                q = [vs[i][j], vs[i2][j], vs[i2][j2], vs[i][j2]]
                if flip:
                    q.reverse()
                if len({id(x) for x in q}) < 4:
                    continue
                try:
                    f = self.bm.faces.new(q)
                except ValueError:
                    continue
                f.material_index = mi
                if uvfn:
                    for l in f.loops:
                        l[self.uv].uv = uvfn(l.vert.co)
                else:
                    self._uv(f)
                fs.append(f)
        return vs, fs

    def merge(self, dist=1e-4):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=dist)

    def fit_to_hull(self, margin=0.1, step=1.5, zmin=-1e9, clamp=False):
        """Narrows this part wherever it would hang out past the hull's sides (a house front over a
        tapering bow, say). The part is sliced across every `step` metres where it is too wide, then
        each slice is scaled in x to sit `margin` inside the hull's widest point there, so walls follow
        the hull's taper and windows and rails keep their places on them. Vertices below zmin are
        left alone. clamp=True instead pulls in only the vertices that stick out (for deck fittings
        such as a breakwater, so the bulwarks beside them keep their shape). Call after the hull
        part is finished."""
        lim = hull_halfbreadth()
        if lim is None:
            return
        vs = [v for v in self.bm.verts if v.co.z >= zmin]
        if not vs:
            return
        y0 = min(v.co.y for v in vs)
        y1 = max(v.co.y for v in vs)

        def width_at(y):
            return max((abs(v.co.x) for v in self.bm.verts if v.co.z >= zmin and abs(v.co.y - y) < step * 0.5),
                       default=0.0)
        y = y0
        cuts = []
        while y <= y1:
            if width_at(y) > lim(y) - margin + 1e-3:
                cuts.append(y)
            y += step * 0.5
        if not cuts:
            return
        lo, hi = max(y0, cuts[0] - step), min(y1, cuts[-1] + step)
        yy = lo
        while yy < hi:
            geom = list(self.bm.verts) + list(self.bm.edges) + list(self.bm.faces)
            bmesh.ops.bisect_plane(self.bm, geom=geom, plane_co=(0, yy, 0), plane_no=(0, 1, 0))
            yy += step
        # widest point of the part per slice, then the scale that brings it inside the hull
        bins = {}
        for v in self.bm.verts:
            if v.co.z >= zmin:
                k = round(v.co.y / 0.05)
                bins[k] = max(bins.get(k, 0.0), abs(v.co.x))
        for v in self.bm.verts:
            if v.co.z < zmin:
                continue
            if clamp:
                room = max(lim(v.co.y) - margin, 0.05)
                if abs(v.co.x) > room:
                    v.co.x = math.copysign(room, v.co.x)
                continue
            # this vertex's slice width: the widest vertex within a short span either side
            k = round(v.co.y / 0.05)
            w = max((bins[q] for q in range(k - 2, k + 3) if q in bins), default=abs(v.co.x))
            room = lim(v.co.y) - margin
            if w > room and w > 1e-3:
                v.co.x *= max(room, 0.05) / w

    def finish(self, parent=None, smooth_angle=35.0, merge=True, recalc=True):
        if merge:
            self.merge()
        if recalc:
            bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        if smooth_angle is not None:
            me.shade_smooth()
            me.set_sharp_from_angle(angle=math.radians(smooth_angle))
        if parent:
            ob.parent = parent
        return ob

    # ---------------- primitives (all appended into this part)
    def box(self, c, size, m, rot_z=0.0, bevel=0.0):
        if WINDOW_FRAMES and rot_z == 0.0 and getattr(m, "name", "") == "glass":
            self._window_frame(c, size)
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        geom = bmesh.ops.create_cube(self.bm, size=1.0)
        vs = geom["verts"]
        R = Matrix.Rotation(rot_z, 4, "Z")
        for v in vs:
            v.co = R @ Vector((v.co.x * 2 * sx, v.co.y * 2 * sy, v.co.z * 2 * sz)) + Vector(c)
        fs = list({f for v in vs for f in v.link_faces})
        mi = self.mi(m)
        for f in fs:
            f.material_index = mi
        if bevel > 0:
            edges = list({e for v in vs for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=2,
                                  profile=0.5, affect="EDGES")
            fs = list(set(fs) | set(res["faces"]) | {f for v in res["verts"] for f in v.link_faces})
            fs = [f for f in fs if f.is_valid]
        for f in fs:
            f.material_index = mi
            self._uv(f)
        return fs

    def _window_frame(self, c, size):
        """A dark frame round a thin glass pane (a window), standing a little proud of the wall,
        so windows read as framed openings rather than flat dark stickers."""
        thin = min(range(3), key=lambda i: size[i])
        u, v = [i for i in range(3) if i != thin]
        if size[thin] > 0.1 or size[u] < 0.3 or size[v] < 0.3:
            return
        t = min(max(0.05 * min(size[u], size[v]) + 0.03, 0.05), 0.11)
        depth = size[thin] + 0.05
        fm = mat("win_frame", color=(0.13, 0.14, 0.15), rough=0.45, metal=0.3)
        for axis, other in ((u, v), (v, u)):
            for sgn in (-1, 1):
                cc = list(c)
                cc[other] += sgn * size[other] / 2
                sz = [0.0, 0.0, 0.0]
                sz[thin] = depth
                sz[axis] = size[axis] + (t if axis == u else -t * 0.0)
                sz[other] = t
                Part.box(self, tuple(cc), tuple(sz), fm)
        if size[u] > 2.4:   # a mullion across wide panes
            n = int(size[u] // 1.6)
            for k in range(1, n + 1):
                cc = list(c)
                cc[u] += -size[u] / 2 + k * size[u] / (n + 1)
                sz = [0.0, 0.0, 0.0]
                sz[thin] = depth
                sz[u] = t * 0.7
                sz[v] = size[v]
                Part.box(self, tuple(cc), tuple(sz), fm)

    def cyl(self, a, b, r, m, seg=16, cap=True, r2=None, axis_up=None):
        """Cylinder (or cone if r2) from point a to point b."""
        a, b = Vector(a), Vector(b)
        d = (b - a)
        L = d.length
        z = d.normalized()
        up = Vector(axis_up) if axis_up else (Vector((0, 0, 1)) if abs(z.z) < 0.9 else Vector((1, 0, 0)))
        x = z.cross(up).normalized()
        y = z.cross(x)
        r2 = r if r2 is None else r2
        ring = []
        for rr, p in ((r, a), (r2, b)):
            ring.append([p + (x * math.cos(t) + y * math.sin(t)) * rr
                         for t in [2 * math.pi * k / seg for k in range(seg)]])
        circ = 2 * math.pi * max(r, r2)
        uvfn = None
        vs, fs = self.grid(ring, m, close_v=True, flip=True)
        # cylindrical UVs
        for f in fs:
            for l in f.loops:
                p = l.vert.co - a
                ang = math.atan2(p.dot(y), p.dot(x)) % (2 * math.pi)
                l[self.uv].uv = (ang * max(r, r2) / UV_M, p.dot(z) / UV_M)
        if cap:
            mi = self.mi(m)
            for k, ringv in enumerate(vs):
                try:
                    f = self.bm.faces.new(ringv if k == 1 else list(reversed(ringv)))
                    f.material_index = mi
                    self._uv(f)
                except ValueError:
                    pass
        return vs

    def tube(self, path, r, m, seg=10, closed=False, up=(0, 0, 1)):
        """Sweep a circle along a polyline."""
        path = [Vector(p) for p in path]
        n = len(path)
        rings = []
        upv = Vector(up)
        for i, p in enumerate(path):
            if closed:
                t = (path[(i + 1) % n] - path[i - 1])
            else:
                t = path[min(i + 1, n - 1)] - path[max(i - 1, 0)]
            t.normalize()
            u = upv if abs(t.dot(upv)) < 0.95 else Vector((1, 0, 0))
            x = t.cross(u).normalized()
            y = x.cross(t)
            rings.append([p + (x * math.cos(a) + y * math.sin(a)) * r
                          for a in [2 * math.pi * k / seg for k in range(seg)]])
        acc = [0.0]
        for i in range(1, n):
            acc.append(acc[-1] + (path[i] - path[i - 1]).length)
        idx = {}
        vs, fs = self.grid(rings, m, close_u=closed, close_v=True, flip=True)
        for i, ring in enumerate(vs):
            for j, v in enumerate(ring):
                idx[v] = (acc[i] / UV_M, j / seg * 2 * math.pi * r / UV_M)
        for f in fs:
            for l in f.loops:
                l[self.uv].uv = idx[l.vert]
        if not closed:
            mi = self.mi(m)
            for k in (0, -1):
                ring = vs[k]
                try:
                    f = self.bm.faces.new(ring if k == -1 else list(reversed(ring)))
                    f.material_index = mi
                    self._uv(f)
                except ValueError:
                    pass
        return vs

    def sphere(self, c, r, m, seg=12):
        g = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=seg // 2, radius=r)
        mi = self.mi(m)
        for v in g["verts"]:
            v.co += Vector(c)
        for f in {f for v in g["verts"] for f in v.link_faces}:
            f.material_index = mi
            self._uv(f)

    def torus(self, c, R, r, m, axis="x", seg=24, rseg=8):
        pts = []
        for k in range(seg + 1):
            a = 2 * math.pi * k / seg
            if axis == "x":
                pts.append(Vector(c) + Vector((0, math.cos(a) * R, math.sin(a) * R)))
            elif axis == "y":
                pts.append(Vector(c) + Vector((math.cos(a) * R, 0, math.sin(a) * R)))
            else:
                pts.append(Vector(c) + Vector((math.cos(a) * R, math.sin(a) * R, 0)))
        pts = pts[:-1]
        upv = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]
        self.tube(pts, r, m, seg=rseg, closed=True, up=upv)

    def railing(self, path, m, h=1.0, spacing=1.5, r=0.025, closed=False, mid=True):
        path = [Vector(p) for p in path]
        pts = path + ([path[0]] if closed else [])
        self.tube([p + Vector((0, 0, h)) for p in pts], r, m, seg=6)
        if mid:
            self.tube([p + Vector((0, 0, h * 0.5)) for p in pts], r * 0.8, m, seg=6)
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            L = (b - a).length
            n = max(1, int(L / spacing + 0.5))
            for k in range(n + (1 if (i == len(pts) - 2 and not closed) else 0)):
                p = a + (b - a) * (k / n)
                self.cyl(p, p + Vector((0, 0, h)), r, m, seg=6, cap=False)

    def extrude_profile(self, prof, z0, z1, m, cap=True):
        """Vertical prism from a closed 2D (x,y) profile (CCW from above)."""
        bot = [Vector((x, y, z0)) for x, y in prof]
        top = [Vector((x, y, z1)) for x, y in prof]
        vs, fs = self.grid([bot, top], m, close_v=True, flip=True)
        if cap:
            mi = self.mi(m)
            for ring, rev in ((vs[1], False), (vs[0], True)):
                f = self.bm.faces.new(list(reversed(ring)) if rev else ring)
                f.material_index = mi
                self._uv(f)
        return vs


def empty(name, parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob


def export_glb(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True,
                              export_image_format="WEBP", export_image_quality=88,
                              export_yup=True, export_lights=False, export_cameras=False)
    print("wrote", path, os.path.getsize(path) // 1024, "KB")


def bisect_assign(bm, faces_mi_fn, cuts):
    """Cut all geometry with horizontal planes at the given z, then set materials."""
    for z in cuts:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, z), plane_no=(0, 0, 1))
    for f in bm.faces:
        f.material_index = faces_mi_fn(f.calc_center_median())


def text_polys(text, size=1.0, align="CENTER"):
    """Flat text as polygons in 2D (u right, v up), metres. Uses Blender's built-in font."""
    cu = bpy.data.curves.new("txt", type="FONT")
    cu.body = text
    cu.size = size
    cu.align_x = align
    cu.fill_mode = "BOTH"
    ob = bpy.data.objects.new("txt", cu)
    bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = ob.evaluated_get(dg).to_mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(2):  # small triangles so the text can bend with the hull
        long_edges = [e for e in bm.edges if e.calc_length() > size * 0.08]
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=bm.faces)
    polys = [[(v.co.x, v.co.y) for v in f.verts] for f in bm.faces]
    bm.free()
    ob.evaluated_get(dg).to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.curves.remove(cu)
    return polys


WINDOW_FRAMES = True   # glass panes made with Part.box get a frame (see Part._window_frame)
_snap = {"n": -1, "bvh": None}
_hb = {"n": -1, "f": None}


def hull_halfbreadth(bin_m=0.5):
    """lim(y): the hull plating's widest half-breadth at station y (from objects named hull*),
    linearly interpolated between stations; 0 past the ends."""
    obs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("hull")]
    if not obs:
        return None
    if len(obs) == _hb["n"]:
        return _hb["f"]
    bins = {}
    for o in obs:
        mw = o.matrix_world
        for v in o.data.vertices:
            p = mw @ v.co
            k = int(math.floor(p.y / bin_m))
            bins[k] = max(bins.get(k, 0.0), abs(p.x))
    ks = sorted(bins)
    kmin, kmax = ks[0], ks[-1]
    # fill gaps between stations
    vals = {}
    prev = kmin
    for k in range(kmin, kmax + 1):
        if k in bins:
            vals[k] = bins[k]
            prev = k
        else:
            nxt = next(q for q in ks if q > k)
            t = (k - prev) / (nxt - prev)
            vals[k] = bins[prev] * (1 - t) + bins[nxt] * t

    def f(y):
        k = int(math.floor(y / bin_m))
        if k < kmin or k > kmax:
            return 0.0
        return vals[k]
    _hb["n"] = len(obs)
    _hb["f"] = f
    return f


def _hull_bvh():
    """BVH of the finished hull plating (objects named hull*), rebuilt when new ones appear."""
    from mathutils.bvhtree import BVHTree
    obs = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("hull")]
    if len(obs) != _snap["n"]:
        _snap["n"] = len(obs)
        bm = bmesh.new()
        for o in obs:
            tmp = bmesh.new()
            tmp.from_mesh(o.data)
            tmp.transform(o.matrix_world)
            me = bpy.data.meshes.new("_snap")
            tmp.to_mesh(me)
            tmp.free()
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        _snap["bvh"] = BVHTree.FromBMesh(bm) if obs else None
        bm.free()
    return _snap["bvh"]


def snap_to_hull(p, inward, reach=0.8, lift=0.03):
    """Moves p onto the real hull mesh along `inward` (the loft between sections is not exactly the
    analytic hull, so text placed from the formula can float off or sink in). Unchanged if no hit."""
    bvh = _hull_bvh()
    if bvh is None:
        return p, None
    d = Vector(inward).normalized()
    start = p - d * reach
    loc, nrm, _i, dist = bvh.ray_cast(start, d, reach * 2.0)
    if loc is None:
        return p, False
    if nrm.dot(d) > 0:
        nrm = -nrm
    return loc + nrm * lift, True


def add_text(part, text, size, m, mapfn, align="CENTER", inward="auto"):
    """mapfn(u, v) -> 3D point on the surface for text coordinate (u, v). Side text (|x| > 0.3 m) is
    snapped onto the hull mesh so the letters lie on the plating; pass inward=None to skip that,
    or a direction vector (e.g. (0, 1, 0) for a transom)."""
    for poly in text_polys(text, size, align):
        area = sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))
        if area < 0:
            poly = poly[::-1]
        pts = []
        missed = False
        for u, v in poly:
            q = mapfn(u, v)
            hit = None
            if inward == "auto":
                if abs(q.x) > 0.3:
                    q, hit = snap_to_hull(q, (-math.copysign(1.0, q.x), 0.0, 0.0))
            elif inward is not None:
                q, hit = snap_to_hull(q, inward)
            missed = missed or hit is False
            pts.append(q)
        if missed:
            continue   # this bit of the letter would hang off the end of the hull
        vs = [part.bm.verts.new(q) for q in pts]
        try:
            f = part.bm.faces.new(vs)
            f.material_index = part.mi(m)
            part._uv(f)
        except ValueError:
            pass


# ================================================================ hull lofting
def clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def stations(y0, y1, n=120, cluster=0.5):
    """Stations from stern y0 to bow y1, denser at the ends."""
    out = []
    for i in range(n):
        t = i / (n - 1)
        c = 0.5 - 0.5 * math.cos(math.pi * t)
        out.append(y0 + (y1 - y0) * (t * (1 - cluster) + c * cluster))
    return out


class DispHull:
    """Displacement hull: superellipse sections between the keel line and the deck edge.

    y forward, origin midships on the waterline. Fractions are of the half length."""

    def __init__(self, L, B, D, T, sheer_f=1.0, sheer_a=0.3, pm=(-0.25, 0.2), forefoot=0.75,
                 transom=0.6, transom_z=0.3, run=-0.45, n_mid=7.0, n_bow=2.2, n_stern=2.4,
                 bow_exp=1.9, stern_exp=2.0, stem_top=1.0):
        self.L, self.B, self.D, self.T = L, B, D, T
        self.h = L / 2
        self.__dict__.update(dict(sheer_f=sheer_f, sheer_a=sheer_a, pm=pm, forefoot=forefoot,
                                  transom=transom, transom_z=transom_z, run=run, n_mid=n_mid,
                                  n_bow=n_bow, n_stern=n_stern, bow_exp=bow_exp,
                                  stern_exp=stern_exp, stem_top=stem_top))
        self.zd_bow = self.zd(self.h)

    def zd(self, y):
        f = y / self.h
        return (self.D - self.T) + self.sheer_f * clamp((f - 0.1) / 0.9) ** 2 \
            + self.sheer_a * clamp((-f - 0.3) / 0.7) ** 2

    def zbot(self, y):
        f = y / self.h
        if f > self.forefoot:
            s = clamp((f - self.forefoot) / (self.stem_top - self.forefoot), 0, 0.999)
            return self.zd_bow - (self.zd_bow + self.T) * math.cos(math.asin(s))
        if f < self.run:
            s = (self.run - f) / (1 + self.run)
            return -self.T + (self.T + self.transom_z) * smooth(s) ** 0.8
        return -self.T

    def bdeck(self, y):
        f = y / self.h
        b = self.B / 2
        if f > self.pm[1]:
            s = clamp((f - self.pm[1]) / (self.stem_top - self.pm[1]))
            return max(0.03 * b, b * (1 - s ** self.bow_exp) ** 0.5)
        if f < self.pm[0]:
            s = clamp((self.pm[0] - f) / (1 + self.pm[0]))
            return b * (1 - (1 - self.transom ** 2) * s ** self.stern_exp) ** 0.5
        return b

    def nexp(self, y):
        f = y / self.h
        if f > self.pm[1]:
            return self.n_mid + (self.n_bow - self.n_mid) * smooth((f - self.pm[1]) / (1 - self.pm[1]))
        if f < self.pm[0]:
            return self.n_mid + (self.n_stern - self.n_mid) * smooth((self.pm[0] - f) / (1 + self.pm[0]))
        return self.n_mid

    def section_pt(self, y, th):
        b, top, bot, n = self.bdeck(y), self.zd(y), self.zbot(y), self.nexp(y)
        s, c = abs(math.sin(th)), abs(math.cos(th))
        return Vector((math.copysign(b * s ** (2 / n), th), y, top - (top - bot) * c ** (2 / n)))

    def section(self, y, K=22):
        return [self.section_pt(y, math.pi / 2 * k / K) for k in range(-K, K + 1)]

    def hb(self, y, z):
        b, top, bot, n = self.bdeck(y), self.zd(y), self.zbot(y), self.nexp(y)
        if z <= bot:
            return 0.0
        f = clamp((top - z) / (top - bot))
        return b * (1 - f ** n) ** (1 / n)

    def edge(self, y):
        return self.bdeck(y), self.zd(y)


def loft(part, ys, section_fn, m, caps=True):
    rows = [section_fn(y) for y in ys]
    vs, _ = part.grid(rows, m)
    if caps:
        for ring, rev in ((vs[0], False), (vs[-1], True)):
            try:
                f = part.bm.faces.new(list(reversed(ring)) if rev else ring)
                f.material_index = part.mi(m)
                part._uv(f)
            except ValueError:
                pass
    return vs


def paint_zones(part, cuts, zone_fn):
    """zone_fn(center) -> material; cuts are z heights to split faces at."""
    idx = {}

    def fn(c):
        m = zone_fn(c)
        return part.mi(m)
    bisect_assign(part.bm, fn, cuts)
    for f in part.bm.faces:
        part._uv(f)


def deck_surface(part, ys, edge_fn, m, camber=0.15, na=12, inset=0.02, zoff=0.0):
    rows = []
    for y in ys:
        b, z = edge_fn(y)
        b -= inset
        rows.append([Vector((b * (2 * j / na - 1), y,
                             z + zoff + camber * (1 - (2 * j / na - 1) ** 2) * min(1, b / 3)))
                     for j in range(na + 1)])
    part.grid(rows, m)


def bulwark(part, ys, edge_fn, h_fn, outer, inner, thick=0.18, closed=True, y_range=None,
            stays=1.5):
    """Bulwark along the deck edge. h_fn(y) height (0 = none there)."""
    sel = [y for y in ys if (y_range is None or y_range[0] <= y <= y_range[1])]
    loop = [Vector((edge_fn(y)[0], y, edge_fn(y)[1])) for y in sel]
    loop += [Vector((-p.x, p.y, p.z)) for p in reversed(loop)]
    n = len(loop)
    orows, irows = [], []
    for i, p in enumerate(loop):
        a, b2 = loop[i - 1], loop[(i + 1) % n]
        tg = b2 - a
        tg.z = 0
        tg.normalize()
        nrm = Vector((tg.y, -tg.x, 0))
        if nrm.dot(Vector((p.x, p.y * 0.3, 0))) < 0:
            nrm = -nrm
        h = h_fn(p.y)
        ot = p + nrm * 0.03 + Vector((0, 0, h))
        it = ot - nrm * thick
        ib = p - nrm * (thick - 0.03) + Vector((0, 0, 0.05))
        orows.append([p, ot, it])
        irows.append([it, ib])
    part.grid(orows, outer, close_u=closed)
    part.grid(irows, inner, close_u=closed)
    acc = 0.0
    for i in range(1, n):
        acc += (loop[i] - loop[i - 1]).length
        if stays and acc > stays and abs(loop[i].x) > 0.4:
            acc = 0.0
            p = loop[i]
            h = h_fn(p.y)
            inward = Vector((-math.copysign(1, p.x), 0, 0))
            part.box(p + inward * (thick + 0.12) + Vector((0, 0, h * 0.5)),
                     (0.2, 0.04, h * 0.9), inner)


def windows_row(part, pts_fn, m_glass, m_frame, z0, h, w, gap, side_x_fn, y0, y1, side=(-1, 1),
                depth=0.03):
    """Rectangular windows on a wall: side_x_fn(y) gives the wall half-breadth."""
    for s in side:
        y = y0
        while y + w <= y1:
            yc = y + w / 2
            x = s * (side_x_fn(yc) + depth)
            part.box((x, yc, z0 + h / 2), (0.02, w, h), m_glass)
            y += w + gap


def ensure_mats(M, extra):
    for k, v in extra.items():
        M[k] = v
    return M


class PlaningHull:
    """Hard-chine deep-V planing hull: keel -> chine (bottom), chine -> deck edge (topsides)."""

    def __init__(self, L, B, D, T, beta_aft=18.0, beta_bow=45.0, chine_frac=0.86, sheer=0.5,
                 transom_frac=0.9, keel_rise=0.25, kb=7, ks=6):
        self.L, self.B, self.D, self.T, self.h = L, B, D, T, L / 2
        self.beta_aft, self.beta_bow = math.radians(beta_aft), math.radians(beta_bow)
        self.chine_frac, self.sheer, self.transom_frac, self.keel_rise = chine_frac, sheer, transom_frac, keel_rise
        self.kb, self.ks = kb, ks

    def f(self, y):
        return y / self.h

    def zd(self, y):
        return (self.D - self.T) + self.sheer * clamp((self.f(y) + 0.2) / 1.2) ** 2

    def zk(self, y):
        f = self.f(y)
        if f > self.keel_rise:
            s = (f - self.keel_rise) / (1 - self.keel_rise)
            return -self.T + (self.zd(self.h) + self.T) * s ** 2.0
        return -self.T * (0.92 + 0.08 * clamp((f + 1) / 1.0))

    def bd(self, y):
        f = self.f(y)
        b = self.B / 2
        if f > 0.05:
            return max(0.02, b * (1 - ((f - 0.05) / 0.95) ** 1.9) ** 0.5)
        if f < -0.3:
            return b * (1 - (1 - self.transom_frac) * ((-0.3 - f) / 0.7) ** 1.5)
        return b

    def chine(self, y):
        f = self.f(y)
        bc = self.bd(y) * (self.chine_frac - 0.25 * clamp((f - 0.2) / 0.8))
        beta = self.beta_aft + (self.beta_bow - self.beta_aft) * smooth((f + 0.2) / 1.2)
        zc = min(self.zk(y) + bc * math.tan(beta), self.zd(y) - 0.12)
        return bc, zc

    def section(self, y):
        zk, bd, zd = self.zk(y), self.bd(y), self.zd(y)
        bc, zc = self.chine(y)
        half = []
        for i in range(self.kb + 1):
            t = i / self.kb
            half.append((bc * t, zk + (zc - zk) * (t ** 1.08)))
        half.append((bc + 0.04, zc + 0.0))  # spray rail lip
        for i in range(1, self.ks + 1):
            t = i / self.ks
            half.append((bc + 0.04 + (bd - bc - 0.04) * t, zc + (zd - zc) * t))
        pts = [Vector((-x, y, z)) for x, z in reversed(half[1:])] + [Vector((x, y, z)) for x, z in half]
        return pts

    def hb(self, y, z):
        bc, zc = self.chine(y)
        bd, zd = self.bd(y), self.zd(y)
        if z >= zc:
            return bc + (bd - bc) * clamp((z - zc) / max(1e-3, zd - zc))
        zk = self.zk(y)
        return bc * clamp((z - zk) / max(1e-3, zc - zk))

    def edge(self, y):
        return self.bd(y), self.zd(y)
