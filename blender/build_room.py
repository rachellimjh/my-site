"""Builds the cosy bedroom scene.

Run:  blender -b --factory-startup --python blender/build_room.py -- \
          --save blender/room.blend [--render out.png] [--cam hero|desk|overview] [--blinds 0..1]

Coordinates: metres, Z up. The focal corner is the back-left corner at (-3, 3):
  back wall  : inner face y = 3   (desk + hutch along it, starting at the corner)
  left wall  : inner face x = -3  (low HDB window near the corner)
The opening camera sits out in the room looking diagonally into that corner, with the
same framing as the reference site (45 deg vertical FOV, ~15 deg downward tilt).

Interactive objects the website raycasts against (keep these names stable):
  Laptop          -> projects
  LaptopScreen    -> the plane the projects page is mapped onto
  BlogNotebook    -> blog
  Speaker         -> music
  Kobo            -> reading list
  KoboScreen      -> the e-reader's screen plane
  Blinds          -> raises / lowers the blind (BlindRail, BlindTapes, BlindSlat_*)

Swayed by the website: ShelfTrailingPlant, SillPlant_*

Easter eggs (the website can make these clickable for a little message):
  EggChopeTissue  tissue packet "choping" the swivel chair
"""
import math
import os
import random
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402

import blinds  # noqa: E402
from lib import (NodeKit, add_bevel, area, args, bm_box, bm_cyl, bm_ring, bm_segment,  # noqa: E402
                 bm_sphere, box,
                 collection, eevee, empty, hexc, look_at, mat, obj_from_bm, point, render,
                 reset, sun)

HERE = os.path.dirname(os.path.abspath(__file__))
R = math.radians
random.seed(3)

H = 3.2           # wall height
T = 0.15          # wall thickness
WIN_Y = (0.65, 2.05)   # window on the left wall
WIN_Z = (0.8, 1.65)
DESK_TOP = 0.775
DESK = (-2.97, -1.45, 2.3, 2.985)   # x0, x1, y0, y1
HUTCH_D = 0.28                      # hutch depth (from the wall)
HUTCH_TOP = 1.36

M = {}


def materials():
    M["wall"] = mat("wall", "#F3E8D6", 0.9)
    M["wall_edge"] = mat("wall_edge", "#E6D5BC", 0.9)
    M["white"] = mat("white_paint", "#FAF7F1", 0.55)
    M["deskwhite"] = mat("desk_white", "#F6F3EE", 0.45)
    M["slat"] = translucent_mat("blind_slat", "#FAF5EA", 0.3)
    M["oak"] = mat("oak", "#D2A878", 0.55)
    M["walnut"] = mat("walnut", "#8C5E3C", 0.55)
    M["linen"] = mat("linen", "#F4EFE6", 0.95)
    M["oat"] = mat("oatmeal", "#E6D7C3", 0.95)
    M["rose"] = mat("rose", "#E58FA6", 0.85)
    M["sage"] = mat("sage", "#9CC4A2", 0.9)
    M["sky"] = mat("sky", "#9CC3EA", 0.8)
    M["leaf"] = mat("leaf", "#5E8C4A", 0.7)
    M["leaf2"] = mat("leaf_light", "#7DAA5A", 0.7)
    M["pot"] = mat("pot", "#C57B57", 0.9)
    M["potpink"] = mat("pot_pink", "#EFB3C1", 0.7)
    M["potblue"] = mat("pot_blue", "#B7D3F0", 0.8)
    M["blush"] = mat("blush", "#F7C9D4", 0.8)
    M["blue_deep"] = mat("blue_deep", "#7FA8D9", 0.6)
    M["grille"] = mat("speaker_grille", "#3A3836", 1.0)
    M["iron"] = mat("dumbbell_black", "#1F1F21", 0.55)
    M["potcream"] = mat("pot_cream", "#ECE5D8", 0.8)
    M["soil"] = mat("soil", "#4A3A2E", 1.0)
    M["metal_dark"] = mat("laptop_dark", "#3B3F47", 0.4, 0.3)
    M["silver"] = mat("silver", "#C9CDD3", 0.35, 0.6)
    M["laptop_black"] = mat("laptop_black", "#26272B", 0.45, 0.2)
    M["keys"] = mat("laptop_keys", "#141518", 0.6)
    M["screen"] = mat("screen", "#1E2B40", 0.3, emit="#3D5A85", strength=1.5)
    M["bulb"] = mat("bulb", "#FFE7B5", 0.5, emit="#FFD58A", strength=12)
    M["fairy"] = mat("fairy", "#FFE7B5", 0.5, emit="#FFC96B", strength=18)
    M["charcoal"] = mat("charcoal", "#33302D", 0.8)
    M["paper"] = mat("paper", "#FBF7EE", 0.95)
    M["yoga"] = mat("yoga_mat", "#F29BB3", 0.9)
    M["cork"] = mat("cork", "#C8A27A", 0.95)
    M["kettlebell"] = mat("kettlebell", "#2F3135", 0.5, 0.2)
    M["fanblue"] = mat("fan_blue", "#8FC1D9", 0.5)
    M["chair_fabric"] = mat("chair_fabric", "#A8C5E6", 0.95)
    M["chair_base"] = mat("chair_base", "#F1EEE8", 0.4)
    for c in ("#C85C7A", "#3E6A8A", "#6E8B6B", "#E8E1D3", "#2F4858", "#D98BA0", "#7FA3C8",
              "#F1EBDD", "#4F7A5A"):
        M.setdefault("books", []).append(mat(f"book_{c[1:]}", c, 0.8))
    M["floor"] = floor_mat()


