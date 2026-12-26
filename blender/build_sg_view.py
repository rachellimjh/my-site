"""Builds an everyday Singapore HDB estate and renders it as the view outside the window.

Run:  blender -b --factory-startup --python blender/build_sg_view.py -- \
          --out blender/textures/sg_view.png [--save blender/sg_view.blend] \
          [--layers blender/textures/sg]

--layers also renders the view as separate layers for the website to animate, back to front:
  sky.png    (opaque)     the sky gradient
  clouds.png (alpha)      clouds only; kept clear of the left/right edges so it wraps seamlessly
  city.png   (alpha)      blocks, trees, ground, MRT viaduct
  train.png  (alpha)      the MRT train on its own; slide it horizontally along the track
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402

from lib import (NodeKit, add_bevel, args, bm_box, bm_cyl, bm_segment, bm_sphere, box, camera,  # noqa: E402
                 collection, eevee, empty, hexc, mat, obj_from_bm, render, reset, sun)

FLOOR_H = 2.8
random.seed(7)


def facade_mat(name, base, trim="#F7F3EA", glass="#46566A", bay=3.2):
    m = mat(name, base, rough=0.85)
    k = NodeKit(m.node_tree)
    x, y, z, _ = k.coords("Object")
    fz = k.math("FRACT", k.math("DIVIDE", z, FLOOR_H))
    fx = k.math("FRACT", k.math("DIVIDE", k.math("ADD", x, y), bay))
    band = k.math("LESS_THAN", fz, 0.28)
    winx = k.math("MULTIPLY", k.math("GREATER_THAN", fx, 0.2), k.math("LESS_THAN", fx, 0.78))
    winz = k.math("MULTIPLY", k.math("GREATER_THAN", fz, 0.42), k.math("LESS_THAN", fz, 0.86))
    win = k.math("MULTIPLY", winx, winz)
    c = k.mix(band, base, trim)
    c = k.mix(win, c, glass)
    k.L.new(c, k.N["Principled BSDF"].inputs["Base Color"])
    return m


def sky_world(scene):
    w = bpy.data.worlds.new("Sky")
    scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    k = NodeKit(w.node_tree)
    _, _, z, _ = k.coords("Generated")
    ramp = k.N.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*hexc("#F6E7CF"), 1)
    els[1].position, els[1].color = 0.55, (*hexc("#5E9BD6"), 1)
    mid = els.new(0.12)
    mid.color = (*hexc("#BEDCF2"), 1)
    k.L.new(z, ramp.inputs[0])
    bg = k.N["Background"]
    k.L.new(ramp.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0


def hazed(color, haze, sky="#CFE3F3"):
    """Blend a hex colour toward the horizon sky colour to fake distance haze."""
    a = [int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(sky.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * haze):02X}" for x, y in zip(a, b))


CLOTHES = ["#E8505B", "#F9D56E", "#3E92CC", "#FFFFFF", "#6BCB77", "#F3A6C8", "#2E3A59"]


def hdb_block(col, name, cx, cy, length, depth, floors, color, rot_z=0.0, lift=3.0,
              poles=False, accent="#E07A5F", mats=None, haze=0.0, cores=2):
    h = floors * FLOOR_H
    color = hazed(color, haze)
    accent = hazed(accent, haze)
    root = empty(name, (cx, cy, 0), (0, 0, math.radians(rot_z)), col=col)
    box(f"{name}_body", (length, depth, h), (0, 0, lift + h / 2),
        facade_mat(f"{name}_facade", color), col=col, parent=root)
    box(f"{name}_parapet", (length + 0.3, depth + 0.3, 1.0), (0, 0, lift + h + 0.5),
        mats["trim"], col=col, parent=root)
    box(f"{name}_roofhouse", (9, depth * 0.55, 4.0), (length * 0.18, 0, lift + h + 2.5),
        mat(f"{name}_accent", accent, 0.8), col=col, parent=root)

    # stair / lift cores: vertical accent strips that stick out of the facade
    if cores:
        cb_ = bmesh.new()
        for i in range(cores):
            px = -length / 2 + length * (i + 1) / (cores + 1)
            bm_box(cb_, (3.2, depth + 1.2, h + 1.5), (px, 0, lift + (h + 1.5) / 2))
        obj_from_bm(f"{name}_cores", cb_, [mat(f"{name}_core", hazed("#F4F0E6", haze), 0.8)],
                    col, parent=root)
        box(f"{name}_corecap", (3.4, depth + 1.4, 0.8), (length / 2 - length / (cores + 1), 0,
            lift + h + 1.9), mat(f"{name}_accent2", accent, 0.8), col=col, parent=root)

    # void deck: recessed core + pillars
    bm = bmesh.new()
    bm_box(bm, (length - 3, depth - 3.5, lift), (0, 0, lift / 2), mi=0)
    n = int(length // 6)
    for i in range(n + 1):
        px = -length / 2 + 0.4 + i * (length - 0.8) / n
        for py in (-depth / 2 + 0.4, depth / 2 - 0.4):
            bm_box(bm, (0.7, 0.7, lift), (px, py, lift / 2), mi=1)
    obj_from_bm(f"{name}_voiddeck", bm, [mats["shade"], mats["trim"]], col, parent=root)

    if not poles:
        return root
    pb = bmesh.new()
    cb = bmesh.new()
    face_y = -depth / 2
    bays = int(length // 3.2)
    for f in range(1, floors):
        zf = lift + f * FLOOR_H + 2.25
        for b in range(bays):
            if random.random() > 0.4:
                continue
            px = -length / 2 + 1.6 + b * 3.2
            bm_cyl(pb, 0.07, 2.4, (px, face_y - 1.2, zf), (math.radians(90), 0, 0), segs=6)
            for c in range(random.randint(1, 3)):
                cy_ = face_y - 0.45 - c * 0.7
                hh = random.uniform(0.7, 1.2)
                bm_box(cb, (0.6, 0.6, hh), (px, cy_, zf - hh / 2 - 0.05), mi=random.randrange(len(CLOTHES)))
    obj_from_bm(f"{name}_poles", pb, [mats["pole"]], col, parent=root)
    obj_from_bm(f"{name}_laundry", cb, mats["clothes"], col, parent=root)
    return root


def rain_trees(col, spots, mats):
    """Rain trees: a short trunk forking into a wide umbrella of small leafy puffs."""
    rnd = random.Random(12)
    trunk = bmesh.new()
    canopy = bmesh.new()
    for (x, y, s) in spots:
        fork = (x, y, 3.0 * s)
        bm_cyl(trunk, 0.42 * s, 3.2 * s, (x, y, 1.6 * s), segs=12, r2=0.3 * s)
        spin = rnd.random() * math.tau
        for i in range(5):
            a = spin + i / 5 * math.tau
            bm_segment(trunk, fork, (x + math.cos(a) * 2.9 * s, y + math.sin(a) * 2.9 * s, 6.0 * s),
                       0.15 * s, segs=8, stretch=1.05)
        # rings of puffs from the rim up to the crown, following a shallow dome
        for n, ring, z, r in ((13, 4.7, 6.1, 1.15), (10, 3.4, 6.9, 1.45), (6, 1.9, 7.6, 1.6),
                              (1, 0.0, 7.9, 1.7)):
            for i in range(n):
                a = spin + (i + rnd.uniform(-0.2, 0.2)) / n * math.tau
                d = ring * rnd.uniform(0.92, 1.08)
                bm_sphere(canopy, r * rnd.uniform(0.9, 1.12) * s,
                          (x + math.cos(a) * d * s, y + math.sin(a) * d * s,
                           (z + rnd.uniform(-0.2, 0.2)) * s),
                          scale=(1, 1, 0.8), subdiv=3, mi=1 if rnd.random() < 0.3 else 0)
    obj_from_bm("tree_trunks", trunk, [mats["trunk"]], col)
    obj_from_bm("tree_canopy", canopy, [mats["leaf1"], mats["leaf2"]], col)


def mrt(col, y, mats):
    bm = bmesh.new()
    bm_box(bm, (600, 7.5, 1.6), (0, y, 9.2), mi=0)
    for px in range(-300, 301, 28):
        bm_box(bm, (2.4, 2.4, 8.6), (px, y, 4.3), mi=0)
        bm_box(bm, (2.8, 6.5, 1.0), (px, y, 8.1), mi=0)
    for py in (y - 3.5, y + 3.5):
        bm_box(bm, (600, 0.4, 1.1), (0, py, 10.5), mi=1)
    obj_from_bm("mrt_viaduct", bm, [mats["concrete"], mats["trim"]], col)

    tb = bmesh.new()
    x0 = -31.5
    for car in range(4):
        cx = x0 + car * 21.0
        bm_box(tb, (20.2, 3.1, 3.4), (cx, y, 11.9), mi=0)
        bm_box(tb, (20.22, 3.12, 0.35), (cx, y, 10.95), mi=1)
        bm_box(tb, (18.6, 3.14, 1.0), (cx, y, 12.35), mi=2)
    ob = obj_from_bm("mrt_train", tb, [mats["train"], mats["stripe"], mats["glass"]], col)
    add_bevel(ob, 0.25, 2)


def clouds(col, mats):
    bm = bmesh.new()
    for (cx, cy, cz, s) in [(-330, 700, 230, 1.1), (-80, 780, 300, 1.0), (170, 720, 215, 1.25),
                            (360, 760, 320, 0.8), (40, 680, 190, 0.8)]:
        for i in range(11):
            r = random.uniform(18, 38) * s
            bm_sphere(bm, r, (cx + random.uniform(-55, 55) * s, cy + random.uniform(-20, 20),
                              cz + random.uniform(-6, 28) * s),
                      scale=(1.25, 1, 0.8), subdiv=3)
    obj_from_bm("clouds", bm, [mats["cloud"]], col)


def render_layers(out_dir):
    import numpy as np
    os.makedirs(out_dir, exist_ok=True)
    scene = bpy.context.scene
    meshes = [o for o in scene.objects if o.type in ("MESH", "EMPTY")]
    groups = {
        "sky": set(),
        "clouds": {"clouds"},
        "train": {"mrt_train"},
    }
    groups["city"] = {o.name for o in meshes} - groups["clouds"] - groups["train"]
    report = {}
    for name in ("sky", "clouds", "city", "train"):
        keep = groups[name]
        for o in meshes:
            o.hide_render = o.name not in keep
        scene.render.film_transparent = name != "sky"
        scene.render.image_settings.color_mode = "RGB" if name == "sky" else "RGBA"
        path = os.path.join(out_dir, f"{name}.png")
        render(path)
        if name in ("clouds", "train"):
            img = bpy.data.images.load(path)
            w, h = img.size
            px = np.array(img.pixels[:]).reshape(h, w, 4)
            report[name] = {"left_edge_alpha": float(px[:, :4, 3].max()),
                            "right_edge_alpha": float(px[:, -4:, 3].max())}
    for o in meshes:
        o.hide_render = False
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"
    print("LAYERS", report)


def main():
    a = args()
    scene = reset()
    sky_world(scene)
    col = collection("SG_View")
    mats = {
        "trim": mat("trim", "#F4F0E6", 0.8),
        "shade": mat("voiddeck_shade", "#6F6E6A", 0.9),
        "pole": mat("bamboo_pole", "#C9C2B0", 0.6),
        "clothes": [mat(f"cloth_{i}", c, 0.9) for i, c in enumerate(CLOTHES)],
        "trunk": mat("trunk", "#5B4636", 0.9),
        "leaf1": mat("leaf_dark", "#3F6E35", 0.9),
        "leaf2": mat("leaf_light", "#5F9440", 0.9),
        "concrete": mat("concrete", "#B9B5AC", 0.9),
        "train": mat("train_body", "#E9ECEF", 0.4, 0.2),
        "stripe": mat("train_stripe", "#D0313D", 0.5),
        "glass": mat("train_glass", "#2B3442", 0.2),
        "cloud": mat("cloud", "#FFFFFF", 1.0, emit="#FFF6EA", strength=0.35),
    }

    box("ground", (1600, 1600, 0.1), (0, 300, -0.05), mat("grass", "#8DB86B", 1.0), col=col)
    box("road", (600, 16, 0.06), (0, 62, 0.02), mat("asphalt", "#5C5F66", 0.9), col=col)
    for py in (52.5, 71.5):
        box(f"path_{py}", (600, 3, 0.08), (0, py, 0.03), mat(f"path_{py}", "#D6CFC0"), col=col)

    hdb_block(col, "blockA", -62, 110, 54, 12, 13, "#F2B8A0", rot_z=18, poles=True,
              accent="#D96C4F", mats=mats)
    hdb_block(col, "blockB", 70, 120, 56, 12, 14, "#A9D9C2", rot_z=-16, poles=True,
              accent="#4F9C83", mats=mats)
    hdb_block(col, "blockC", 2, 200, 64, 14, 16, "#B5CDEB", accent="#4E78B5", mats=mats,
              haze=0.15, cores=3)
    hdb_block(col, "blockD", 150, 230, 46, 12, 12, "#F3DC8E", rot_z=22, accent="#D39B2A",
              mats=mats, haze=0.2)
    hdb_block(col, "blockE", -150, 220, 46, 12, 12, "#D6C1E6", rot_z=-18, accent="#8C6BB1",
              mats=mats, haze=0.2)
    hdb_block(col, "blockF", 75, 320, 24, 22, 28, "#F1E6D3", accent="#C0504D", mats=mats,
              haze=0.3, cores=1)
    hdb_block(col, "blockG", -85, 340, 60, 12, 22, "#F4C7C3", rot_z=8, accent="#B35C6E",
              mats=mats, haze=0.32)
    hdb_block(col, "blockH", 230, 380, 60, 12, 20, "#C9E2B3", rot_z=-25, accent="#5E8C3A",
              mats=mats, haze=0.38)
    for i, (x, y, fl, c) in enumerate([(-260, 460, 24, "#E9D7C0"), (-20, 520, 30, "#D9E4EE"),
                                       (160, 500, 26, "#EAD9E3"), (320, 540, 22, "#E4E9D2"),
                                       (-380, 560, 20, "#E6DDEB"), (420, 620, 28, "#EFE3CC")]):
        hdb_block(col, f"far{i}", x, y, 50, 12, fl, c, rot_z=random.uniform(-25, 25),
                  accent="#A89A8C", mats=mats, haze=0.5, cores=1)

    mrt(col, 62, mats)

    spots = [(x, y, random.uniform(0.9, 1.3))
             for x, y in [(-60, 18), (-38, 20), (-14, 30), (8, 32), (30, 18), (55, 20),
                          (78, 17), (-80, 45), (-25, 48), (12, 44), (48, 46), (95, 50),
                          (-110, 80), (-20, 82), (25, 85), (130, 88), (-30, 140), (40, 150),
                          (-95, 160), (110, 170)]]
    rain_trees(col, spots, mats)
    clouds(col, mats)

    sun("Sun", (0.55, 0.45, -0.7), "#FFE2B8", 4.0, angle_deg=2.0, col=col)
    camera("ViewCam", (0, 0, 24), (0, 100, 24), lens=24, col=col)

    eevee(scene, 2048, 1502, samples=64)
    if a.get("save"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["save"]))
    if a.get("out"):
        os.makedirs(os.path.dirname(os.path.abspath(a["out"])), exist_ok=True)
        render(os.path.abspath(a["out"]))
    if a.get("layers"):
        render_layers(os.path.abspath(a["layers"]))


main()
