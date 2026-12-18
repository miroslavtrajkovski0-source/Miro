"""Semi-realistic procedural sets (furnished rooms) built from primitives with real-world scale (metres).

Everything here is original geometry generated in code: no external assets needed.
"""
import math
import random

import bpy
from mathutils import Vector

from .scenes import hex_rgba


def _mat(name, color, rough=0.5, metal=0.0, emit=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = hex_rgba(color)
        b.inputs["Emission Strength"].default_value = emit
    return m


def wood_mat(name="wood", base="#8a5a35", dark="#5c3a1e", scale=6.0, planks=True):
    """Procedural wood: stretched noise grain, optional plank seams."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale * 0.08, scale)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 4.0
    nz.inputs["Detail"].default_value = 6.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = hex_rgba(dark)
    ramp.color_ramp.elements[1].color = hex_rgba(base)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    if planks:
        br = nt.nodes.new("ShaderNodeTexBrick")
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Mortar Size"].default_value = 0.004
        br.inputs["Brick Width"].default_value = 1.2
        br.inputs["Row Height"].default_value = 0.16
        br.offset = 0.37
        mp2 = nt.nodes.new("ShaderNodeMapping")
        nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"])
        nt.links.new(mp2.outputs["Vector"], br.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(br.outputs["Fac"], mix.inputs["Factor"])
        mix.inputs["A"].default_value = hex_rgba("#3a2410")
        nt.links.new(col, mix.inputs["B"])
        col = mix.outputs["Result"]
    nt.links.new(col, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    b.inputs["Coat Weight"].default_value = 0.2
    return m


def box(name, loc, size, mat, bevel=0.02, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        md = o.modifiers.new("bev", "BEVEL")
        md.width, md.segments = bevel, 3
        md.limit_method = "ANGLE"
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    return o


def cyl(name, loc, r, h, mat, verts=32, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    md = o.modifiers.new("bev", "BEVEL")
    md.width, md.segments, md.limit_method = min(0.01, r * 0.3), 2, "ANGLE"
    return o


def sphere(name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = scale
    for p in o.data.polygons:
        p.use_smooth = True
    o.data.materials.append(mat)
    return o


# ------------------------------------------------------------------ furniture

def sofa(loc=(0, 1.2, 0), color="#5b6c8f", width=2.1):
    fab = _mat("sofa_fabric", color, rough=0.9)
    x, y, z = loc
    box("sofa_base", (x, y, z + 0.22), (width, 0.9, 0.3), fab, 0.05)
    box("sofa_back", (x, y + 0.38, z + 0.6), (width, 0.2, 0.6), fab, 0.07)
    for sx in (-1, 1):
        box("sofa_arm", (x + sx * (width / 2 - 0.1), y, z + 0.45), (0.2, 0.9, 0.42), fab, 0.07)
    n = 2
    cw = (width - 0.4) / n
    for i in range(n):
        cx = x - (width - 0.4) / 2 + cw * (i + 0.5)
        box("cushion", (cx, y - 0.05, z + 0.43), (cw - 0.03, 0.72, 0.14), fab, 0.06)
        box("back_cushion", (cx, y + 0.24, z + 0.68), (cw - 0.05, 0.16, 0.42), fab, 0.07)
    pil = _mat("pillow", "#e9c46a", rough=0.9)
    box("pillow", (x - width / 2 + 0.38, y + 0.12, z + 0.66), (0.4, 0.14, 0.36), pil, 0.08, rot=(0.2, 0, 0.3))
    leg = _mat("leg", "#2b2b2b", rough=0.4)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("sofa_leg", (x + sx * (width / 2 - 0.08), y + sy * 0.35, z + 0.04), 0.025, 0.08, leg)


def coffee_table(loc=(0, 0.1, 0)):
    wd = wood_mat("table_wood", "#a0703f", "#6b4423", scale=3, planks=False)
    x, y, z = loc
    box("table_top", (x, y, z + 0.42), (1.1, 0.6, 0.05), wd, 0.012)
    blk = _mat("table_leg", "#222222", rough=0.35, metal=0.6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("table_leg", (x + sx * 0.5, y + sy * 0.25, z + 0.2), 0.018, 0.4, blk)
    # props on table
    mug = _mat("mug", "#e76f51", rough=0.3, coat=0.5)
    cyl("mug", (x + 0.3, y - 0.05, z + 0.49), 0.045, 0.1, mug)
    book = _mat("book", "#264653", rough=0.7)
    box("book", (x - 0.25, y + 0.05, z + 0.465), (0.3, 0.22, 0.04), book, 0.004, rot=(0, 0, 0.25))
    box("book2", (x - 0.24, y + 0.04, z + 0.5), (0.26, 0.2, 0.03), _mat("book2", "#e9c46a", 0.7), 0.004, rot=(0, 0, 0.1))
    gum = _mat("gum_pack", "#4cc9f0", rough=0.3, coat=0.6)
    box("gum_pack", (x + 0.05, y - 0.12, z + 0.455), (0.08, 0.05, 0.02), gum, 0.004, rot=(0, 0, -0.4))


def bookshelf(loc=(-2.4, 1.6, 0), rnd=None):
    rnd = rnd or random.Random(4)
    wd = wood_mat("shelf_wood", "#d9b48f", "#b08960", scale=4, planks=False)
    x, y, z = loc
    w, d, h = 1.0, 0.32, 2.0
    for sx in (-1, 1):
        box("shelf_side", (x + sx * w / 2, y, z + h / 2), (0.03, d, h), wd, 0.006)
    for i in range(5):
        box("shelf", (x, y, z + 0.02 + i * (h - 0.04) / 4), (w, d, 0.03), wd, 0.006)
    cols = ["#e63946", "#457b9d", "#2a9d8f", "#f4a261", "#264653", "#8338ec", "#ffb703", "#6d6875", "#e5e5e5"]
    for i in range(4):
        sz = z + 0.035 + i * (h - 0.04) / 4
        cx = x - w / 2 + 0.05
        while cx < x + w / 2 - 0.08:
            bw = rnd.uniform(0.025, 0.05)
            bh = rnd.uniform(0.2, 0.3)
            if rnd.random() < 0.12:
                cx += 0.12
                continue
            box("book", (cx + bw / 2, y, sz + bh / 2), (bw, d * 0.8, bh), _mat("bk", rnd.choice(cols), 0.7), 0.003,
                rot=(0, rnd.uniform(-0.05, 0.05), 0))
            cx += bw + 0.004
    plant(loc=(x + 0.3, y, z + h + 0.0), scale=0.5)


def plant(loc=(2.2, 1.3, 0), scale=1.0, seed=2):
    rnd = random.Random(seed)
    x, y, z = loc
    pot = _mat("pot", "#c96f4a", rough=0.6)
    cyl("pot", (x, y, z + 0.18 * scale), 0.17 * scale, 0.36 * scale, pot)
    soil = _mat("soil", "#3b2a1a", rough=1)
    cyl("soil", (x, y, z + 0.35 * scale), 0.15 * scale, 0.02 * scale, soil)
    leaf = _mat("leaf", "#2d6a4f", rough=0.5, coat=0.3)
    leaf2 = _mat("leaf2", "#40916c", rough=0.5, coat=0.3)
    for i in range(14):
        a = rnd.uniform(0, math.tau)
        tilt = rnd.uniform(0.3, 0.9)
        L = rnd.uniform(0.35, 0.6) * scale
        base = Vector((x, y, z + 0.35 * scale))
        dirv = Vector((math.cos(a) * math.sin(tilt), math.sin(a) * math.sin(tilt), math.cos(tilt)))
        c = base + dirv * L * 0.6
        o = sphere("leaf", tuple(c), (0.06 * scale, 0.018 * scale, L * 0.45), leaf if i % 2 else leaf2)
        o.rotation_euler = dirv.to_track_quat("Z", "Y").to_euler()


def floor_lamp(loc=(1.6, 1.5, 0)):
    x, y, z = loc
    metal = _mat("lamp_metal", "#1d1d1d", rough=0.3, metal=0.8)
    cyl("lamp_base", (x, y, z + 0.015), 0.16, 0.03, metal)
    cyl("lamp_pole", (x, y, z + 0.8), 0.012, 1.6, metal)
    shade = _mat("lamp_shade", "#fff1d6", rough=0.8, emit=6)
    bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=0.24, radius2=0.14, depth=0.3, location=(x, y, z + 1.65))
    o = bpy.context.object
    o.data.materials.append(shade)
    bpy.ops.object.light_add(type="POINT", location=(x, y, z + 1.55))
    L = bpy.context.object
    L.data.energy = 60
    L.data.color = (1.0, 0.85, 0.65)
    L.data.shadow_soft_size = 0.15


def rug(loc=(0, 0.2, 0.003)):
    m = bpy.data.materials.new("rug")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 3
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = hex_rgba("#d8cbb3")
    ramp.color_ramp.elements[1].color = hex_rgba("#b5838d")
    ramp.color_ramp.interpolation = "CONSTANT"
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 1.0
    box("rug", loc, (2.6, 1.8, 0.012), m, 0.004)


def frame(loc, size=(0.5, 0.04, 0.4), art="#e76f51"):
    x, y, z = loc
    box("frame", loc, size, _mat("frame_wood", "#1d1d1d", 0.4), 0.004)
    m = bpy.data.materials.new("art")
    m.use_nodes = True
    nt = m.node_tree
    g = nt.nodes.new("ShaderNodeTexGradient")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = hex_rgba(art)
    ramp.color_ramp.elements[1].color = hex_rgba("#264653")
    nt.links.new(g.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    box("art", (x, y - 0.021, z), (size[0] - 0.06, 0.002, size[2] - 0.06), m, 0)


def window(loc=(2.0, 2.04, 1.45), w=1.3, h=1.3):
    """Window in the back wall with a bright sky behind it and a sun lamp shining in."""
    x, y, z = loc
    white = _mat("win_frame", "#f1f1f1", 0.4)
    for sx in (-1, 0, 1):
        box("win_v", (x + sx * w / 2, y, z), (0.05, 0.1, h), white, 0.005)
    for sz in (-1, 0, 1):
        box("win_h", (x, y, z + sz * h / 2), (w, 0.1, 0.05), white, 0.005)
    sky = bpy.data.materials.new("sky")
    sky.use_nodes = True
    nt = sky.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = hex_rgba("#d8f0ff")
    ramp.color_ramp.elements[1].color = hex_rgba("#5fa8e8")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 2.5
    nt.links.new(em.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
    box("sky", (x, y + 1.5, z + 0.3), (w * 4, 0.02, h * 3), sky, 0)
    # a few distant tree blobs outside
    tree = _mat("tree_out", "#5c9e5c", 0.9)
    for tx, tz, r in ((-0.35, -0.35, 0.45), (0.2, -0.45, 0.4), (0.55, -0.3, 0.35)):
        sphere("tree_out", (x + tx, y + 1.3, z + tz), (r, 0.1, r * 0.9), tree)
    box("sill", (x, y - 0.08, z - h / 2 - 0.03), (w + 0.2, 0.2, 0.04), white, 0.008)
    bpy.ops.object.light_add(type="AREA", location=(x, y - 0.05, z))
    L = bpy.context.object
    L.data.shape, L.data.size, L.data.size_y = "RECTANGLE", w, h
    L.data.energy = 220
    L.data.color = (0.85, 0.93, 1.0)
    L.rotation_euler = (math.radians(-90), 0, 0)
    L.visible_camera = False


def _bump(m, scale=60.0, strength=0.12, kind="noise"):
    """Fine surface texture (fabric weave, wall plaster) so big flat areas don't look like plastic."""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tex = nt.nodes.new("ShaderNodeTexNoise" if kind == "noise" else "ShaderNodeTexWave")
    tex.inputs["Scale"].default_value = scale
    if kind == "noise":
        tex.inputs["Detail"].default_value = 6
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def extras(rnd):
    """Lived-in details: second pillow, throw blanket, curtains, wall clock, side table, slippers."""
    pil2 = _mat("pillow2", "#2a9d8f", rough=0.95)
    _bump(pil2, 120, 0.15)
    box("pillow2", (0.55, 1.57, 0.66), (0.38, 0.13, 0.34), pil2, 0.08, rot=(0.25, 0, -0.35))
    throw = _mat("throw", "#f4a261", rough=0.95)
    _bump(throw, 40, 0.3, kind="wave")
    box("throw", (-0.95, 1.5, 0.5), (0.5, 0.8, 0.025), throw, 0.012, rot=(0.15, 0.05, 0.08))
    box("throw_hang", (-0.95, 1.08, 0.36), (0.5, 0.025, 0.26), throw, 0.012, rot=(0.05, 0, 0.08))
    cur = _mat("curtain", "#c9d6df", rough=0.95)
    _bump(cur, 6, 0.6, kind="wave")
    for sx in (-1, 1):
        box("curtain", (2.0 + sx * 0.82, 2.02, 1.45), (0.32, 0.06, 2.1), cur, 0.02)
    cyl("clock", (0.75, 2.09, 2.15), 0.17, 0.035, _mat("clock_rim", "#2b2b2b", 0.35), rot=(math.pi / 2, 0, 0))
    cyl("clock_face", (0.75, 2.065, 2.15), 0.15, 0.01, _mat("clock_face", "#fbfbf8", 0.6), rot=(math.pi / 2, 0, 0))
    hand = _mat("clock_hand", "#222222", 0.4)
    box("clock_h1", (0.75, 2.055, 2.19), (0.012, 0.004, 0.09), hand, 0.001)
    box("clock_h2", (0.78, 2.055, 2.14), (0.012, 0.004, 0.11), hand, 0.001, rot=(0, -1.0, 0))
    wd = wood_mat("side_wood", "#8a5a35", "#5c3a1e", scale=3, planks=False)
    cyl("side_table", (1.05, 1.0, 0.5), 0.24, 0.03, wd)
    cyl("side_leg", (1.05, 1.0, 0.25), 0.025, 0.5, _mat("side_leg", "#222222", 0.35, metal=0.5))
    cyl("side_vase", (1.0, 1.02, 0.6), 0.05, 0.17, _mat("vase", "#e9c46a", 0.25, coat=0.6))
    for i, c in enumerate(("#7fb069", "#5a8f4e", "#9cc58a")):
        sphere("vase_leaf", (1.0 + 0.03 * (i - 1), 1.02, 0.73 + 0.02 * i), (0.05, 0.035, 0.06), _mat(f"vleaf{i}", c, 0.6))
    box("remote", (-0.55, 1.35, 0.505), (0.05, 0.17, 0.02), _mat("remote_m", "#1d1d1f", 0.35), 0.006, rot=(0, 0, 0.4))
    sl = _mat("slipper", "#6d597a", 0.95)
    for k, (sx, a) in enumerate(((-0.12, 0.2), (0.05, -0.15))):
        box("slipper", (0.4 + sx, 0.95 + 0.03 * k, 0.025), (0.1, 0.26, 0.05), sl, 0.03, rot=(0, 0, a))


def living_room(wall="#e9e1d4", accent_wall="#8fb3a3", seed=4):
    """Furnished living room. Back wall at y=2.1, left wall at x=-3; camera usually at -y looking +y."""
    wd = wood_mat("floor_wood", "#b07b4f", "#7a4e2d", scale=2.2)
    box("floor", (0, 0, -0.05), (8, 8, 0.1), wd, 0)
    wm = _mat("wall", wall, 0.9)
    wx, wz, ww, wh = 2.0, 1.45, 1.3, 1.3  # window opening
    box("wall_back_l", ((-4 + wx - ww / 2) / 2, 2.15, 1.5), (wx - ww / 2 + 4, 0.1, 3.2), wm, 0)
    box("wall_back_r", ((4 + wx + ww / 2) / 2, 2.15, 1.5), (4 - wx - ww / 2, 0.1, 3.2), wm, 0)
    box("wall_back_b", (wx, 2.15, (wz - wh / 2 - 0.1) / 2), (ww, 0.1, wz - wh / 2 + 0.1), wm, 0)
    box("wall_back_t", (wx, 2.15, (wz + wh / 2 + 3.1) / 2), (ww, 0.1, 3.1 - wz - wh / 2), wm, 0)
    box("wall_left", (-3.05, 0, 1.5), (0.1, 8, 3.2), _mat("wall_l", accent_wall, 0.9), 0)
    box("skirting", (0, 2.08, 0.05), (8, 0.04, 0.1), _mat("skirt", "#f5f5f5", 0.5), 0.005)
    window()
    sofa(loc=(-0.3, 1.45, 0))
    coffee_table(loc=(-0.3, 0.35, 0))
    rug(loc=(-0.3, 0.6, 0.006))
    bookshelf(loc=(-2.4, 1.85, 0), rnd=random.Random(seed))
    plant(loc=(1.1, 1.75, 0), scale=1.1)
    floor_lamp(loc=(-1.75, 1.7, 0))
    frame((-0.9, 2.09, 1.75), (0.6, 0.03, 0.45), "#e76f51")
    frame((-0.15, 2.09, 1.8), (0.4, 0.03, 0.55), "#2a9d8f")
    frame((-3.0, 0.6, 1.6), (0.03, 0.7, 0.5), "#f4a261")
    extras(random.Random(seed))
    _bump(wm, 25, 0.05)
    for m in bpy.data.materials:
        if m.name.startswith("sofa_fabric"):
            _bump(m, 140, 0.18)
    # soft fill so shadows are never pitch black
    w = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba("#fff4e6")
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    bpy.ops.object.light_add(type="AREA", location=(0.5, -2.5, 2.6))
    L = bpy.context.object
    L.data.energy, L.data.size = 260, 3
    L.rotation_euler = (math.radians(50), 0, 0)
    L.visible_camera = False
