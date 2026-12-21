"""Shared helpers for building scenes headlessly with bpy + bmesh."""
import math
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def args():
    """Parse `--key value` pairs that come after `--` on the blender command line."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            key = argv[i][2:]
            if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
                out[key] = argv[i + 1]
                i += 2
            else:
                out[key] = True
                i += 1
        else:
            i += 1
    return out


def _lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexc(h):
    h = h.lstrip("#")
    return tuple(_lin(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def collection(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


# ---------------------------------------------------------------- materials

def _node_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m


def mat(name, color, rough=0.7, metal=0.0, emit=None, strength=0.0):
    m = _node_mat(name)
    p = m.node_tree.nodes.get("Principled BSDF")
    col = hexc(color) if isinstance(color, str) else color
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if emit:
        ecol = hexc(emit) if isinstance(emit, str) else emit
        p.inputs["Emission Color"].default_value = (*ecol, 1)
        p.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*col, 1)
    return m


class NodeKit:
    """Tiny helper for wiring shader node graphs."""

    def __init__(self, tree):
        self.t = tree
        self.N = tree.nodes
        self.L = tree.links

    def _set(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        elif isinstance(v, str):
            sock.default_value = (*hexc(v), 1)
        else:
            sock.default_value = v

    def math(self, op, a, b=None):
        n = self.N.new("ShaderNodeMath")
        n.operation = op
        self._set(n.inputs[0], a)
        self._set(n.inputs[1], b)
        return n.outputs[0]

    def mix(self, fac, a, b):
        n = self.N.new("ShaderNodeMix")
        n.data_type = "RGBA"
        self._set(n.inputs[0], fac)
        A = [s for s in n.inputs if s.name == "A" and s.type == "RGBA"][0]
        B = [s for s in n.inputs if s.name == "B" and s.type == "RGBA"][0]
        self._set(A, a)
        self._set(B, b)
        return [s for s in n.outputs if s.type == "RGBA"][0]

    def coords(self, kind="Object"):
        tc = self.N.new("ShaderNodeTexCoord")
        sep = self.N.new("ShaderNodeSeparateXYZ")
        self.L.new(tc.outputs[kind], sep.inputs[0])
        return sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"], tc.outputs[kind]


# ---------------------------------------------------------------- geometry

def xform(loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    return (Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4()
            @ Matrix.Diagonal((*scale, 1.0)))


def _tag(res, mi):
    faces = set()
    for v in res["verts"]:
        faces.update(v.link_faces)
    for f in faces:
        f.material_index = mi


def bm_box(bm, size, loc=(0, 0, 0), rot=(0, 0, 0), mi=0, m=None):
    mtx = xform(loc, rot, size)
    if m is not None:
        mtx = m @ mtx
    _tag(bmesh.ops.create_cube(bm, size=1.0, matrix=mtx), mi)


def bm_cyl(bm, r, h, loc=(0, 0, 0), rot=(0, 0, 0), segs=24, r2=None, mi=0,
           caps=True, m=None):
    mtx = xform(loc, rot)
    if m is not None:
        mtx = m @ mtx
    res = bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=segs,
                                radius1=r, radius2=r if r2 is None else r2,
                                depth=h, matrix=mtx)
    _tag(res, mi)


def bm_sphere(bm, r, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), subdiv=2, mi=0,
              m=None):
    mtx = xform(loc, rot, scale)
    if m is not None:
        mtx = m @ mtx
    _tag(bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r, matrix=mtx), mi)


def bm_ring(bm, center, radius, tube, axis="y", segs=24, mi=0):
    """A wire circle made of short cylinders. axis: the circle's normal ('x', 'y' or 'z')."""
    cx, cy, cz = center
    pts = []
    for i in range(segs + 1):
        a = math.tau * i / segs
        u, v = math.cos(a) * radius, math.sin(a) * radius
        pts.append({"y": (cx + u, cy, cz + v), "z": (cx + u, cy + v, cz),
                    "x": (cx, cy + u, cz + v)}[axis])
    for p, q in zip(pts, pts[1:]):
        bm_segment(bm, p, q, tube, mi=mi, stretch=1.12)


def bm_segment(bm, p, q, r, mi=0, segs=8, stretch=1.0):
    """A cylinder from point p to point q."""
    d = [q[i] - p[i] for i in range(3)]
    ln = math.sqrt(sum(c * c for c in d)) * stretch
    mid = tuple((p[i] + q[i]) / 2 for i in range(3))
    rot = (0, math.atan2(math.hypot(d[0], d[1]), d[2]), math.atan2(d[1], d[0]))
    bm_cyl(bm, r, ln, mid, rot, segs=segs, mi=mi)


def autosmooth(bm, deg=35.0):
    lim = math.radians(deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if not e.is_manifold or e.calc_face_angle(math.pi) > lim:
            e.smooth = False


def obj_from_bm(name, bm, mats, col=None, smooth=True, loc=(0, 0, 0), rot=(0, 0, 0),
                parent=None):
    if smooth:
        autosmooth(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def add_bevel(ob, w, segs=3):
    md = ob.modifiers.new("Bevel", "BEVEL")
    md.width = w
    md.segments = segs
    md.limit_method = "ANGLE"
    md.harden_normals = True
    return md


def box(name, size, loc, m, col=None, bevel=0.0, rot=(0, 0, 0), parent=None):
    bm = bmesh.new()
    bm_box(bm, size)
    ob = obj_from_bm(name, bm, [m] if m else [], col, loc=loc, rot=rot, parent=parent)
    if bevel:
        add_bevel(ob, bevel)
    return ob


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), col=None, parent=None):
    ob = bpy.data.objects.new(name, None)
    (col or bpy.context.scene.collection).objects.link(ob)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def sun(name, direction, color, energy, angle_deg=3.0, col=None):
    ld = bpy.data.lights.new(name, "SUN")
    ld.color = hexc(color)
    ld.energy = energy
    ld.angle = math.radians(angle_deg)
    ob = bpy.data.objects.new(name, ld)
    (col or bpy.context.scene.collection).objects.link(ob)
    ob.rotation_euler = Vector(direction).normalized().to_track_quat("-Z", "Y").to_euler()
    return ob


def point(name, loc, color, watts, radius=0.05, col=None):
    ld = bpy.data.lights.new(name, "POINT")
    ld.color = hexc(color)
    ld.energy = watts
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    (col or bpy.context.scene.collection).objects.link(ob)
    ob.location = loc
    return ob


def area(name, loc, target, color, watts, size=2.0, col=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.color = hexc(color)
    ld.energy = watts
    ld.size = size
    ob = bpy.data.objects.new(name, ld)
    (col or bpy.context.scene.collection).objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    return ob


def camera(name, loc, target, lens=35.0, col=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    ob = bpy.data.objects.new(name, cd)
    (col or bpy.context.scene.collection).objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    bpy.context.scene.camera = ob
    return ob


def eevee(scene, w, h, samples=64):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    for attr, val in (("taa_render_samples", samples), ("use_raytracing", True),
                      ("use_shadows", True)):
        try:
            setattr(scene.eevee, attr, val)
        except Exception:
            pass
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.file_format = "PNG"


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
