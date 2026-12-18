"""Blender scene library: original rounded 'clay toy' 3D explainer look.

Runs inside Blender's Python (the `bpy` module). Each beat of an episode is
built from a small spec, e.g.
    {"type": "hero", "preset": "heart", "camera": "push_in", "label": "100,000"}
and rendered as a short camera move with a fast whip-in at the start.
"""
import math
import random

import bpy
from mathutils import Vector

# ---------------------------------------------------------------- helpers

def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, a)


_MATS = {}


def mat(color, rough=0.45, emit=0.0, alpha=1.0, glossy=False):
    key = (color, rough, emit, alpha, glossy)
    if key in _MATS and _MATS[key].name in bpy.data.materials:
        return _MATS[key]
    m = bpy.data.materials.new(f"m_{color}_{len(_MATS)}")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgba(color)
    b.inputs["Roughness"].default_value = 0.15 if glossy else rough
    # soft "clay" sheen
    b.inputs["Coat Weight"].default_value = 0.3 if glossy else 0.08
    if emit:
        b.inputs["Emission Color"].default_value = hex_rgba(color)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
    _MATS[key] = m
    return m


def smooth(obj, bevel=0.0, subsurf=0):
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
        if bevel:
            md = obj.modifiers.new("bev", "BEVEL")
            md.width = bevel
            md.segments = 3
        if subsurf:
            md = obj.modifiers.new("sub", "SUBSURF")
            md.levels = md.render_levels = subsurf
    return obj


def prim(kind, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), color="#ffffff", parent=None, **mk):
    ops = {
        "sphere": lambda: bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24),
        "cube": lambda: bpy.ops.mesh.primitive_cube_add(size=1),
        "cylinder": lambda: bpy.ops.mesh.primitive_cylinder_add(vertices=48, depth=1),
        "cone": lambda: bpy.ops.mesh.primitive_cone_add(vertices=48, depth=1),
        "torus": lambda: bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=24),
        "ico": lambda: bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1),
    }
    ops[kind]()
    o = bpy.context.object
    o.location, o.scale, o.rotation_euler = loc, scale, rot
    o.data.materials.append(mat(color, **mk))
    smooth(o, bevel=0.04 if kind in ("cube", "cylinder") else 0.0)
    if parent:
        o.parent = parent
    return o


