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
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        geom = bmesh.ops.create_cube(self.bm, size=1.0)
        vs = geom["verts"]
        R = Matrix.Rotation(rot_z, 4, "Z")
        for v in vs:
            v.co = R @ Vector((v.co.x * 2 * sx, v.co.y * 2 * sy, v.co.z * 2 * sz)) + Vector(c)
        fs = list({f for v in vs for f in v.link_faces})
        if bevel > 0:
            edges = list({e for v in vs for e in v.link_edges})
            res = bmesh.ops.bevel(self.bm, geom=edges, offset=bevel, segments=2,
                                  profile=0.5, affect="EDGES")
            fs = list(set(fs) | set(res["faces"]))
            fs = [f for f in fs if f.is_valid]
        mi = self.mi(m)
        for f in fs:
            f.material_index = mi
            self._uv(f)
        return fs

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


def add_text(part, text, size, m, mapfn, align="CENTER"):
    """mapfn(u, v) -> 3D point on the surface for text coordinate (u, v)."""
    for poly in text_polys(text, size, align):
        area = sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))
        if area < 0:
            poly = poly[::-1]
        vs = [part.bm.verts.new(mapfn(u, v)) for u, v in poly]
        try:
            f = part.bm.faces.new(vs)
            f.material_index = part.mi(m)
            part._uv(f)
        except ValueError:
            pass
