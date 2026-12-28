"""Bakes the room's lighting into textures and exports the web model.

Run on a freshly built room.blend:
  blender -b blender/room.blend --python blender/bake_export.py -- \
      [--size 4096] [--shell-size 2048] [--samples 128] [--out public/models/room.glb] \
      [--light-dir public/textures/light] [--resume 1] [--draco 0]

--resume 1 carries on after an interrupted run: images already in blender/bake that are newer
than the .blend and the right size are used as they are.
--draco 0 leaves the geometry uncompressed, for when Blender's Draco library can't be loaded:
compress.mjs does that step instead.

Pipeline:
  1. apply modifiers (bevels) so the baked UVs match the exported geometry
  2. static meshes are joined (bake cost is per object), then unwrapped into UV atlases:
     "shell" (floor, walls, window), "props" (everything else) and "blinds"
  3. Cycles bakes direct + indirect light (no view-dependent gloss) into each atlas, once per
     blind position in STATES: "up" goes in the model, the others are saved to --light-dir.
     The blind itself is baked hanging free, in bright and in dim daylight: gathered slats
     would hide each other and bake black
  4. every baked mesh gets one flat material with its atlas
  5. hidden-from-camera parts (ceiling, front/right walls, wardrobe) are dropped after baking:
     they still bounce light into the bake but never show on the site
  6. export GLB with Draco-compressed geometry and WebP textures

Objects kept separate (the site animates or clicks them) are listed in KEEP_ROOTS.
Objects not baked (the site gives them their own material) are listed in NO_BAKE.
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402

import blinds  # noqa: E402
from lib import args  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

NO_BAKE = {"WindowView", "LaptopScreen", "KopiCup", "IceCubes", "DogPhotoPrint", "KoboScreen"}
KEEP_ROOTS = {"Laptop", "BlogNotebook", "Speaker", "Kobo", "DeskFan", "EggChopeTissue", "KopiPeng",
              "Blinds", "ShelfTrailingPlant", "SillPlant_0", "SillPlant_1", "SillPlant_2"}
DETAIL = {"EggChopeTissue": 2.0}
# stand right behind the lowered blind: their shadows would stay on it when it is raised
ON_SILL = {"Kobo", "SillPlant_0", "SillPlant_1", "SillPlant_2"}
# name: (blind position, atlas size relative to --size / --shell-size)
# "half" and "down" are only ever seen for a moment, so they can be smaller
STATES = {"up": (0.0, 1.0), "half": (0.5 * blinds.DOWN, 0.5), "down": (blinds.DOWN, 0.5),
          "shut": (1.0, 0.75)}
SHELL_COLLECTIONS = {"Room"}
DROP_AFTER_BAKE_COLLECTIONS = {"Enclosure"}
DROP_AFTER_BAKE_ROOTS = {"Wardrobe", "RacePoster"}
DROP_NOW = {"FloorSlab"}
ROOM_HALF = 3.0
WALL_H = 3.2


T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def descendants(ob):
    out = [ob]
    for c in ob.children:
        out += descendants(c)
    return out


def root_of(ob):
    while ob.parent is not None:
        ob = ob.parent
    return ob


def is_kept(ob):
    """True if ob or any ancestor is a clickable / animated root."""
    while ob is not None:
        if ob.name in KEEP_ROOTS:
            return True
        ob = ob.parent
    return False


def in_collections(ob, names):
    return any(c.name in names for c in ob.users_collection)


def apply_modifiers(objs):
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in objs:
        if not ob.modifiers:
            continue
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        old = ob.data
        ob.modifiers.clear()
        ob.data = me
        if old.users == 0:
            bpy.data.meshes.remove(old)


def cull_outside_faces(ob):
    """Delete shell faces that only face out of the room (wall backs, floor underside, wall
    tops): nobody sees them, and they would waste atlas space."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    mw = ob.matrix_world
    rot = mw.to_3x3()
    dead = []
    for f in bm.faces:
        c = mw @ f.calc_center_median()
        n = (rot @ f.normal).normalized()
        outside = (abs(c.x) > ROOM_HALF + 0.01 and n.x * c.x > 0.5 * abs(c.x)) or \
                  (abs(c.y) > ROOM_HALF + 0.01 and n.y * c.y > 0.5 * abs(c.y)) or \
                  (c.z < -0.005 and n.z < -0.5) or (c.z > WALL_H - 0.01 and n.z > 0.5)
        if outside:
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    return len(dead)