def empty(name="grp", loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.collection.objects.link(o)
    return o


def blob(balls, color, parent=None, resolution=0.08):
    """Organic shape from metaballs: balls = [(x,y,z,radius), ...]."""
    mb = bpy.data.metaballs.new("blob")
    mb.resolution = mb.render_resolution = resolution
    for b in balls:
        x, y, z, r = b[:4]
        e = mb.elements.new()
        e.co, e.radius = (x, y, z), r
        if len(b) >= 7:  # ellipsoid: x,y,z,r,sx,sy,sz[,rot_y_degrees]
            e.type = "ELLIPSOID"
            e.size_x, e.size_y, e.size_z = b[4:7]
            if len(b) >= 8:
                from mathutils import Euler
                e.rotation = Euler((0, math.radians(b[7]), 0)).to_quaternion()
    o = bpy.data.objects.new("blob", mb)
    bpy.context.collection.objects.link(o)
    o.data.materials.append(mat(color))
    if parent:
        o.parent = parent
    return o


def text3d(body, loc=(0, 0, 0), size=1.0, color="#ffffff", parent=None, depth=0.12):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size, cu.extrude, cu.bevel_depth = size, depth, 0.02
    o = bpy.data.objects.new("txt", cu)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (math.radians(90), 0, 0)
    o.data.materials.append(mat(color, rough=0.3))
    if parent:
        o.parent = parent
    return o


def eyes(parent, z=0.35, y=-0.92, spread=0.28, size=0.17):
    for sx in (-1, 1):
        eye = empty("eye", (sx * spread, y, z))
        eye.parent = parent
        eye["blink"] = 1  # animated in animate_life()
        prim("sphere", (0, 0, 0), (size,) * 3, color="#ffffff", parent=eye, glossy=True)
        pupil = prim("sphere", (0, -size * 0.75, 0), (size * 0.5,) * 3, color="#111111", parent=eye, glossy=True)
        prim("sphere", (size * 0.15, -size * 1.05, size * 0.18), (size * 0.14,) * 3, color="#ffffff", parent=pupil.parent, emit=2)


def mouth(parent, y, z, width=0.22, mood="happy"):
    """Smile / frown / 'O' built from a smooth metaball arc."""
    if mood == "shock":
        prim("torus", (0, y, z), (0.09, 0.09, 0.12), rot=(math.radians(90), 0, 0), color="#6a040f", parent=parent)
        return
    curve = 0.09 if mood == "happy" else -0.07
    pts = []
    for i in range(11):
        u = i / 10 * 2 - 1
        pts.append((u * width, y, z - curve * (1 - u * u), 0.085))
    blob(pts, "#5a0a12", parent, resolution=0.025)


def cheeks(parent, y, z, spread):
    for sx in (-1, 1):
        prim("sphere", (sx * spread, y, z), (0.1, 0.03, 0.06), color="#ff6b8b", parent=parent, rough=0.9)


# ---------------------------------------------------------------- presets
# Every preset returns a root empty, roughly 2 units tall, centred on origin.

def p_planet(c):
    g = empty("planet")
    prim("sphere", scale=(1.2,) * 3, color=c.get("color", "#3a86ff"), parent=g)
    rnd = random.Random(3)
    for _ in range(7):
        v = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized() * 1.12
        prim("sphere", tuple(v), (0.35, 0.35, 0.18), color=c.get("color2", "#52b788"), parent=g).rotation_euler = v.to_track_quat("Z", "Y").to_euler()
    ring = prim("torus", rot=(math.radians(70), 0, 0.3), scale=(1.7, 1.7, 0.25), color="#ffd166", parent=g)
    if not c.get("ring", False):
        bpy.data.objects.remove(ring)
    return g


def p_heart(c):
    g = empty("heart")
    blob([(-0.45, 0, 0.1, 1.25, 0.62, 0.5, 1.1, -40), (0.45, 0, 0.1, 1.25, 0.62, 0.5, 1.1, 40)], c.get("color", "#e63946"), g)
    return g


def p_cell(c):
    g = empty("cell")
    prim("sphere", scale=(1.3, 1.3, 1.1), color=c.get("color", "#90e0ef"), parent=g, alpha=c.get("alpha", 1.0)).name = "shell"
    prim("sphere", (0.15, 0, 0.1), (0.5,) * 3, color="#7b2cbf", parent=g)
    rnd = random.Random(5)
    for _ in range(9):
        prim("sphere", (rnd.uniform(-0.8, 0.8), rnd.uniform(-0.8, 0.8), rnd.uniform(-0.6, 0.6)), (0.12, 0.08, 0.08), color="#f77f00", parent=g)
    return g


def p_bacteria(c):
    g = empty("bacteria")
    prim("sphere", scale=(0.55, 0.55, 1.1), rot=(0, math.radians(70), 0), color=c.get("color", "#80ed99"), parent=g)
    for i in range(10):
        a = i / 10 * math.tau
        prim("cylinder", (math.cos(a) * 0.9, math.sin(a) * 0.5, math.sin(a) * 0.3), (0.03, 0.03, 0.5),
             rot=(a, 1.2, 0), color="#57cc99", parent=g)
    eyes(g, z=0.15, y=-0.5, spread=0.2, size=0.12)
    return g


def p_coin(c):
    g = empty("coin")
    prim("cylinder", rot=(math.radians(90), 0, 0), scale=(1, 1, 0.18), color=c.get("color", "#ffc300"), parent=g, glossy=True)
    text3d(c.get("symbol", "$"), (0, -0.1, 0), 1.0, "#e0a100", g, depth=0.05)
    return g


def p_rocket(c):
    g = empty("rocket")
    prim("cylinder", scale=(0.45, 0.45, 1.6), color="#f1faee", parent=g)
    prim("cone", (0, 0, 1.15), (0.45, 0.45, 0.7), color=c.get("color", "#e63946"), parent=g)
    prim("sphere", (0, -0.42, 0.3), (0.18, 0.08, 0.18), color="#48cae4", parent=g, glossy=True)
    for i in range(3):
        a = i / 3 * math.tau
        prim("cube", (math.cos(a) * 0.5, math.sin(a) * 0.5, -0.65), (0.08, 0.35, 0.45), rot=(0, 0, a), color=c.get("color", "#e63946"), parent=g)
    prim("cone", (0, 0, -1.05), (0.3, 0.3, -0.5), color="#ff9f1c", parent=g, emit=6)
    return g


def p_drop(c):
    g = empty("drop")
    blob([(0, 0, -0.3, 0.95), (0, 0, 0.35, 0.6), (0, 0, 0.8, 0.3)], c.get("color", "#4cc9f0"), g)
    return g


def p_bean(c):
    """Simple original toy character."""
    g = empty("bean")
    col = c.get("color", "#ffb703")
    body = prim("sphere", (0, 0, 0), (0.75, 0.6, 1.0), color=col, parent=g)
    body["squash"] = 1
    eyes(g, z=0.45, y=-0.5, spread=0.25, size=0.15)
    mood = c.get("mood", {"shake": "shock", "fall": "sad"}.get(c.get("action"), "happy"))
    mouth(g, -0.58, 0.08, mood=mood)
    cheeks(g, -0.52, 0.2, 0.45)
    for sx in (-1, 1):
        arm = empty("arm", (sx * 0.68, 0, 0.1))
        arm.parent = g
        arm["wave"] = sx
        prim("sphere", (sx * 0.1, 0, -0.2), (0.14, 0.14, 0.36), rot=(0, sx * 0.5, 0), color=col, parent=arm)
        prim("sphere", (sx * 0.3, -0.05, -1.05), (0.2, 0.3, 0.12), color="#333333", parent=g)
    return g


def p_tree(c):
    g = empty("tree")
    prim("cylinder", (0, 0, -0.6), (0.18, 0.18, 1.0), color="#8d5524", parent=g)
    blob([(0, 0, 0.5, 0.8), (0.45, 0.1, 0.25, 0.55), (-0.45, -0.1, 0.3, 0.55), (0, 0, 1.0, 0.5)], c.get("color", "#38b000"), g)
    return g


def p_building(c):
    g = empty("building")
    col = c.get("color", "#adb5bd")
    prim("cube", (0, 0, 0), (1.2, 1.0, 2.2), color=col, parent=g)
    for row in range(4):
        for colx in (-0.3, 0.3):
            prim("cube", (colx, -0.51, -0.75 + row * 0.5), (0.25, 0.02, 0.3), color="#ffe066", parent=g, emit=1.5)
    return g


def p_brain(c):
    g = empty("brain")
    rnd = random.Random(11)
    balls = [(rnd.uniform(-0.8, 0.8), rnd.uniform(-0.6, 0.6), rnd.uniform(-0.4, 0.6), rnd.uniform(0.35, 0.5)) for _ in range(22)]
    blob(balls, c.get("color", "#ffafcc"), g, resolution=0.06)
    return g


def p_box(c):
    g = empty("box")
    prim("cube", scale=(1.4, 1.4, 1.4), color=c.get("color", "#ff8fab"), parent=g)
    return g


PRESETS = {k[2:]: v for k, v in globals().items() if k.startswith("p_")}


def build_objects(spec):
    """Custom model from primitives: spec['objects'] = [{kind, loc, scale, rot, color}]."""
    g = empty("custom")
    for o in spec.get("objects", []):
        if o.get("kind") == "blob":
            blob(o["balls"], o.get("color", "#ffffff"), g)
        elif o.get("kind") == "text":
            text3d(o["body"], tuple(o.get("loc", (0, 0, 0))), o.get("size", 1), o.get("color", "#fff"), g)
        else:
            prim(o.get("kind", "sphere"), tuple(o.get("loc", (0, 0, 0))), tuple(o.get("scale", (1, 1, 1))),
                 tuple(o.get("rot", (0, 0, 0))), o.get("color", "#ffffff"), g, glossy=o.get("glossy", False))
    return g


def make_subject(spec):
    if spec.get("objects"):
        return build_objects(spec)
    return PRESETS.get(spec.get("preset", "box"), p_box)(spec)


# ---------------------------------------------------------------- stage

def stage(spec, palette):
    w = bpy.context.scene.world or bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = hex_rgba(spec.get("bg", palette.get("bg", "#1d3557")))
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9
    # floor that fades into background colour
    if spec.get("floor", True):
        cyclorama(spec.get("floor_color", palette.get("floor", "#264b73")))
    # soft 3-point lighting
    for loc, energy, size in (((-4, -5, 6), 900, 6), ((5, -3, 3), 350, 4), ((0, 6, 5), 600, 5), ((-3, 4, 1.5), 500, 2)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        L = bpy.context.object
        L.data.energy, L.data.size = energy, size
        L.visible_camera = False
        L.visible_glossy = False
        L.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def lighten(h, k):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{int(v + (255 - v) * k) if k > 0 else int(v * (1 + k)):02x}" for v in c)


def decorations(spec, palette, frames, seed=7):
    """Soft out-of-focus shapes behind the subject, so the frame never looks empty."""
    if spec.get("deco", palette.get("deco", True)) is False:
        return
    rnd = random.Random(spec.get("seed", seed))
    base = spec.get("bg", palette.get("bg", "#1d3557"))
    kinds = ["sphere", "torus", "ico", "sphere"]
    for i in range(14):
        k = rnd.choice(kinds)
        loc = (rnd.uniform(-9, 9), rnd.uniform(3.5, 8.0), rnd.uniform(-0.6, 5.5))
        sc = rnd.uniform(0.15, 0.5)
        col = lighten(base, rnd.uniform(0.12, 0.35))
        o = prim(k, loc, (sc, sc, sc * (0.35 if k == "torus" else 1)), (rnd.random() * 3, rnd.random() * 3, 0), col)
        z = o.location.z
        o.keyframe_insert("location", frame=1)
        o.location.z = z + rnd.uniform(0.2, 0.5)
        o.keyframe_insert("location", frame=frames)


def animate_life(frames, seed=3):
    """Blinks, arm waves and squash/stretch for anything that has a face."""
    rnd = random.Random(seed)
    for o in bpy.context.scene.objects:
        if "blink" in o.keys():
            t = rnd.randint(int(frames * 0.25), max(int(frames * 0.25) + 1, int(frames * 0.7)))
            for f, z in ((t - 2, 1.0), (t, 0.08), (t + 2, 1.0)):
                o.scale = (1, 1, z)
                o.keyframe_insert("scale", frame=max(1, f))
        if "wave" in o.keys():
            sx = o["wave"]
            for i, f in enumerate(range(1, frames + 1, 8)):
                o.rotation_euler = (0, sx * (0.25 if i % 2 else -0.35), 0)
                o.keyframe_insert("rotation_euler", frame=f)
        if "squash" in o.keys():
            base = o.scale.copy()
            for i, f in enumerate(range(1, frames + 1, 12)):
                k = 1.0 + (0.04 if i % 2 else -0.03)
                o.scale = (base.x / k ** 0.5, base.y / k ** 0.5, base.z * k)
                o.keyframe_insert("scale", frame=f)


def cyclorama(color, z=-1.25, wall_y=9.0, radius=5.0, width=90.0):
    """Seamless studio backdrop: floor that curves up into a back wall (no horizon line)."""
    import bmesh
    prof = [(y, z) for y in (-40.0, -10.0, 0.0, wall_y - radius)]
    for i in range(1, 13):
        a = i / 12 * math.pi / 2
        prof.append((wall_y - radius + math.sin(a) * radius, z + radius - math.cos(a) * radius))
    prof += [(wall_y, z + radius + 10), (wall_y, z + 60)]
    me = bpy.data.meshes.new("cyc")
    bm = bmesh.new()
    rows = [[bm.verts.new((x, y, zz)) for (y, zz) in prof] for x in (-width / 2, width / 2)]
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("cyc", me)
    bpy.context.collection.objects.link(o)
    for p in me.polygons:
        p.use_smooth = True
    o.data.materials.append(mat(color, rough=0.85))
    return o


def pop(obj, f0, f1, overshoot=1.15):
    s = obj.scale.copy()
    obj.scale = (0.001,) * 3
    obj.keyframe_insert("scale", frame=f0)
    obj.scale = s * overshoot
    obj.keyframe_insert("scale", frame=int(f0 + (f1 - f0) * 0.7))
    obj.scale = s
    obj.keyframe_insert("scale", frame=f1)


# ---------------------------------------------------------------- camera

DIST = {"compare": 8.5, "swarm": 8.0, "big_text": 7.0, "count": 7.0}


def camera(spec, frames, vertical):
    bpy.ops.object.camera_add()
    cam = bpy.context.object
    bpy.context.scene.camera = cam
    cam.data.lens = 38 if vertical else 40
    target = empty("target", tuple(spec.get("target", (0, 0, 0.2))))
    tc = cam.constraints.new("TRACK_TO")
    tc.target = target
    tc.track_axis, tc.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    cam.data.dof.use_dof = spec.get("dof", True)
    cam.data.dof.focus_object = target
    cam.data.dof.aperture_fstop = spec.get("fstop", 2.2)
    d = spec.get("distance", DIST.get(spec.get("type"), 6.5)) * (1.2 if vertical else 1.0)
    move = spec.get("camera", "push_in")
    a0 = math.radians(spec.get("angle", -20))
    h = spec.get("height", 1.2)

    def pos(t):  # t in 0..1
        if move == "push_in":
            r, a = d * (1.2 - 0.3 * t), a0 + 0.15 * t
        elif move == "pull_out":
            r, a = d * (0.9 + 0.35 * t), a0 - 0.15 * t
        elif move == "orbit":
            r, a = d, a0 + math.radians(70) * t
        elif move == "dolly":
            r, a = d, a0 - math.radians(35) * (t - 0.5)
        elif move == "xray":
            r, a = d * (1.1 - 0.75 * t), a0
        else:  # static wobble
            r, a = d, a0 + 0.05 * math.sin(t * math.pi)
        return Vector((math.sin(a) * r, -math.cos(a) * r, h + (0.6 if move == "xray" else 0.3) * (1 - t)))

    # whip-in: start far off to the side, snap into place over 5 frames
    whip = pos(0) + Vector((3.5, -1.5, 1.0))
    cam.location = whip
    cam.keyframe_insert("location", frame=1)
    steps = 6
    for i in range(steps + 1):
        f = 6 + int((frames - 6) * i / steps)
        cam.location = pos(i / steps)
        cam.keyframe_insert("location", frame=f)
    for fc in _fcurves(cam):
        for k in fc.keyframe_points:
            k.interpolation = "BEZIER"
    return cam


def _fcurves(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    out = []  # Blender 5 layered actions
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


# ---------------------------------------------------------------- beat types

def idle_motion(g, frames, kind="bob"):
    g.keyframe_insert("rotation_euler", frame=1)
    g.rotation_euler.z += math.radians(25)
    g.keyframe_insert("rotation_euler", frame=frames)
    if kind == "bob":
        z = g.location.z
        for f, dz in ((1, 0), (frames // 2, 0.15), (frames, 0)):
            g.location.z = z + dz
            g.keyframe_insert("location", frame=f)


def beat_hero(spec, frames, palette):
    g = make_subject(spec)
    g.scale = (spec.get("scale", 1.0),) * 3
    pop(g, 1, 9)
    idle_motion(g, frames)
    return g


def beat_xray(spec, frames, palette):
    spec = dict(spec, preset=spec.get("preset", "cell"))
    g = make_subject(spec)
    shells = [o for o in g.children if o.name.startswith("shell")] or g.children[:1]
    for s in shells:  # outer layer fades away as camera dives in
        m = s.active_material.copy()
        s.active_material = m
        a = m.node_tree.nodes["Principled BSDF"].inputs["Alpha"]
        a.default_value = 1.0
        a.keyframe_insert("default_value", frame=int(frames * 0.25))
        a.default_value = 0.12
        a.keyframe_insert("default_value", frame=int(frames * 0.6))
    idle_motion(g, frames, "spin")
    return g


def beat_swarm(spec, frames, palette):
    root = empty("swarm")
    n = spec.get("count", 24)
    rnd = random.Random(spec.get("seed", 1))
    for i in range(n):
        g = make_subject(spec)
        g.parent = root
        s = spec.get("item_scale", 0.35)
        g.scale = (s,) * 3
        end = Vector((rnd.uniform(-3.5, 3.5), rnd.uniform(-1.5, 2.5), rnd.uniform(-0.8, 2.2)))
        g.location = (0, 0, 0)
        g.keyframe_insert("location", frame=1)
        g.location = end
        g.keyframe_insert("location", frame=int(6 + rnd.uniform(0, frames * 0.4)))
        g.rotation_euler = (rnd.random() * 3, rnd.random() * 3, rnd.random() * 3)
        g.keyframe_insert("rotation_euler", frame=1)
        g.rotation_euler.z += rnd.uniform(2, 5)
        g.keyframe_insert("rotation_euler", frame=frames)
    return root


def fit_size(body, size, width=6.0):
    return min(size, width / max(1, len(body) * 0.55))


def beat_big_text(spec, frames, palette):
    body = spec.get("text", "?")
    t = text3d(body, (0, 0, 0.3), fit_size(body, spec.get("size", 1.4)), spec.get("color", palette.get("accent", "#ffd166")), depth=0.3)
    pop(t, 1, 10)
    idle_motion(t, frames, "spin")
    if spec.get("preset") or spec.get("objects"):
        g = make_subject(spec)
        g.location = (0, 1.5, -0.3)
        g.scale = (0.8,) * 3
    return t


def beat_count(spec, frames, palette):
    longest = f'{spec.get("prefix", "")}{int(float(spec.get("to", 100))):,}{spec.get("suffix", "")}'
    t = text3d("0", (0, 0, 0.3), fit_size(longest, spec.get("size", 1.5)), spec.get("color", palette.get("accent", "#ffd166")), depth=0.3)
    start, end = float(spec.get("from", 0)), float(spec.get("to", 100))
    prefix, suffix = spec.get("prefix", ""), spec.get("suffix", "")
    t["count"] = {"start": start, "end": end, "prefix": prefix, "suffix": suffix, "frames": frames}
    pop(t, 1, 8)
    return t


def update_counters(scene):
    for o in scene.objects:
        if "count" in o.keys():
            c = o["count"]
            p = min(1.0, scene.frame_current / max(1, c["frames"] * 0.75))
            p = 1 - (1 - p) ** 3
            o.data.body = f'{c["prefix"]}{int(c["start"] + (c["end"] - c["start"]) * p):,}{c["suffix"]}'


def beat_compare(spec, frames, palette):
    a = dict(spec.get("left", {"preset": "box"}))
    b = dict(spec.get("right", {"preset": "planet"}))
    ga, gb = make_subject(a), make_subject(b)
    sa, sb = a.get("scale", 0.8), b.get("scale", 0.8)
    gap = 0.4
    ga.location, gb.location = (-(gap + 1.2 * sa), 0, 0), ((gap + 1.2 * sb), 0, 0)
    ga.scale, gb.scale = (sa,) * 3, (sb,) * 3
    pop(ga, 1, 9)
    pop(gb, 6, 14)
    for g in (ga, gb):
        idle_motion(g, frames)
    return ga


def beat_character(spec, frames, palette):
    g = p_bean(spec)
    act = spec.get("action", "jump")
    if act == "jump":
        for f, z in ((1, 0), (frames * 0.3, 1.2), (frames * 0.55, 0), (frames * 0.75, 0.5), (frames, 0)):
            g.location.z = z
            g.keyframe_insert("location", frame=int(f))
    elif act == "shake":
        for i in range(0, frames, 3):
            g.rotation_euler.y = math.radians(10 if (i // 3) % 2 else -10)
            g.keyframe_insert("rotation_euler", frame=i + 1)
    elif act == "fall":
        g.keyframe_insert("rotation_euler", frame=int(frames * 0.3))
        g.rotation_euler.x = math.radians(-85)
        g.keyframe_insert("rotation_euler", frame=int(frames * 0.5))
        g.location.z = -0.6
        g.keyframe_insert("location", frame=int(frames * 0.5))
    if spec.get("prop"):
        p = make_subject({"preset": spec["prop"]})
        p.location, p.scale = (1.7, 0, 0), (0.6,) * 3
        idle_motion(p, frames)
    return g


BEATS = {"hero": beat_hero, "xray": beat_xray, "swarm": beat_swarm, "big_text": beat_big_text,
         "count": beat_count, "compare": beat_compare, "character": beat_character}


# ---------------------------------------------------------------- build

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATS.clear()


def build_beat(spec, frames, palette, vertical=False):
    reset()
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, frames
    if spec.get("type") == "shot":  # hand-made story shot (studio/shots/<episode>.py)
        from . import shots
        shots.run(spec["shot"], frames, vertical, spec)
        from . import anim
        anim.polish(frames)
        bpy.app.handlers.frame_change_pre.clear()
        return sc
    stage(spec, palette)
    decorations(spec, palette, frames)
    BEATS.get(spec.get("type", "hero"), beat_hero)(spec, frames, palette)
    animate_life(frames)
    camera(spec, frames, vertical)
    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(update_counters)
    return sc