def translucent_mat(name, color, amount):
    """Matt surface that glows a little when lit from behind."""
    m = mat(name, color, 0.7)
    nt = m.node_tree
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    tr.inputs["Color"].default_value = (*hexc(color), 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = amount
    nt.links.new(nt.nodes["Principled BSDF"].outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m


def floor_mat():
    m = mat("floor_planks", "#CDA97F", 0.6)
    k = NodeKit(m.node_tree)
    _, _, _, vec = k.coords("Object")
    brick = k.N.new("ShaderNodeTexBrick")
    k.L.new(vec, brick.inputs["Vector"])
    brick.offset = 0.5
    brick.squash_frequency = 1
    brick.inputs["Color1"].default_value = (*hexc("#D1AC81"), 1)
    brick.inputs["Color2"].default_value = (*hexc("#C49D71"), 1)
    brick.inputs["Mortar"].default_value = (*hexc("#A87E55"), 1)
    brick.inputs["Scale"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.008
    brick.inputs["Brick Width"].default_value = 1.6
    brick.inputs["Row Height"].default_value = 0.28
    k.L.new(brick.outputs["Color"], k.N["Principled BSDF"].inputs["Base Color"])
    return m


def flat_plane(name, w, h, normal_axis, mats, col, loc, uv_v0=0.0, parent=None, flip_u=False):
    """A single quad with UVs. normal_axis: '-y' (faces -Y) or '+x' (faces +X)."""
    bm = bmesh.new()
    if normal_axis == "-y":
        pts = ((-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2))
    else:  # '+x' : u runs along -Y so the image reads correctly from inside the room
        pts = ((0, w / 2, -h / 2), (0, -w / 2, -h / 2), (0, -w / 2, h / 2), (0, w / 2, h / 2))
    face = bm.faces.new([bm.verts.new(p) for p in pts])
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, co in zip(face.loops, ((0, uv_v0), (1, uv_v0), (1, 1), (0, 1))):
        loop[uv].uv = (1 - co[0], co[1]) if flip_u else co
    bm.normal_update()
    want = {"-y": (1, -1), "+x": (0, 1)}[normal_axis]
    if face.normal[want[0]] * want[1] < 0:
        face.normal_flip()
    return obj_from_bm(name, bm, mats, col, smooth=False, loc=loc, parent=parent)


# ------------------------------------------------------------------ shell

def shell(col):
    box("Floor", (6.15, 6.15, 0.04), (-0.075, 0.075, -0.02), M["floor"], col)
    box("FloorSlab", (6.15, 6.15, 0.28), (-0.075, 0.075, -0.18), M["wall_edge"], col)

    box("BackWall", (6.3, T, H), (0, 3 + T / 2, H / 2), M["wall"], col)

    x = -3 - T / 2
    y0, y1 = WIN_Y
    z0, z1 = WIN_Z
    # one seamless slab with a hole for the window, running on into the back wall so the
    # corner has no gap either
    ys, zs = (-3.0, y0, y1, 3 + T / 2), (0, z0, z1, H)
    bm = bmesh.new()
    v = {(s, i, k): bm.verts.new((x + s * T / 2, ys[i], zs[k]))
         for s in (-1, 1) for i in range(4) for k in range(4)}
    solid = {(i, k) for i in range(3) for k in range(3)} - {(1, 1)}
    for i, k in solid:
        ring = ((i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1))
        bm.faces.new([v[1, *c] for c in ring])
        bm.faces.new([v[-1, *c] for c in reversed(ring)])
        for (a, b), beside in zip(zip(ring, ring[1:] + ring[:1]),
                                  ((i, k - 1), (i + 1, k), (i, k + 1), (i - 1, k))):
            if beside not in solid:
                bm.faces.new((v[1, *b], v[1, *a], v[-1, *a], v[-1, *b]))
    obj_from_bm("LeftWall", bm, [M["wall"]], col)

    box("Baseboard_back", (6.0, 0.03, 0.1), (0, 2.985, 0.05), M["white"], col)
    box("Baseboard_left", (0.03, 6.0, 0.1), (-2.985, 0, 0.05), M["white"], col)


DOOR_Y = (-2.55, -1.65)
DOOR_H = 2.1


def enclosure(col):
    """Right wall (with the door), front wall and ceiling: no void from any orbit angle."""
    y0, y1 = DOOR_Y
    x = 3 + T / 2
    bm = bmesh.new()
    bm_box(bm, (T, y0 + 3.15, H), (x, (y0 - 3.15) / 2, H / 2))
    bm_box(bm, (T, 3.15 - y1, H), (x, (y1 + 3.15) / 2, H / 2))
    bm_box(bm, (T, y1 - y0, H - DOOR_H), (x, (y0 + y1) / 2, (H + DOOR_H) / 2))
    obj_from_bm("RightWall", bm, [M["wall"]], col)
    bm = bmesh.new()
    bm_box(bm, (0.04, y1 - y0 - 0.02, DOOR_H - 0.01), (x - 0.02, (y0 + y1) / 2, DOOR_H / 2),
           mi=0)
    bm_cyl(bm, 0.025, 0.06, (x - 0.07, y1 - 0.12, 1.0), (0, R(90), 0), segs=16, mi=1)
    bm_box(bm, (0.03, y1 - y0 + 0.16, 0.08), (x - T / 2 - 0.01, (y0 + y1) / 2, DOOR_H), mi=2)
    for yy in (y0 - 0.04, y1 + 0.04):
        bm_box(bm, (0.03, 0.08, DOOR_H), (x - T / 2 - 0.01, yy, DOOR_H / 2), mi=2)
    obj_from_bm("Door", bm, [M["oak"], M["silver"], M["white"]], col)
    box("FrontWall", (6.3, T, H), (0, -3 - T / 2, H / 2), M["wall"], col)
    box("Baseboard_right", (0.03, 6.0, 0.1), (2.985, 0, 0.05), M["white"], col)
    box("Ceiling", (6.3, 6.3, 0.1), (0, 0, H + 0.05), M["white"], col)


def venetian_blind(col, y0, y1):
    """Hangs between the window jambs. Every slat is its own object so the site can move it."""
    yc, w = (y0 + y1) / 2, y1 - y0 - 0.012
    root = empty("Blinds", (0, 0, 0), col=col)
    bm = bmesh.new()
    bm_box(bm, (0.034, w, 0.029), (blinds.X, yc, blinds.TOP + 0.0145), mi=0)
    cy = y1 - 0.03                                                             # pull cord
    bm_cyl(bm, 0.0022, 0.42, (blinds.X + 0.027, cy, blinds.TOP - 0.2), segs=6, mi=1)
    bm_cyl(bm, 0.009, 0.035, (blinds.X + 0.027, cy, blinds.TOP - 0.425), segs=10, r2=0.004,
           mi=2)
    obj_from_bm("BlindHead", bm, [M["white"], M["oat"], M["oak"]], col, parent=root)
    for i in range(blinds.SLATS):
        box(f"BlindSlat_{i}", (0.034, w, 0.0018), (blinds.X, yc, blinds.hang_z(i)), M["slat"],
            col, parent=root)
    box("BlindRail", (0.034, w, 0.012), (blinds.X, yc, blinds.BOTTOM), M["white"], col,
        parent=root)
    drop = blinds.TOP - blinds.BOTTOM
    bm = bmesh.new()
    for ty in (y0 + 0.14, yc, y1 - 0.14):
        bm_box(bm, (0.0015, 0.008, drop), (0.0178, ty, -drop / 2))
    obj_from_bm("BlindTapes", bm, [M["oat"]], col, smooth=False,
                loc=(blinds.X, 0, blinds.TOP), parent=root)


def window(col):
    """Low sliding HDB window on the left wall, grille outside."""
    y0, y1 = WIN_Y
    z0, z1 = WIN_Z
    x = -3 - T / 2
    yc, zc = (y0 + y1) / 2, (z0 + z1) / 2
    f = 0.06
    bm = bmesh.new()
    bm_box(bm, (T + 0.02, f, z1 - z0), (x, y0 + f / 2, zc))
    bm_box(bm, (T + 0.02, f, z1 - z0), (x, y1 - f / 2, zc))
    # rails fit between the jambs: overlapping coplanar faces bake black
    bm_box(bm, (T + 0.02, y1 - y0 - 2 * f, f), (x, yc, z1 - f / 2))
    bm_box(bm, (T + 0.02, y1 - y0 - 2 * f, f), (x, yc, z0 + f / 2))
    # two sliding panes, overlapping in the middle
    bm_box(bm, (0.035, 0.05, z1 - z0 - 0.1), (x - 0.02, yc - 0.02, zc))
    bm_box(bm, (0.035, 0.05, z1 - z0 - 0.1), (x + 0.02, yc + 0.02, zc))
    bm_box(bm, (0.14, y1 - y0 + 0.16, 0.035), (-2.95, yc, z0 - 0.02))           # inside sill
    for i in range(1, 7):                                                      # grille
        gy = y0 + (y1 - y0) * i / 7
        bm_box(bm, (0.016, 0.016, z1 - z0), (x - 0.08, gy, zc))
    bm_box(bm, (0.016, y1 - y0, 0.016), (x - 0.08, yc, zc))
    obj_from_bm("WindowFrame", bm, [M["white"]], col)

    venetian_blind(col, y0 + f, y1 - f)

    # the Singapore view: an emissive picture just outside the window
    img_path = os.path.join(HERE, "textures", "sg_view.png")
    vm = bpy.data.materials.new("sg_view")
    vm.use_nodes = True
    nt = vm.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.0
    if os.path.exists(img_path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(img_path)
        nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = (*hexc("#9CC8EE"), 1)
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    ob = flat_plane("WindowView", 2.6, 1.6, "+x", [vm], col, (-3.5, yc, zc + 0.1), uv_v0=0.12)
    ob.visible_shadow = False


# ------------------------------------------------------------------ desk corner

def desk(col):
    x0, x1, y0, y1 = DESK
    cx = (x0 + x1) / 2
    bm = bmesh.new()
    bm_box(bm, (x1 - x0, y1 - y0, 0.04), (cx, (y0 + y1) / 2, DESK_TOP - 0.02))
    # panel legs + modesty panel + drawer under the right side
    for lx in (x0 + 0.02, x1 - 0.02):
        bm_box(bm, (0.035, y1 - y0 - 0.04, DESK_TOP - 0.04), (lx, (y0 + y1) / 2,
                                                             (DESK_TOP - 0.04) / 2))
    bm_box(bm, (x1 - x0 - 0.06, 0.02, 0.35), (cx, y1 - 0.06, DESK_TOP - 0.22))
    bm_box(bm, (0.45, y1 - y0 - 0.06, 0.15), (x1 - 0.26, (y0 + y1) / 2, DESK_TOP - 0.115))
    # hutch
    hy = y1 - HUTCH_D / 2
    for hx in (x0 + 0.015, -2.45, -1.92, x1 - 0.015):
        tall = hx in (x0 + 0.015, x1 - 0.015)
        hh = (HUTCH_TOP - DESK_TOP) if tall else (1.13 - DESK_TOP)
        bm_box(bm, (0.025, HUTCH_D, hh), (hx, hy, DESK_TOP + hh / 2))
    bm_box(bm, (x1 - x0, HUTCH_D + 0.02, 0.03), (cx, hy - 0.01, HUTCH_TOP))
    bm_box(bm, (0.52, HUTCH_D, 0.025), ((x0 - 2.45) / 2, hy, 1.13))
    bm_box(bm, (0.47, HUTCH_D, 0.025), ((x1 - 1.92) / 2, hy, 1.13))
    bm_box(bm, (x1 - x0, 0.015, HUTCH_TOP - DESK_TOP), (cx, y1 - 0.0075,
                                                       (HUTCH_TOP + DESK_TOP) / 2))
    obj_from_bm("Desk", bm, [M["deskwhite"]], col)
    box("DeskDrawerHandle", (0.16, 0.02, 0.018), (x1 - 0.26, y0 - 0.005, DESK_TOP - 0.115),
        M["oak"], col)

    swivel_chair(col, (-2.3, 1.95), -28)
    laptop(col)
    notebook(col)
    kopi_peng(col)
    digital_clock(col)
    windowsill_plants(col)
    kobo(col)

    speaker(col)
    desk_fan(col)

    # hutch contents
    bm = bmesh.new()
    xx = -2.42
    i = 0
    while xx < -2.22:
        t = random.uniform(0.03, 0.05)
        hgt = random.uniform(0.13, 0.18)
        bm_box(bm, (t, 0.17, hgt), (xx + t / 2, 2.86, HUTCH_TOP + 0.015 + hgt / 2), mi=i)
        xx += t + 0.004
        i += 1
    obj_from_bm("HutchBooks", bm, M["books"][:i], col)
    bm = bmesh.new()
    for j, (w, t) in enumerate(((0.15, 0.03), (0.14, 0.025))):
        z = 1.1425 + (0.03 if j else 0)
        bm_box(bm, (w, 0.12, t), (-1.56, 2.87, z + t / 2), rot=(0, 0, R(random.uniform(-8, 8))),
               mi=j)
    obj_from_bm("ShelfBooks", bm, M["books"][4:6], col)
    dog_photo(col)
    tiny_plant(col, "HutchCactus", (-2.72, 2.85, HUTCH_TOP + 0.015), "cactus", M["pot"])
    tiny_plant(col, "CubbySucculent", (-2.82, 2.88, 1.1425), "succulent", M["potcream"],
               r=0.032)
    craft_corner(col)


def image_mat(name, filenames, rough=0.5):
    """Principled material using the first texture in filenames that exists."""
    m = mat(name, "#808080", rough)
    for fn in filenames:
        path = os.path.join(HERE, "textures", fn)
        if os.path.exists(path):
            tex = m.node_tree.nodes.new("ShaderNodeTexImage")
            tex.image = bpy.data.images.load(path)
            # by name: when baking, the default UV map is the atlas one
            uv = m.node_tree.nodes.new("ShaderNodeUVMap")
            uv.uv_map = "UVMap"
            m.node_tree.links.new(uv.outputs["UV"], tex.inputs["Vector"])
            m.node_tree.links.new(tex.outputs["Color"],
                                  m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
            break
    return m


def yarn_mat(name, color):
    """Yarn: fine diagonal strands as a bump."""
    m = mat(name, color, 0.95)
    k = NodeKit(m.node_tree)
    _, _, _, vec = k.coords("Object")
    wave = k.N.new("ShaderNodeTexWave")
    wave.inputs["Scale"].default_value = 90
    wave.inputs["Distortion"].default_value = 6
    k.L.new(vec, wave.inputs["Vector"])
    bump = k.N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    k.L.new(wave.outputs["Fac"], bump.inputs["Height"])
    k.L.new(bump.outputs["Normal"], k.N["Principled BSDF"].inputs["Normal"])
    return m


def craft_corner(col):
    """Art + crochet supplies on the hutch top, right of the books."""
    top = HUTCH_TOP + 0.015
    yarns = [yarn_mat("yarn_pink", "#E7A3B5"), yarn_mat("yarn_sage", "#A9C49E"),
             yarn_mat("yarn_cream", "#EFE4D0"), yarn_mat("yarn_blue", "#9DBCE0")]
    # pencil + brush cup
    bm = bmesh.new()
    bm_cyl(bm, 0.032, 0.085, (0, 0, 0.0425), segs=24, mi=0)
    rnd = random.Random(11)
    for i, m_i in enumerate((1, 2, 3, 1, 4, 2)):
        a = i / 6 * math.tau
        tilt = R(rnd.uniform(6, 14))
        ln = rnd.uniform(0.15, 0.19)
        bm_cyl(bm, 0.0045, ln, (math.cos(a) * 0.013, math.sin(a) * 0.013, ln / 2 + 0.01),
               (tilt * math.sin(a), -tilt * math.cos(a), 0), segs=6, mi=m_i)
    obj_from_bm("PencilCup", bm, [M["potcream"], M["oak"], M["charcoal"], M["rose"],
                                  M["blue_deep"]], col, loc=(-2.14, 2.87, top))
    # yarn basket with three balls and a crochet hook
    basket = mat("basket", "#C9A579", 0.9)
    bm = bmesh.new()
    bm_cyl(bm, 0.085, 0.07, (0, 0, 0.035), segs=32, mi=0)
    bm_cyl(bm, 0.088, 0.012, (0, 0, 0.068), segs=32, mi=0)
    for i, (dx, dy, dz) in enumerate(((-0.035, 0.015, 0.095), (0.035, 0.02, 0.09),
                                      (0.0, -0.03, 0.1))):
        bm_sphere(bm, 0.042, (dx, dy, dz), subdiv=3, mi=1 + i)
    bm_cyl(bm, 0.003, 0.15, (0.02, -0.01, 0.16), (R(25), R(18), 0), segs=8, mi=4)
    bm_sphere(bm, 0.0045, (0.044, -0.042, 0.228), subdiv=1, mi=4)
    obj_from_bm("YarnBasket", bm, [basket, yarns[0], yarns[1], yarns[2],
                                   mat("crochet_hook", "#7FA8D9", 0.3, 0.7)], col,
                loc=(-1.86, 2.86, top))
    # a loose ball of yarn with its strand hanging over the front edge
    bm = bmesh.new()
    bc = (-1.6, 2.82, top + 0.038)
    bm_sphere(bm, 0.038, bc, subdiv=3, mi=0)
    edge_y = DESK[3] - HUTCH_D - 0.02
    pts = [(bc[0] - 0.01, bc[1] - 0.035, top + 0.004), (-1.62, 2.76, top + 0.003),
           (-1.63, edge_y + 0.01, top + 0.002), (-1.635, edge_y - 0.004, top - 0.012),
           (-1.64, edge_y - 0.006, top - 0.06), (-1.638, edge_y - 0.004, top - 0.11),
           (-1.63, edge_y - 0.002, top - 0.15)]
    for a_, b_ in zip(pts, pts[1:]):
        bm_segment(bm, a_, b_, 0.0025, mi=0, segs=6, stretch=1.08)
    obj_from_bm("YarnBall", bm, [yarns[3]], col)


def dog_photo(col):
    """Framed photo of the dog standing in the right cubby."""
    root = empty("DogPhoto", (-1.76, 2.9, 1.1425 + 0.0125), (R(-9), 0, R(14)), col)
    box("DogPhotoFrame", (0.19, 0.014, 0.14), (0, 0, 0.07), M["oak"], col, parent=root)
    box("DogPhotoMat", (0.17, 0.002, 0.12), (0, -0.0075, 0.07), M["paper"], col, parent=root)
    flat_plane("DogPhotoPrint", 0.147, 0.098, "-y",
               [image_mat("dog_photo", ["dog_photo.jpg", "dog_photo_placeholder.png"], 0.35)],
               col, (0, -0.0088, 0.072), parent=root)
    # strut at the back
    box("DogPhotoStrut", (0.03, 0.006, 0.11), (0, 0.03, 0.05), M["oak"], col,
        rot=(R(25), 0, 0), parent=root)


def easter_eggs(col):
    """The "chope" tissue packet reserving the chair: a soft flat pack in a clear sleeve, with
    one sheet pulled up through the slit behind its label."""
    chair = bpy.data.objects["SwivelChair"]
    L, W, TH = 0.066, 0.041, 0.021      # half length, half width, thickness

    def top_z(u, v):
        """Height of the soft top surface at u, v in -1..1."""
        base = max(0.0, (1 - abs(u) ** 10) * (1 - abs(v) ** 8)) ** 0.45
        sag = 0.0012 * (u * u + v * v)
        crinkle = 0.0004 * math.sin(v * 13 + u * 5) * abs(u) ** 2
        return TH * (0.5 + 0.5 * base) + (crinkle - sag) * base

    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    nu, nv = 44, 28
    # rows bunch up towards the edges, where the surface turns over
    grid_u = [math.sin((i / nu - 0.5) * math.pi) for i in range(nu + 1)]
    grid_v = [math.sin((j / nv - 0.5) * math.pi) for j in range(nv + 1)]
    top, bot, coord = {}, {}, {}
    for i, u in enumerate(grid_u):
        for j, v in enumerate(grid_v):
            z = top_z(u, v)
            top[i, j] = bm.verts.new((u * L, v * W, z))
            rim = i in (0, nu) or j in (0, nv)
            bot[i, j] = top[i, j] if rim else bm.verts.new((u * L, v * W, TH - z))
            coord[top[i, j]] = coord[bot[i, j]] = ((u + 1) / 2, (v + 1) / 2)
    for i in range(nu):
        for j in range(nv):
            ring = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
            for f in (bm.faces.new([top[k] for k in ring]),
                      bm.faces.new([bot[k] for k in reversed(ring)])):
                for loop in f.loops:
                    loop[uv].uv = coord[loop.vert]
    # the clear sleeve sticks out past the paper at both ends, pressed flat and a bit wavy
    for s in (-1, 1):
        n = 16
        rows = []
        for x, dz in ((L - 0.002, 0.0006), (L + 0.007, 0.0004)):
            rows.append([[bm.verts.new((s * x, (k / n * 2 - 1) * W * 0.97,
                                        TH / 2 + 0.0009 * math.sin(k * 1.3 + s) + side * dz))
                          for k in range(n + 1)] for side in (-1, 1)])
        (in_lo, in_hi), (out_lo, out_hi) = rows
        for k in range(n):
            quads = [(in_hi[k], out_hi[k], out_hi[k + 1], in_hi[k + 1]),
                     (in_lo[k + 1], out_lo[k + 1], out_lo[k], in_lo[k]),
                     (out_hi[k], out_lo[k], out_lo[k + 1], out_hi[k + 1])]
            for q in quads:
                bm.faces.new(q if s > 0 else q[::-1]).material_index = 1
    packet = obj_from_bm("EggChopeTissue", bm,
                         [image_mat("tissue_wrap", ["tissue_wrap.png"], 0.4),
                          mat("tissue_sleeve", "#F3E4E8", 0.3)],
                         col, loc=(0.03, 0.02, 0.525), rot=(0, 0, R(58)), parent=chair)

    # one big sheet: pinched at the slit, opening into broad folds with two loose corners
    bm = bmesh.new()
    ns, nr = 64, 24
    slit_v = 0.22
    base = top_z(0, slit_v) - 0.002
    for y0, lean, hgt, wide, phase in ((0.0, 0.012, 0.060, 0.036, 0.0),
                                       (0.004, 0.022, 0.044, 0.030, 2.1)):
        g = {}
        for i in range(ns + 1):
            for j in range(nr + 1):
                s, r = i / ns * 2 - 1, j / nr
                fold = math.sin(s * 4.2 + 0.6 + phase) + 0.3 * math.sin(s * 11 + phase)
                # corners reach up on the left and flop outwards on the right
                rise = hgt * (0.8 + 0.16 * math.cos(s * 5.2 + 1.1 + phase) - 0.10 * s)
                flop = 0.010 * max(0.0, abs(s) - 0.55) / 0.45 * r ** 3
                g[i, j] = bm.verts.new((s * (0.019 + (wide - 0.019) * r ** 0.8),
                                        slit_v * W + y0 + lean * r ** 1.6
                                        + 0.0075 * fold * r ** 0.8 - flop,
                                        base + rise * r - flop * 0.9))
        for i in range(ns):
            for j in range(nr):
                bm.faces.new((g[i, j], g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
    sheets = obj_from_bm("TissueSheets", bm, [mat("tissue_white", "#FFFFFF", 1.0)], col,
                         parent=packet)
    md = sheets.modifiers.new("Thickness", "SOLIDIFY")
    md.thickness = 0.0008


def swivel_chair(col, xy, rz):
    root = empty("SwivelChair", (xy[0], xy[1], 0), (0, 0, R(rz)), col)
    root.scale = (0.9, 0.9, 0.9)
    bm = bmesh.new()
    for i in range(5):
        a = i / 5 * math.tau + R(18)
        bm_box(bm, (0.28, 0.045, 0.03), (math.cos(a) * 0.14, math.sin(a) * 0.14, 0.075),
               rot=(0, 0, a), mi=0)
        bm_sphere(bm, 0.028, (math.cos(a) * 0.28, math.sin(a) * 0.28, 0.03), subdiv=2, mi=1)
    bm_cyl(bm, 0.05, 0.06, (0, 0, 0.08), segs=24, mi=0)
    bm_cyl(bm, 0.024, 0.3, (0, 0, 0.25), segs=16, mi=2)
    bm_box(bm, (0.2, 0.2, 0.04), (0, 0, 0.415), mi=0)
    bm_box(bm, (0.05, 0.03, 0.32), (0, -0.25, 0.6), rot=(R(-8), 0, 0), mi=0)
    obj_from_bm("ChairBase", bm, [M["chair_base"], M["charcoal"], M["silver"]], col,
                parent=root)
    box("ChairSeat", (0.5, 0.48, 0.09), (0, 0.01, 0.48), M["chair_fabric"], col, bevel=0.04,
        parent=root)
    box("ChairBack", (0.46, 0.07, 0.34), (0, -0.27, 0.82), M["chair_fabric"], col, bevel=0.035,
        rot=(R(-9), 0, 0), parent=root)


def laptop(col):
    root = empty("Laptop", (-2.2, 2.51, DESK_TOP), (0, 0, R(12)), col)
    root.scale = (1.2, 1.2, 1.2)
    bm = bmesh.new()
    bm_box(bm, (0.34, 0.24, 0.016), (0, 0, 0.008), mi=0)
    bm_box(bm, (0.3, 0.11, 0.002), (0, 0.035, 0.0165), mi=1)
    bm_box(bm, (0.1, 0.065, 0.001), (0, -0.075, 0.0162), mi=1)
    obj_from_bm("LaptopBase", bm, [M["laptop_black"], M["keys"]], col, parent=root)
    lid = empty("LaptopHinge", (0, 0.12, 0.016), (R(-14), 0, 0), col, parent=root)
    box("LaptopLid", (0.34, 0.01, 0.23), (0, 0.005, 0.115), M["laptop_black"], col, parent=lid)
    box("LaptopBezel", (0.33, 0.001, 0.22), (0, -0.0005, 0.115), M["keys"], col,
        parent=lid)
    # The page plane: website maps the projects page here. Faces -Y (towards the chair).
    flat_plane("LaptopScreen", 0.32, 0.2, "-y", [M["screen"]], col, (0, -0.0015, 0.118),
               parent=lid)


def notebook(col):
    root = empty("BlogNotebook", (-1.8, 2.45, DESK_TOP), (0, 0, R(-10)), col)
    bm = bmesh.new()
    bm_box(bm, (0.21, 0.28, 0.006), (0, 0, 0.003), mi=0)
    bm_box(bm, (0.2, 0.27, 0.022), (0.004, 0, 0.017), mi=1)
    bm_box(bm, (0.21, 0.28, 0.006), (0, 0, 0.031), mi=0)
    bm_box(bm, (0.008, 0.28, 0.034), (-0.103, 0, 0.017), mi=0)
    bm_box(bm, (0.012, 0.286, 0.036), (0.075, 0, 0.017), mi=2)
    obj_from_bm("NotebookBody", bm, [M["rose"], M["paper"], M["charcoal"]], col,
                parent=root)
    box("NotebookRibbon", (0.012, 0.05, 0.002), (-0.04, -0.155, 0.02), M["sky"], col,
        parent=root)
    bm = bmesh.new()
    bm_cyl(bm, 0.006, 0.15, (0, 0, 0), (R(90), 0, 0), segs=12, mi=0)
    bm_cyl(bm, 0.006, 0.015, (0, -0.0825, 0), (R(90), 0, 0), segs=12, r2=0.001, mi=1)
    obj_from_bm("Pen", bm, [M["fanblue"], M["charcoal"]], col,
                loc=(-1.77, 2.44, DESK_TOP + 0.043), rot=(0, 0, R(-35)))


DIGITS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd",
          "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg"}


def digital_clock(col, text=" 430"):
    root = empty("DigitalClock", (-2.63, 2.84, 1.1425), (0, 0, R(18)), col)
    box("ClockBody", (0.17, 0.06, 0.08), (0, 0, 0.04), M["oak"], col, parent=root)
    box("ClockFace", (0.145, 0.004, 0.058), (0, -0.03, 0.04), M["charcoal"], col, parent=root)
    led = mat("clock_led", "#FFB36B", 0.5, emit="#FFB36B", strength=8)
    w, h, t = 0.02, 0.036, 0.004
    seg = {"a": (0, h / 2, True), "b": (w / 2, h / 4, False), "c": (w / 2, -h / 4, False),
           "d": (0, -h / 2, True), "e": (-w / 2, -h / 4, False), "f": (-w / 2, h / 4, False),
           "g": (0, 0, True)}
    bm = bmesh.new()
    for ch, dx in zip(text, (-0.05, -0.024, 0.024, 0.05)):
        for sname in DIGITS.get(ch, ""):
            sx, sz, horiz = seg[sname]
            size = (w, 0.002, t) if horiz else (t, 0.002, h / 2)
            bm_box(bm, size, (dx + sx, -0.0325, 0.04 + sz))
    for dz in (-0.008, 0.008):
        bm_box(bm, (t, 0.002, t), (0, -0.0325, 0.04 + dz))
    obj_from_bm("ClockDigits", bm, [led], col, smooth=False, parent=root)


def kopi_peng(col):
    """Iced kopi in a takeaway cup with a straw."""
    root = empty("KopiPeng", (-1.51, 2.36, DESK_TOP), col=col)
    cup = mat("cup_plastic", "#F4F7F8", 0.08)
    cup.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.3
    try:
        cup.surface_render_method = "BLENDED"
    except Exception:
        pass
    kopi = mat("kopi_milky", "#B07245", 0.25)
    ice = mat("ice", "#EAF4F8", 0.05)
    ice.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.7
    straw = mat("straw", "#E0413B", 0.4)
    bm = bmesh.new()
    bm_cyl(bm, 0.04, 0.005, (0, 0, 0.0025), segs=28)
    obj_from_bm("Coaster", bm, [M["cork"]], col, parent=root)
    bm = bmesh.new()
    bm_cyl(bm, 0.034, 0.105, (0, 0, 0.058), segs=28, r2=0.042)
    obj_from_bm("KopiLiquid", bm, [kopi], col, parent=root)
    bm = bmesh.new()
    for ix, iy, iz, r in ((0.012, 0.008, 0.105, 20), (-0.014, 0.004, 0.11, -15),
                          (0.0, -0.016, 0.104, 40)):
        bm_box(bm, (0.022, 0.022, 0.022), (ix, iy, iz), rot=(R(r), R(r / 2), R(r)))
    obj_from_bm("IceCubes", bm, [ice], col, parent=root)
    bm = bmesh.new()
    bm_cyl(bm, 0.036, 0.135, (0, 0, 0.0725), segs=28, r2=0.046, caps=False)
    bm_cyl(bm, 0.036, 0.002, (0, 0, 0.006), segs=28)
    obj_from_bm("KopiCup", bm, [cup], col, parent=root)
    bm = bmesh.new()
    bm_cyl(bm, 0.0045, 0.2, (0.012, 0, 0.12), (0, R(12), 0), segs=10)
    obj_from_bm("Straw", bm, [straw], col, parent=root)


def desk_fan(col):
    """Small desk fan. Animated on the website:
      FanHead   oscillates side to side about its local Z (Blender) / Y (three.js)
      FanBlades spin about their local Y (Blender) / Z (three.js), axis through the hub
    """
    body = mat("fan_body", "#F1EBDD", 0.45)
    guard_m = mat("fan_guard", "#E9E6DF", 0.3, 0.5)
    blade_m = mat("fan_blade", "#A9CFEA", 0.25)
    blade_m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.8
    try:
        blade_m.surface_render_method = "BLENDED"
    except Exception:
        pass

    root = empty("DeskFan", (-2.8, 2.52, DESK_TOP), (0, 0, R(38)), col)
    bm = bmesh.new()
    bm_cyl(bm, 0.075, 0.022, (0, 0, 0.011), segs=40)
    bm_cyl(bm, 0.012, 0.17, (0, 0, 0.105), segs=16)
    bm_cyl(bm, 0.018, 0.02, (0, 0, 0.19), segs=16)
    obj_from_bm("FanBase", bm, [body], col, parent=root)

    # the head hangs in front of the pole, so the blades never pass through it
    F = -0.055
    head = empty("FanHead", (0, 0, 0.215), col=col, parent=root)
    bm = bmesh.new()
    bm_cyl(bm, 0.042, 0.075, (0, 0.06 + F, 0), (R(90), 0, 0), segs=32)          # motor housing
    bm_sphere(bm, 0.022, (0, 0, -0.04), subdiv=2)                     # neck joint
    bm_cyl(bm, 0.028, 0.01, (0, -0.04 + F, 0), (R(90), 0, 0), segs=24)          # front badge
    obj_from_bm("FanBody", bm, [body], col, parent=head)

    bm = bmesh.new()
    for y in (-0.035 + F, 0.028 + F):
        bm_ring(bm, (0, y, 0), 0.105, 0.0022, axis="y", segs=36)
        bm_ring(bm, (0, y, 0), 0.06, 0.0016, axis="y", segs=24)
        for i in range(12):
            a = i / 12 * math.tau
            bm_segment(bm, (math.cos(a) * 0.028, y, math.sin(a) * 0.028),
                       (math.cos(a) * 0.105, y, math.sin(a) * 0.105), 0.0013, segs=5)
    for i in range(8):
        a = i / 8 * math.tau
        bm_segment(bm, (math.cos(a) * 0.105, -0.035 + F, math.sin(a) * 0.105),
                   (math.cos(a) * 0.105, 0.028 + F, math.sin(a) * 0.105), 0.0018, segs=5)
    obj_from_bm("FanGuard", bm, [guard_m], col, parent=head)

    blades = empty("FanBlades", (0, -0.004 + F, 0), col=col, parent=head)
    bm = bmesh.new()
    bm_cyl(bm, 0.018, 0.026, (0, 0, 0), (R(90), 0, 0), segs=24, mi=0)
    for i in range(4):
        a = i / 4 * math.tau
        bm_sphere(bm, 0.05, (math.cos(a) * 0.048, 0, math.sin(a) * 0.048),
                  scale=(1.05, 0.1, 0.7), rot=(0, -a, 0), subdiv=3, mi=1)
    ob = obj_from_bm("FanBladeMesh", bm, [body, blade_m], col, parent=blades)
    # tilt each blade a little for pitch by shearing the whole blade set slightly
    ob.rotation_euler = (0, 0, R(8))


def speaker(col):
    """Small wood + fabric speaker in the right cubby. The site plays music on click."""
    root = empty("Speaker", (-1.69, 2.83, DESK_TOP), (0, 0, R(-8)), col)
    box("SpeakerBody", (0.2, 0.09, 0.12), (0, 0, 0.06), M["walnut"], col, parent=root)
    box("SpeakerGrille", (0.18, 0.004, 0.085), (0, -0.045, 0.055), M["grille"], col,
        parent=root)
    bm = bmesh.new()
    for i, dx in enumerate((-0.05, -0.02, 0.01)):
        bm_cyl(bm, 0.008, 0.01, (dx, 0.005, 0.124), segs=16, mi=1 if i == 0 else 0)
    bm_box(bm, (0.012, 0.004, 0.005), (0.07, -0.0455, 0.105), mi=2)
    obj_from_bm("SpeakerKnobs", bm, [M["silver"], M["silver"],
                                     mat("speaker_led", "#9BF0B0", emit="#9BF0B0", strength=8)],
                col, parent=root)


def tiny_plant(col, name, loc, kind, pot_mat, r=0.04, rz=0.0):
    rnd = random.Random(zlib.crc32(name.encode()))
    bm = bmesh.new()
    bm_cyl(bm, r, r * 1.5, (0, 0, r * 0.75), segs=24, r2=r * 0.82, mi=0)
    bm_cyl(bm, r * 0.88, 0.004, (0, 0, r * 1.48), segs=24, mi=1)
    top = r * 1.48
    if kind == "cactus":
        bm_sphere(bm, r * 0.62, (0, 0, top + r * 0.95), scale=(1, 1, 1.75), subdiv=3, mi=2)
        bm_sphere(bm, r * 0.3, (r * 0.55, 0, top + r * 0.95), scale=(1, 1, 1.5), subdiv=2, mi=2)
        bm_sphere(bm, r * 0.18, (0, 0, top + r * 2.0), subdiv=2, mi=4)
    elif kind == "succulent":
        for layer, (n, tilt, scale) in enumerate(((7, 55, 1.0), (5, 30, 0.75))):
            for i in range(n):
                a = i / n * math.tau + layer * 0.4
                bm_sphere(bm, r * 0.5 * scale, (math.cos(a) * r * 0.38 * scale,
                                                math.sin(a) * r * 0.38 * scale,
                                                top + r * (0.25 + layer * 0.22)),
                          scale=(1.0, 0.45, 0.3), rot=(0, -R(tilt), a), subdiv=2,
                          mi=2 + layer)
    elif kind == "snake":
        for i in range(6):
            a = i / 6 * math.tau + rnd.uniform(-0.3, 0.3)
            hgt = rnd.uniform(2.6, 3.6) * r
            bm_box(bm, (r * 0.28, r * 0.06, hgt), (math.cos(a) * r * 0.25,
                                                    math.sin(a) * r * 0.25, top + hgt / 2),
                   rot=(rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), a), mi=2 + i % 2)
    else:  # leafy
        for i in range(8):
            a = i / 8 * math.tau
            bm_sphere(bm, r * 0.5, (math.cos(a) * r * 0.45, math.sin(a) * r * 0.45,
                                    top + r * 0.45 + (i % 2) * r * 0.35),
                      scale=(1, 0.5, 1.3), rot=(R(30), 0, a), subdiv=2, mi=2 + i % 2)
    mats_ = [pot_mat, M["soil"], M["leaf"], M["leaf2"], M["rose"]]
    if kind == "succulent":
        mats_ = [pot_mat, M["soil"], mat("succ_a", "#8DB79A", 0.7), mat("succ_b", "#B5D3A4", 0.7),
                 M["rose"]]
    if kind == "cactus":
        mats_[4] = mat("cactus_flower", "#F28DB2", 0.6)
    obj_from_bm(name, bm, mats_, col, loc=loc, rot=(0, 0, R(rz)))


def windowsill_plants(col):
    sill_z = WIN_Z[0] - 0.0025
    for i, (y, kind, pm) in enumerate(((1.25, "succulent", M["potcream"]),
                                       (1.45, "cactus", M["potblue"]),
                                       (1.88, "leafy", M["pot"]))):
        tiny_plant(col, f"SillPlant_{i}", (-2.935, y, sill_z), kind, pm, r=0.032)


def kobo(col):
    """Black Kobo e-reader propped up on the windowsill, screen facing the room."""
    sill_z = WIN_Z[0] - 0.0025
    root = empty("Kobo", (-2.94, 1.66, sill_z + 0.002), (0, R(-12), 0), col)
    bm = bmesh.new()
    bm_box(bm, (0.009, 0.112, 0.155), (0, 0, 0.0775))
    obj_from_bm("KoboBody", bm, [mat("kobo_black", "#1C1C1E", 0.55)], col, parent=root)
    flat_plane("KoboScreen", 0.09, 0.12, "+x",
               [image_mat("kobo_screen", ["kobo_screen.png"], 0.85)], col,
               (0.0047, 0, 0.083), parent=root, flip_u=True)


def plant_stand(col):
    """Little two-tier wooden stand beside the desk, full of tiny plants."""
    root = empty("PlantStand", (-1.18, 2.72, 0), col=col)
    bm = bmesh.new()
    for dx in (-0.16, 0.16):
        for dy in (-0.13, 0.13):
            bm_box(bm, (0.025, 0.025, 0.72), (dx, dy, 0.36))
    for z in (0.32, 0.7):
        bm_box(bm, (0.38, 0.32, 0.022), (0, 0, z))
    obj_from_bm("PlantStandFrame", bm, [M["oak"]], col, parent=root)
    for name, off, kind, pm, r in (("StandSnake", (-0.08, 0.04, 0.711), "snake", M["potcream"], 0.045),
                                   ("StandSucculent", (0.1, -0.05, 0.711), "succulent", M["potpink"], 0.04),
                                   ("StandLeafy", (-0.06, -0.02, 0.331), "leafy", M["potblue"], 0.05),
                                   ("StandCactus", (0.1, 0.05, 0.331), "cactus", M["white"], 0.035)):
        tiny_plant(col, name, (root.location.x + off[0], root.location.y + off[1], off[2]),
                   kind, pm, r=r)


def pothos(col, loc):
    bm = bmesh.new()
    bm_cyl(bm, 0.06, 0.09, (0, 0, 0.045), segs=20, mi=0)
    for i in range(16):
        bm_sphere(bm, 0.03, (-0.02 + (i % 3) * 0.015, -0.07 - (i % 2) * 0.02,
                             0.07 - i * 0.04), scale=(1, 0.5, 0.8), subdiv=2, mi=1 + i % 2)
    obj_from_bm("Pothos", bm, [M["potcream"], M["leaf"], M["leaf2"]], col, loc=loc)


# ------------------------------------------------------------------ around the corner

def monstera(col, loc):
    bm = bmesh.new()
    bm_cyl(bm, 0.2, 0.4, (0, 0, 0.2), segs=32, r2=0.16, mi=0)
    bm_cyl(bm, 0.19, 0.01, (0, 0, 0.395), segs=32, mi=1)
    rnd = random.Random(11)
    for i in range(9):
        a = i / 9 * math.tau + rnd.uniform(-0.2, 0.2)
        hgt = rnd.uniform(0.75, 1.3)
        rr = rnd.uniform(0.18, 0.32)
        lx, ly = math.cos(a) * rr, math.sin(a) * rr
        sx, sy = lx * 0.5, ly * 0.5
        ln = math.sqrt(sx * sx + sy * sy + (hgt - 0.4) ** 2)
        tilt = math.atan2(math.hypot(lx, ly), hgt - 0.4)
        bm_cyl(bm, 0.008, ln, (sx, sy, (hgt + 0.4) / 2), (0, tilt, a), segs=6, mi=2)
        bm_sphere(bm, 0.17, (lx, ly, hgt), scale=(1.0, 0.75, 0.14),
                  rot=(0, R(-30) + rnd.uniform(-0.3, 0.3), a), subdiv=3, mi=2 + i % 2)
    obj_from_bm("Monstera", bm, [M["potcream"], M["soil"], M["leaf"], M["leaf2"]], col, loc=loc)


def workout(col):
    """Yoga mat under the window with dumbbells and a kettlebell."""
    mat_root = empty("YogaMat", (-2.848, 0.95, 0), (0, R(-8), 0), col)
    bm = bmesh.new()
    bm_cyl(bm, 0.065, 0.62, (0, 0, 0.31), segs=32, mi=0)                      # rolled mat
    bm_cyl(bm, 0.02, 0.0025, (0, 0, 0.621), segs=16, mi=1)                    # spiral core
    for z in (0.15, 0.47):
        bm_cyl(bm, 0.068, 0.025, (0, 0, z), segs=32, mi=2)                    # carry strap
    obj_from_bm("YogaMatBody", bm, [M["yoga"], mat("yoga_core", "#D9789A", 0.9),
                                    M["charcoal"]], col, parent=mat_root)
    box("YogaBlock", (0.23, 0.15, 0.08), (-2.62, 1.12, 0.04), M["cork"], col,
        rot=(0, 0, R(-20)))
    for i, (x, y, rz) in enumerate(((-2.52, 1.45, 70), (-2.375, 1.25, 85))):
        bm = bmesh.new()
        bm_cyl(bm, 0.017, 0.2, (0, 0, 0), (0, R(90), 0), segs=12, mi=1)
        for dx in (-0.13, 0.13):
            bm_cyl(bm, 0.065, 0.075, (dx, 0, 0), (0, R(90), 0), segs=6, mi=0)
        obj_from_bm(f"Dumbbell_{i}", bm, [M["iron"], M["silver"]], col,
                    loc=(x, y, 0.065), rot=(R(30), 0, R(rz)))




def corkboard(col):
    """On the left wall between the window and the corner, above the desk."""
    root = empty("Corkboard", (-2.985, 2.6, 1.3), (0, 0, R(90)), col)
    box("CorkFrame", (0.62, 0.02, 0.46), (0, 0, 0), M["white"], col, parent=root)
    box("CorkFace", (0.57, 0.024, 0.41), (0, 0, 0), M["cork"], col, parent=root)
    rnd = random.Random(5)
    cards = [(-0.17, 0.08, 0.14, 0.17, "paper"), (0.02, 0.09, 0.15, 0.12, "photo1"),
             (0.19, 0.05, 0.12, 0.15, "photo2"), (-0.08, -0.1, 0.17, 0.12, "photo3"),
             (0.15, -0.11, 0.13, 0.1, "note")]
    for i, (cx, cz, w, h, kind) in enumerate(cards):
        m = {"paper": M["paper"], "note": M["blush"], "photo1": M["sage"],
             "photo2": M["sky"], "photo3": M["rose"]}[kind]
        box(f"CorkCard_{i}", (w, 0.004, h), (cx, -0.014, cz), M["paper"], col,
            rot=(0, R(rnd.uniform(-6, 6)), 0), parent=root)
        if kind.startswith("photo"):
            box(f"CorkPhoto_{i}", (w - 0.03, 0.005, h - 0.04), (cx, -0.016, cz + 0.007), m,
                col, rot=(0, R(rnd.uniform(-6, 6)), 0), parent=root)
        bm = bmesh.new()
        bm_sphere(bm, 0.009, (cx, -0.02, cz + h / 2 - 0.02), subdiv=1)
        obj_from_bm(f"CorkPin_{i}", bm, [M["rose"] if i % 2 else M["fanblue"]], col,
                    parent=root)


def floating_shelf(col):
    """Small oak wall shelf beside the window: trailing plant, candle, ceramic cat."""
    top = 1.335
    box("FloatingShelf", (0.15, 0.44, 0.03), (-2.925, 2.42, top - 0.015), M["oak"], col)
    # trailing plant, vines spilling over the front edge
    bm = bmesh.new()
    pc = (-2.93, 2.27)
    bm_cyl(bm, 0.042, 0.065, (pc[0], pc[1], top + 0.0325), segs=24, r2=0.035, mi=0)
    bm_cyl(bm, 0.037, 0.004, (pc[0], pc[1], top + 0.064), segs=24, mi=1)
    rnd = random.Random(21)
    for i in range(7):
        a = rnd.uniform(-1.2, 1.2)
        bm_sphere(bm, 0.02, (pc[0] + math.cos(a) * 0.025, pc[1] + math.sin(a) * 0.03,
                             top + 0.08 + rnd.uniform(0, 0.02)), scale=(1, 0.55, 0.8),
                  rot=(R(30), 0, a), subdiv=2, mi=2 + i % 2)
    for v, (dy, drop) in enumerate(((-0.03, 0.2), (0.0, 0.27), (0.035, 0.15))):
        x, y, z = pc[0] + 0.03, pc[1] + dy, top + 0.06
        pts = [(x, y, z)]
        for k in range(10):
            t = (k + 1) / 10
            pts.append((-2.85 + 0.008 * math.sin(k + v), y + 0.01 * math.sin(k * 0.9 + v),
                        top + 0.04 - drop * t))
        for a_, b_ in zip(pts, pts[1:]):
            bm_segment(bm, a_, b_, 0.0018, mi=2, segs=5)
        for k, p in enumerate(pts[1:]):
            side = 1 if k % 2 else -1
            bm_sphere(bm, 0.012, (p[0] + 0.004, p[1] + side * 0.009, p[2]),
                      scale=(0.45, 1, 0.8), rot=(0, 0, side * R(25)), subdiv=2,
                      mi=2 + (k + v) % 2)
    obj_from_bm("ShelfTrailingPlant", bm, [M["potcream"], M["soil"], M["leaf"], M["leaf2"]],
                col)
    # candle in an amber jar
    bm = bmesh.new()
    bm_cyl(bm, 0.03, 0.06, (0, 0, 0.03), segs=24, mi=0)
    bm_cyl(bm, 0.027, 0.004, (0, 0, 0.05), segs=24, mi=1)
    bm_cyl(bm, 0.0015, 0.01, (0, 0, 0.057), segs=6, mi=2)
    bm_cyl(bm, 0.031, 0.012, (0, 0, -0.0), segs=24, mi=3)
    obj_from_bm("ShelfCandle", bm, [mat("amber_glass", "#B5793A", 0.2),
                                    mat("candle_wax", "#F4ECDD", 0.6), M["charcoal"], M["oak"]],
                col, loc=(-2.93, 2.42, top + 0.006))
    # little ceramic cat, sitting, looking into the room
    glaze = mat("ceramic_glaze", "#F7F3EC", 0.15)
    bm = bmesh.new()
    bm_sphere(bm, 0.032, (0, 0, 0.03), scale=(0.9, 0.85, 1.05), subdiv=3, mi=0)       # body
    bm_sphere(bm, 0.024, (0, -0.008, 0.075), subdiv=3, mi=0)                           # head
    for sx in (-1, 1):
        bm_cyl(bm, 0.009, 0.016, (sx * 0.013, -0.006, 0.098), (0, sx * R(18), 0), segs=8,
               r2=0.0005, mi=0)                                                        # ears
        bm_sphere(bm, 0.0035, (sx * 0.009, -0.03, 0.079), subdiv=1, mi=1)              # eyes
    bm_sphere(bm, 0.0028, (0, -0.032, 0.071), subdiv=1, mi=2)                          # nose
    bm_sphere(bm, 0.008, (0.022, 0.018, 0.012), scale=(1, 2.6, 0.8), rot=(0, 0, R(-35)),
              subdiv=2, mi=0)                                                          # tail
    obj_from_bm("ShelfCeramicCat", bm, [glaze, M["charcoal"], mat("cat_nose", "#E89AAA", 0.4)],
                col, loc=(-2.93, 2.57, top), rot=(0, 0, R(45)))


def fairy_lights(col):
    """Draped along the front edge of the hutch top."""
    x0, x1 = DESK[0] + 0.05, DESK[1] - 0.05
    pts = []
    n = 22
    for i in range(n):
        t = i / (n - 1)
        sag = abs(math.sin(t * math.pi * 3)) * 0.06
        pts.append((x0 + t * (x1 - x0), DESK[3] - HUTCH_D - 0.015, HUTCH_TOP - 0.02 - sag))
    bm = bmesh.new()
    for p in pts:
        bm_sphere(bm, 0.014, p, subdiv=1)
    obj_from_bm("FairyLights", bm, [M["fairy"]], col)
    wire = bmesh.new()
    for a_, b_ in zip(pts, pts[1:]):
        mid = [(a_[i] + b_[i]) / 2 for i in range(3)]
        d = [b_[i] - a_[i] for i in range(3)]
        ln = math.sqrt(sum(c * c for c in d))
        bm_cyl(wire, 0.002, ln, mid, (0, math.atan2(math.hypot(d[0], d[1]), d[2]),
                                      math.atan2(d[1], d[0])), segs=4)
    obj_from_bm("FairyWire", wire, [M["charcoal"]], col, smooth=False)
    point("FairyGlow", (-2.1, 2.5, 1.4), "#FFC269", 8, 0.6, col)


def elsewhere(col):
    """Things behind the opening camera, seen only when orbiting."""
    root = empty("Wardrobe", (2.68, 0.6, 0), (0, 0, R(90)), col=col)
    bm = bmesh.new()
    bm_box(bm, (1.2, 0.58, 2.05), (0, 0, 1.075), mi=0)
    bm_box(bm, (0.005, 0.005, 1.9), (0, -0.291, 1.08), mi=1)
    for x in (-0.04, 0.04):
        bm_box(bm, (0.015, 0.02, 0.22), (x, -0.3, 1.15), mi=1)
    obj_from_bm("WardrobeBody", bm, [M["white"], M["oak"]], col, parent=root)
    root = empty("RacePoster", (-2.99, -0.6, 1.6), col=col)
    box("PosterFrame", (0.025, 0.6, 0.8), (0, 0, 0), M["charcoal"], col, parent=root)
    box("PosterPaper", (0.03, 0.53, 0.73), (0.002, 0, 0), M["paper"], col, parent=root)
    bm = bmesh.new()
    bm_sphere(bm, 0.14, (0.02, 0.04, 0.1), scale=(0.1, 1, 1), subdiv=3, mi=0)
    for i in range(5):
        bm_box(bm, (0.01, 0.42 - i * 0.05, 0.03), (0.02, 0, -0.1 - i * 0.055), mi=1 + i % 2)
    obj_from_bm("PosterArt", bm, [M["rose"], M["sage"], M["sky"]], col, parent=root)


# ------------------------------------------------------------------ softening

SKIP_SOFTEN = {"LeftWall", "BackWall", "WindowView", "LaptopScreen", "ClockDigits", "FairyWire", "Floor", "FloorSlab",
               "FanGuard", "DogPhotoPrint", "DogPhotoMat", "YarnBall", "YarnBasket",
               "PencilCup", "KoboScreen", "EggChopeTissue", "TissueSheets",
               "ShelfTrailingPlant", "ShelfCeramicCat", "ShelfCandle"}


def soften():
    """Rounded edges everywhere for a soft, toy-like look."""
    bpy.context.view_layer.update()
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.name in SKIP_SOFTEN:
            continue
        dims = sorted(ob.dimensions)
        thin = dims[0]
        if thin < 0.003:
            continue
        md = ob.modifiers.get("Bevel") or add_bevel(ob, 0.0)
        target = 0.03 if thin > 0.5 else min(0.02, thin * 0.35)
        md.width = max(md.width, target)
        md.segments = 4
        md.use_clamp_overlap = True


# ------------------------------------------------------------------ lights + camera

def lighting(scene, col):
    # warm afternoon sun through the left window, landing on the floor by the desk
    sun("Sun", (0.8, 0.25, -0.6), "#FFD29E", 3.6, angle_deg=1.5, col=col)
    area("Fill", (0.6, -0.6, 2.8), (-2.4, 2.4, 0.6), "#FFE6CC", 108, size=3.0, col=col)
    area("WindowGlow", (-2.75, 1.35, 1.25), (0.0, 1.35, 0.9), "#CFE6FF", 28, size=1.2, col=col)
    w = bpy.data.worlds.new("Ambient")
    scene.world = w
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*hexc("#3A322C"), 1)
    bg.inputs["Strength"].default_value = 1.0


# Reference-site framing, scaled to this room: corner-relative offsets of its camera/target.
CORNER = (-3.0, 3.0)
CAMS = {
    "hero": ((CORNER[0] + 2.19, CORNER[1] - 2.58, 1.22), (CORNER[0] - 0.69, CORNER[1] + 0.08, 0.19)),
    "desk": ((-1.75, 1.55, 1.25), (-2.1, 2.65, 0.92)),
    "overview": ((2.5, -2.5, 2.6), (-2.0, 2.0, 0.6)),
}
FOV_Y = 45.0


def camera_vfov(name, loc, target, col):
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "VERTICAL"
    cd.angle_y = math.radians(FOV_Y)
    ob = bpy.data.objects.new(name, cd)
    col.objects.link(ob)
    ob.location = loc
    look_at(ob, target)
    bpy.context.scene.camera = ob
    return ob


def main():
    a = args()
    scene = reset()
    materials()
    room = collection("Room")
    encl = collection("Enclosure")
    desk_c = collection("Desk")
    furn = collection("Furniture")
    lights = collection("Lights")

    shell(room)
    enclosure(encl)
    window(room)
    desk(desk_c)
    floating_shelf(furn)
    plant_stand(furn)
    workout(furn)
    elsewhere(furn)
    easter_eggs(furn)
    soften()
    lighting(scene, lights)
    blinds.pose(float(a.get("blinds", 0)))

    cam = a.get("cam", "hero")
    if cam == "overview":
        for n in ("Ceiling", "FrontWall", "RightWall"):
            bpy.data.objects[n].hide_render = True
    loc, tgt = CAMS[cam]
    camera_vfov("Camera", loc, tgt, lights)
    eevee(scene, 1600, 900, samples=int(a.get("samples", 64)))

    if a.get("save"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(a["save"]))
    if a.get("render"):
        render(os.path.abspath(a["render"]))


main()