def select_only(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def unwrap(objs):
    for ob in objs:
        me = ob.data
        if "UVMap" in me.uv_layers:
            me.uv_layers["UVMap"].active_render = True
        lay = me.uv_layers.get("bake") or me.uv_layers.new(name="bake")
        me.uv_layers.active = lay
    select_only(objs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0,
                             area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in objs:  # small things with fine print get a bigger share of the atlas
        for loop in ob.data.uv_layers["bake"].data if ob.name in DETAIL else ():
            loop.uv = loop.uv * DETAIL[ob.name]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake_group(name, objs, size, samples):
    img = bpy.data.images.new(f"bake_{name}", size, size, alpha=False, float_buffer=True)
    mats = {s.material for ob in objs for s in ob.material_slots if s.material}
    for m in mats:
        nt = m.node_tree
        node = nt.nodes.get("BAKE_TARGET") or nt.nodes.new("ShaderNodeTexImage")
        node.name = "BAKE_TARGET"
        node.image = img
        nt.nodes.active = node
    # Cycles bakes each selected object over the whole image, so bake one merged stand-in
    # (UVs come along with the copies) and hide the originals while it renders.
    select_only(objs)
    bpy.ops.object.duplicate()
    copies = list(bpy.context.selected_objects)
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    if len(copies) > 1:
        select_only(copies)
        bpy.ops.object.join()
    proxy = bpy.context.view_layer.objects.active
    for ob in objs:
        ob.hide_render = True
    select_only([proxy])
    sc = bpy.context.scene
    sc.cycles.samples = samples
    sc.render.bake.margin = 6
    sc.render.bake.use_clear = True
    log(f"BAKE {name}: {len(objs)} objects, {size}px, {samples} spp")
    bpy.ops.object.bake(type="COMBINED", uv_layer="bake",
                        pass_filter={"DIRECT", "INDIRECT", "DIFFUSE", "TRANSMISSION", "EMIT"})
    log(f"baked {name}")
    bpy.data.objects.remove(proxy, do_unlink=True)
    for ob in objs:
        ob.hide_render = False
    out = os.path.join(HERE, "bake", f"{name}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.filepath_raw = out
    img.file_format = "PNG"
    img.save_render(out, scene=sc)
    baked = bpy.data.images.load(out)
    baked.name = f"room_{name}"
    return baked


def finished_bake(name, size):
    """The image an interrupted run already baked from this same .blend, or None."""
    path = os.path.join(HERE, "bake", f"{name}.png")
    if not os.path.exists(path) or os.path.getmtime(path) < os.path.getmtime(bpy.data.filepath):
        return None
    img = bpy.data.images.load(path)
    if tuple(img.size) != (size, size):
        bpy.data.images.remove(img)
        return None
    img.name = f"room_{name}"
    log(f"reusing {name}")
    return img


def save_webp(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    sc = bpy.context.scene
    settings = sc.render.image_settings
    settings.file_format, settings.color_mode, settings.quality = "WEBP", "RGB", 88
    img.save_render(path, scene=sc)
    settings.file_format = "PNG"


def flat_material(name, img):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.links.new(tex.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 1.0
    return m


def assign_baked(objs, m):
    for ob in objs:
        me = ob.data
        me.materials.clear()
        me.materials.append(m)
        for lay in [lay for lay in me.uv_layers if lay.name != "bake"]:
            me.uv_layers.remove(lay)
        me.uv_layers["bake"].name = "UVMap"


def main():
    a = args()
    size = int(a.get("size", 4096))
    sizes = {"props": size, "shell": int(a.get("shell-size", max(512, size // 2))),
             "blinds": size // 4}
    samples = int(a.get("samples", 128))
    out = os.path.abspath(a.get("out", os.path.join(ROOT, "public", "models", "room.glb")))

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.max_bounces = 6
    # 8-bit sRGB (Standard view, no filmic) like the preview renders
    sc.view_settings.view_transform = "Standard"

    # opaque surfaces bake cleanly; fan blades were slightly see-through
    for m in bpy.data.materials:
        if m.name == "fan_blade":
            m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 1.0

    drop = set()
    for ob in bpy.data.objects:
        if in_collections(ob, DROP_AFTER_BAKE_COLLECTIONS) or root_of(ob).name in DROP_AFTER_BAKE_ROOTS:
            drop.add(ob)
    for n in DROP_NOW:
        if n in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[n], do_unlink=True)
    meshes = [ob for ob in bpy.data.objects if ob.type == "MESH"]
    apply_modifiers(meshes)
    bakeable = [ob for ob in meshes if ob.name not in NO_BAKE and ob not in drop]
    blind = [ob for ob in bakeable if root_of(ob).name == "Blinds"]
    shell = [ob for ob in bakeable if in_collections(ob, SHELL_COLLECTIONS) and ob not in blind]
    props = [ob for ob in bakeable if ob not in shell and ob not in blind]

    groups = {"shell": shell, "props": props, "blinds": blind}
    log(f"modifiers applied; faces: {sum(len(o.data.polygons) for o in bakeable)}")
    # join static meshes per atlas; clickable / animated hierarchies stay separate
    for name, objs in list(groups.items()):
        static = [ob for ob in objs if not is_kept(ob)]
        kept = [ob for ob in objs if is_kept(ob)]
        if len(static) > 1:
            select_only(static)
            bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
            select_only(static)
            bpy.ops.object.join()
            joined = bpy.context.view_layer.objects.active
            joined.name = f"Static_{name}"
            groups[name] = [joined] + kept
    log("joined: " + ", ".join(f"{k}={len(v)}" for k, v in groups.items()))
    log(f"culled {cull_outside_faces(groups['shell'][0])} outward shell faces")
    for name, objs in groups.items():
        unwrap(objs)
        log(f"unwrapped {name}")
    light_dir = os.path.abspath(a.get("light-dir",
                                      os.path.join(ROOT, "public", "textures", "light")))
    images = {}
    jobs = [("blinds", "up", 1.0, 0.0, 1.0), ("blinds", "shut", 1.0, 1.0, 1.0)]
    jobs += [(name, state, position, position, scale)
             for state, (position, scale) in STATES.items() for name in ("shell", "props")]
    for name, state, position, daylight, scale in jobs:
        size = int(sizes[name] * scale)
        img = finished_bake(f"{name}_{state}", size) if a.get("resume") else None
        if img is None:
            blinds.pose(position, daylight)
            hidden = [ob for ob in bpy.data.objects
                      if name == "blinds" and root_of(ob).name in ON_SILL]
            for ob in hidden:
                ob.hide_render = True
            img = bake_group(f"{name}_{state}", groups[name], size, samples)
            for ob in hidden:
                ob.hide_render = False
        if state == "up":
            images[name] = img
        else:
            save_webp(img, os.path.join(light_dir, f"{name}_{state}.webp"))
    blinds.pose(1.0)  # the site reads each slat's hanging height and tilt from the model
    for name, objs in groups.items():
        assign_baked(objs, flat_material(f"baked_{name}", images[name]))

    # drop what the camera never sees, plus lights and cameras
    for ob in list(drop) + [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA")]:
        bpy.data.objects.remove(ob, do_unlink=True)

    # the window gets a layered, animated material on the site
    win = bpy.data.objects["WindowView"]
    win.data.materials.clear()
    win.data.materials.append(bpy.data.materials.new("WindowView"))

    # empties left without children are clutter
    for ob in [o for o in bpy.data.objects if o.type == "EMPTY" and not o.children
               and not is_kept(o)]:
        bpy.data.objects.remove(ob, do_unlink=True)

    os.makedirs(os.path.dirname(out), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=out, export_format="GLB", export_cameras=False, export_lights=False,
        export_normals=False, export_image_format="WEBP", export_image_quality=88,
        export_draco_mesh_compression_enable=a.get("draco") != "0", export_draco_mesh_compression_level=6,
        export_apply=False, export_yup=True)
    log("exported")
    print("EXPORTED", out, round(os.path.getsize(out) / 1e6, 2), "MB", flush=True)


main()
